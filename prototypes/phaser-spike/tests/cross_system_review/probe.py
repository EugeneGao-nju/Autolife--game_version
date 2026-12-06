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
            CREATE TABLE pending(tick, class, suborder, seq, id PRIMARY KEY);
            CREATE TABLE order_format(version);
            INSERT INTO order_format VALUES (2);
            CREATE TABLE state(name PRIMARY KEY, value);
            CREATE TABLE receipt(id PRIMARY KEY, command_id UNIQUE, result);
            CREATE TABLE history(id PRIMARY KEY, result);
            CREATE TABLE outbox(id PRIMARY KEY, result);
            CREATE TABLE delivery(w, t, e, r, c, d, outcome,
                                  PRIMARY KEY(w,t,e,r,c,d));
            CREATE TABLE effect(w, t, e, r, c, d, value,
                                PRIMARY KEY(w,t,e,r,c,d));
            INSERT INTO state VALUES ('grant',1),('rule',0),('watermark',''),
                ('watermark_v2',''),('position','source'),('target','a'),('emergency','safe'),
                ('quota',1),('sealed',0),('generation',1),('world',8),('cognition',4),
                ('materials',2),('terrain','empty'),('project','planned');
        """)

    def state(self, name):
        return self.db.execute("SELECT value FROM state WHERE name=?", (name,)).fetchone()[0]

    def set_state(self, name, value):
        self.db.execute("UPDATE state SET value=? WHERE name=?", (value, name))

    def schedule(self, *rows):
        if self.db.execute("SELECT version FROM order_format").fetchone() != (2,):
            raise ValueError("unverified order version")
        classification = {
            "expiry": (10, 0), "activation": (10, 1),
            "earlier": (20, 0), "exit-a": (20, 0), "exit-b": (20, 0),
            "ordinary": (30, 0),
        }
        with self.db:
            for tick, seq, event in rows:
                if tick <= self.state("sealed"):
                    raise ValueError("sealed tick")
                self.db.execute("INSERT INTO pending VALUES (?,?,?,?,?)",
                                (tick, *classification[event], seq, event))

    def settle(self, event, result, changes=(), fault=None, command_id=None):
        command_id = command_id or f"command-{event}"
        saved = self.db.execute("SELECT command_id,result FROM receipt WHERE id=?", (event,)).fetchone()
        if saved:
            if command_id != saved[0]:
                raise ValueError("wrong original command ID")
            return saved[1]
        with self.db:
            first = self.db.execute("SELECT * FROM pending ORDER BY tick,class,suborder,seq,id LIMIT 1").fetchone()
            if first is None or first[-1] != event:
                raise ValueError("uncommitted predecessor or sealed key")
            for name, value in changes:
                self.set_state(name, value)
            for table in ("receipt", "history", "outbox"):
                values = (event, command_id, result) if table == "receipt" else (event, result)
                placeholders = ",".join("?" for _ in values)
                self.db.execute(f"INSERT INTO {table} VALUES ({placeholders})", values)
                if fault == table:
                    raise Fault(table)
            self.set_state("watermark", event)
            self.set_state("watermark_v2", repr(first))
            self.db.execute("DELETE FROM pending WHERE id=?", (event,))
            if not self.db.execute("SELECT 1 FROM pending WHERE tick=?", (first[0],)).fetchone():
                self.set_state("sealed", first[0])
        if fault == "after_commit":
            raise UnknownCommit(event)
        return result

    def test_A_effective_order_and_unknown_commit(self):
        self.schedule((6, 5, "earlier"), (7, 9, "expiry"),
                      (7, 8, "activation"), (7, 1, "exit-b"),
                      (7, 1, "exit-a"), (7, 0, "ordinary"))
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

    def test_A1_both_acceptance_orders_and_legacy_refusal(self):
        for tick, expiry_seq, activation_seq in ((20, 8, 9), (21, 9, 8)):
            with self.subTest(expiry_seq=expiry_seq):
                with self.db:
                    self.set_state("grant", 1)
                    self.db.execute("DELETE FROM receipt")
                    self.db.execute("DELETE FROM history")
                    self.db.execute("DELETE FROM outbox")
                self.schedule((tick, activation_seq, "activation"), (tick, expiry_seq, "expiry"),
                              (tick, 1, "exit-a"))
                with self.assertRaises(ValueError):
                    self.settle("activation", "incorrect-activation")
                self.settle("expiry", "expired", [("grant", 0)])
                result = "rejected" if self.state("grant") == 0 else "activated"
                with self.assertRaises(UnknownCommit):
                    self.settle("activation", result, fault="after_commit", command_id="original-activation")
                with self.assertRaises(ValueError):
                    self.settle("activation", "wrong-command", command_id="new-activation")
                self.assertEqual(self.state("watermark_v2"), repr((tick, 10, 1, activation_seq, "activation")))
                self.assertEqual(self.settle("activation", "wrong-replay", command_id="original-activation"), "rejected")
                self.assertEqual(self.state("rule"), 0)
                self.settle("exit-a", "independent-fallback", [("position", "safe")])
                self.assertEqual(self.state("position"), "safe")
                with self.assertRaises(ValueError):
                    self.schedule((tick, 99, "ordinary"))
        with self.db:
            self.db.execute("UPDATE order_format SET version=1")
        with self.assertRaises(ValueError):
            self.schedule((22, 1, "ordinary"))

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

    def test_B1_takeover_at_actual_output_and_commit(self):
        path = self.directory / "synthetic.db"
        # Independent endpoint connections retain independently acquired tokens.
        old = sqlite3.connect(path)
        new = sqlite3.connect(path)
        self.addCleanup(old.close)
        self.addCleanup(new.close)
        self.db.executescript("""
            CREATE TABLE fence(scope PRIMARY KEY, generation, token);
            INSERT INTO fence VALUES ('room',1,1);
            CREATE TABLE grant_state(scope, recipient, purpose, allowed,
                                     PRIMARY KEY(scope,recipient,purpose));
            INSERT INTO grant_state VALUES ('room','alice','observe',1),('room','bob','observe',1);
            CREATE TABLE attempt(recipient, unit, status, PRIMARY KEY(recipient,unit));
            INSERT INTO attempt VALUES ('alice','stream-next','buffered'),
                ('alice','external','unknown'),('bob','memory','prepared');
            CREATE TABLE final_effect(w,t,e,r,c,d, PRIMARY KEY(w,t,e,r,c,d));
        """)

        def release(endpoint, generation, token, key, unit, fault=None):
            endpoint.execute("BEGIN IMMEDIATE")
            with endpoint:
                if endpoint.execute("SELECT generation,token FROM fence WHERE scope='room'").fetchone() != (generation, token):
                    return "stale"
                if endpoint.execute("SELECT 1 FROM final_effect WHERE (w,t,e,r,c,d)=(?,?,?,?,?,?)", key).fetchone():
                    return "proven-previous"
                recipient = key[3]
                status = endpoint.execute("SELECT status FROM attempt WHERE recipient=? AND unit=?",
                                          (recipient, unit)).fetchone()
                if status == ("unknown",):
                    return "unknown"
                allowed = endpoint.execute(
                    "SELECT allowed FROM grant_state WHERE scope='room' AND recipient=? AND purpose='observe'",
                    (recipient,)).fetchone()
                if allowed != (1,):
                    return "refused"
                endpoint.execute("INSERT INTO final_effect VALUES(?,?,?,?,?,?)", key)
                endpoint.execute("UPDATE attempt SET status='completed' WHERE recipient=? AND unit=?",
                                 (recipient, unit))
                if fault == "before":
                    raise Fault("before commit")
            if fault == "after":
                raise UnknownCommit("after commit")
            return "completed"

        alice = ("w", "line", "event", "alice", "bridge", "stream")
        bob = ("w", "line", "event", "bob", "bridge", "memory")
        external = ("w", "line", "event", "alice", "connector", "dispatch")
        with self.assertRaises(Fault):
            release(old, 1, 1, bob, "memory", fault="before")
        with new:
            new.execute("UPDATE fence SET token=2")
            new.execute("UPDATE grant_state SET allowed=0 WHERE recipient='alice'")
        self.assertEqual(release(old, 1, 1, alice, "stream-next"), "stale")
        self.assertEqual(release(old, 1, 1, bob, "memory"), "stale")
        self.assertEqual(release(new, 1, 2, alice, "stream-next"), "refused")
        self.assertEqual(release(new, 1, 2, external, "external"), "unknown")
        with self.assertRaises(UnknownCommit):
            release(new, 1, 2, bob, "memory", fault="after")
        with new:
            new.execute("UPDATE fence SET generation=2,token=3")
            new.execute("UPDATE grant_state SET allowed=0 WHERE recipient='bob'")
        self.assertEqual(release(new, 1, 2, bob, "memory"), "stale")
        self.assertEqual(release(old, 2, 3, bob, "memory"), "proven-previous")
        self.assertEqual(self.db.execute("SELECT r FROM final_effect").fetchall(), [("bob",)])
        # Internal proof survives while the current output endpoint denies a new read.
        self.assertEqual(self.db.execute("SELECT allowed FROM grant_state WHERE recipient='bob'").fetchone(), (0,))

    def test_C1_prepared_pointer_revocation_and_orphan_evidence(self):
        self.db.executescript("""
            CREATE TABLE persona(version, pointer, fence, allowed);
            INSERT INTO persona VALUES (1,1,1,1);
            CREATE TABLE source_obligation(key PRIMARY KEY);
            INSERT INTO source_obligation VALUES ('k');
            CREATE TABLE persona_inbox(key PRIMARY KEY);
            CREATE TABLE persona_effect(key PRIMARY KEY);
            CREATE TABLE completion(key PRIMARY KEY, version, digest);
        """)
        parts = ("identity", "history")
        for version in (1, 2):
            for part in parts:
                (self.directory / f"{version}-{part}").write_text(f"{version}/{part}")

        def digest(version):
            return tuple(hashlib.sha256((self.directory / f"{version}-{part}").read_bytes()).hexdigest()
                         for part in parts)

        old_hash, target_hash = digest(1), digest(2)

        def finish(token, fault=False):
            with self.db:
                version, pointer, active, allowed = self.db.execute("SELECT * FROM persona").fetchone()
                if active != token or not allowed or digest(1) != old_hash or digest(2) != target_hash:
                    return "closed"
                if (version, pointer) != (1, 2):
                    return "closed"
                if self.db.execute("SELECT key FROM source_obligation WHERE key='k'").fetchone() is None:
                    return "closed"
                self.db.execute("UPDATE persona SET version=2")
                self.db.execute("INSERT INTO persona_inbox VALUES ('k')")
                self.db.execute("INSERT INTO persona_effect VALUES ('k')")
                if fault:
                    raise Fault("before completion marker")
                self.db.execute("INSERT INTO completion VALUES ('k',2,?)", (repr(target_hash),))
            return "completed"

        def verified_cut():
            version, pointer, _, _ = self.db.execute("SELECT * FROM persona").fetchone()
            sources = set(self.db.execute("SELECT key FROM source_obligation"))
            inbox = set(self.db.execute("SELECT key FROM persona_inbox"))
            effects = set(self.db.execute("SELECT key FROM persona_effect"))
            completed = set(self.db.execute("SELECT key FROM completion"))
            if not (inbox == effects == completed <= sources) or version != pointer:
                return False
            if version == 1:
                return not completed and digest(1) == old_hash
            marker = self.db.execute("SELECT version,digest FROM completion WHERE key='k'").fetchone()
            return marker == (version, repr(digest(version))) and digest(version) == target_hash

        with self.db:
            self.db.execute("UPDATE persona SET pointer=2")
        self.assertFalse(verified_cut())
        with self.assertRaises(Fault):
            finish(1, fault=True)
        self.assertEqual(self.db.execute("SELECT * FROM persona_inbox").fetchall(), [])
        with self.db:
            self.db.execute("UPDATE persona SET fence=2,allowed=0")
        self.assertEqual(finish(1), "closed")
        self.assertEqual(finish(2), "closed")
        self.assertEqual(digest(1), old_hash)
        with self.db:
            self.db.execute("UPDATE persona SET pointer=1")
            self.db.execute("INSERT INTO persona_inbox VALUES ('orphan')")
        self.assertFalse(verified_cut())
        with self.db:
            self.db.execute("DELETE FROM persona_inbox WHERE key='orphan'")
        self.assertTrue(verified_cut())
        # Separate authorized retry after reconciliation, then lose the ACK and revoke.
        with self.db:
            self.db.execute("UPDATE persona SET pointer=2,allowed=1")
        self.assertEqual(finish(2), "completed")
        with self.db:
            self.db.execute("UPDATE persona SET fence=3,allowed=0")
        self.assertTrue(verified_cut())
        self.assertEqual(finish(3), "closed")
        self.assertEqual(self.db.execute("SELECT key FROM completion").fetchall(), [("k",)])
        (self.directory / "2-history").write_text("third state")
        self.assertFalse(verified_cut())

    def test_D_ordinary_write_preconditions_and_rollback(self):
        def engineer(organization, root_rule, reserved, fail=False):
            if not (organization and root_rule) or reserved or self.state("materials") < 2:
                return "denied"
            return self.settle("ordinary", "applied",
                               [("materials", 0), ("terrain", "wall"), ("project", "built")],
                               fault="outbox" if fail else None)

        self.schedule((8, 1, "ordinary"))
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
