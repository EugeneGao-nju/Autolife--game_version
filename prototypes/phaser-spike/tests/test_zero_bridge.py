"""Local verification of the Zero bridge against the real V2 game server.

No model is called here. The bridge is only exercised in read-only modes, and
the commit path is verified directly against the game's own endpoints.
"""
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

import zero_bridge  # noqa: E402
from zero_experiment import copy_save  # noqa: E402


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def request(port, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    try:
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        conn.request(method, path, body=payload,
                     headers={"Content-Type": "application/json", **(headers or {})})
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    finally:
        conn.close()


class ServerFixture:
    def __init__(self, save, port):
        self.save = Path(save)
        self.port = port
        self.proc = None

    def start(self):
        env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "TEMP", "TMP")
               if key in os.environ}
        env.update(V2_DB=str(self.save), PORT=str(self.port), V2_HOST="127.0.0.1")
        self.proc = subprocess.Popen(["node", "server/play-v2.mjs"], cwd=ROOT, env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        deadline = time.time() + 30
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(self.proc.stderr.read().decode("utf-8", "ignore"))
            try:
                status, _ = request(self.port, "GET", "/state")
                if status == 200:
                    return
            except OSError:
                time.sleep(0.2)
        raise RuntimeError("服务未在 30 秒内就绪")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=10)


class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="zero-bridge-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.work = ROOT / ".work" / "world-v2"
        self.work.mkdir(parents=True, exist_ok=True)
        seed_id = str(int(time.time() * 1000) % 10 ** 12)
        seed_path = self.work / ("settlement-%s.sqlite" % seed_id)
        self.addCleanup(lambda: seed_path.unlink(missing_ok=True))
        self._seed(seed_path, seed_id)
        self.save = self.base / "experiment.sqlite"
        copy_save(seed_path, self.save)
        self.port = free_port()
        self.server = ServerFixture(self.save, self.port)
        self.server.start()
        self.addCleanup(self.server.stop)
        self.experiment = self.base / "sidecar"

    def _seed(self, path, seed_id):
        env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "TEMP", "TMP")
               if key in os.environ}
        env.update(V2_SETTLEMENT=seed_id, PORT=str(free_port()), V2_HOST="127.0.0.1")
        proc = subprocess.Popen(["node", "server/play-v2.mjs"], cwd=ROOT, env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            deadline = time.time() + 30
            while time.time() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(proc.stderr.read().decode("utf-8", "ignore"))
                if path.exists() and path.stat().st_size > 0:
                    break
                time.sleep(0.2)
            time.sleep(1.0)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)

    def state(self):
        status, data = request(self.port, "GET", "/state")
        self.assertEqual(status, 200)
        return data

    def test_explicit_save_must_exist(self):
        env = {key: os.environ[key] for key in ("PATH", "SystemRoot") if key in os.environ}
        env.update(V2_DB=str(self.base / "missing.sqlite"), PORT=str(free_port()),
                   V2_HOST="127.0.0.1")
        result = subprocess.run(["node", "server/play-v2.mjs"], cwd=ROOT, env=env,
                                capture_output=True, timeout=60)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"V2_DB save does not exist", result.stderr)

    def test_explicit_save_is_exclusive_with_samples(self):
        env = {key: os.environ[key] for key in ("PATH", "SystemRoot") if key in os.environ}
        env.update(V2_DB=str(self.save), V2_SETTLEMENT="10001", PORT=str(free_port()),
                   V2_HOST="127.0.0.1")
        result = subprocess.run(["node", "server/play-v2.mjs"], cwd=ROOT, env=env,
                                capture_output=True, timeout=60)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"V2_DB cannot be combined", result.stderr)

    def test_copy_save_refuses_to_overwrite(self):
        with self.assertRaises(SystemExit):
            copy_save(self.save, self.save)

    def test_bridge_reads_the_live_snapshot(self):
        report = zero_bridge.run_once(zero_bridge.Server("http://127.0.0.1:%d" % self.port),
                                      self.experiment, dry_run=True)
        self.assertEqual(report["status"], "dry_run")
        observation = report["observation"]
        self.assertIn("prompt", observation["protocol"])
        self.assertEqual(observation["rev"], self.state()["rev"])
        self.assertIn("parts", observation)
        self.assertIn("objects", observation)
        self.assertIn("region", observation)
        self.assertIn("since_last_observation", observation)
        self.assertIn("continuity", observation)
        self.assertNotIn("goal", observation)

    def test_bridge_sees_a_player_change_without_touching_the_world(self):
        before = self.state()
        status, _ = request(self.port, "POST", "/act", {
            "rev": before["rev"], "op": "edit", "kind": "小树",
            "cells": [[20, 20]], "r": 0,
        })
        self.assertEqual(status, 200)
        after = self.state()
        self.assertEqual(after["rev"], before["rev"] + 1)
        report = zero_bridge.run_once(zero_bridge.Server("http://127.0.0.1:%d" % self.port),
                                      self.experiment, dry_run=True)
        changes = report["observation"]["since_last_observation"]
        self.assertTrue(changes["player_commands"])
        self.assertEqual(changes["player_commands"][-1]["command"]["kind"], "小树")
        self.assertEqual(report["observation"]["rev"], after["rev"])

    def test_prime_then_player_change_is_detected(self):
        server = zero_bridge.Server("http://127.0.0.1:%d" % self.port)
        primed = zero_bridge.run_once(server, self.experiment, prime=True)
        self.assertEqual(primed["status"], "primed")
        before = self.state()
        status, _ = request(self.port, "POST", "/act", {
            "rev": before["rev"], "op": "edit", "kind": "小树",
            "cells": [[23, 23]], "r": 0,
        })
        self.assertEqual(status, 200)
        report = zero_bridge.run_once(server, self.experiment, dry_run=True)
        changes = report["observation"]["since_last_observation"]
        self.assertFalse(changes["first_observation"])
        self.assertEqual(changes["added_total"], 1)
        self.assertEqual(changes["added"][0]["k"], "小树")
        self.assertEqual(changes["added"][0]["p"], [23, 23])
        self.assertTrue(changes["player_commands"])

    def test_bridge_refuses_to_decide_without_authorization(self):
        with self.assertRaises(SystemExit):
            zero_bridge.run_once(zero_bridge.Server("http://127.0.0.1:%d" % self.port),
                                 self.experiment)

    def test_zero_channel_commit_is_recorded_and_persists(self):
        before = self.state()
        command = {"rev": before["rev"], "op": "edit", "kind": "小树",
                   "cells": [[21, 21]], "r": 0}
        status, preview = request(self.port, "POST", "/preview", command)
        self.assertEqual(status, 200)
        self.assertTrue(preview.get("ok"))
        self.assertEqual(self.state()["rev"], before["rev"])
        status, committed = request(self.port, "POST", "/act", command,
                                    {"X-Zero-Channel": "1"})
        self.assertEqual(status, 200)
        self.assertEqual(committed["rev"], before["rev"] + 1)
        status, history = request(self.port, "GET", "/history?since=%d" % before["rev"])
        self.assertEqual(status, 200)
        self.assertEqual(history["rows"][-1]["source"], "zero-bridge")
        self.server.stop()
        self.server = ServerFixture(self.save, self.port)
        self.addCleanup(self.server.stop)
        self.server.start()
        restarted = self.state()
        self.assertEqual(restarted["rev"], before["rev"] + 1)
        self.assertIn("21,21", restarted["m"]["items"])

    def test_rejected_command_leaves_the_world_untouched(self):
        before = self.state()
        status, body = request(self.port, "POST", "/act", {
            "rev": before["rev"], "op": "edit", "kind": "小树",
            "cells": [[-1, 0]], "r": 0,
        })
        self.assertEqual(status, 409)
        self.assertIn("error", body)
        self.assertEqual(self.state()["rev"], before["rev"])

    def test_stale_revision_is_rejected(self):
        before = self.state()
        request(self.port, "POST", "/act", {
            "rev": before["rev"], "op": "tool", "tool": "斧",
        })
        status, body = request(self.port, "POST", "/act", {
            "rev": before["rev"], "op": "edit", "kind": "小树",
            "cells": [[22, 22]], "r": 0,
        })
        self.assertEqual(status, 409)
        self.assertIn("世界已更新", body.get("error", ""))

    def test_bridge_never_opens_the_database(self):
        source = (ROOT / "server" / "zero_bridge.py").read_text(encoding="utf-8")
        self.assertNotIn("import sqlite3", source)
        self.assertNotIn("DatabaseSync", source)


if __name__ == "__main__":
    unittest.main()
