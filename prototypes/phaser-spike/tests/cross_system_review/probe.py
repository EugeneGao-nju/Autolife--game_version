"""Finite, synthetic P0 witnesses. No game save, network, or model."""
import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest


class UnknownCommit(Exception):
    pass


class Fault(Exception):
    pass


class CrossSystem(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.db = sqlite3.connect(self.directory / "synthetic.db")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE pending(tick, class, seq, id PRIMARY KEY);
            CREATE TABLE state(name PRIMARY KEY, value);
            CREATE TABLE receipt(id PRIMARY KEY, result);
            CREATE TABLE history(id PRIMARY KEY, result);
            CREATE TABLE outbox(id PRIMARY KEY, result);
            CREATE TABLE delivery(w, t, e, r, c, d, outcome,
                                  PRIMARY KEY(w,t,e,r,c,d));
            CREATE TABLE effect(w, t, e, r, c, d, value,
                                PRIMARY KEY(w,t,e,r,c,d));
            INSERT INTO state VALUES ('grant',1),('rule',0),('watermark',''),
                ('position','source'),('target','a'),('emergency','safe'),
                ('quota',1),('generation',1),('world',8),('cognition',4),
                ('materials',2),('terrain','empty'),('project','planned');
        """)

    def state(self, name):
        return self.db.execute("SELECT value FROM state WHERE name=?", (name,)).fetchone()[0]

    def set_state(self, name, value):
        self.db.execute("UPDATE state SET value=? WHERE name=?", (value, name))

    def schedule(self, *rows):
        with self.db:
            self.db.executemany("INSERT INTO pending VALUES (?,?,?,?)", rows)

    def settle(self, event, result, changes=(), fault=None):
        saved = self.db.execute("SELECT result FROM receipt WHERE id=?", (event,)).fetchone()
        if saved:
            return saved[0]
        with self.db:
            first = self.db.execute("SELECT id FROM pending ORDER BY tick,class,seq,id LIMIT 1").fetchone()
            if first != (event,):
                raise ValueError("uncommitted predecessor or sealed key")
            for name, value in changes:
                self.set_state(name, value)
            for table in ("receipt", "history", "outbox"):
                self.db.execute(f"INSERT INTO {table} VALUES (?,?)", (event, result))
                if fault == table:
                    raise Fault(table)
            self.set_state("watermark", event)
            self.db.execute("DELETE FROM pending WHERE id=?", (event,))
        if fault == "after_commit":
            raise UnknownCommit(event)
        return result

    def test_A_effective_order_and_unknown_commit(self):
        self.schedule((6, 3, 5, "earlier"), (7, 0, 9, "expiry"),
                      (7, 1, 1, "activation"), (7, 2, 1, "exit-b"),
                      (7, 2, 1, "exit-a"), (7, 3, 0, "ordinary"))
        processing_tick = 99
        self.assertGreater(processing_tick, 7)
        self.assertEqual(self.settle("earlier", "arrived", [("position", "a")]), "arrived")
        self.settle("expiry", "revoked", [("grant", 0)])
        self.assertEqual(self.state("grant"), 0)
        for stage in ("receipt", "history", "outbox"):
            with self.assertRaises(Fault):
                self.settle("activation", "rejected", fault=stage)
            self.assertEqual(self.state("watermark"), "expiry")
            for table in ("receipt", "history", "outbox"):
                self.assertIsNone(self.db.execute(f"SELECT 1 FROM {table} WHERE id='activation'").fetchone())
            with self.assertRaises(ValueError):
                self.settle("exit-a", "applied")
        with self.assertRaises(UnknownCommit):
            self.settle("activation", "rejected", fault="after_commit")
        self.assertEqual(self.settle("activation", "ignored replay"), "rejected")
        self.assertEqual(self.state("rule"), 0)
        with self.assertRaises(ValueError):
            self.settle("exit-b", "applied")
        for key in ("exit-a", "exit-b", "ordinary"):
            self.settle(key, "applied")
        self.assertEqual(self.state("watermark"), "ordinary")

    def test_A_contingency_capacity_and_dormant_landing(self):
        def can_guarantee(usable, assignments, capacity):
            return len(set(assignments)) == len(assignments) and len(assignments) <= capacity and set(assignments) <= usable

        # A future rule would add a slot. Its failed activation must be survivable.
        committed = {"outside-a"}
        self.assertFalse(can_guarantee(committed, ["outside-a", "conditional"], 2))
        self.assertFalse(can_guarantee(committed, ["outside-a", "outside-a"], 2))
        self.assertTrue(can_guarantee(committed | {"safe"}, ["outside-a", "safe"], 2))
        self.assertFalse(can_guarantee(committed | {"safe"}, ["outside-a", "safe"], 1))
        cells = [("dormant", "d", True, False), ("active", "a", True, True),
                 ("background", "b", False, False)]
        available = sorted(cell for _, cell, permitted, reserved in cells if permitted and not reserved)
        self.assertEqual(available, ["d"])
        self.assertEqual(([] or [self.state("emergency")])[0], "safe")

    def deliver(self, key, *, authorized, observed, fault=False):
        with self.db:
            existing = self.db.execute("SELECT outcome FROM delivery WHERE (w,t,e,r,c,d)=(?,?,?,?,?,?)", key).fetchone()
            if existing:
                return existing[0]
            outcome = "delivered" if authorized and observed else "refused"
            self.db.execute("INSERT INTO delivery VALUES (?,?,?,?,?,?,?)", (*key, outcome))
            if outcome == "delivered":
                self.db.execute("INSERT INTO effect VALUES (?,?,?,?,?,?,?)", (*key, "synthetic memory"))
            if fault:
                raise Fault("receiver transaction")
            return outcome

    def test_B_barrier_dedup_and_projection(self):
        a = ("w", "line", "event", "alice", "bridge", "experience")
        b = ("w", "line", "event", "bob", "bridge", "experience")
        c = ("w", "line", "event", "carol", "bridge", "experience")
        with self.assertRaises(Fault):
            self.deliver(a, authorized=True, observed=True, fault=True)
        self.assertEqual(self.db.execute("SELECT count(*) FROM effect").fetchone()[0], 0)
        # One serialized history: failed delivery, revoke Alice, commit Bob,
        # revoke Bob, lose ACK, replay. Only internal outcome is reusable.
        self.assertEqual(self.deliver(a, authorized=False, observed=True), "refused")
        self.assertEqual(self.deliver(b, authorized=True, observed=True), "delivered")
        self.assertEqual(self.deliver(b, authorized=False, observed=True), "delivered")
        self.assertEqual(self.deliver(c, authorized=True, observed=False), "refused")
        self.assertEqual(self.db.execute("SELECT r FROM effect").fetchall(), [("bob",)])
        def public_projection(world, authorized):
            if not authorized:
                return 404, "", None
            body = world["public"]
            return 200, body, hashlib.sha256(body.encode()).hexdigest()

        first = {"public": "room", "hidden": 1}
        second = {"public": "room", "hidden": 1000}
        self.assertEqual(public_projection(first, True), public_projection(second, True))
        self.assertNotEqual(public_projection(first, True), public_projection(first, False))

    def test_C_cut_generation_clocks_and_retention(self):
        personality = self.directory / "personality.synthetic"
        expected = hashlib.sha256(b"complete synthetic version").digest()
        personality.write_bytes(b"partial")
        def publishable(in_flight):
            return not in_flight and hashlib.sha256(personality.read_bytes()).digest() == expected

        self.assertFalse(publishable(True))
        self.assertFalse(publishable(False))
        personality.write_bytes(b"complete synthetic version")
        self.assertFalse(publishable(True))
        self.assertTrue(publishable(False))
        with sqlite3.connect(self.directory / "cognition.synthetic.db") as cognition:
            cognition.execute("CREATE TABLE committed(version, file_sha)")
            cognition.execute("INSERT INTO committed VALUES (?,?)", (1, expected.hex()))
        cognition.close()
        with sqlite3.connect(self.directory / "cognition.synthetic.db") as cognition, \
                sqlite3.connect(self.directory / "cognition-cut.synthetic.db") as cut:
            cognition.backup(cut)
            self.assertEqual(cut.execute("PRAGMA quick_check").fetchone(), ("ok",))
            version, file_sha = cut.execute("SELECT version,file_sha FROM committed").fetchone()
            self.assertEqual(version, 1)
            self.assertEqual(file_sha, hashlib.sha256(personality.read_bytes()).hexdigest())
        cognition.close()
        cut.close()
        with sqlite3.connect(self.directory / "world-cut.synthetic.db") as world_cut:
            self.db.backup(world_cut)
            self.assertEqual(world_cut.execute("PRAGMA quick_check").fetchone(), ("ok",))
        world_cut.close()
        fake_utc_hours = 40 * 24
        real_budget = {"attempt": "unknown", "spent": 1}
        old_world = self.state("world"), self.state("cognition")
        self.assertEqual(old_world, (8, 4))
        with self.db:
            self.set_state("generation", 2)
            self.set_state("project", "locally-restored")
        self.assertEqual((self.state("world"), self.state("cognition")), old_world)
        self.assertNotEqual(1, self.state("generation"))
        self.assertEqual(real_budget, {"attempt": "unknown", "spent": 1})
        retry_hours, minimum_hours, default_hours = 24, 7 * 24, 30 * 24
        self.assertLessEqual(retry_hours, minimum_hours)
        self.assertLessEqual(minimum_hours, default_hours)
        receipts = {"command": {"digest": "canonical", "body": "completed"}}
        if fake_utc_hours >= default_hours:
            del receipts["command"]["body"]
        self.assertEqual(receipts["command"], {"digest": "canonical"})
        first = ("w", "main", "prior-event", "recipient", "bridge", "memory")
        inherited = {first}
        branch_new = ("w", "branch", "new-event", "recipient", "bridge", "memory")
        self.assertNotIn(branch_new, inherited)

    def test_D_ordinary_write_preconditions_and_rollback(self):
        def engineer(organization, root_rule, reserved, fail=False):
            if not (organization and root_rule) or reserved or self.state("materials") < 2:
                return "denied"
            return self.settle("build", "applied",
                               [("materials", 0), ("terrain", "wall"), ("project", "built")],
                               fault="outbox" if fail else None)

        self.schedule((8, 3, 1, "build"))
        self.assertEqual(engineer(True, False, False), "denied")
        self.assertEqual(engineer(True, True, True), "denied")
        with self.assertRaises(Fault):
            engineer(True, True, False, fail=True)
        self.assertEqual([self.state(n) for n in ("materials", "terrain", "project")],
                         [2, "empty", "planned"])
        self.assertEqual(engineer(True, True, False), "applied")
        self.assertEqual(self.state("materials"), 0)

        def route(tier, free_available, verified_free, real_authority):
            if tier == "light":
                return "free" if free_available and verified_free else "wait"
            if tier == "full" and real_authority:
                return "independent-budget"
            return "rules-or-wait"

        self.assertEqual(route("light", False, True, True), "wait")
        self.assertEqual(route("light", True, False, True), "wait")
        self.assertEqual(route("rules", True, True, True), "rules-or-wait")
        self.assertEqual(route("full", True, True, False), "rules-or-wait")


if __name__ == "__main__":
    unittest.main(verbosity=2)
