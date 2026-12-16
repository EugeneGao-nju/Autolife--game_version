"""Offline fault injection for the Qoder decision host.

A mock CLI runs as a real subprocess, so the temporary working directory, the
result-first ordering and the cleanup retries are exercised for real. No model
is called and no Credits are spent.
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

HOST_PATH = os.environ.get("ZERO_HOST_PATH")

MOCK_SOURCE = '''
import json, os, sys
mode = {mode!r}
record = {record!r}
log = {log!r}
with open(log, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({{"cwd": os.getcwd(), "argv": sys.argv[1:]}}) + "\\n")
if mode == "leave-file":
    with open("leftover.bin", "wb") as handle:
        handle.write(b"x" * 16)
if mode == "fail":
    sys.stderr.write("simulated failure\\n")
    sys.exit(3)
print(json.dumps(record))
'''

RESULT_OK = {
    "type": "result", "subtype": "success",
    "result": json.dumps({"op": "wait"}),
    "total_credits": 1.25,
    "model_usage": {"auto": {}},
    "usage": {"input_tokens": 10, "output_tokens": 2},
}
RESULT_NO_CREDITS = {
    "type": "result", "subtype": "success",
    "result": json.dumps({"op": "wait"}),
    "model_usage": {"auto": {}},
}
RESULT_BAD_JSON = {
    "type": "result", "subtype": "success",
    "result": "这不是 JSON", "total_credits": 1.25,
}
RESULT_NO_RESULT = {"type": "assistant", "subtype": "hello"}


def load_host():
    spec = importlib.util.spec_from_file_location("zero_host_under_test", HOST_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class HostTestBase(unittest.TestCase):
    def setUp(self):
        if not HOST_PATH or not Path(HOST_PATH).is_file():
            self.skipTest("设置 ZERO_HOST_PATH 指向 qoder_only.py 后再运行")
        self.host = load_host()
        self.host._last_usage = None
        self.host._credits_spent = 0.0
        self.host._unknown_billing.clear()
        self.temp = tempfile.TemporaryDirectory(prefix="zero-host-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.log = self.base / "calls.jsonl"
        self.observation = {
            "protocol": {"prompt": "规则说明"},
            "continuity": {"long_term_world": True},
            "parts": {"石路": {}, "玫瑰": {}},
        }

    def mock_cli(self, mode="ok", record=None):
        record = RESULT_OK if record is None else record
        source = MOCK_SOURCE.format(mode=mode, record=record, log=str(self.log))
        script = self.base / ("mock-%s.py" % mode)
        script.write_text(source, encoding="utf-8")
        launcher = self.base / ("mock-%s.cmd" % mode)
        launcher.write_text('@echo off\r\n"%s" "%s" %%*\r\n'
                            % (sys.executable, script), encoding="utf-8")
        return str(launcher)

    def calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in
                self.log.read_text(encoding="utf-8").splitlines() if line.strip()]


class CallHandlingTest(HostTestBase):
    def test_result_is_read_and_returned(self):
        cli = self.mock_cli()
        decision = self.host.choose(cli, "上下文", self.observation)
        self.assertEqual(decision, {"op": "wait"})
        usage = self.host.last_usage()
        self.assertEqual(usage["credits"], 1.25)
        self.assertEqual(usage["billing"], "confirmed")
        self.assertEqual(len(self.calls()), 1)

    def test_each_call_uses_an_independent_directory(self):
        cli = self.mock_cli()
        self.host.choose(cli, "上下文", self.observation)
        self.host.choose(cli, "上下文", self.observation)
        dirs = [item["cwd"] for item in self.calls()]
        self.assertEqual(len(dirs), 2)
        self.assertNotEqual(dirs[0], dirs[1])

    def test_cleanup_failure_never_loses_the_result(self):
        cli = self.mock_cli()
        real = shutil.rmtree
        calls = {"n": 0}

        def flaky(path, *args, **kwargs):
            calls["n"] += 1
            if calls["n"] <= 8:
                raise OSError("模拟占用")
            return real(path, *args, **kwargs)

        self.host.shutil.rmtree = flaky
        self.addCleanup(setattr, self.host.shutil, "rmtree", real)
        decision = self.host.choose(cli, "上下文", self.observation)
        self.assertEqual(decision, {"op": "wait"})
        usage = self.host.last_usage()
        self.assertEqual(usage["credits"], 1.25)
        self.assertEqual(usage["billing"], "confirmed")
        self.assertGreaterEqual(calls["n"], self.host.CLEANUP_ATTEMPTS)

    def test_cleanup_failure_does_not_trigger_a_second_model_call(self):
        cli = self.mock_cli()
        real = shutil.rmtree
        self.host.shutil.rmtree = lambda *a, **k: (_ for _ in ()).throw(OSError("占用"))
        self.addCleanup(setattr, self.host.shutil, "rmtree", real)
        self.host.choose(cli, "上下文", self.observation)
        self.assertEqual(len(self.calls()), 1)

    def test_leftover_file_does_not_break_the_result(self):
        cli = self.mock_cli(mode="leave-file")
        decision = self.host.choose(cli, "上下文", self.observation)
        self.assertEqual(decision, {"op": "wait"})
        self.assertEqual(self.host.last_usage()["billing"], "confirmed")


class UnknownBillingTest(HostTestBase):
    def assert_unknown(self):
        usage = self.host.last_usage()
        self.assertIsNotNone(usage)
        self.assertEqual(usage["billing"], "unknown")
        self.assertIsNone(usage["credits"])
        self.assertEqual(len(self.host.unknown_billing_calls()), 1)
        self.assertEqual(self.host.unknown_billing_calls()[0]["billing"], "unknown")

    def test_missing_credits_is_unknown_not_zero(self):
        cli = self.mock_cli(record=RESULT_NO_CREDITS)
        decision = self.host.choose(cli, "上下文", self.observation)
        self.assertEqual(decision, {"op": "invalid"})
        self.assert_unknown()

    def test_unparseable_answer_is_unknown(self):
        cli = self.mock_cli(record=RESULT_BAD_JSON)
        self.host.choose(cli, "上下文", self.observation)
        self.assert_unknown()

    def test_missing_result_is_unknown(self):
        cli = self.mock_cli(record=RESULT_NO_RESULT)
        self.host.choose(cli, "上下文", self.observation)
        self.assert_unknown()

    def test_nonzero_exit_is_unknown(self):
        cli = self.mock_cli(mode="fail")
        self.host.choose(cli, "上下文", self.observation)
        self.assert_unknown()
        self.assertEqual(self.host.last_usage()["returncode"], 3)

    def test_unknown_call_never_adds_to_spent_credits(self):
        cli = self.mock_cli(record=RESULT_NO_CREDITS)
        self.host.choose(cli, "上下文", self.observation)
        self.assertEqual(self.host._credits_spent, 0.0)


class QuotaTest(HostTestBase):
    def write_quota(self, remaining, age_hours):
        path = self.base / "quota.json"
        checked = datetime.now(timezone.utc) - timedelta(hours=age_hours)
        path.write_text(json.dumps({
            "total": 10000, "remaining": remaining,
            "checked_at": checked.isoformat(),
        }), encoding="utf-8")
        os.environ["QODER_QUOTA_FILE"] = str(path)
        self.addCleanup(os.environ.pop, "QODER_QUOTA_FILE", None)

    def test_fresh_snapshot_passes(self):
        self.write_quota(8491, 1)
        self.assertAlmostEqual(self.host.quota_guard(), 84.91, places=2)

    def test_expired_snapshot_stops(self):
        self.write_quota(8491, 48)
        with self.assertRaises(self.host.HostStop) as caught:
            self.host.quota_guard()
        self.assertEqual(caught.exception.reason, "quota_snapshot_stale")

    def test_missing_timestamp_stops(self):
        path = self.base / "quota.json"
        path.write_text(json.dumps({"total": 10000, "remaining": 8491}), encoding="utf-8")
        os.environ["QODER_QUOTA_FILE"] = str(path)
        self.addCleanup(os.environ.pop, "QODER_QUOTA_FILE", None)
        with self.assertRaises(self.host.HostStop) as caught:
            self.host.quota_guard()
        self.assertEqual(caught.exception.reason, "quota_snapshot_invalid")

    def test_below_threshold_stops(self):
        self.write_quota(1500, 1)
        with self.assertRaises(self.host.HostStop) as caught:
            self.host.quota_guard()
        self.assertEqual(caught.exception.reason, "quota_below_threshold")


class ProtocolTextTest(HostTestBase):
    def test_mirror_matches_the_repository_text(self):
        canonical = json.loads(
            (ROOT / "server" / "zero_plan_format.json").read_text(encoding="utf-8")
        )["plan_format"]
        self.assertEqual(self.host.PLAN_FORMAT, canonical)


if __name__ == "__main__":
    unittest.main()
