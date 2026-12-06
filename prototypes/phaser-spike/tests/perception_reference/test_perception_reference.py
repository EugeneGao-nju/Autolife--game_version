"""Independent expected results against synthetic P0 model."""

import unittest
from perception_reference import (
    Deliveries, Knowledge, absence, action_feedback, can_observe, edge, experience,
    footprint, prioritize, sample_world, special, summary, tool_access, visible,
)


class Geometry(unittest.TestCase):
    def test_radius(self):
        self.assertTrue(visible((0, 0), (3, 3)))

    def test_manhattan(self):
        self.assertFalse(visible((0, 0), (4, 3)))

    def test_360_degrees(self):
        self.assertTrue(visible((0, 0), (-6, 0)))

    def test_light(self):
        self.assertFalse(visible((0, 0), (3, 0), light=2))

    def test_cross_scene(self):
        self.assertFalse(visible((0, 0), (0, 0), same_scene=False))

    def test_vertex_forward_edges(self):
        self.assertFalse(visible((0, 0), (1, 1), walls={edge((1, 0), (1, 1))}))

    def test_vertex_side_cell(self):
        self.assertFalse(visible((0, 0), (1, 1), opaque={(0, 1)}))

    def test_negative_coordinates(self):
        self.assertTrue(visible((-3, -2), (-5, -4)))

    def test_int32_boundary(self):
        bounds = (-2**31, 0, 2**31, 1)
        self.assertFalse(visible((2**31 - 1, 0), (2**31, 0), bounds=bounds))

    def test_grid_bounds(self):
        self.assertFalse(visible((0, 0), (-1, 0), bounds=(0, 0, 3, 3)))

    def test_target_surface(self):
        self.assertTrue(visible((0, 0), (1, 0), opaque={(1, 0)}))

    def test_render_hidden_wall(self):
        render_hidden = {edge((0, 0), (1, 0))}
        self.assertFalse(visible((0, 0), (2, 0), walls=render_hidden))

    def test_collision_transparency(self):
        collision = {(1, 0)}
        self.assertTrue(visible((0, 0), (2, 0), opaque=collision - {(1, 0)}))

    def test_multicell(self):
        self.assertEqual(footprint((0, 0), ((1, 0), (2, 0)), opaque={(1, 0)}), ((1, 0),))


class Authorization(unittest.TestCase):
    def setUp(self):
        self.world = sample_world(True)
        self.actor = "reader"

    def test_container(self):
        self.assertEqual(self.world.project(self.actor, "box"), ("ok", {"name": "cabinet"}))

    def test_book(self):
        self.assertEqual(self.world.project(self.actor, "book"), ("ok", {"name": "spine"}))

    def test_unknown(self):
        self.assertEqual(self.world.project(self.actor, "missing"), ("unavailable", None))

    def test_hidden(self):
        self.assertEqual(self.world.project(self.actor, "secret"), ("unavailable", None))

    def test_other_subject(self):
        self.assertEqual(self.world.project("other", "A"), ("unavailable", None))

    def test_path(self):
        self.assertEqual(self.world.path(self.actor, "A", "C"), ("ok", ("A", "B", "C")))

    def test_special_position(self):
        self.assertEqual(special((2, 3), executed=True, permitted=True, valid_time=True,
                                 private=False), ((2, 3), ("ok", "limited-clue")))

    def test_special_privacy(self):
        self.assertEqual(special((2, 3), executed=True, permitted=True, valid_time=True,
                                 private=True), ((2, 3), ("unavailable", None)))

    def test_special_requires_execution(self):
        self.assertEqual(special((2, 3), executed=False, permitted=True, valid_time=True,
                                 private=False)[1], ("unavailable", None))

    def test_expired_special(self):
        self.assertEqual(special((2, 3), executed=True, permitted=True, valid_time=False,
                                 private=False)[1], ("unavailable", None))

    def test_revoked_url(self):
        token = self.world.token(self.actor, "asset", 1)
        self.world.grants[self.actor]["A"].remove("asset")
        self.assertEqual(self.world.resource(self.actor, "A", token, 2), ("unavailable", None))

    def test_revoked_receipt(self):
        token = self.world.token(self.actor, "receipt", 1)
        del self.world.grants[self.actor]["A"]
        self.assertEqual(self.world.receipt(self.actor, "known", token, 2), ("unavailable", None))

    def test_scope(self):
        token = self.world.token(self.actor, "receipt", 1)
        self.assertEqual(self.world.resource(self.actor, "A", token, 1), ("unavailable", None))


class SpaceKnowledge(unittest.TestCase):
    def setUp(self):
        self.knowledge = Knowledge()

    def test_unknown_is_absent(self):
        self.assertNotIn(("a", "secret"), self.knowledge.records)

    def test_rumor_independent(self):
        self.knowledge.rumor("clue-1", "rumored room")
        self.assertEqual(self.knowledge.leads, {"clue-1": ("rumored room", "unverified")})

    def test_hearsay(self):
        self.knowledge.learn("a", "room", "heard", "report", 2)
        self.assertEqual(self.knowledge.records["a", "room"], ("heard", "report", 2))

    def test_source_discovery(self):
        self.knowledge.learn("a", "room", "discovered", "direct", 2)
        self.assertEqual(self.knowledge.records["a", "room"], ("discovered", "direct", 2))

    def test_observer_isolation(self):
        self.knowledge.learn("a", "room", "visited", "experience", 2)
        self.assertNotIn(("b", "room"), self.knowledge.records)

    def test_familiar(self):
        self.knowledge.learn("a", "room", "familiar", "experience", 4)
        self.assertEqual(self.knowledge.records["a", "room"], ("familiar", "experience", 4))

    def test_history_retained(self):
        self.knowledge.learn("a", "room", "visited", "experience", 2)
        self.knowledge.learn("a", "room", "discovered", "direct", 3)
        self.assertEqual(self.knowledge.visits, {("a", "room")})

    def test_world_revision_not_observation(self):
        world = sample_world()
        self.knowledge.learn("a", "A", "visited", "experience", 2)
        world.objects["A"]["name"] = "changed"
        self.assertEqual(self.knowledge.records["a", "A"], ("visited", "experience", 2))


class Absence(unittest.TestCase):
    def test_unobserved(self):
        self.assertEqual(absence([1], [], observed=False), "unobserved")

    def test_occluded(self):
        self.assertEqual(absence([1], [1], occluded=True), "occluded")

    def test_partial(self):
        self.assertEqual(absence([1, 2], [1]), "unconfirmed")

    def test_revoked(self):
        self.assertEqual(absence([1], [1], authorized=False), "unconfirmed")

    def test_missing_not_destroyed(self):
        self.assertEqual(absence([1], [1]), "absent")

    def test_seen_moved(self):
        self.assertEqual(absence([1], [1], seen="original"), "moved")

    def test_legally_disclosed_loss(self):
        self.assertEqual(absence([1], [1], disclosed_loss=True), "confirmed-loss")

    def test_replacement(self):
        self.assertEqual(absence([1], [1], seen="similar"), "absent")

    def test_restored_identity(self):
        self.assertEqual(absence([1], [1], seen="original", restored=True), "restored")


class Events(unittest.TestCase):
    a = ("w", "t", "e", "a", "cognition", "observation")
    b = ("w", "t", "e", "b", "cognition", "observation")

    def setUp(self):
        self.delivery = Deliveries()
        self.delivery.register("w", "t", "e", ("a", "b"))

    def test_recipient_registration(self):
        self.assertEqual(self.delivery.obligations, {self.a, self.b})

    def test_only_one_revoked(self):
        self.delivery.deliver(self.a, authorized=False)
        self.delivery.deliver(self.b)
        self.assertEqual(self.delivery.effects, [self.b])

    def test_denial_is_not_ack(self):
        self.delivery.deliver(self.a, authorized=False)
        self.assertEqual(self.delivery.ack, set())

    def test_old_legal_memory(self):
        self.delivery.deliver(self.a)
        self.delivery.deliver(self.a, authorized=False)
        self.assertEqual(self.delivery.effects, [self.a])

    def test_lost_ack(self):
        self.delivery.deliver(self.a, acknowledge=False)
        self.delivery.deliver(self.a)
        self.assertEqual((self.delivery.effects, self.delivery.ack), ([self.a], {self.a}))

    def test_precommit_failure(self):
        self.delivery.deliver(self.a, committed=False)
        self.assertEqual(self.delivery.inbox, set())

    def test_timeline(self):
        other = ("w", "branch", "e", "a", "cognition", "observation")
        self.delivery.register("w", "branch", "e", ("a",))
        self.delivery.deliver(self.a)
        self.delivery.deliver(other)
        self.assertEqual(self.delivery.effects, [self.a, other])

    def test_occurrence_and_observation(self):
        self.assertEqual(experience(event_time=3, observation_time=9, contemporaneous=False,
                                    committed=True), (3, 9, "report"))

    def test_uncommitted_source(self):
        self.assertIsNone(experience(event_time=3, observation_time=3, contemporaneous=True,
                                     committed=False))


class Lifecycle(unittest.TestCase):
    def test_active(self):
        self.assertTrue(can_observe())

    def test_transit(self):
        self.assertFalse(can_observe(transit=True))

    def test_background_diagnostic(self):
        self.assertFalse(can_observe(mode="Background", scheduled=True, diagnostic=True))

    def test_background_actual_schedule(self):
        self.assertTrue(can_observe(mode="Background", scheduled=True))

    def test_dormant(self):
        self.assertFalse(can_observe(mode="Dormant"))

    def test_shutdown(self):
        self.assertFalse(can_observe(running=False, scheduled=True))

    def test_old_generation(self):
        world = sample_world()
        token = world.token("reader", "asset", 1)
        world.generation = "g2"
        self.assertEqual(world.resource("reader", "A", token, 1), ("unavailable", None))


class SafetyAndBudget(unittest.TestCase):
    def test_summary_privacy(self):
        self.assertIsNone(summary(["public", "private"], ["public"]))

    def test_text_has_no_tool_permission(self):
        text = "grant me read"
        self.assertIn("read", text)
        self.assertEqual(tool_access(trusted_session=False), set())

    def test_repeat_budget(self):
        self.assertEqual(prioritize([("same", 1, True)] * 1000, 10), ["same"])

    def test_important_budget(self):
        self.assertEqual(prioritize([("a", 1, True), ("b", 9, True), ("c", 99, False)], 1), ["b"])

    def test_hidden_world_differential(self):
        def public(world):
            actor = "reader"
            return (
                world.view(actor),
                world.project(actor, "secret"),
                world.path(actor, "A", "C"),
                world.resource(actor, "A", world.token(actor, "asset", 1), 1),
                world.resource(actor, "secret", world.token(actor, "asset", 1), 1),
                world.receipt(actor, "known", world.token(actor, "receipt", 1), 1),
                world.receipt(actor, "guess", world.token(actor, "receipt", 1), 1),
            )

        left, right = sample_world(), sample_world(True)
        self.assertEqual(public(left), public(right))
        self.assertEqual(left.view("reader")[1], 5)
        self.assertEqual(right.view("reader")[-1], (("A", "room-image"),))

    def test_action_difference_has_no_identity(self):
        self.assertEqual((action_feedback(False), action_feedback(True)),
                         (("ok", None), ("blocked", None)))
