"""Run from the repository root with unittest discover; fixtures are fictional."""
import os
import unittest
from copy import deepcopy

from entity_reference import Item, Model, Rejected


class EntityCases(unittest.TestCase):
    def setUp(self):
        self.m = Model(faults=frozenset(filter(None, os.getenv("ENTITY_PROBE_FAULT", "").split(","))))
        self.m.positions = {"zero": "a", "explorer": "b"}
        self.m.modes = {"zero": "active", "explorer": "active"}
        self.m.register("i0", "a0", "c0", "mind0")
        self.m.register("i1", "a1", "c1")
        self.m.items = {
            "book": Item(cell="shelf", owner="alice"),
            "bag": Item(capacity=5, parent="chest"),
            "chest": Item(capacity=3, cell="floor"),
            "stone": Item(cost=3),
        }
        self.m.change_grants("alice", {"book", "bag", "chest", "stone"})
        self.rights = set(self.m.items)

    def transfer(self, item="book", parent="bag", rights=None, revision=0):
        return self.m.transfer(item, parent, rights=self.rights if rights is None else rights, revision=revision)

    def command(self, generation="g1", payload="into bag", fail=False):
        return self.m.command("alice", generation, "cmd", payload, "book",
                              lambda draft: draft.transfer("book", "bag", rights=self.rights, revision=0),
                              fail=fail)

    def replace(self):
        self.m.bind("i0", "zero")
        self.m.positions["new"] = "other"
        self.m.modes["new"] = "active"
        self.m.replace_body("i0", "new", rules_ready=True)

    def test_E01_01_identity_can_exist_unembodied(self):
        self.assertIn("i0", self.m.identities)
        self.assertNotIn("i0", self.m.bindings)

    def test_E01_02_distinct_controllers(self):
        self.m.bind("i0", "zero")
        self.m.bind("i1", "explorer")
        self.assertEqual(self.m.bindings, {"i0": "zero", "i1": "explorer"})
        self.assertNotEqual(self.m.identities["i0"][1], self.m.identities["i1"][1])

    def test_E01_03_identity_cannot_bind_two_bodies(self):
        self.m.bind("i0", "zero")
        with self.assertRaisesRegex(Rejected, "binding"):
            self.m.bind("i0", "explorer")
        self.assertEqual(self.m.bindings["i0"], "zero")

    def test_E01_04_body_cannot_bind_two_identities(self):
        self.m.bind("i0", "zero")
        with self.assertRaisesRegex(Rejected, "binding"):
            self.m.bind("i1", "zero")

    def test_E01_05_body_required(self):
        with self.assertRaisesRegex(Rejected, "reference"):
            self.m.bind("i0", "missing")

    def test_E01_06_duplicate_active_mind_rejected(self):
        with self.assertRaisesRegex(Rejected, "mind"):
            self.m.register("clone", "new actor", "new control", "mind0")

    def test_E01_07_actor_stable_on_replacement(self):
        self.replace()
        self.assertEqual(self.m.identities["i0"], ("a0", "c0", "mind0"))
        self.assertEqual(self.m.bindings["i0"], "new")

    def test_E01_08_pending_replacement_closed(self):
        self.m.bind("i0", "zero")
        before = deepcopy(self.m)
        with self.assertRaisesRegex(Rejected, "unsupported"):
            self.m.replace_body("i0", "new")
        self.assertEqual(self.m, before)

    def test_E02_01_valid_definition(self):
        self.m.define(("book", 1), {"Readable", "ContentReference", "Render"})
        self.assertEqual(self.m.definitions[("book", 1)], {"Readable", "ContentReference", "Render"})

    def test_E02_02_unknown_component_rejected(self):
        with self.assertRaisesRegex(Rejected, "unknown component"):
            self.m.define(("book", 1), {"RunPython"})

    def test_E02_03_readable_requires_source(self):
        with self.assertRaisesRegex(Rejected, "dependency"):
            self.m.define(("book", 1), {"Readable"})

    def test_E02_04_unknown_state_rejected(self):
        with self.assertRaisesRegex(Rejected, "unknown state"):
            self.m.define(("lamp", 1), {"LightSource"}, {"eval"})

    def test_E02_05_definition_versions_immutable(self):
        self.m.define(("book", 1), {"Item"})
        with self.assertRaisesRegex(Rejected, "immutable"):
            self.m.define(("book", 1), {"Container"})
        self.m.define(("book", 2), {"Item", "Container"})
        self.assertEqual(self.m.definitions[("book", 1)], {"Item"})

    def test_E02_06_body_item_exclusive(self):
        with self.assertRaisesRegex(Rejected, "exclusive"):
            self.m.define(("book", 1), {"Spatial", "Body", "Item"})

    def test_E03_01_transfer_removes_ground_position(self):
        self.transfer()
        self.assertEqual((self.m.items["book"].parent, self.m.items["book"].cell), ("bag", None))

    def test_E03_02_transfer_keeps_ownership(self):
        self.m.items["bag"].owner = "bob"
        self.transfer()
        self.assertEqual(self.m.items["book"].owner, "alice")

    def test_E03_03_self_cycle(self):
        with self.assertRaisesRegex(Rejected, "cycle"):
            self.transfer("bag", "bag")

    def test_E03_04_ancestor_cycle(self):
        with self.assertRaisesRegex(Rejected, "cycle"):
            self.transfer("chest", "bag")

    def test_E03_05_invalid_parent(self):
        for parent in ("missing", "stone"):
            with self.subTest(parent=parent), self.assertRaisesRegex(Rejected, "parent"):
                self.transfer(parent=parent)

    def test_E03_06_cross_timeline(self):
        self.m.items["bag"].scope = ("world", "other-line")
        with self.assertRaisesRegex(Rejected, "scope"):
            self.transfer()

    def test_E03_07_capacity_bypass_through_child(self):
        with self.assertRaisesRegex(Rejected, "capacity"):
            self.transfer("stone")
        self.assertIsNone(self.m.items["stone"].parent)

    def test_E03_08_shared_descendant_requires_permission(self):
        self.transfer()
        self.m.items["outer"] = Item(capacity=10)
        with self.assertRaisesRegex(Rejected, "rights"):
            self.transfer("bag", "outer", rights={"bag", "outer"})

    def test_E03_09_nonempty_delete(self):
        self.transfer()
        with self.assertRaisesRegex(Rejected, "not empty"):
            self.m.delete("bag")
        self.assertEqual(self.m.items["book"].parent, "bag")

    def test_E03_10_fault_rolls_back_state_revision_history_receipt_outbox(self):
        before = deepcopy(self.m)
        with self.assertRaisesRegex(Rejected, "injected"):
            self.command(fail=True)
        self.assertEqual(self.m, before)
        self.assertEqual(self.command(), 1)
        self.assertEqual(len(self.m.outbox), 1)

    def test_E04_01_reserve_retains_source(self):
        self.m.reserve("zero", "c")
        self.assertEqual(self.m.positions["zero"], "a")
        self.assertEqual(self.m.transit["zero"], ("a", "c", None))

    def test_E04_02_source_is_protected_from_edits(self):
        self.m.reserve("zero", "c")
        with self.assertRaisesRegex(Rejected, "protected"):
            self.m.disable_cell("a")

    def test_E04_03_target_cannot_be_double_booked(self):
        self.m.reserve("zero", "c")
        with self.assertRaisesRegex(Rejected, "target"):
            self.m.reserve("explorer", "c")

    def test_E04_04_opposite_edge_rejected(self):
        self.m.transit["zero"] = ("a", "b", None)
        with self.assertRaisesRegex(Rejected, "opposite edge"):
            self.m.reserve("explorer", "a")

    def test_E04_05_emergency_lease_is_exclusive(self):
        self.m.reserve("zero", "c", "safe")
        with self.assertRaisesRegex(Rejected, "emergency"):
            self.m.reserve("explorer", "other", "safe")

    def test_E04_06_egress_guarantee_protected(self):
        self.m.guarantees.add("safe")
        with self.assertRaisesRegex(Rejected, "protected"):
            self.m.disable_cell("safe")

    def test_E04_07_arrival_before_expiry_releases_reservations(self):
        self.m.reserve("zero", "c", "safe")
        self.assertEqual(self.m.settle("zero", 9, 10), "c")
        self.assertEqual(self.m.protected(), set())

    def test_E04_08_same_tick_expiry_uses_emergency(self):
        self.m.reserve("zero", "c", "safe")
        self.assertEqual(self.m.settle("zero", 10, 10), "safe")
        self.assertNotIn("zero", self.m.transit)

    def test_E05_01_template_retry_reuses_id(self):
        expected = self.m.instantiate(("scene", "v1", "local"), "fresh")
        self.assertEqual(self.m.instantiate(("scene", "v1", "local"), "other"), expected)
        self.assertNotIn("other", self.m.items)

    def test_E05_02_delete_typing_and_no_id_reuse(self):
        self.m.delete("book")
        self.assertEqual(self.m.tombstones, {"book": "item"})
        with self.assertRaisesRegex(Rejected, "id unavailable"):
            self.m.instantiate(("copy", 1), "book")

    def test_E05_03_replacement_retains_binding_history(self):
        self.replace()
        self.assertEqual(self.m.binding_history[-2:], [("i0", "zero", "end"), ("i0", "new", "bind")])
        self.assertEqual(self.m.modes["zero"], "lost")
        self.assertNotIn("zero", self.m.positions)

    def test_E05_04_decline_in_transit_death_without_settlement(self):
        self.m.bind("i0", "zero")
        self.m.reserve("zero", "c", "safe")
        before = deepcopy(self.m)
        with self.assertRaisesRegex(Rejected, "in transit"):
            self.m.replace_body("i0", "new", rules_ready=True)
        self.assertEqual(self.m, before)

    def test_E05_05_stop_freezes_time_without_catchup(self):
        self.m.advance(3)
        self.m.stopped = True
        self.m.advance(100)
        self.m.stopped = False
        self.m.advance(1)
        self.assertEqual(self.m.tick, 4)

    def test_E05_06_active_identity_not_recreated_by_restore(self):
        self.m.bind("i0", "zero")
        with self.assertRaisesRegex(Rejected, "not frozen"):
            self.m.restore("zero", "other")
        self.assertEqual(self.m.bindings, {"i0": "zero"})

    def archive(self, candidates=None, rights=None, fail=False):
        options = {"zero": {"c": (1, 0), "safe": (1, 1)}, "explorer": {"c": (1, 0)}}
        self.m.archive(("zero", "explorer"), ("resident",),
                       options if candidates is None else candidates,
                       carried={"zero": {"book"}}, rights={"book"} if rights is None else rights,
                       fail=fail)

    def resident(self):
        self.m.positions["resident"] = "resident-room"
        self.m.modes["resident"] = "active"

    def test_E06_01_full_matching_avoids_greedy_failure(self):
        self.resident()
        self.archive()
        self.assertEqual(self.m.positions, {"zero": "safe", "explorer": "c"})
        self.assertEqual(self.m.modes["resident"], "frozen")

    def test_E06_02_partial_matching_rejected_atomically(self):
        self.resident()
        before = deepcopy(self.m)
        with self.assertRaisesRegex(Rejected, "matching"):
            self.archive({"zero": {"c": (1, 0)}, "explorer": {"c": (1, 0)}})
        self.assertEqual(self.m, before)

    def test_E06_03_shared_denial_and_late_failure_preserve_batch(self):
        self.resident()
        before = deepcopy(self.m)
        with self.assertRaisesRegex(Rejected, "rights"):
            self.archive(rights=set())
        with self.assertRaisesRegex(Rejected, "injected"):
            self.archive(fail=True)
        self.assertEqual(self.m, before)

    def test_E06_04_thaw_does_not_recall_movers(self):
        self.resident()
        self.archive()
        self.m.restore("resident", "other")
        self.assertEqual(self.m.positions, {"zero": "safe", "explorer": "c", "resident": "other"})

    def test_E07_01_effect_replay_and_recipient_scope(self):
        self.m.cognition["source"] = "fictional reference"
        key = ("world", "line", "event", "reader A", "bridge", "book")
        self.assertEqual(self.m.map_content(key, "source", "mapped A", authorized=True), "mapped A")
        self.assertEqual(self.m.map_content(key, "source", "retry", authorized=True), "mapped A")
        other = (*key[:3], "reader B", *key[4:])
        self.assertEqual(self.m.map_content(other, "source", "mapped B", authorized=True), "mapped B")
        self.assertNotIn("retry", self.m.items)

    def test_E07_02_source_permission_even_on_retry(self):
        self.m.cognition["source"] = "fictional reference"
        key = ("world", "line", "event", "reader", "bridge", "book")
        self.m.map_content(key, "source", "mapped", authorized=True)
        with self.assertRaisesRegex(Rejected, "source"):
            self.m.map_content(key, "source", "retry", authorized=False)

    def test_E07_03_delete_has_no_cognitive_cascade(self):
        self.m.cognition["source"] = "fictional reference"
        self.m.delete("book", source="source")
        self.assertEqual(self.m.cognition, {"source": "fictional reference"})

    def test_E08_01_old_generation_checked_before_replay(self):
        self.command()
        self.m.generation = "g2"
        with self.assertRaisesRegex(Rejected, "generation"):
            self.command()

    def test_E08_02_hidden_equivalence_and_replay_revocation(self):
        self.command()
        self.m.change_grants("alice", set())
        for item in ("book", "missing"):
            with self.subTest(item=item), self.assertRaisesRegex(Rejected, "^unavailable$"):
                self.m.project("alice", item)
        with self.assertRaisesRegex(Rejected, "^unavailable$"):
            self.command()

    def test_E08_03_replay_same_content_and_reject_key_reuse(self):
        self.assertEqual(self.command(), self.command())
        with self.assertRaisesRegex(Rejected, "key reused"):
            self.command(payload="elsewhere")
        self.assertEqual(len(self.m.history), 1)
        self.assertEqual(self.m.items["book"].revision, 1)
