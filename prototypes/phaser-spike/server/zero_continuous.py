"""Agent 0 long-running experiments on the current V2 engine.

The Node host owns the world and the database. This module drives it over a
line protocol, keeps the private cognition sidecar, enforces budgets and stop
conditions, and writes recoverable snapshots, screenshots and reports.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import queue
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work" / "world-v2" / "zero-continuity"
HOST_SCRIPT = "server/zero-host.mjs"
SNAPSHOT_EVERY = 10
SCREENSHOT_EVERY = 25
REPORT_EVERY = 50
MAX_EXPERIENCE = 4000
ACTION_FIELDS = {"op", "kind", "cells", "r", "from"}
CONTINUITY_FIELDS = {"experience", "plan"}
PLAN_STATUSES = {"active", "paused", "completed", "abandoned"}
PLAN_ACTIONS = {"create", "update", "abandon"}
BROWSERS = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
)


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    with temp.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def append_event(path, data):
    with Path(path).open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(data, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path, default=None):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def database_image(path):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RuntimeError("实验数据库完整性检查失败")
        body = conn.execute("SELECT body FROM world WHERE id=1").fetchone()
        history = conn.execute("SELECT rev,time,action FROM history ORDER BY rev").fetchall()
        return {"world": json.loads(body[0]) if body else None, "history": history}
    finally:
        conn.close()


def backup_sqlite(source, destination):
    src = sqlite3.connect(Path(source).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(destination)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    database_image(destination)


def delta_changed(delta):
    if not delta:
        return False
    return bool(
        delta["added"]["total"]
        or delta["removed"]["total"]
        or delta["changed"]["total"]
        or delta["life"]
        or delta["maps_added"]
        or delta["maps_removed"]
    )


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def browser_path():
    override = os.environ.get("ZERO_BROWSER")
    if override:
        return Path(override) if Path(override).is_file() else None
    for candidate in BROWSERS:
        if Path(candidate).is_file():
            return Path(candidate)
    return None


class FileLock:
    """Prevents two runners from writing the same experiment directory."""

    def __init__(self, path):
        self.path = Path(path)
        self.handle = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a+")
        try:
            if os.name == "nt":
                import msvcrt

                self.handle.seek(0)
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            self.handle.close()
            self.handle = None
            raise RuntimeError("实验目录已被另一个运行占用") from error
        self.handle.seek(0)
        self.handle.truncate()
        self.handle.write(json.dumps({"pid": os.getpid(), "at": utcnow()}))
        self.handle.flush()
        return self

    def __exit__(self, *_):
        if self.handle:
            try:
                if os.name == "nt":
                    import msvcrt

                    self.handle.seek(0)
                    msvcrt.locking(self.handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
            finally:
                self.handle.close()
                self.handle = None


def normalize_plan(update):
    """Accept both the flat and the nested plan shape the model may emit.

    Returns (plan, converted). Ambiguous or mixed objects raise instead of being
    guessed at, so the existing validation stays the only authority on meaning.
    """
    if not isinstance(update, dict) or not update:
        return update, False
    keys = set(update)
    if "action" in keys:
        if keys & PLAN_ACTIONS:
            raise ValueError("计划对象同时给出 action 和嵌套动作，含义冲突")
        return update, False
    nested = keys & PLAN_ACTIONS
    if not nested:
        return update, False
    if len(nested) > 1:
        raise ValueError("计划对象同时给出多个动作，含义冲突")
    action = next(iter(nested))
    payload = update[action]
    if not isinstance(payload, dict):
        raise ValueError("计划动作的值必须是对象")
    if keys - nested:
        raise ValueError("计划对象混用了嵌套与平铺字段")
    if "action" in payload:
        raise ValueError("计划动作的值里不能再给出 action")
    return {"action": action, **payload}, True


def validate_decision(choice):
    """The decision contract of the existing Qoder host: one action per round."""
    if not isinstance(choice, dict):
        raise ValueError("决策必须是对象")
    if not set(choice) <= ACTION_FIELDS | CONTINUITY_FIELDS:
        raise ValueError("决策包含未知字段")
    if choice.get("op") == "wait":
        action = {"op": "wait"}
    elif choice.get("op") == "edit":
        if not {"kind", "cells", "r"} <= set(choice):
            raise ValueError("edit 缺少字段")
        action = {key: choice[key] for key in ACTION_FIELDS if key in choice}
        if not isinstance(action["kind"], str) or not action["kind"].strip():
            raise ValueError("kind 无效")
        if not isinstance(action["cells"], list) or not action["cells"]:
            raise ValueError("cells 必须非空")
        points = action["cells"] + ([action["from"]] if "from" in action else [])
        if any(not isinstance(point, list) or len(point) != 2 or
               any(type(axis) is not int for axis in point) for point in points):
            raise ValueError("坐标无效")
        if type(action["r"]) is not int or not 0 <= action["r"] < 4:
            raise ValueError("r 无效")
        if (action["kind"] == "移动") != ("from" in action):
            raise ValueError("移动必须且只能附带 from")
    else:
        raise ValueError("只允许 wait 或 edit")
    experience = choice.get("experience")
    if experience is not None:
        if not isinstance(experience, str):
            raise ValueError("experience 必须是字符串")
        if len(experience) > MAX_EXPERIENCE:
            raise ValueError("experience 过长")
    plan = choice.get("plan")
    if plan is not None and not isinstance(plan, dict):
        raise ValueError("plan 必须是对象")
    return {"action": action, "experience": experience, "plan": plan}


class World:
    """The Node host process. Only stdin may change the world."""

    def __init__(self, directory, port=None, capture=True, view_only=False,
                 database=None, sample=None):
        self.directory = Path(directory)
        self.port = port or free_port()
        env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "TEMP", "TMP")
               if key in os.environ}
        env.update(
            V2_DB=str(database or (self.directory / "world.sqlite")),
            V2_HOST="127.0.0.1",
            PORT=str(self.port),
        )
        if view_only:
            env["V2_VIEW_ONLY"] = "1"
        if capture and not view_only:
            env["V2_CAPTURE_DIR"] = str(self.directory / "captures")
            env["V2_STATUS_FILE"] = str(self.directory / "state.json")
            env["V2_SNAPSHOT_DIR"] = str(self.directory / "snapshots")
        if sample:
            env["V2_SAMPLE"] = sample
        self.proc = subprocess.Popen(
            ["node", HOST_SCRIPT],
            cwd=ROOT,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            encoding="utf-8",
        )
        self.lines = queue.Queue()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        for line in self.proc.stdout:
            self.lines.put(line)

    def send(self, mode, action=None, **extra):
        request = {"mode": mode}
        if action is not None:
            request["action"] = action
        request.update(extra)
        self.proc.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()
        try:
            line = self.lines.get(timeout=120)
        except queue.Empty as error:
            raise RuntimeError("V2 宿主无响应") from error
        return json.loads(line)

    def __enter__(self):
        return self.send

    def __exit__(self, *_):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=10)
        self.proc.stdin.close()
        self.proc.stdout.close()
        self.reader.join(timeout=1)


class Experiment:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        root = WORK.resolve()
        if self.directory == root or root not in self.directory.parents:
            raise ValueError("实验目录必须位于 .work/world-v2/zero-continuity 内")
        self.directory.mkdir(parents=True, exist_ok=True)
        if self.directory.is_symlink():
            raise ValueError("实验目录不能是符号链接")
        self.world_path = self.directory / "world.sqlite"
        self.baseline_path = self.directory / "baseline.sqlite"
        self.state_path = self.directory / "state.json"
        self.cognition_path = self.directory / "cognition.json"
        self.pending_path = self.directory / "pending.json"
        self.control_path = self.directory / "control.json"
        self.events_path = self.directory / "events.jsonl"
        self.manifest_path = self.directory / "manifest.json"
        self.baseline_digest_path = self.directory / "baseline_digest.json"
        self.lock_path = self.directory / "run.lock"
        self.snapshots_dir = self.directory / "snapshots"
        self.reports_dir = self.directory / "reports"
        self.captures_dir = self.directory / "captures"
        if self.world_path.resolve() == self.baseline_path.resolve():
            raise ValueError("工作库与基线库必须分离")

    @classmethod
    def fresh(cls, directory, sample="initial"):
        experiment = cls(directory)
        if experiment.state_path.exists():
            return experiment
        if experiment.world_path.exists() or experiment.baseline_path.exists():
            raise RuntimeError("实验目录已有存档，拒绝覆盖")
        with World(experiment.directory, capture=False, sample=sample) as send:
            observation = send("observe")
            digest = send("digest")
        backup_sqlite(experiment.world_path, experiment.baseline_path)
        atomic_json(experiment.manifest_path, {
            "version": 2,
            "created_at": utcnow(),
            "source_run_id": "sample:" + sample,
            "baseline_sha256": file_hash(experiment.baseline_path),
        })
        atomic_json(experiment.baseline_digest_path, digest)
        atomic_json(experiment.cognition_path,
                    {"version": 2, "experiences": [], "plans": []})
        atomic_json(experiment.state_path, experiment._initial_state(observation["rev"]))
        return experiment

    def import_experiences(self, source):
        """Carry earlier experiences and counters into this experiment."""
        source = Path(source)
        old_cognition = read_json(source / "cognition.json")
        old_state = read_json(source / "state.json")
        if not old_cognition or not old_state:
            raise RuntimeError("来源实验缺少 cognition.json 或 state.json")
        cognition = read_json(self.cognition_path)
        state = read_json(self.state_path)
        if cognition["experiences"]:
            raise RuntimeError("本实验已有经历，拒绝重复导入")
        cognition["experiences"] = deepcopy(old_cognition.get("experiences", []))
        cognition["plans"] = deepcopy(old_cognition.get("plans", []))
        cognition["imported_from"] = {
            "experiment": source.name,
            "experiences": len(cognition["experiences"]),
            "plans": len(cognition["plans"]),
            "at": utcnow(),
        }
        atomic_json(self.cognition_path, cognition)
        state["decision_seq"] = int(old_state.get("decision_seq", 0))
        state["calls"] = int(old_state.get("calls", 0))
        state["credits"] = float(old_state.get("credits", 0.0))
        state["cost_unit"] = old_state.get("cost_unit")
        state["imported_from"] = source.name
        self._save_state(state)
        append_event(self.events_path, {
            "event": "experiences_imported", "from": source.name,
            "experiences": len(cognition["experiences"]),
            "plans": len(cognition["plans"]), "at": utcnow(),
        })
        return {"experiences": len(cognition["experiences"]),
                "plans": len(cognition["plans"]),
                "decision_seq": state["decision_seq"],
                "credits": state["credits"]}

    def _initial_state(self, rev):
        return {
            "version": 2,
            "run_id": self.directory.name,
            "status": "ready",
            "decision_source": None,
            "calls": 0,
            "call_failures": 0,
            "cost_cny": 0.0,
            "credits": 0.0,
            "cost_unit": None,
            "active_seconds": 0.0,
            "decision_seq": 0,
            "wait_streak": 0,
            "failure_streak": 0,
            "last_rev": rev,
            "last_feedback": None,
            "changes_from_baseline": {"added": 0, "removed": 0, "changed": 0},
            "updated_at": utcnow(),
        }

    def _load(self):
        state = read_json(self.state_path)
        cognition = read_json(self.cognition_path)
        manifest = read_json(self.manifest_path)
        if not state or not cognition or not manifest:
            raise RuntimeError("实验状态不完整")
        if file_hash(self.baseline_path) != manifest["baseline_sha256"]:
            raise RuntimeError("基线存档已改变")
        for key, value in (("credits", 0.0), ("cost_unit", None), ("failure_streak", 0),
                           ("call_failures", 0), ("wait_streak", 0)):
            state.setdefault(key, value)
        return state, cognition

    def _save_state(self, state):
        state["updated_at"] = utcnow()
        atomic_json(self.state_path, state)

    def pause(self):
        atomic_json(self.control_path, {"command": "pause", "at": utcnow()})
        state = read_json(self.state_path)
        if state and state["status"] != "running":
            state["status"] = "paused"
            self._save_state(state)

    def resume(self):
        state = read_json(self.state_path)
        if not state or state["status"] == "stopped":
            raise RuntimeError("已退出实验不能恢复")
        if self.control_path.exists():
            self.control_path.unlink()
        if state["status"] in {"interrupted", "error"} and self.pending_path.exists():
            interrupted = read_json(self.pending_path)
            atomic_json(self.directory / ("interrupted-" + uuid4().hex + ".json"), interrupted)
            self.pending_path.unlink()
        state["status"] = "ready"
        self._save_state(state)

    def stop(self):
        atomic_json(self.control_path, {"command": "stop", "at": utcnow()})
        state = read_json(self.state_path)
        if state:
            state["status"] = "stopped"
            self._save_state(state)

    def _model_feedback(self, feedback):
        if not feedback:
            return None
        out = {
            key: feedback.get(key)
            for key in ("decision_seq", "decision_source", "status", "execution",
                        "saved", "rev", "changed", "error", "message", "recovered", "at")
        }
        delta = feedback.get("delta")
        if delta:
            out["delta"] = {
                "rev": delta["rev"],
                "time": delta["time"],
                "map": delta["map"],
                "position": delta["position"],
                "added": delta["added"]["total"],
                "removed": delta["removed"]["total"],
                "changed": delta["changed"]["total"],
                "maps_added": delta["maps_added"],
                "maps_removed": delta["maps_removed"],
                "added_objects": delta["added"]["shown"][:20],
                "removed_objects": delta["removed"]["shown"][:20],
                "life": delta["life"],
            }
        return out

    def _continuity(self, observation, state, cognition):
        result = deepcopy(observation)
        experiences = cognition["experiences"]
        recent = [
            {
                "decision_seq": item.get("decision_seq"),
                "choice": item.get("choice"),
                "note": item.get("note"),
                "result": {
                    key: (item.get("result") or {}).get(key)
                    for key in ("status", "execution", "saved", "rev", "changed", "error")
                },
            }
            for item in experiences[-12:]
        ]
        older = [
            {"decision_seq": item.get("decision_seq"), "note": item.get("note")}
            for item in experiences[:-12][-60:]
        ]
        result["continuity"] = {
            "experiment_id": self.directory.name,
            "long_term_world": True,
            "next_decision_seq": state["decision_seq"] + 1,
            "previous_feedback": self._model_feedback(state["last_feedback"]),
            "experiences": recent,
            "older_experiences": older,
            "plans": deepcopy(cognition["plans"]),
            "imported_from": cognition.get("imported_from"),
            "limits": deepcopy(state.get("limits")),
        }
        return result

    def _apply_plan(self, cognition, update, seq):
        if update is None:
            return None
        if not isinstance(update, dict) or update.get("action") not in {"create", "update", "abandon"}:
            raise ValueError("计划操作无效")
        action = update["action"]
        if action == "create":
            text = update.get("text")
            if not isinstance(text, str) or not text.strip():
                raise ValueError("新计划需要文本")
            plan = {
                "id": "p-" + str(seq),
                "text": text.strip(),
                "status": "active",
                "created_seq": seq,
                "updated_seq": seq,
                "history": [{"seq": seq, "action": "create", "at": utcnow()}],
            }
            cognition["plans"].append(plan)
            return plan["id"]
        plan_id = update.get("id")
        plan = next((item for item in cognition["plans"] if item["id"] == plan_id), None)
        if not plan:
            raise ValueError("计划不存在")
        if action == "update":
            if "text" in update:
                if not isinstance(update["text"], str) or not update["text"].strip():
                    raise ValueError("计划文本无效")
                plan["text"] = update["text"].strip()
            if "status" in update:
                if update["status"] not in PLAN_STATUSES - {"abandoned"}:
                    raise ValueError("计划状态无效")
                plan["status"] = update["status"]
        else:
            plan["status"] = "abandoned"
        plan["updated_seq"] = seq
        plan["history"].append({"seq": seq, "action": action, "at": utcnow()})
        return plan_id

    def _execute(self, send, choice, before, progress=None):
        try:
            decision = validate_decision(choice)
        except ValueError as error:
            after = send("observe")
            if delta_changed(after["delta"]):
                raise RuntimeError("无效决策出现了意外世界变化")
            return {
                "decision": None,
                "status": "invalid",
                "execution": "failure",
                "saved": False,
                "rev": after["rev"],
                "changed": False,
                "delta": after["delta"],
                "message": None,
                "error": str(error),
                "observation": after,
            }
        action = decision["action"]
        error = None
        message = None
        receipt = {}
        if action["op"] == "wait":
            send("wait")
            status = "wait"
        else:
            preview = send("preview", action)
            if "error" in preview:
                status, error = "preview_rejected", preview["error"]
            else:
                receipt = send("commit", action)
                if receipt.get("saved"):
                    status = "committed"
                    message = receipt.get("message")
                    if progress:
                        progress(receipt.get("rev"), receipt.get("log_seq"))
                else:
                    status = "rejected"
                    error = receipt.get("error", "提交被拒绝")
        after = send("observe")
        delta = after["delta"]
        changed = delta_changed(delta)
        if status == "committed" and not receipt.get("saved"):
            raise RuntimeError("提交回执与世界差异不一致")
        if status != "committed" and changed:
            raise RuntimeError("失败或等待出现了意外世界变化")
        return {
            "decision": decision,
            "status": status,
            "execution": "success" if status == "committed" else (
                "wait" if status == "wait" else "failure"),
            "saved": bool(receipt.get("saved")),
            "rev": after["rev"],
            "changed": changed,
            "delta": delta,
            "message": message,
            "error": error,
            "observation": after,
        }

    def _record(self, state, cognition, choice, usage, outcome, source, recovered=False):
        decision = outcome["decision"]
        seq = state["decision_seq"] + 1
        feedback = {
            "decision_seq": seq,
            "decision_source": source,
            "status": outcome["status"],
            "execution": outcome["execution"],
            "saved": outcome["saved"],
            "rev": outcome["rev"],
            "changed": outcome["changed"],
            "delta": outcome["delta"],
            "message": outcome["message"],
            "error": outcome["error"],
            "usage": usage,
            "plans_seen": outcome.get("plans_seen"),
            "recovered": recovered,
            "at": utcnow(),
        }
        experience = {
            "decision_seq": seq,
            "choice": choice if isinstance(choice, dict) else None,
            "result": feedback,
            "note": decision["experience"] if decision else None,
        }
        plan_error = None
        plan_normalized = False
        raw_plan = decision["plan"] if decision else None
        try:
            plan_update, plan_normalized = normalize_plan(raw_plan)
            self._apply_plan(cognition, plan_update, seq)
        except ValueError as error:
            plan_error = str(error)
        if plan_error:
            feedback["plan_error"] = plan_error
        if plan_normalized:
            feedback["plan_format"] = "nested-normalized"
        cognition["experiences"].append(experience)
        atomic_json(self.cognition_path, cognition)
        append_event(self.events_path, {
            "decision_seq": seq,
            "decision_source": source,
            "choice": experience["choice"],
            "result": feedback,
        })
        if plan_normalized and not plan_error:
            append_event(self.events_path, {
                "event": "plan_format_normalized", "decision_seq": seq,
                "raw": raw_plan, "at": utcnow(),
            })
        state["decision_seq"] = seq
        state["last_rev"] = outcome["rev"]
        state["last_feedback"] = feedback
        waiting = outcome["execution"] == "wait" and not outcome["changed"]
        state["wait_streak"] = state["wait_streak"] + 1 if waiting else 0
        if outcome["execution"] == "failure":
            state["failure_streak"] += 1
        elif outcome["execution"] == "success":
            state["failure_streak"] = 0
        baseline = outcome["observation"].get("since_baseline")
        if baseline:
            state["changes_from_baseline"] = {
                "added": baseline["added"],
                "removed": baseline["removed"],
                "changed": baseline["changed"],
            }
        self._save_state(state)
        return feedback

    def snapshot(self, send, seq):
        name = "round-%06d" % seq
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        receipt = send("snapshot", name=name)
        if not receipt.get("saved"):
            raise RuntimeError("快照失败：" + str(receipt.get("error")))
        target = self.snapshots_dir / (name + ".sqlite")
        manifest = {
            "name": name,
            "decision_seq": seq,
            "at": utcnow(),
            "rev": receipt.get("rev"),
            "time": receipt.get("time"),
            "world_sha256": file_hash(target),
            "state_sha256": file_hash(self.state_path),
            "cognition_sha256": file_hash(self.cognition_path),
        }
        atomic_json(self.snapshots_dir / (name + ".json"), manifest)
        return manifest

    def restore(self, name):
        source = self.snapshots_dir / (name + ".sqlite")
        if not source.exists():
            raise RuntimeError("快照不存在：" + name)
        database_image(source)
        safety = self.directory / ("world.before-restore-" + uuid4().hex + ".sqlite")
        shutil.copy2(self.world_path, safety)
        shutil.copy2(source, self.world_path)
        append_event(self.events_path, {
            "event": "restored", "snapshot": name, "at": utcnow(),
            "previous_world": safety.name,
        })
        return {"restored": name, "previous_world": safety.name}

    def capture(self, port, rev, time_value):
        browser = browser_path()
        if not browser:
            raise RuntimeError("未找到可用的无头浏览器")
        self.captures_dir.mkdir(parents=True, exist_ok=True)
        profile = tempfile.mkdtemp(prefix="zero-shot-")
        target = Path(profile) / "shot.png"
        try:
            result = subprocess.run(
                [str(browser), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                 "--no-first-run", "--disable-extensions", "--user-data-dir=" + profile,
                 "--window-size=1280,800", "--virtual-time-budget=9000",
                 "--screenshot=" + str(target), "http://127.0.0.1:%d/" % port],
                capture_output=True, timeout=180,
            )
            if result.returncode or not target.exists():
                raise RuntimeError("无头截图失败：" + result.stderr.decode("utf-8", "ignore")[:200])
            body = target.read_bytes()
        finally:
            shutil.rmtree(profile, ignore_errors=True)
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        try:
            conn.request("POST", "/capture.png?rev=%d&time=%d" % (rev, time_value),
                         body=body, headers={"Content-Type": "image/png"})
            response = conn.getresponse()
            payload = json.loads(response.read())
        finally:
            conn.close()
        if not payload.get("saved"):
            raise RuntimeError("截图保存失败：" + str(payload.get("error")))
        return payload

    def mark_phase(self, name, start_seq=None, **info):
        """Record an experiment phase boundary without touching the world.

        A phase owns every round from start_seq onward, so boundaries must not
        overlap; the default is the next round after the current one.
        """
        state, cognition = self._load()
        phases = state.setdefault("phases", {})
        first = state["decision_seq"] + 1 if start_seq is None else int(start_seq)
        entry = {"at": utcnow(), "start_seq": first,
                 "marked_at_seq": state["decision_seq"],
                 "rev": state["last_rev"], "credits": state["credits"], **info}
        phases[name] = entry
        self._save_state(state)
        append_event(self.events_path, {"event": "phase", "phase": name, **entry})
        return entry

    def stats(self):
        state, cognition = self._load()
        phases = state.get("phases") or {}
        boundaries = sorted((value.get("start_seq", 0), key)
                            for key, value in phases.items())
        events = []
        if self.events_path.exists():
            for line in self.events_path.read_text(encoding="utf-8").splitlines():
                try:
                    events.append(json.loads(line))
                except ValueError:
                    continue
        decisions = [item for item in events if "result" in item]

        def phase_of(seq):
            current = None
            for start, name in boundaries:
                if seq >= start:
                    current = name
            return current

        intents = ("计划", "下一步", "打算", "接下来", "后续", "将要", "准备", "先", "待")
        buckets = {}
        for item in decisions:
            name = phase_of(item.get("decision_seq", 0)) or "unassigned"
            bucket = buckets.setdefault(name, {
                "rounds": 0, "plan_attempts": 0, "plan_create": 0, "plan_update": 0,
                "plan_abandon": 0, "plan_errors": 0, "plan_normalized": 0,
                "plans_seen_rounds": 0, "intent_notes": 0, "notes": 0,
                "added": 0, "removed": 0, "changed": 0, "waits": 0, "max_wait_streak": 0,
                "committed": 0, "rejected": 0, "invalid": 0, "credits": 0.0,
                "first_plan_seq": None,
            })
            result = item["result"]
            choice = item.get("choice") or {}
            bucket["rounds"] += 1
            bucket["credits"] = round(bucket["credits"] + float(
                (result.get("usage") or {}).get("credits") or 0), 6)
            status = result.get("status")
            if status == "committed":
                bucket["committed"] += 1
            elif status in {"rejected", "preview_rejected"}:
                bucket["rejected"] += 1
            elif status == "invalid":
                bucket["invalid"] += 1
            if status == "wait":
                bucket["waits"] += 1
            delta = result.get("delta") or {}
            bucket["added"] += (delta.get("added") or {}).get("total", 0)
            bucket["removed"] += (delta.get("removed") or {}).get("total", 0)
            bucket["changed"] += (delta.get("changed") or {}).get("total", 0)
            streak = bucket.get("wait_run", 0) + 1 if status == "wait" else 0
            bucket["wait_run"] = streak
            bucket["max_wait_streak"] = max(bucket["max_wait_streak"], streak)
            if choice.get("plan"):
                bucket["plan_attempts"] += 1
            if result.get("plan_error"):
                bucket["plan_errors"] += 1
            if result.get("plan_format"):
                bucket["plan_normalized"] += 1
            if result.get("plans_seen"):
                bucket["plans_seen_rounds"] += 1
            note = choice.get("experience") or ""
            if note:
                bucket["notes"] += 1
                if any(word in note for word in intents):
                    bucket["intent_notes"] += 1
            raw_plan = choice.get("plan") or {}
            try:
                flat, _ = normalize_plan(raw_plan)
            except ValueError:
                flat = raw_plan if isinstance(raw_plan, dict) else {}
            action = flat.get("action") if isinstance(flat, dict) else None
            if action in ("create", "update", "abandon") and not result.get("plan_error"):
                bucket["plan_" + action] += 1
            if not result.get("plan_error") and action == "create":
                if bucket["first_plan_seq"] is None:
                    bucket["first_plan_seq"] = item.get("decision_seq")
        for plan in cognition["plans"]:
            created = plan.get("created_seq", 0)
            name = phase_of(created) or "unassigned"
            buckets.setdefault(name, {})["plans_alive"] = \
                buckets.get(name, {}).get("plans_alive", 0) + 1
        return {"decision_seq": state["decision_seq"], "credits": state["credits"],
                "phases": phases, "plans_total": len(cognition["plans"]),
                "by_phase": buckets}

    def report(self, state, cognition, observation, seq):
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        events = []
        if self.events_path.exists():
            for line in self.events_path.read_text(encoding="utf-8").splitlines():
                try:
                    events.append(json.loads(line))
                except ValueError:
                    continue
        decisions = [item for item in events if "result" in item]
        window = [item for item in decisions if item["decision_seq"] > seq - REPORT_EVERY]
        statuses = {}
        for item in window:
            status = item["result"].get("status")
            statuses[status] = statuses.get(status, 0) + 1
        failures = [
            {"decision_seq": item["decision_seq"], "error": item["result"].get("error")}
            for item in window if item["result"].get("error")
        ]
        data = {
            "generated_at": utcnow(),
            "decision_seq": seq,
            "rev": observation["rev"],
            "time": observation["time"],
            "map": observation["map"]["id"],
            "maps": [
                {"id": item["id"], "name": item["name"], "items": item["items"],
                 "life": item["life"]}
                for item in observation["maps"]
            ],
            "current_map_kinds": observation["map"]["kinds"],
            "life": observation["life"],
            "since_baseline": observation.get("since_baseline"),
            "decisions_in_window": len(window),
            "status_counts": statuses,
            "failures_in_window": failures[:20],
            "plans": [
                {"id": plan["id"], "status": plan["status"], "text": plan["text"]}
                for plan in cognition["plans"]
            ],
            "experiences": len(cognition["experiences"]),
            "credits": state.get("credits"),
            "cost_unit": state.get("cost_unit"),
            "limits": state.get("limits"),
            "calls": state.get("calls"),
            "call_failures": state.get("call_failures"),
            "wait_streak": state.get("wait_streak"),
            "failure_streak": state.get("failure_streak"),
        }
        atomic_json(self.reports_dir / ("round-%06d.json" % seq), data)
        lines = [
            "# 观察报告 · 第 %d 轮" % seq,
            "",
            "- 生成时间：%s" % data["generated_at"],
            "- 世界版本：%d，世界时间：%d" % (data["rev"], data["time"]),
            "- 当前地图：%s" % data["map"],
            "- 累计决策：%d，模型调用：%d，调用失败：%d"
            % (seq, data["calls"] or 0, data["call_failures"] or 0),
            "- 累计 Credits：%s" % data["credits"],
            "- 连续等待：%d，连续失败：%d" % (data["wait_streak"], data["failure_streak"]),
            "",
            "## 世界",
            "",
        ]
        for item in data["maps"]:
            lines.append("- %s（%s）：%d 个物件%s" % (
                item["name"], item["id"], item["items"], "，含生命" if item["life"] else ""))
        lines += ["", "当前地图物件种类：%s" % json.dumps(data["current_map_kinds"],
                                                     ensure_ascii=False), ""]
        if data["since_baseline"]:
            lines.append("相对基线：新增 %d，移除 %d，变化 %d" % (
                data["since_baseline"]["added"], data["since_baseline"]["removed"],
                data["since_baseline"]["changed"]))
        if data["life"]:
            lines += ["", "## 生命", "", "```json",
                      json.dumps(data["life"], ensure_ascii=False, indent=2), "```"]
        lines += ["", "## 最近 %d 轮决策" % REPORT_EVERY, "",
                  "状态统计：%s" % json.dumps(statuses, ensure_ascii=False)]
        if failures:
            lines += ["", "失败记录：", ""]
            lines += ["- 第 %d 轮：%s" % (item["decision_seq"], item["error"])
                      for item in failures]
        lines += ["", "## 自主计划", ""]
        lines += ["- %s（%s）：%s" % (plan["id"], plan["status"], plan["text"])
                  for plan in data["plans"]] or ["- 无"]
        (self.reports_dir / ("round-%06d.md" % seq)).write_text(
            "\n".join(lines) + "\n", encoding="utf-8")
        return data

    def run(self, decide, *, usage=None, feedback=None, source="synthetic",
            max_seconds, max_calls, max_cost_cny=None, max_credits=None,
            max_consecutive_waits=30, max_consecutive_failures=5,
            snapshot_every=SNAPSHOT_EVERY, screenshot_every=SCREENSHOT_EVERY,
            report_every=REPORT_EVERY, port=None, capture=True):
        if (max_cost_cny is None) == (max_credits is None):
            raise ValueError("必须且只能提供一种费用上限")
        meter = "credits" if max_credits is not None else "cost_cny"
        if source == "qoder" and meter != "credits":
            raise ValueError("Qoder 模式必须使用 Credits 上限")
        if source in {"metered", "qoder"} and usage is None:
            raise ValueError("计量模式必须提供用量回执")
        limit = max_credits if meter == "credits" else max_cost_cny
        if not all(math.isfinite(float(value)) and float(value) >= 0
                   for value in (max_seconds, max_calls, limit)):
            raise ValueError("三项运行限制必须是非负有限数")
        if max_consecutive_waits < 1 or max_consecutive_failures < 1:
            raise ValueError("连续停止阈值必须至少为 1")
        state, cognition = self._load()
        if state["status"] == "stopped":
            raise RuntimeError("已退出实验不能继续")
        baseline_digest = read_json(self.baseline_digest_path)
        if not baseline_digest:
            raise RuntimeError("缺少基线摘要")
        state.update(status="running", decision_source=source, cost_unit=meter, limits={
            "max_seconds": float(max_seconds),
            "max_calls": int(max_calls),
            "max_" + meter: float(limit),
            "max_consecutive_waits": int(max_consecutive_waits),
            "max_consecutive_failures": int(max_consecutive_failures),
            "snapshot_every": int(snapshot_every),
            "screenshot_every": int(screenshot_every),
            "report_every": int(report_every),
        })
        self._save_state(state)
        started = time.monotonic()
        calls = 0
        cost = 0.0
        limit_status = "credit_limit" if meter == "credits" else "cost_limit"
        with FileLock(self.lock_path):
            try:
                if max_seconds == 0 or max_calls == 0 or limit == 0:
                    state["status"] = ("time_limit" if max_seconds == 0
                                       else "call_limit" if max_calls == 0 else limit_status)
                    return deepcopy(state)
                world = World(self.directory, port=port, capture=capture)
                with world as send:
                    send("baseline", summary=baseline_digest)
                    pending = read_json(self.pending_path)
                    if pending:
                        recovered = self._recover(send, state, cognition, pending, source,
                                                  feedback)
                        if recovered is None:
                            state["status"] = "interrupted"
                            return deepcopy(state)
                        self.pending_path.unlink(missing_ok=True)
                        state["status"] = "ready"
                        return deepcopy(state)
                    while True:
                        control = read_json(self.control_path, {})
                        if control.get("command") in {"pause", "stop"}:
                            state["status"] = ("paused" if control["command"] == "pause"
                                               else "stopped")
                            break
                        if time.monotonic() - started >= max_seconds:
                            state["status"] = "time_limit"
                            break
                        if calls >= max_calls:
                            state["status"] = "call_limit"
                            break
                        if state[meter] >= limit:
                            state["status"] = limit_status
                            break
                        before = send("observe")
                        observation = self._continuity(before, state, cognition)
                        seq = state["decision_seq"] + 1
                        atomic_json(self.pending_path, {
                            "decision_seq": seq, "rev": before["rev"], "choice": None,
                            "log_seq": before.get("log_seq", 0),
                        })
                        try:
                            choice = decide(observation)
                        except Exception as error:
                            reason = getattr(error, "reason", None)
                            if isinstance(reason, str) and reason:
                                state["status"] = reason
                                self.pending_path.unlink(missing_ok=True)
                                break
                            state["call_failures"] += 1
                            state["failure_streak"] += 1
                            append_event(self.events_path, {
                                "event": "call_failure", "decision_seq": seq,
                                "error": str(error)[:500], "at": utcnow(),
                            })
                            self._save_state(state)
                            self.pending_path.unlink(missing_ok=True)
                            if state["failure_streak"] >= max_consecutive_failures:
                                state["status"] = "call_failure_limit"
                                break
                            continue
                        call_usage = usage() if usage else {
                            "model": "synthetic", "tokens_in": 0, "tokens_out": 0,
                            "cost_cny": 0.0, "credits": 0.0,
                        }
                        measured = call_usage.get(meter) if isinstance(call_usage, dict) else None
                        if not isinstance(measured, (int, float)) or isinstance(measured, bool):
                            state["status"] = "error"
                            raise RuntimeError("模型用量计量缺失")
                        calls += 1
                        cost += float(measured)
                        state["calls"] += 1
                        state[meter] = round(state[meter] + float(measured), 12)
                        state["last_usage"] = call_usage
                        self._save_state(state)
                        atomic_json(self.pending_path, {
                            "decision_seq": seq, "rev": before["rev"], "choice": choice,
                            "usage": call_usage, "log_seq": before.get("log_seq", 0),
                        })

                        def progress(rev, log_seq, seq=seq, choice=choice,
                                     call_usage=call_usage, before=before):
                            atomic_json(self.pending_path, {
                                "decision_seq": seq, "rev": before["rev"], "choice": choice,
                                "usage": call_usage, "applied": True,
                                "log_seq": before.get("log_seq", 0),
                            })

                        outcome = self._execute(send, choice, before, progress)
                        outcome["plans_seen"] = len(observation["continuity"]["plans"])
                        record = self._record(state, cognition, choice, call_usage,
                                              outcome, source)
                        self.pending_path.unlink(missing_ok=True)
                        if feedback:
                            feedback(deepcopy(record))
                        seq = state["decision_seq"]
                        if capture and screenshot_every and seq % screenshot_every == 0:
                            try:
                                self.capture(world.port, outcome["rev"],
                                             outcome["observation"]["time"])
                            except Exception as error:
                                append_event(self.events_path, {
                                    "event": "screenshot_failed", "decision_seq": seq,
                                    "error": str(error)[:300], "at": utcnow(),
                                })
                        if snapshot_every and seq % snapshot_every == 0:
                            self.snapshot(send, seq)
                        if report_every and seq % report_every == 0:
                            self.report(state, cognition, outcome["observation"], seq)
                        if state["wait_streak"] >= max_consecutive_waits:
                            state["status"] = "wait_limit"
                            break
                        if state["failure_streak"] >= max_consecutive_failures:
                            state["status"] = "failure_limit"
                            break
                    if state["status"] == "running":
                        state["status"] = "ready"
            except Exception:
                state["status"] = "error"
                raise
            finally:
                state["active_seconds"] += time.monotonic() - started
                state["last_run_calls"] = calls
                state["last_run_" + meter] = cost
                self._save_state(state)
        return deepcopy(state)

    def _recover(self, send, state, cognition, pending, source, feedback):
        if not pending.get("choice"):
            return None
        rows = send("actions", since=pending.get("log_seq", 0)).get("rows", [])
        if len(rows) > 1:
            return None
        if rows:
            try:
                decision = validate_decision(pending["choice"])
            except ValueError:
                return None
            if rows[0]["action"] != decision["action"]:
                return None
        outcome = self._execute(send, pending["choice"], send("observe"))
        record = self._record(state, cognition, pending["choice"], pending.get("usage"),
                              outcome, source, recovered=True)
        if feedback:
            feedback(deepcopy(record))
        return record


def synthetic_decision(observation):
    """Offline placeholder used for local checks; never a model decision."""
    if observation["continuity"]["next_decision_seq"] > 1:
        return {"op": "wait"}
    if observation["map"]["inside"]:
        return {"op": "wait"}
    taken = {tuple(item[1]) for item in observation["objects"]}
    taken |= {tuple(int(axis) for axis in key.split(",")) for key in observation["reserved"]}
    taken.add(tuple(observation["anchor"]["p"]))
    for y in range(observation["size"][1]):
        for x in range(observation["size"][0]):
            if (x, y) not in taken:
                return {"op": "edit", "kind": "石路", "cells": [[x, y]], "r": 0}
    return {"op": "wait"}


def load_host(path):
    path = Path(path).resolve(strict=True)
    spec = importlib.util.spec_from_file_location("private_continuous_host", path)
    host = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    sys.modules[spec.name] = host
    spec.loader.exec_module(host)
    if getattr(host, "PROVIDER", None) != "qodercn":
        raise RuntimeError("Only Qoder CLI CN hosts may make game decisions")
    return host


def experiment_directory(value):
    path = Path(value)
    return path if path.is_absolute() else WORK / path


def main():
    parser = argparse.ArgumentParser(description="Agent 0 连续 V2 实验")
    parser.add_argument("experiment")
    commands = parser.add_subparsers(dest="command", required=True)
    fresh = commands.add_parser("fresh")
    fresh.add_argument("--sample", choices=("initial", "terrain", "settlement"),
                       default="initial")
    adopt = commands.add_parser("import-experiences")
    adopt.add_argument("--from", dest="source", type=Path, required=True)
    run = commands.add_parser("run")
    run.add_argument("--host", type=Path)
    mode = run.add_mutually_exclusive_group(required=True)
    mode.add_argument("--qoder", action="store_true")
    mode.add_argument("--offline", action="store_true")
    run.add_argument("--max-seconds", type=float, required=True)
    run.add_argument("--max-calls", type=int, required=True)
    cost = run.add_mutually_exclusive_group(required=True)
    cost.add_argument("--max-credits", type=float)
    cost.add_argument("--max-cost-cny", type=float)
    run.add_argument("--max-consecutive-waits", type=int, default=30)
    run.add_argument("--max-consecutive-failures", type=int, default=5)
    run.add_argument("--port", type=int)
    run.add_argument("--no-capture", action="store_true")
    restore = commands.add_parser("restore")
    restore.add_argument("--snapshot", required=True)
    phase = commands.add_parser("mark-phase")
    phase.add_argument("--name", required=True)
    phase.add_argument("--start-seq", type=int)
    phase.add_argument("--note")
    commands.add_parser("stats")
    for command in ("pause", "resume", "stop", "status", "report"):
        commands.add_parser(command)
    args = parser.parse_args()
    experiment = Experiment(experiment_directory(args.experiment))
    if args.command == "fresh":
        experiment = Experiment.fresh(experiment.directory, args.sample)
    elif args.command == "import-experiences":
        print(json.dumps(experiment.import_experiences(args.source), ensure_ascii=False))
        return
    elif args.command in {"pause", "resume", "stop"}:
        getattr(experiment, args.command)()
    elif args.command == "status":
        experiment._load()
    elif args.command == "restore":
        print(json.dumps(experiment.restore(args.snapshot), ensure_ascii=False))
        return
    elif args.command == "report":
        state, cognition = experiment._load()
        with World(experiment.directory, capture=False) as send:
            send("baseline", summary=read_json(experiment.baseline_digest_path))
            observation = send("observe")
        experiment.report(state, cognition, observation, state["decision_seq"])
    elif args.command == "mark-phase":
        print(json.dumps(experiment.mark_phase(
            args.name, start_seq=args.start_seq,
            **({"note": args.note} if args.note else {})), ensure_ascii=False))
        return
    elif args.command == "stats":
        print(json.dumps(experiment.stats(), ensure_ascii=False, indent=2))
        return
    else:
        if args.qoder and args.host is None:
            parser.error("Qoder 模式必须提供 --host")
        if args.qoder and args.max_credits is None:
            parser.error("Qoder 模式必须使用 --max-credits")
        host = load_host(args.host) if args.qoder else None
        experiment.run(
            host.decide if args.qoder else synthetic_decision,
            usage=host.last_usage if args.qoder else None,
            feedback=host.receive_feedback if args.qoder else None,
            source="qoder" if args.qoder else "synthetic",
            max_seconds=args.max_seconds,
            max_calls=args.max_calls,
            max_cost_cny=args.max_cost_cny,
            max_credits=args.max_credits,
            max_consecutive_waits=args.max_consecutive_waits,
            max_consecutive_failures=args.max_consecutive_failures,
            port=args.port,
            capture=not args.no_capture,
        )
    print(json.dumps(read_json(experiment.state_path), ensure_ascii=False))


if __name__ == "__main__":
    main()
