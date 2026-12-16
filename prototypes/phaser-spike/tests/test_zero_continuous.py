import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))

from zero_continuous import (  # noqa: E402
    WORK,
    Experiment,
    World,
    atomic_json,
    browser_path,
    database_image,
    load_host,
    read_json,
)


class Decisions:
    """Deterministic stand-in for a decision host. Never a model decision."""

    def __init__(self, choices):
        self.choices = list(choices)
        self.observations = []

    def __call__(self, observation):
        self.observations.append(observation)
        return self.choices[min(len(self.observations) - 1, len(self.choices) - 1)]


class ContinuousTest(unittest.TestCase):
    def setUp(self):
        WORK.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=WORK, prefix="test-")
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / "experiment"

    def fresh(self, sample="initial"):
        return Experiment.fresh(self.directory, sample)

    def test_capabilities_come_from_the_engine(self):
        experiment = self.fresh()
        world = World(experiment.directory, capture=False)
        with world as send:
            observation = send("observe")
            rejected = send("commit", {"op": "spawn", "who": "human"})
            terrain = send("commit", {"op": "terrain", "p": [10, 10], "kind": "河流"})
            body = send("commit", {"op": "go", "p": [10, 10]})
        parts = observation["parts"]
        for kind in ("小树", "大树", "玫瑰", "灌木", "石路", "桌", "灯", "储物箱",
                     "围栏", "篝火", "工作台", "井", "住宅", "酒馆", "工坊", "公馆",
                     "木桥", "仓库", "隔墙"):
            self.assertIn(kind, parts)
        self.assertEqual(observation["tier"], 5)
        self.assertTrue(observation["creative"])
        self.assertIn("prompt", observation["protocol"])
        self.assertFalse(rejected.get("saved"))
        self.assertFalse(terrain.get("saved"))
        self.assertFalse(body.get("saved"))
        self.assertEqual(observation["map"]["id"], "town")

    def test_batch_edit_really_applies(self):
        experiment = self.fresh()
        cells = [[60 + index % 10, 60 + index // 10] for index in range(40)]
        decisions = Decisions([
            {"op": "edit", "kind": "石路", "cells": cells, "r": 0}
        ])
        state = experiment.run(decisions, max_seconds=120, max_calls=1, max_cost_cny=1)
        self.assertEqual(state["status"], "call_limit")
        self.assertEqual(state["last_rev"], 1)
        self.assertEqual(state["changes_from_baseline"]["added"], 40)
        self.assertEqual(database_image(experiment.world_path)["world"]["rev"], 1)

    def test_structural_rules_still_apply(self):
        experiment = self.fresh()
        decisions = Decisions([
            {"op": "edit", "kind": "石路", "cells": [[9, 9]], "r": 0},
        ])
        state = experiment.run(decisions, max_seconds=60, max_calls=1, max_cost_cny=1)
        self.assertEqual(state["last_rev"], 0)
        self.assertEqual(state["failure_streak"], 1)
        self.assertEqual(state["changes_from_baseline"]["added"], 0)

    def test_world_and_cognition_survive_restart(self):
        experiment = self.fresh()
        first = Decisions([{
            "op": "edit", "kind": "石路", "cells": [[60, 60]], "r": 0,
            "experience": "第一段经历",
            "plan": {"action": "create", "text": "长期计划"},
        }])
        experiment.run(first, max_seconds=60, max_calls=1, max_cost_cny=1)
        second = Decisions([{"op": "wait"}])
        experiment.run(second, max_seconds=60, max_calls=1, max_cost_cny=1)
        observation = second.observations[0]
        self.assertTrue(observation["continuity"]["long_term_world"])
        self.assertEqual(observation["continuity"]["plans"][0]["text"], "长期计划")
        self.assertEqual(len(observation["continuity"]["experiences"]), 1)
        self.assertEqual(observation["continuity"]["previous_feedback"]["status"], "committed")
        self.assertEqual(observation["since_baseline"]["added"], 1)
        self.assertEqual(observation["rev"], 1)

    def test_life_exists_and_moves_but_cannot_be_created(self):
        experiment = self.fresh("settlement")
        world = World(experiment.directory, capture=False)
        with world as send:
            before = send("observe")
            for _ in range(8):
                send("commit", {"op": "tick", "n": 1})
            after = send("observe")
        self.assertIsNotNone(before["life"])
        resident = before["life"]["residents"][0]
        animal = before["life"]["animals"][0]
        moved = after["life"]["residents"][0]
        sheep = after["life"]["animals"][0]
        self.assertTrue(
            moved["p"] != resident["p"] or moved["activity"] != resident["activity"])
        self.assertTrue(
            sheep["p"] != animal["p"] or sheep["hunger"] != animal["hunger"])
        self.assertGreater(after["time"], before["time"])

    def test_invalid_actions_leave_the_save_untouched(self):
        experiment = self.fresh()
        decisions = Decisions([
            {"op": "edit", "kind": "石路", "cells": [[-1, 0]], "r": 0},
            {"op": "go", "p": ["x", 1]},
            {"op": "unknown"},
        ])
        state = experiment.run(decisions, max_seconds=60, max_calls=3, max_cost_cny=1)
        self.assertEqual(state["last_rev"], 0)
        self.assertEqual(state["changes_from_baseline"]["added"], 0)
        self.assertEqual(database_image(experiment.world_path)["world"]["rev"], 0)

    def test_only_qoder_cn_hosts_may_decide(self):
        module = Path(self.temp.name) / "host.py"
        module.write_text("PROVIDER = 'deepseek'\n", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            load_host(module)
        module.write_text("PROVIDER = 'qodercn'\n", encoding="utf-8")
        self.assertEqual(load_host(module).PROVIDER, "qodercn")

    def test_wait_streak_stops_the_run(self):
        experiment = self.fresh()
        decisions = Decisions([{"op": "wait"}])
        state = experiment.run(decisions, max_seconds=120, max_calls=20, max_cost_cny=1,
                               max_consecutive_waits=3)
        self.assertEqual(state["status"], "wait_limit")
        self.assertEqual(state["wait_streak"], 3)

    def test_repeated_action_failures_stop_the_run(self):
        experiment = self.fresh()
        decisions = Decisions([
            {"op": "edit", "kind": "石路", "cells": [[-1, 0]], "r": 0}])
        state = experiment.run(decisions, max_seconds=120, max_calls=20, max_cost_cny=1,
                               max_consecutive_failures=3)
        self.assertEqual(state["status"], "failure_limit")
        self.assertEqual(state["failure_streak"], 3)

    def test_model_call_failures_are_counted_and_stop(self):
        experiment = self.fresh()

        def failing(_observation):
            raise RuntimeError("模型调用失败")

        state = experiment.run(failing, max_seconds=120, max_calls=20, max_cost_cny=1,
                               max_consecutive_failures=3)
        self.assertEqual(state["status"], "call_failure_limit")
        self.assertEqual(state["call_failures"], 3)
        self.assertEqual(state["decision_seq"], 0)

    def test_host_stop_reason_ends_the_run(self):
        experiment = self.fresh()

        class Stop(Exception):
            reason = "quota_below_threshold"

        def stopping(_observation):
            raise Stop()

        state = experiment.run(stopping, max_seconds=60, max_calls=5, max_cost_cny=1)
        self.assertEqual(state["status"], "quota_below_threshold")
        self.assertEqual(state["decision_seq"], 0)

    def test_credit_limit_is_cumulative(self):
        experiment = self.fresh()
        decisions = Decisions([{"op": "wait"}])
        state = experiment.run(
            decisions, usage=lambda: {"provider": "qodercn", "credits": 1.5},
            source="qoder", max_seconds=60, max_calls=5, max_credits=3,
        )
        self.assertEqual(state["status"], "credit_limit")
        self.assertEqual(state["calls"], 2)
        self.assertEqual(state["credits"], 3.0)

    def test_snapshot_every_round_and_restore(self):
        experiment = self.fresh()
        decisions = Decisions([
            {"op": "edit", "kind": "石路", "cells": [[60, 60]], "r": 0},
            {"op": "wait"},
        ])
        experiment.run(decisions, max_seconds=120, max_calls=2, max_cost_cny=1,
                       snapshot_every=1)
        self.assertTrue((experiment.snapshots_dir / "round-000001.sqlite").exists())
        result = experiment.restore("round-000001")
        self.assertEqual(result["restored"], "round-000001")
        self.assertEqual(database_image(experiment.world_path)["world"]["rev"], 1)

    def test_report_is_generated_without_a_model_call(self):
        experiment = self.fresh()
        decisions = Decisions([{"op": "wait"}])
        experiment.run(decisions, max_seconds=60, max_calls=1, max_cost_cny=1,
                       report_every=1)
        report = read_json(experiment.reports_dir / "round-000001.json")
        self.assertEqual(report["decision_seq"], 1)
        self.assertIn("maps", report)
        self.assertTrue((experiment.reports_dir / "round-000001.md").exists())

    def test_import_experiences_carries_history_and_counters(self):
        source = self.fresh()
        decisions = Decisions([{
            "op": "edit", "kind": "石路", "cells": [[60, 60]], "r": 0,
            "experience": "旧世界的一段经历",
            "plan": {"action": "create", "text": "旧计划"},
        }])
        source.run(decisions, max_seconds=60, max_calls=1, max_cost_cny=1)
        self.directory = Path(self.temp.name) / "second"
        target = Experiment.fresh(self.directory, "initial")
        result = target.import_experiences(source.directory)
        self.assertEqual(result["experiences"], 1)
        self.assertEqual(result["decision_seq"], 1)
        cognition = read_json(target.cognition_path)
        self.assertEqual(cognition["experiences"][0]["note"], "旧世界的一段经历")
        self.assertEqual(cognition["plans"][0]["text"], "旧计划")
        self.assertEqual(cognition["imported_from"]["experiment"], source.directory.name)
        with self.assertRaises(RuntimeError):
            target.import_experiences(source.directory)

    def test_pause_resume_and_stop(self):
        experiment = self.fresh()
        experiment.pause()
        self.assertEqual(read_json(experiment.state_path)["status"], "paused")
        experiment.resume()
        self.assertEqual(read_json(experiment.state_path)["status"], "ready")
        experiment.stop()
        self.assertEqual(read_json(experiment.state_path)["status"], "stopped")
        with self.assertRaises(RuntimeError):
            experiment.run(Decisions([{"op": "wait"}]), max_seconds=1, max_calls=1,
                           max_cost_cny=1)

    def test_pending_decision_is_recovered_without_a_new_call(self):
        experiment = self.fresh()
        choice = {"op": "edit", "kind": "石路", "cells": [[60, 60]], "r": 0}
        world = World(experiment.directory, capture=False)
        with world as send:
            before = send("observe")
            send("commit", choice)
        state = read_json(experiment.state_path)
        state.update(calls=1, cost_cny=0.001)
        atomic_json(experiment.state_path, state)
        atomic_json(experiment.pending_path, {
            "decision_seq": 1, "rev": before["rev"], "choice": choice,
            "usage": {"model": "synthetic", "cost_cny": 0.001},
            "log_seq": before.get("log_seq", 0),
        })
        decisions = Decisions([{"op": "wait"}])
        state = experiment.run(decisions, max_seconds=60, max_calls=1, max_cost_cny=1)
        self.assertEqual(len(decisions.observations), 0)
        self.assertEqual(state["last_rev"], 1)
        self.assertTrue(state["last_feedback"]["recovered"])
        self.assertFalse(experiment.pending_path.exists())

    def test_restarting_after_a_building_still_loads_the_save(self):
        experiment = self.fresh()
        decisions = Decisions([
            {"op": "edit", "kind": "住宅", "cells": [[50, 60]], "r": 0},
        ])
        state = experiment.run(decisions, max_seconds=120, max_calls=1, max_cost_cny=1,
                               snapshot_every=0, screenshot_every=0, report_every=0)
        self.assertEqual(state["last_rev"], 1)
        with World(experiment.directory, capture=False) as send:
            observation = send("observe")
        houses = [item["id"] for item in observation["maps"]
                  if item["id"].startswith("house")]
        self.assertTrue(houses)
        with World(experiment.directory, capture=False) as send:
            again = send("observe")
        self.assertEqual(again["rev"], 1)
        self.assertEqual(again["map"]["id"], "town")

    def test_screenshot_capture(self):
        if not browser_path():
            self.skipTest("未找到可用的无头浏览器")
        experiment = self.fresh()
        world = World(experiment.directory, capture=True)
        with world as send:
            observation = send("observe")
            payload = experiment.capture(world.port, observation["rev"],
                                         observation["time"])
        self.assertTrue(payload["saved"])
        self.assertTrue((experiment.captures_dir / "rev-0-time-0.png").exists())


if __name__ == "__main__":
    unittest.main()
