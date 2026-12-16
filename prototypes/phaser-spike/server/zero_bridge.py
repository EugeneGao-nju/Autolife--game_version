"""Bridge between the running V2 game server and the real Agent 0.

The game server stays the only writer of the world. This bridge reads the
server's own snapshot over HTTP, hands it to the existing Qoder decision host,
and submits the decision through the game's own preview and commit endpoints.
It never opens the world database.
"""
from __future__ import annotations

import argparse
import http.client
import importlib.util
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from zero_plan import (
    apply_plan,
    normalize_plan,
    plan_feedback,
    plan_format_text,
)

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work" / "world-v2" / "zero-bridge"
ACTION_FIELDS = {"op", "kind", "cells", "r", "from"}
CONTINUITY_FIELDS = {"experience", "plan"}
MAX_OBJECTS = 400
MAX_RESERVED = 400
MAX_HISTORY = 20
REGION_RADIUS = 12
BARRIER = {"河流", "湖泊", "山岩"}
# Both the shared-world bridge and the autonomous host write history rows, and
# both are the agent's own actions rather than the player's.
ZERO_SOURCES = {"zero-bridge", "zero-channel"}


def is_zero_row(row):
    return row.get("source") in ZERO_SOURCES

PROTOCOL_PROMPT = (
    "你是 0。你没有身体、角色或玩家化身，只能通过宿主提交的世界编辑指令影响世界。\n"
    "这个世界由你与一位玩家共同影响；服务端是唯一的写入者，你和玩家看到的是同一个世界。\n"
    "本轮只输出一个 JSON 对象，不要输出解释、理由或任何私人内容。\n"
    "可用决策只有三种：\n"
    "1. {\"op\":\"edit\",\"kind\":<部件>,\"cells\":[[x,y],...],\"r\":0-3} 建造；kind 必须是 parts 中的名称。\n"
    "2. {\"op\":\"edit\",\"kind\":\"拆除\",\"cells\":[[x,y],...],\"r\":0-3} 移除格内物件。\n"
    "3. {\"op\":\"edit\",\"kind\":\"移动\",\"cells\":[[x,y]],\"r\":0-3,\"from\":[x,y]} 把一个物件移到空位。\n"
    "4. {\"op\":\"wait\"} 不操作。\n"
    "可附加 \"experience\"（字符串，记录你这一轮的经历）。\n"
    + plan_format_text() + "\n"
    "你不能移动玩家、不能切换工具、不能执行需要站在旁边的动作，也没有撤销操作。\n"
    "所有指令都由游戏引擎校验；被拒绝时返回真实错误，不会伪造成功。\n"
    "仍然生效的游戏规则：建造消耗 bag 中的材料，受 tier 等级、capacity 容量和每笔 16 格限制；"
    "不能建在墙、入口、封闭格、玩家脚下和农牧通道上；建筑只能建在聚落；"
    "树木、花卉、灌木、石路和建筑只能建在室外；隔墙只能建在室内；木桥只能架在河流上；"
    "水面与山岩不可施工；任何编辑之后当前地图的入口和门必须仍然可达。\n"
    "引擎没有地形编辑操作，也没有投放或创造生命的操作。\n"
    "坐标从 0 开始，r 为朝向 0–3。region 是玩家周围的局部详情，objects 是当前地图的全部物件。\n"
    "没有指定任务，也没有必须建设、必须创造生命或必须发展的要求。\n"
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


def read_json(path, default=None):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def append_event(path, data):
    with Path(path).open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(data, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


class BridgeLock:
    """Only one bridge may talk to the game server at a time."""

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
            raise SystemExit("另一个桥接器正在运行") from error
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


class Server:
    def __init__(self, base):
        parsed = urlparse(base)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}:
            raise SystemExit("只允许连接本机回环地址的 V2 服务")
        self.host = parsed.hostname
        self.port = parsed.port or 80

    def _request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=60)
        try:
            payload = None if body is None else json.dumps(body, ensure_ascii=False).encode()
            conn.request(method, path, body=payload,
                         headers={"Content-Type": "application/json", **(headers or {})})
            response = conn.getresponse()
            data = response.read()
            try:
                return response.status, json.loads(data)
            except ValueError:
                return response.status, {"error": data.decode("utf-8", "ignore")[:300]}
        finally:
            conn.close()

    def state(self):
        status, data = self._request("GET", "/state")
        if status != 200:
            raise SystemExit("读取世界快照失败：%s" % data)
        if data.get("navigation") != 2 or not isinstance(data.get("m"), dict):
            raise SystemExit("该端口不是兼容的 V2 服务（navigation 或地图结构不符）")
        return data

    def history(self, since):
        status, data = self._request("GET", "/history?since=%d" % max(0, int(since)))
        if status != 200:
            return []
        return data.get("rows", [])

    def preview(self, action):
        return self._request("POST", "/preview", action)

    def act(self, action):
        return self._request("POST", "/act", action, {"X-Zero-Channel": "1"})


def item_tuple(item):
    return [
        item.get("k"),
        item.get("r", 0),
        item.get("age", 0),
        item.get("hp", 0),
        item.get("fire", 0),
        1 if item.get("open") else 0,
        item.get("stock", 0),
        item.get("drop", 0),
        1 if item.get("lit") else 0,
    ]


def map_items(map_object):
    return {key: item_tuple(item) for key, item in map_object.get("items", {}).items()}


def diff_items(before, after):
    added, removed, changed = [], [], []
    for key, value in after.items():
        if key not in before:
            added.append({"p": [int(axis) for axis in key.split(",")], "k": value[0], "r": value[1]})
        elif before[key] != value:
            changed.append({"p": [int(axis) for axis in key.split(",")],
                            "before": before[key], "after": value})
    for key, value in before.items():
        if key not in after:
            removed.append({"p": [int(axis) for axis in key.split(",")], "k": value[0], "r": value[1]})
    return added, removed, changed


def region_of(map_object, center, radius=REGION_RADIUS):
    x0 = max(0, center[0] - radius)
    y0 = max(0, center[1] - radius)
    x1 = min(map_object["w"] - 1, center[0] + radius)
    y1 = min(map_object["h"] - 1, center[1] + radius)
    items, walls, ports, closed, terrain, wet = [], [], [], [], [], []
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            key = "%d,%d" % (x, y)
            item = map_object.get("items", {}).get(key)
            if item:
                entry = {"k": item.get("k"), "p": item.get("p"), "r": item.get("r", 0)}
                for field in ("age", "hp", "fire", "stock", "drop", "room"):
                    if item.get(field):
                        entry[field] = item[field]
                if "open" in item:
                    entry["open"] = item["open"]
                if "lit" in item:
                    entry["lit"] = item["lit"]
                items.append(entry)
            if map_object.get("walls", {}).get(key):
                walls.append([x, y])
            if map_object.get("wet", {}).get(key):
                wet.append([x, y])
            if map_object.get("terrain", {}).get(key):
                terrain.append([x, y, map_object["terrain"][key]])
            if map_object.get("closed", {}).get(key):
                closed.append([x, y, map_object["closed"][key]])
            port = map_object.get("ports", {}).get(key)
            if port:
                ports.append({"at": [x, y], "to": port.get("to"), "name": port.get("name")})
    village = map_object.get("village")
    life = None
    if village:
        life = {
            "residents": [r for r in village.get("residents", [])
                          if x0 <= r["p"][0] <= x1 and y0 <= r["p"][1] <= y1],
            "animals": [a for a in village.get("animals", [])
                        if x0 <= a["p"][0] <= x1 and y0 <= a["p"][1] <= y1],
        }
    return {"rect": [x0, y0, x1, y1], "items": items, "walls": walls, "ports": ports,
            "closed": closed, "terrain": terrain, "wet": wet, "life": life}


def life_summary(map_object):
    village = map_object.get("village")
    if not village:
        return None
    return {
        "residents": village.get("residents", []),
        "animals": village.get("animals", []),
        "plots": village.get("plots", {}),
        "grain": village.get("grain"),
        "trades": village.get("trades"),
    }


def build_observation(state, last, history_rows):
    map_object = state["m"]
    map_id = state["map"]
    center = state["p"]
    items = map_items(map_object)
    catalog = state.get("catalog", {})
    parts = {name: definition for name, definition in catalog.items()
             if definition.get("tier", 0) <= state.get("tier", 0)}
    reserved = sorted(set(map_object.get("walls", {})) | set(map_object.get("ports", {}))
                      | set(map_object.get("closed", {})))
    previous_maps = (last or {}).get("maps", {})
    before = previous_maps.get(map_id, {})
    if last is None:
        added, removed, changed = [], [], []
    else:
        added, removed, changed = diff_items(before, items)
    player_commands = [row for row in history_rows if not is_zero_row(row)]
    zero_commands = [row for row in history_rows if is_zero_row(row)]
    observation = {
        "protocol": {"prompt": PROTOCOL_PROMPT},
        "rev": state["rev"],
        "time": state["time"],
        "tier": state["tier"],
        "tool": state["tool"],
        "bag": state["bag"],
        "capacity": state.get("capacity"),
        "map": {"id": map_id, "name": map_object.get("name"), "w": map_object["w"],
                "h": map_object["h"], "inside": map_object.get("inside"),
                "spots": map_object.get("spots", {})},
        "player_avatar": {"map": map_id, "p": center},
        "size": [map_object["w"], map_object["h"]],
        "objects": [[value[0], [int(axis) for axis in key.split(",")], value[1]]
                    for key, value in sorted(items.items())][:MAX_OBJECTS],
        "objects_total": len(items),
        "reserved": reserved[:MAX_RESERVED],
        "reserved_total": len(reserved),
        "parts": parts,
        "catalog_all": catalog,
        "region": region_of(map_object, center),
        "life": life_summary(map_object),
        "since_last_observation": {
            "first_observation": last is None,
            "rev": [(last or {}).get("rev"), state["rev"]],
            "time": [(last or {}).get("time"), state["time"]],
            "map": [(last or {}).get("map"), map_id],
            "position": [(last or {}).get("p"), center],
            "added": added[:MAX_OBJECTS],
            "removed": removed[:MAX_OBJECTS],
            "changed": changed[:MAX_OBJECTS],
            "added_total": len(added),
            "removed_total": len(removed),
            "changed_total": len(changed),
            "player_commands": player_commands[-MAX_HISTORY:],
            "zero_commands": zero_commands[-MAX_HISTORY:],
            "note": "世界自身演化（生长、火势、时间推进）不产生指令记录。",
        },
    }
    return observation, items


def snapshot_for_sidecar(state, items, last):
    maps = dict((last or {}).get("maps", {}))
    maps[state["map"]] = items
    return {
        "rev": state["rev"], "time": state["time"], "map": state["map"], "p": state["p"],
        "bag": state["bag"], "tier": state["tier"], "tool": state["tool"], "maps": maps,
    }


def validate_decision(choice):
    """Mirror of the decision host contract: one action per round."""
    if not isinstance(choice, dict):
        raise ValueError("决策必须是对象")
    if not set(choice) <= ACTION_FIELDS | CONTINUITY_FIELDS:
        raise ValueError("决策包含未知字段")
    if choice.get("op") == "wait":
        return {"op": "wait"}
    if choice.get("op") != "edit":
        raise ValueError("只允许 wait 或 edit")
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
    return action


def load_host(path):
    path = Path(path).resolve(strict=True)
    spec = importlib.util.spec_from_file_location("private_zero_host", path)
    host = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    sys.modules[spec.name] = host
    spec.loader.exec_module(host)
    if getattr(host, "PROVIDER", None) != "qodercn":
        raise SystemExit("只有 Qoder CLI CN 宿主可以做出决策")
    return host


def run_once(server, directory, host=None, dry_run=False, authorize=False, expect_save=None,
             prime=False):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    cognition_path = directory / "cognition.json"
    state_path = directory / "state.json"
    events_path = directory / "events.jsonl"
    last_path = directory / "last_observation.json"
    cognition = read_json(cognition_path, {"version": 3, "experiences": [], "plans": []})
    state = read_json(state_path, {"version": 3, "decision_seq": 0, "calls": 0,
                                   "credits": 0.0, "last_rev": None})
    last = read_json(last_path)
    snapshot = server.state()
    if expect_save and snapshot.get("save") != expect_save:
        raise SystemExit("服务端存档是 %s，与预期的 %s 不符" % (snapshot.get("save"), expect_save))
    history_rows = server.history(last["rev"] if last else 0)
    observation, items = build_observation(snapshot, last, history_rows)
    observation["continuity"] = {
        "long_term_world": True,
        "next_decision_seq": state["decision_seq"] + 1,
        "experiences": cognition["experiences"][-12:],
        "plans": cognition["plans"],
        "previous_feedback": state.get("last_feedback"),
    }
    report = {"at": utcnow(), "save": snapshot.get("save"), "rev": snapshot["rev"],
              "map": snapshot["map"], "dry_run": dry_run}
    if prime:
        atomic_json(last_path, snapshot_for_sidecar(snapshot, items, last))
        report["status"] = "primed"
        report["summary"] = "已记录观察基线；没有调用模型，也没有改动世界。"
        return report
    if dry_run:
        report["status"] = "dry_run"
        report["summary"] = "只读取世界，没有调用模型，也没有改动世界。"
        report["observation"] = observation
        return report
    if not authorize or host is None:
        raise SystemExit("未授权模型调用：本轮只读取世界，没有作出任何决策")
    started = time.monotonic()
    seq = state["decision_seq"] + 1
    try:
        choice = host.decide(observation)
    except Exception as error:
        append_event(events_path, {"decision_seq": seq, "event": "model_error",
                                   "error": str(error)[:500], "at": utcnow()})
        report["status"] = "model_error"
        report["summary"] = "模型调用失败，本轮没有作出决策，也没有改动世界。"
        report["error"] = str(error)[:500]
        return report
    usage = host.last_usage() or {}
    state["calls"] += 1
    state["credits"] = round(state["credits"] + float(usage.get("credits") or 0), 12)
    result = {"status": "invalid", "execution": "failure", "error": None}
    action = None
    try:
        action = validate_decision(choice)
    except ValueError as error:
        result["error"] = str(error)
    if action is not None and action["op"] == "wait":
        result = {"status": "wait", "execution": "wait", "error": None}
    elif action is not None:
        command = dict(action, rev=snapshot["rev"])
        status, preview = server.preview(command)
        if status != 200 or preview.get("error"):
            result = {"status": "preview_rejected", "execution": "failure",
                      "error": preview.get("error") or "预览被拒绝"}
        else:
            status, committed = server.act(command)
            if status != 200 or committed.get("error"):
                result = {"status": "rejected", "execution": "failure",
                          "error": committed.get("error") or "提交被拒绝"}
            else:
                result = {"status": "committed", "execution": "success",
                          "message": committed.get("message"),
                          "blockedDoor": committed.get("blockedDoor"),
                          "rev": committed.get("rev")}
    raw_plan = choice.get("plan") if isinstance(choice, dict) else None
    receipt = None
    plan_error = None
    plan_normalized = False
    try:
        plan_update, plan_normalized = normalize_plan(raw_plan)
        receipt = apply_plan(cognition, plan_update, seq, utcnow())
    except ValueError as error:
        plan_error = str(error)
    plan_report = plan_feedback(raw_plan, receipt, plan_normalized, plan_error)
    feedback = {
        "decision_seq": seq, "status": result["status"], "execution": result["execution"],
        "error": result.get("error"), "message": result.get("message"),
        "rev": result.get("rev", snapshot["rev"]), "usage": usage,
        "plan": plan_report, "plan_error": plan_error, "at": utcnow(),
    }
    record = {
        "decision_seq": seq,
        "choice": {key: choice.get(key) for key in ACTION_FIELDS | CONTINUITY_FIELDS
                   if isinstance(choice, dict) and key in choice},
        "result": feedback,
        "note": choice.get("experience") if isinstance(choice, dict) else None,
    }
    cognition["experiences"].append(record)
    atomic_json(cognition_path, cognition)
    after = server.state()
    state["decision_seq"] = seq
    state["last_rev"] = after["rev"]
    state["last_feedback"] = feedback
    state["last_usage"] = usage
    state["active_seconds"] = round(state.get("active_seconds", 0.0) + time.monotonic() - started, 3)
    atomic_json(state_path, state)
    atomic_json(last_path, snapshot_for_sidecar(after, map_items(after["m"]), last))
    append_event(events_path, {"decision_seq": seq, "choice": record["choice"],
                               "result": feedback, "rev_before": snapshot["rev"],
                               "rev_after": after["rev"], "at": utcnow()})
    if plan_normalized and not plan_error:
        append_event(events_path, {"event": "plan_format_normalized",
                                   "decision_seq": seq, "raw": raw_plan, "at": utcnow()})
    if hasattr(host, "receive_feedback"):
        host.receive_feedback(feedback)
    report.update({"status": result["status"], "decision": choice, "result": result,
                   "rev_after": after["rev"], "credits": usage.get("credits"),
                   "model": usage.get("model")})
    if result["status"] == "wait":
        report["summary"] = "连接成功，暂未观察到世界改造。"
    elif result["status"] == "committed":
        report["summary"] = "0 的世界改造已通过服务端校验并写入存档。"
    else:
        report["summary"] = "0 的决策未生效：" + str(result.get("error"))
    return report


def bridge_running(directory):
    """True when another bridge currently holds the experiment lock."""
    lock = BridgeLock(Path(directory) / "bridge.lock")
    try:
        lock.__enter__()
    except SystemExit:
        return True
    lock.__exit__(None, None, None)
    return False


def status_report(server, directory):
    """Read-only view of everything a single round produces. No model, no writes."""
    directory = Path(directory)
    cognition = read_json(directory / "cognition.json", {"experiences": [], "plans": []})
    state = read_json(directory / "state.json", {})
    snapshot = server.state()
    rows = server.history(0)
    events = []
    if (directory / "events.jsonl").exists():
        for line in (directory / "events.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
    decisions = [item for item in events if "result" in item]
    last = decisions[-1] if decisions else None
    plan_changes = [
        {"plan_id": plan["id"], "seq": entry["seq"], "action": entry["action"],
         "at": entry["at"]}
        for plan in cognition.get("plans", []) for entry in plan.get("history", [])
    ]
    return {
        "world": {
            "save": snapshot.get("save"),
            "rev": snapshot["rev"],
            "time": snapshot["time"],
            "map": snapshot["map"],
            "tier": snapshot["tier"],
            "items_in_map": len(snapshot["m"]["items"]),
            "map_name": snapshot["m"].get("name"),
        },
        "player_commands": [
            {"rev": row["rev"], "command": row["command"], "map": row.get("map")}
            for row in rows if not is_zero_row(row)
        ][-20:],
        "zero_commands": [
            {"rev": row["rev"], "command": row["command"], "map": row.get("map")}
            for row in rows if is_zero_row(row)
        ][-20:],
        "plans": [
            {"id": plan["id"], "status": plan["status"], "text": plan["text"],
             "created_seq": plan.get("created_seq"),
             "updated_seq": plan.get("updated_seq")}
            for plan in cognition.get("plans", [])
        ],
        "plan_changes": plan_changes[-20:],
        "latest_experience": (
            {"decision_seq": cognition["experiences"][-1].get("decision_seq"),
             "note": cognition["experiences"][-1].get("note")}
            if cognition.get("experiences") else None),
        "last_decision": last,
        "credits_last_round": (
            ((last or {}).get("result") or {}).get("usage", {}).get("credits")),
        "decision_seq": state.get("decision_seq"),
        "round_finished": not bridge_running(directory),
        "bridge_running": bridge_running(directory),
    }


def main():
    parser = argparse.ArgumentParser(description="Agent 0 与运行中的 V2 世界桥接")
    parser.add_argument("--server", default="http://127.0.0.1:3000")
    parser.add_argument("--experiment", required=True,
                        help="实验目录名或绝对路径，保存 0 的经历与计划")
    parser.add_argument("--host", type=Path, help="外部 Qoder 决策宿主模块")
    parser.add_argument("--dry-run", action="store_true",
                        help="只读取并打印观察，不调用模型，不改动世界")
    parser.add_argument("--prime", action="store_true",
                        help="只记录观察基线，不调用模型，不改动世界")
    parser.add_argument("--status", action="store_true",
                        help="只读查看世界、玩家操作、计划、上一轮回执与是否已结束")
    parser.add_argument("--authorize-model", action="store_true",
                        help="明确授权本轮发起一次真实模型调用")
    parser.add_argument("--expect-save", help="要求服务端存档文件名与该值一致")
    args = parser.parse_args()
    directory = Path(args.experiment)
    if not directory.is_absolute():
        directory = WORK / directory
    server = Server(args.server)
    if args.status:
        print(json.dumps(status_report(server, directory), ensure_ascii=False, indent=2))
        return
    host = load_host(args.host) if args.host else None
    with BridgeLock(directory / "bridge.lock"):
        report = run_once(server, directory, host=host, dry_run=args.dry_run,
                          authorize=args.authorize_model, expect_save=args.expect_save,
                          prime=args.prime)
    report_path = directory / "last_report.json"
    atomic_json(report_path, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("报告文件：" + str(report_path))


if __name__ == "__main__":
    main()
