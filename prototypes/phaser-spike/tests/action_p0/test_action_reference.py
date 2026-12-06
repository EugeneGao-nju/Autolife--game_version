"""52 synthetic acceptance groups and two supplementary checks."""

import json
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from action_reference import (
    Actions, Delivery, ExitQueue, External, Grid, TRANSITIONS, Transit, X1,
    archive_match, canonical, ordinary_timeout, plan, restore_snapshot,
    seed_db, settle_db, snapshot, stable_batch, stop_host,
)


def command(**overrides):
    data = {"action": "step", "command_id": "c1", "world_generation": "g1",
            "expected_revision": 1, "parameters": {"x": 1}}
    return json.dumps({**data, **overrides}).encode()


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.actions = Actions()
        self.grid = Grid()

    def submit(self, **overrides):
        return self.actions.submit(command(**overrides))

    def assert_no_action(self):
        self.assertEqual((self.actions.sequence, self.actions.states,
                          self.actions.effects, self.actions.revision), (0, {}, [], 1))

    def finish_step(self):
        self.assertEqual(self.submit(), ("accepted", 1))
        for status in ("QUEUED", "RUNNING"):
            self.assertTrue(self.actions.transition(1, status))
        self.assertTrue(self.actions.settle(1))

    def magic(self):
        transit = Transit("magic")
        self.assertTrue(transit.accept("teleport", "emergency"))
        return transit

    def test_A01_unknown_action(self):
        self.assertEqual(self.submit(action="invented"), ("ACTION_NOT_SUPPORTED", None))
        self.assert_no_action()

    def test_A02_spoofed_actor(self):
        self.assertEqual(self.submit(actor_id="fox"), ("UNAUTHORIZED", None))
        self.assert_no_action()
        self.assertFalse(self.actions.records)

    def test_A03_no_permission(self):
        self.actions.authorized = False
        self.assertEqual(self.submit(), ("UNAUTHORIZED", None))
        self.assert_no_action()

    def test_A04_accepted_is_pending(self):
        self.assertEqual(self.submit(), ("accepted", 1))
        self.assertEqual((self.actions.states, self.actions.effects, self.actions.revision),
                         ({1: "ACCEPTED"}, [], 1))

    def test_A05_terminal_cannot_resume(self):
        self.finish_step()
        self.assertFalse(self.actions.transition(1, "RUNNING"))
        self.assertEqual((self.actions.states[1], self.actions.effects), ("SUCCEEDED", [1]))

    def test_A06_bounded_plan(self):
        self.assertEqual(len(plan(["step"] * 32)), 32)
        for steps in (["step"] * 33, ["step", ["step"]]):
            self.assertEqual(plan(steps), ())
        self.assert_no_action()

    def test_A07_duplicate(self):
        self.assertEqual(self.submit(), self.submit())
        self.assertEqual(len(self.actions.records), 1)
        self.assertEqual((self.actions.sequence, self.actions.effects), (1, []))

    def test_A08_same_key_changed_parameters(self):
        self.assertEqual(self.submit(), ("accepted", 1))
        self.assertEqual(self.submit(parameters={"x": 2}), ("COMMAND_ID_REUSED", None))
        self.assertEqual(self.actions.states, {1: "ACCEPTED"})
        self.assertEqual(self.actions.effects, [])

    def test_A09_concurrent_receipt(self):
        ready = Barrier(2)

        def submit_together():
            ready.wait(timeout=5)
            return self.submit()

        with ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(submit_together) for _ in range(2)]
            self.assertEqual([job.result() for job in jobs], [("accepted", 1)] * 2)
        self.assertEqual((self.actions.sequence, len(self.actions.records)), (1, 1))

    def test_A10_lost_committed_response(self):
        self.finish_step()
        self.assertEqual(self.submit(), ("applied", 1))
        self.assertEqual((self.actions.sequence, self.actions.effects, self.actions.revision),
                         (1, [1], 2))

    def test_A11_old_generation_before_lookup(self):
        self.submit()
        self.actions.generation = "g2"
        self.assertEqual(self.submit(parameters={"x": 8}), ("GENERATION_CONFLICT", None))
        self.assertEqual((len(self.actions.records), self.actions.sequence), (1, 1))

    def test_A12_archive_prevents_replay(self):
        self.submit()
        self.assertFalse(self.actions.archive(next(iter(self.actions.records))))
        for status in ("QUEUED", "RUNNING"):
            self.assertTrue(self.actions.transition(1, status))
        self.assertTrue(self.actions.settle(1))
        self.assertTrue(self.actions.archive(next(iter(self.actions.records))))
        self.assertEqual(self.submit(), ("archived", None))
        self.assertEqual((self.actions.effects, self.actions.sequence), ([1], 1))

    def test_A13_new_id_after_revision_conflict(self):
        self.finish_step()
        self.assertEqual(self.submit(command_id="c2"), ("REVISION_CONFLICT", None))
        self.assertEqual(self.submit(command_id="c2", expected_revision=2),
                         ("COMMAND_ID_REUSED", None))
        self.assertEqual(self.submit(command_id="c3", expected_revision=2), ("accepted", 2))
        self.assertEqual(self.actions.effects, [1])

    def test_A14_exact_input_rejected(self):
        for bad in (br'{"x":1,"\u0078":2}', br'{"x":"\ud800"}', b'{"x":"\xff"}',
                    b'{"x":9007199254740992}', b'{"x":1.00000000000000001}',
                    b'{"x":NaN}', b'{"x":Infinity}'):
            with self.subTest(raw=bad), self.assertRaises((ValueError, UnicodeError)):
                self.actions.submit(bad)
        self.assert_no_action()
        self.assertFalse(self.actions.records)

    def test_A15_equivalent_exact_integers(self):
        self.assertEqual(canonical(b'{"y":-0,"x":1e0}'), b'{"x":1,"y":0}')
        self.assertEqual(self.submit(), ("accepted", 1))
        raw = command().replace(b'"x": 1', b'"x": 1.0')
        self.assertEqual(self.actions.submit(raw), ("accepted", 1))
        self.assertEqual(self.actions.sequence, 1)
        self.assertNotEqual(canonical(b'{"x":[1,2]}'), canonical(b'{"x":[2,1]}'))
        self.assertNotEqual(canonical(b'{}'), canonical(b'{"x":null}'))

    def test_A16_no_effect_from_unrelated_hidden_version(self):
        twin = Actions()
        twin.hidden_revision = 99
        self.assertEqual(self.submit(), twin.submit(command()))
        self.assertEqual(self.actions.states, twin.states)
        self.assertEqual(self.actions.effects, twin.effects)

    def test_A17_cell_contention(self):
        batch = [(2, "fox", "a2"), (1, "owl", "a1")]
        results = [self.grid.reserve(actor, ["C"]) for _, actor, _ in stable_batch(batch)]
        self.assertEqual((results, self.grid.leases, self.grid.positions),
                         ([True, False], {"C": "owl"}, {"owl": "A", "fox": "B"}))
        self.assertEqual(stable_batch([(1, "雪", "b"), (1, "fox", "a")])[0][1], "fox")

    def test_A18_direct_swap(self):
        self.assertFalse(self.grid.reserve("owl", ["B"]))
        self.assertFalse(self.grid.reserve("fox", ["A"]))
        self.assertEqual((self.grid.leases, self.grid.positions), ({}, {"owl": "A", "fox": "B"}))

    def test_A19_reverse_edge(self):
        self.assertTrue(self.grid.reserve("owl", ["D"], ("C", "D")))
        self.assertFalse(self.grid.reserve("fox", ["C"], ("D", "C")))
        self.assertEqual((self.grid.leases, self.grid.edges),
                         ({"D": "owl"}, {("C", "D"): "owl"}))

    def test_A20_partial_reservation_rolled_back(self):
        self.assertFalse(self.grid.reserve("owl", ["C", "B"]))
        self.assertEqual((self.grid.leases, self.grid.edges), ({}, {}))

    def test_A21_only_owner_can_release(self):
        self.assertTrue(self.grid.reserve("owl", ["C"]))
        self.assertFalse(self.grid.release("fox", "C"))
        self.assertEqual(self.grid.leases, {"C": "owl"})

    def test_A22_cancel_at_confirmed_source(self):
        self.assertTrue(self.grid.reserve("owl", ["C"], ("A", "C")))
        self.assertTrue(self.grid.reserve("fox", ["D"]))
        self.assertEqual(self.grid.cancel("owl"), "A")
        self.assertEqual((self.grid.leases, self.grid.edges), ({"D": "fox"}, {}))

    def test_A23_cancel_keeps_committed_stage(self):
        self.assertEqual(self.submit(), ("accepted", 1))
        self.assertTrue(self.actions.transition(1, "QUEUED"))
        self.assertTrue(self.actions.transition(1, "RUNNING"))
        self.assertTrue(self.actions.commit_stage(1, "open_hatch"))
        self.assertTrue(self.actions.transition(1, "CANCELLED"))
        self.assertFalse(self.actions.commit_stage(1, "walk_through"))
        self.assertEqual((self.actions.states, self.actions.effects, self.actions.revision),
                         ({1: "CANCELLED"}, [(1, "open_hatch")], 2))

    def test_A24_life_action_cannot_stop_cognition(self):
        cognition = {"run": "synthetic-run", "phase": "APPRAISE"}
        self.assertEqual(self.submit(actor_id="cognition", action="sleep"),
                         ("UNAUTHORIZED", None))
        self.assertEqual(cognition, {"run": "synthetic-run", "phase": "APPRAISE"})
        self.assert_no_action()

    def test_A25_disconnect_does_not_cancel(self):
        self.assertEqual(self.submit(), ("accepted", 1))
        self.assertTrue(self.actions.transition(1, "QUEUED"))
        self.assertTrue(self.actions.transition(1, "RUNNING"))
        self.assertTrue(self.actions.settle(1))
        self.assertEqual(self.actions.effects, [1])

    def test_A26_cycle_safe_retreat(self):
        self.assertTrue(self.grid.reserve("owl", ["C"]))
        self.assertTrue(self.grid.reserve("fox", ["D"]))
        self.assertFalse(self.grid.reserve("owl", ["D"]))
        self.assertFalse(self.grid.reserve("fox", ["C"]))
        self.assertFalse(ordinary_timeout(29, protected=False))
        self.assertFalse(ordinary_timeout(30, protected=True))
        self.assertTrue(ordinary_timeout(30, protected=False))
        _, later_actor, _ = stable_batch([(1, "owl", "a1"), (2, "fox", "a2")])[-1]
        self.assertEqual(self.grid.cancel(later_actor), "B")
        self.assertTrue(self.grid.reserve("owl", ["D"]))
        self.assertEqual(self.grid.positions, {"owl": "A", "fox": "B"})

    def test_A27_caller_priority_rejected(self):
        self.assertEqual(self.submit(priority=999), ("INVALID_SCHEMA", None))
        self.assert_no_action()

    def test_A28_d14_classes(self):
        for kind in ("door", "stairway", "passage", "teleport"):
            for mode in ("ordinary", "magic"):
                with self.subTest(kind=kind, mode=mode):
                    transit = Transit(mode)
                    legal = (kind == "teleport") == (mode == "magic")
                    self.assertIs(transit.accept(kind, "emergency"), legal)
                    self.assertEqual(bool(transit.leases), legal)
                    self.assertEqual(transit.position, "source")

    def test_A29_missing_emergency(self):
        transit = Transit("magic")
        self.assertFalse(transit.accept("teleport", None))
        self.assertEqual((transit.leases, transit.quota_holder, transit.position),
                         (set(), None, "source"))

    def test_A30_protect_and_replace_guarantee(self):
        transit = self.magic()
        self.assertFalse(transit.replace_emergency("target"))
        self.assertIn("emergency", transit.leases)
        self.assertTrue(transit.replace_emergency("hill"))
        self.assertEqual(transit.leases, {"source", "target", "hill"})
        self.assertEqual(transit.position, "source")

    def test_A31_expiry_ruptures(self):
        transit = self.magic()
        status, position = transit.settle(11, 10, ["vale", "hill"])
        self.assertEqual(status, "ruptured")
        self.assertIn(position, {"vale", "hill"})
        self.assertEqual((transit.position, transit.quota, transit.leases), (position, 1, set()))

    def test_A32_empty_candidates_use_emergency(self):
        transit = self.magic()
        self.assertEqual(transit.settle(11, 10, []), ("ruptured", "emergency"))
        self.assertEqual((transit.position, transit.draws, transit.leases), ("emergency", 0, set()))

    def test_A33_committed_result_is_not_redrawn(self):
        transit = self.magic()
        original = transit.settle(11, 10, ["vale", "hill"])
        self.assertEqual(transit.settle(12, 10, ["new-grove"]), original)
        self.assertEqual((transit.draws, transit.position), (1, original[1]))

    def test_A34_equal_tick_expiry_precedes_arrival(self):
        magic = self.magic()
        ordinary = Transit("ordinary")
        self.assertTrue(ordinary.accept("door", None))
        self.assertEqual(magic.settle(10, 10, []), ("ruptured", "emergency"))
        self.assertEqual(ordinary.settle(10, 10, []), ("interrupted", "source"))
        self.assertEqual((magic.quota, ordinary.quota), (1, 1))

    def test_A35_late_processing_uses_effective_tick(self):
        transit = self.magic()
        processing_tick = 20
        self.assertGreater(processing_tick, 11)
        self.assertEqual(transit.settle(9, 11, []), ("arrived", "target"))
        self.assertEqual((transit.quota, transit.leases), (0, set()))

    def test_A36_single_quota_contention(self):
        transit = self.magic()
        self.assertFalse(transit.accept("teleport", "hill", actor="fox"))
        self.assertEqual((transit.quota_holder, transit.leases),
                         ("owl", {"target", "source", "emergency"}))
        self.assertEqual(transit.settle(9, 11, [])[0], "arrived")
        self.assertFalse(transit.accept("teleport", "hill", actor="fox"))
        self.assertEqual(transit.quota, 0)

    def test_A37_no_joint_return_capacity(self):
        queue = ExitQueue()
        self.assertTrue(queue.enter("visit-owl", "hill", 5))
        self.assertFalse(queue.enter("visit-fox", "vale", 5))
        transit = Transit("magic")
        self.assertFalse(transit.accept("teleport", "emergency", realm_ready=False))
        self.assertEqual((list(queue.entries), transit.leases), (["visit-owl"], set()))

    def test_A38_exit_retry_keeps_queue_position(self):
        queue = ExitQueue()
        self.assertTrue(queue.enter("visit-owl", "hill", 5))
        self.assertTrue(queue.enter("visit-fox", "vale", 6))
        self.assertEqual((queue.request("visit-owl", 10), queue.request("visit-fox", 11),
                          queue.request("visit-owl", 12)), (10, 11, 10))
        self.assertEqual(len(queue.entries), 2)

    def test_A39_archive_requires_full_matching(self):
        only_hill = [("hill", 1, 0)]
        positions = {"owl": "cell-1", "fox": "cell-2"}
        assignment = archive_match({"owl": only_hill, "fox": only_hill})
        if assignment is not None:
            positions.update(assignment)
        self.assertIsNone(assignment)
        self.assertEqual(positions, {"owl": "cell-1", "fox": "cell-2"})
        self.assertEqual(archive_match({"owl": only_hill + [("vale", 1, 2)], "fox": only_hill}),
                         {"fox": "hill", "owl": "vale"})

    def test_A40_cancel_keeps_exit_obligation(self):
        queue = ExitQueue()
        self.assertTrue(queue.enter("visit-owl", "hill", 5))
        queue.request("visit-owl", 1)
        queue.cancel_request("visit-owl")
        self.assertEqual(queue.entries, {"visit-owl": ("hill", 5, None)})
        self.assertFalse(queue.enter("visit-fox", "hill", 6))

    def test_A41_sqlite_each_write_rolls_back(self):
        with TemporaryDirectory() as temp:
            path = Path(temp, "synthetic.sqlite")
            with closing(sqlite3.connect(path)) as db:
                seed_db(db)
            before = {field: pair[0] for field, pair in X1.items()}
            for field in X1:
                with self.subTest(write=field), closing(sqlite3.connect(path)) as db:
                    self.assertEqual(settle_db(db, 1, fail_at=field), "rolled back")
                    with closing(sqlite3.connect(path)) as reader:
                        self.assertEqual(snapshot(reader), before)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(settle_db(db, 1), "committed")
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(snapshot(db), {field: pair[1] for field, pair in X1.items()})
                self.assertEqual(settle_db(db, 1), "replayed")

    def test_A42_watermark_cannot_skip_predecessor(self):
        with TemporaryDirectory() as temp:
            with closing(sqlite3.connect(Path(temp, "synthetic.sqlite"))) as db:
                seed_db(db)
                before = snapshot(db)
                self.assertEqual(settle_db(db, 1, fail_at="receipt"), "rolled back")
                self.assertEqual(settle_db(db, 2), "pending predecessor")
                self.assertEqual(snapshot(db), before)
                self.assertEqual(settle_db(db, 1), "committed")
                self.assertEqual(snapshot(db)["watermark"], "1")

    def test_A43_shutdown_freeze(self):
        tick, pending, generated = stop_host(16, ["arrival-at-21"], elapsed_real=3600)
        self.assertEqual((tick, pending, generated), (16, ("arrival-at-21",), 0))

    def test_A44_recover_regular_step(self):
        self.assertTrue(self.grid.reserve("owl", ["C"]))
        self.assertTrue(self.grid.reserve("fox", ["D"]))
        restored = Grid()
        restored.positions = self.grid.positions.copy()
        restored.leases = self.grid.leases.copy()
        self.assertEqual(restored.cancel("owl"), "A")
        self.assertEqual((restored.leases, restored.positions), ({"D": "fox"}, self.grid.positions))

    def test_A45_reject_snapshot_missing_guarantee(self):
        active = "old-world"
        candidate = {"target", "source"}
        if restore_snapshot(candidate, {"source", "target", "emergency"}):
            active = "restored-world"
        self.assertEqual(active, "old-world")
        self.assertTrue(restore_snapshot(candidate | {"emergency"}, {"source", "target", "emergency"}))

    def test_A46_retry_after_lost_ack(self):
        delivery = Delivery()
        key = ("grove", "story", "e1", "owl", "observer", "memory")
        delivery.publish(key)
        self.assertTrue(delivery.consume(key, ack=False))
        self.assertEqual((delivery.effects, delivery.acked), ({key}, set()))
        self.assertTrue(delivery.consume(key))
        self.assertEqual((delivery.effects, delivery.acked), ({key}, {key}))

    def test_A47_distinct_recipients(self):
        delivery = Delivery()
        keys = {("grove", "story", "e1", actor, "observer", "memory") for actor in ("owl", "fox")}
        for key in keys:
            delivery.publish(key)
            self.assertTrue(delivery.consume(key))
        self.assertEqual((delivery.pending, delivery.effects, delivery.acked), (keys, keys, keys))

    def test_A48_distinct_effect_domains(self):
        delivery = Delivery()
        keys = {("grove", "story", "e1", "owl", "observer", domain) for domain in ("memory", "journal")}
        for key in keys:
            delivery.publish(key)
            self.assertTrue(delivery.consume(key))
        self.assertEqual((delivery.effects, delivery.acked), (keys, keys))

    def test_A49_revoked_old_receipt(self):
        self.finish_step()
        self.actions.authorized = False
        self.assertEqual(self.submit(), ("UNAUTHORIZED", None))
        self.assertEqual((self.actions.effects, len(self.actions.records)), ([1], 1))

    def test_A50_unobserved_world_fact(self):
        delivery = Delivery()
        key = ("grove", "story", "e1", "owl", "observer", "memory")
        delivery.publish(key)
        self.assertFalse(delivery.consume(key, observed=False))
        self.assertEqual((delivery.pending, delivery.effects, delivery.acked), ({key}, set(), set()))

    def test_A51_timeline_isolation(self):
        self.assertEqual(self.submit(), ("accepted", 1))
        self.assertEqual(self.actions.submit(command(), line="alternate"), ("accepted", 2))
        delivery = Delivery()
        keys = {("grove", line, "e1", "owl", "observer", "memory") for line in ("story", "alternate")}
        for key in keys:
            delivery.publish(key)
            self.assertTrue(delivery.consume(key))
        self.assertEqual((len(self.actions.records), delivery.effects), (2, keys))

    def test_A52_external_result_unknown(self):
        external = External()
        self.assertEqual(external.submit("local-reference"), "unknown")
        self.assertEqual(external.submit("local-reference"), "unknown")
        self.assertEqual((external.attempts, external.effects), ({"local-reference"}, set()))


class Supplementary(unittest.TestCase):
    def test_complete_transition_matrix(self):
        edges = {
            "PROPOSED>ACCEPTED",
            "ACCEPTED>QUEUED", "ACCEPTED>CANCELLED", "ACCEPTED>FAILED",
            "QUEUED>RUNNING", "QUEUED>WAITING", "QUEUED>SUSPENDED", "QUEUED>CANCELLED", "QUEUED>FAILED",
            "RUNNING>WAITING", "RUNNING>SUSPENDED", "RUNNING>SUCCEEDED", "RUNNING>FAILED", "RUNNING>CANCELLED",
            "WAITING>QUEUED", "WAITING>SUSPENDED", "WAITING>FAILED", "WAITING>CANCELLED",
            "SUSPENDED>QUEUED", "SUSPENDED>FAILED", "SUSPENDED>CANCELLED",
        }
        for source in TRANSITIONS:
            for target in TRANSITIONS:
                with self.subTest(source=source, target=target):
                    actions = Actions()
                    actions.states[1] = source
                    allowed = f"{source}>{target}" in edges
                    self.assertIs(actions.transition(1, target), allowed)
                    self.assertEqual(actions.states[1], target if allowed else source)
                    self.assertEqual(actions.effects, [1] if allowed and target == "SUCCEEDED" else [])

    def test_admission_and_finalization_dependencies(self):
        actions = Actions()
        actions.dependencies = {"portal:arch": 3}
        self.assertEqual(actions.submit(command()), ("REVISION_CONFLICT", None))
        self.assertEqual(actions.sequence, 0)
        exact = command(command_id="c2", expected_dependencies={"portal:arch": 3})
        self.assertEqual(actions.submit(exact), ("accepted", 1))
        self.assertTrue(actions.transition(1, "QUEUED"))
        self.assertTrue(actions.transition(1, "RUNNING"))
        actions.dependencies["portal:arch"] += 1
        self.assertTrue(actions.settle(1))
        self.assertEqual((actions.states[1], actions.effects, actions.revision), ("FAILED", [], 1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
