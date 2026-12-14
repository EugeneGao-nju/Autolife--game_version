"""One private host callback, one fresh V2 experiment. No model client here."""
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def world(run_id):
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot") if k in os.environ}
    env.update(V2_ZERO="1", V2_TEST=run_id, PORT="0", V2_HOST="127.0.0.1")
    with subprocess.Popen(
        ["node", "server/play-v2.mjs"], cwd=ROOT, env=env,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8",
    ) as proc:
        def send(mode, action=None):
            proc.stdin.write(json.dumps(dict(mode=mode, action=action)) + "\n")
            proc.stdin.flush()
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError("V2 disconnected; check saved revision before retry")
            return json.loads(line)

        try:
            yield send
        finally:
            proc.terminate()
            proc.wait(timeout=5)


def run_once(decide):
    run_id = str(uuid4().int)
    report = {"run_id": run_id, "saved": False}
    with world(run_id) as send:
        before = send("observe")
        if before["rev"] != 0 or before["map"] != "town":
            raise RuntimeError("Expected a fresh town")
        choice = decide(deepcopy(before))
        if choice == {"op": "wait"}:
            send("wait")
            report["status"] = "wait"
        elif (not isinstance(choice, dict) or choice.get("op") != "edit"
              or set(choice) - {"op", "kind", "cells", "r", "from"}):
            report["status"] = "invalid"
        else:
            action = dict(choice, rev=before["rev"])
            preview = send("preview", action)
            if "error" in preview:
                report["status"] = "preview_rejected"
            else:
                receipt = send("commit", action)
                report["saved"] = receipt["saved"]
                report["status"] = "committed" if receipt["saved"] else "rejected"
        after = send("observe")
    with world(run_id) as send:
        restored = send("observe")
    changed = before["objects"] != after["objects"]
    if (after["rev"] != int(report["saved"]) or changed != report["saved"]
            or after["objects"] != restored["objects"] or after["rev"] != restored["rev"]):
        raise RuntimeError("Readback mismatch for experiment " + run_id)
    return dict(report, rev=after["rev"], changed=changed, restart_verified=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m server.zero_once /path/to/reviewed_host.py")
    path = Path(sys.argv[1]).resolve(strict=True)
    spec = spec_from_file_location("private_v2_host", path)
    host = module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    sys.modules[spec.name] = host
    spec.loader.exec_module(host)
    print(json.dumps(run_once(host.decide)))
