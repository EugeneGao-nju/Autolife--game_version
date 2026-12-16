"""Offline verification of the plan interface compatibility fix.

No model is called and no Credits are spent: decisions come from a deterministic
stub, exactly as in the framework suite.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))

from zero_continuous import (  # noqa: E402
    WORK,
    Experiment,
    World,
    normalize_plan,
    read_json,
)


class Stub:
    def __init__(self, choices):
        self.choices = list(choices)
        self.observations = []

    def __call__(self, observation):
        self.observations.append(observation)
        return self.choices[min(len(self.observations) - 1, len(self.choices) - 1)]


class NormalizeTest(unittest.TestCase):
    def test_flat_form_is_left_alone(self):
        plan = {"action": "create", "text": "计划"}
        self.assertEqual(normalize_plan(plan), (plan, False))

    def test_nested_forms_are_converted(self):
        self.assertEqual(
            normalize_plan({"create": {"text": "计划"}}),
            ({"action": "create", "text": "计划"}, True))
        self.assertEqual(
            normalize_plan({"update": {"id": "p-1", "status": "paused"}}),
            ({"action": "update", "id": "p-1", "status": "paused"}, True))
        self.assertEqual(
            normalize_plan({"abandon": {"id": "p-1"}}),
            ({"action": "abandon", "id": "p-1"}, True))

    def test_absent_plan_passes_through(self):
        self.assertEqual(normalize_plan(None), (None, False))
        self.assertEqual(normalize_plan({}), ({}, False))
        self.assertEqual(normalize_plan({"text": "没有动作"}), ({"text": "没有动作"}, False))

    def test_conflicting_or_incomplete_objects_raise(self):
        for bad in (
            {"create": {"text": "甲"}, "update": {"id": "p-1"}},
            {"action": "create", "create": {"text": "甲"}},
            {"create": "不是对象"},
            {"create": {"text": "甲"}, "text": "乙"},
            {"create": {"action": "update", "id": "p-1"}},
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    normalize_plan(bad)


class PlanCompatibilityTest(unittest.TestCase):
    def setUp(self):
        WORK.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=WORK, prefix="plan-")
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / "experiment"

    def run_rounds(self, experiment, choices):
        stub = Stub(choices)
        state = experiment.run(stub, max_seconds=180, max_calls=len(choices),
                               max_cost_cny=1, snapshot_every=0, screenshot_every=0,
                               report_every=0)
        return state, stub

    def test_nested_create_now_persists(self):
        experiment = Experiment.fresh(self.directory, "initial")
        self.run_rounds(experiment, [
            {"op": "edit", "kind": "石路", "cells": [[60, 60]], "r": 0,
             "plan": {"create": {"text": "沿 48 行铺一条石路"}}},
        ])
        cognition = read_json(experiment.cognition_path)
        self.assertEqual(len(cognition["plans"]), 1)
        self.assertEqual(cognition["plans"][0]["text"], "沿 48 行铺一条石路")
        self.assertEqual(cognition["plans"][0]["status"], "active")
        self.assertIsNone(cognition["experiences"][-1]["result"].get("plan_error"))
        self.assertEqual(cognition["experiences"][-1]["result"]["plan_format"],
                         "nested-normalized")

    def test_flat_create_still_works(self):
        experiment = Experiment.fresh(self.directory, "initial")
        self.run_rounds(experiment, [
            {"op": "edit", "kind": "石路", "cells": [[60, 60]], "r": 0,
             "plan": {"action": "create", "text": "平铺格式计划"}},
        ])
        plans = read_json(experiment.cognition_path)["plans"]
        self.assertEqual(len(plans), 1)
        self.assertNotIn("plan_format", plans[0])
        import json as _json
        events = [_json.loads(line) for line in
                  experiment.events_path.read_text(encoding="utf-8").splitlines()]
        self.assertFalse([e for e in events
                          if e.get("event") == "plan_format_normalized"])

    def test_one_round_creates_exactly_one_plan(self):
        experiment = Experiment.fresh(self.directory, "initial")
        self.run_rounds(experiment, [
            {"op": "edit", "kind": "石路", "cells": [[60, 60]], "r": 0,
             "plan": {"create": {"text": "只建一次"}}},
        ])
        self.assertEqual(len(read_json(experiment.cognition_path)["plans"]), 1)
        # the same plan text must not appear twice in history either
        notes = [p["text"] for p in read_json(experiment.cognition_path)["plans"]]
        self.assertEqual(notes.count("只建一次"), 1)

    def test_invalid_plan_still_rejected_and_world_still_applies(self):
        experiment = Experiment.fresh(self.directory, "initial")
        state, _ = self.run_rounds(experiment, [
            {"op": "edit", "kind": "石路", "cells": [[61, 61]], "r": 0,
             "plan": {"create": {"text": "甲"}, "update": {"id": "p-1"}}},
        ])
        cognition = read_json(experiment.cognition_path)
        self.assertEqual(cognition["plans"], [])
        self.assertTrue(cognition["experiences"][-1]["result"].get("plan_error"))
        self.assertEqual(state["last_rev"], 1)
        self.assertEqual(state["changes_from_baseline"]["added"], 1)

    def test_plan_survives_restart_and_reaches_the_next_observation(self):
        experiment = Experiment.fresh(self.directory, "initial")
        self.run_rounds(experiment, [
            {"op": "edit", "kind": "石路", "cells": [[60, 60]], "r": 0,
             "plan": {"create": {"text": "跨轮计划"}}},
        ])
        plan_id = read_json(experiment.cognition_path)["plans"][0]["id"]
        second = Stub([
            {"op": "edit", "kind": "石路", "cells": [[62, 62]], "r": 0,
             "plan": {"update": {"id": plan_id, "status": "paused"}}},
        ])
        with World(experiment.directory, capture=False) as send:
            send("baseline", summary=read_json(experiment.baseline_digest_path))
            send("observe")
        experiment.run(second, max_seconds=120, max_calls=1, max_cost_cny=1,
                       snapshot_every=0, screenshot_every=0, report_every=0)
        seen = second.observations[0]["continuity"]["plans"]
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0]["text"], "跨轮计划")
        self.assertEqual(seen[0]["status"], "active")

    def test_update_and_abandon_nested_forms_work(self):
        experiment = Experiment.fresh(self.directory, "initial")
        _, stub = self.run_rounds(experiment, [
            {"op": "wait", "plan": {"create": {"text": "先观察"}}},
        ])
        plan_id = read_json(experiment.cognition_path)["plans"][0]["id"]
        self.run_rounds(experiment, [
            {"op": "wait", "plan": {"update": {"id": plan_id, "text": "改成别的做法"}}},
            {"op": "wait", "plan": {"abandon": {"id": plan_id}}},
        ])
        plans = read_json(experiment.cognition_path)["plans"]
        self.assertEqual(plans[0]["text"], "改成别的做法")
        self.assertEqual(plans[0]["status"], "abandoned")
        self.assertEqual([entry["action"] for entry in plans[0]["history"]],
                         ["create", "update", "abandon"])

    def test_phase_stats_split_at_the_boundary(self):
        experiment = Experiment.fresh(self.directory, "initial")
        # Phase A: the interface defect. A conflicting object is still rejected.
        experiment.mark_phase("A", start_seq=1, note="缺陷期")
        self.run_rounds(experiment, [
            {"op": "edit", "kind": "石路", "cells": [[60, 60]], "r": 0,
             "plan": {"create": {"text": "甲"}, "update": {"id": "p-1"}}},
        ])
        # Phase B: compatibility fix in place.
        experiment.mark_phase("B", start_seq=2, note="兼容修复后")
        self.run_rounds(experiment, [
            {"op": "wait", "plan": {"create": {"text": "修复后的计划"}}},
        ])
        stats = experiment.stats()
        self.assertEqual(stats["by_phase"]["A"]["plan_errors"], 1)
        self.assertEqual(stats["by_phase"]["A"]["plan_create"], 0)
        self.assertEqual(stats["by_phase"]["A"]["plan_normalized"], 0)
        self.assertEqual(stats["by_phase"]["B"]["plan_create"], 1)
        self.assertEqual(stats["by_phase"]["B"]["plan_errors"], 0)
        self.assertEqual(stats["by_phase"]["B"]["plan_normalized"], 1)
        self.assertEqual(stats["by_phase"]["B"]["plans_alive"], 1)
        self.assertEqual(stats["by_phase"]["B"]["first_plan_seq"], 2)
        self.assertEqual(stats["by_phase"]["B"]["committed"], 0)
        self.assertEqual(stats["by_phase"]["B"]["waits"], 1)

    def test_rejected_plan_is_reported_separately_in_the_next_round(self):
        experiment = Experiment.fresh(self.directory, "initial")
        bad = {"create": {"text": "甲"}, "update": {"id": "p-1"}}
        self.run_rounds(experiment, [
            {"op": "edit", "kind": "石路", "cells": [[60, 60]], "r": 0, "plan": bad},
        ])
        second = Stub([{"op": "wait"}])
        experiment.run(second, max_seconds=120, max_calls=1, max_cost_cny=1,
                       snapshot_every=0, screenshot_every=0, report_every=0)
        feedback = second.observations[0]["continuity"]["previous_feedback"]
        # the world half succeeded
        self.assertEqual(feedback["status"], "committed")
        self.assertTrue(feedback["saved"])
        self.assertTrue(feedback["changed"])
        # the plan half failed and is reported on its own
        plan = feedback["plan"]
        self.assertEqual(plan["status"], "rejected")
        self.assertIn("含义冲突", plan["error"])
        self.assertEqual(plan["submitted"], bad)
        self.assertIn('"action":"create"', plan["legal_format"])
        self.assertIn("不要把 create、update、abandon 写成键名", plan["legal_format"])

    def test_world_and_archive_are_untouched_by_the_fix(self):
        experiment = Experiment.fresh(self.directory, "initial")
        self.run_rounds(experiment, [
            {"op": "edit", "kind": "玫瑰", "cells": [[60, 60], [61, 60]], "r": 0,
             "plan": {"create": {"text": "种两丛玫瑰"}}},
        ])
        import sqlite3

        conn = sqlite3.connect(experiment.world_path.as_uri() + "?mode=ro", uri=True)
        try:
            body = conn.execute("SELECT body FROM world WHERE id=1").fetchone()[0]
            history = conn.execute("SELECT rev, action FROM history ORDER BY rev").fetchall()
        finally:
            conn.close()
        self.assertEqual(len(history), 1)
        self.assertIn("玫瑰", body)
        self.assertEqual(read_json(experiment.cognition_path)["plans"][0]["text"],
                         "种两丛玫瑰")


if __name__ == "__main__":
    unittest.main()
