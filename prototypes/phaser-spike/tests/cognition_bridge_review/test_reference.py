"""Offline semantic probes. All inputs are synthetic and adapters are local."""
import hashlib
import os
from pathlib import Path
import socket
import sqlite3
import tempfile
import unittest
from unittest.mock import patch


PHASES = ("ORIENT", "PLAN", "BROWSE", "APPRAISE", "CONSOLIDATE", "WRITE", "SLEEP")
KEY = ("world", "line", "event", "reader-a", "cognition", "received")
DENIED = ("unavailable", None)


class Crash(Exception):
    pass


class Reference:
    def __init__(self):
        self.body_action = None
        self.result = {}
        self.material = {}
        self.facts = set()
        self.books = {}
        self.capacity = 1
        self.context = {"awake": [], "reflect": []}
        self.identity = "original"
        self.grants = set()
        self.world_tick = 0
        self.core_tick = 0
        self.calls = []
        self.running = True

    def observe(self, script):
        for phase in script:
            self.context["reflect" if phase == "REFLECT" else "awake"].append(phase)

    def acquire(self, material, version, origin):
        if origin == "acquired":
            self.material[material] = version

    def evaluate_material(self, material, approved):
        if material in self.material and approved:
            self.facts.add(("evaluated", material))

    def remember(self, material, committed):
        if ("evaluated", material) in self.facts and committed:
            self.facts.add(("remembered", material))

    def project(self, material, copy=None, permit=True):
        if not permit or material not in self.material:
            return "denied"
        key = (material, copy)
        if key in self.books and self.books[key] is None:
            return "deleted"
        if key not in self.books and sum(v is not None for v in self.books.values()) >= self.capacity:
            return "pending"
        self.books[key] = self.material[material]
        return "applied"

    def propose(self, command, actor, principal, kind):
        if actor != principal or (principal, kind) not in self.grants or kind not in {"read", "walk"}:
            return "denied"
        if self.body_action is not None:
            return "busy"
        self.body_action = command
        return "accepted"

    def settle(self, command, outcome, authority):
        if authority and command == self.body_action:
            self.result[command] = outcome
            self.body_action = None

    def major(self, evidence, safe, budget, editor, proposed):
        if not evidence:
            return "denied"
        if not safe or not budget:
            return "pending"
        if proposed is None:
            return "no-change"
        if not editor:
            return "refused"
        self.identity = proposed
        return "rewritten"

    def advance(self, elapsed, rate):
        if self.running:
            for _ in range(elapsed):
                self.world_tick += rate
                self.core_tick += 1
                if self.core_tick % 3 == 0:
                    self.calls.append(("scripted-model", self.core_tick))


def absence(observation, authorized):
    if not authorized:
        return "unknown"
    return {
        "none": "unknown", "obstruction": "occluded", "blocked": "unreachable",
        "visible-empty": "empty", "seen-elsewhere": "moved", "verified-deletion": "destroyed",
    }[observation]


def provenance(domain, acquisition):
    if acquisition not in {"external", "observed", "told", "inferred", "derived"}:
        raise ValueError(acquisition)
    return domain, acquisition


def real_evidence(source):
    return source == ("real", "external")


class ReadSurface:
    def __init__(self, secret):
        self.content = {"public": "sample", "private": secret, "derived": "summary", "diary": "entry"}
        self.sources = {"derived": {"private"}, "diary": {"diary"}}
        self.grants = {"public"}
        self.cache = {}

    def read(self, ref, route):
        allowed = {ref} | self.sources.get(ref, set())
        if ref not in self.content or not allowed <= self.grants:
            return DENIED
        value = self.cache.setdefault(ref, self.content[ref]) if route == "cache" else self.content[ref]
        digest = hashlib.sha256(value.encode()).hexdigest()
        return {
            "resource": ("ok", value), "cache": ("ok", value), "version": ("ok", digest),
            "cursor": ("ok", digest[:12]), "receipt": ("ok", ref),
            "subscription": ("ok", ref), "error": ("ok", None),
        }[route]


class Delivery:
    def __init__(self, path):
        self.path = path
        self.world = self.connect("world")
        self.core = self.connect("core")
        self.columns = "world, line, event, recipient, consumer, domain"
        keyed = ", ".join(f"{name} TEXT NOT NULL" for name in self.columns.split(", "))
        for conn, table, extra in (
            (self.world, "outbox", "payload TEXT NOT NULL, ack INTEGER DEFAULT 0"),
            (self.core, "inbox", "payload TEXT NOT NULL"),
            (self.core, "effect", "value TEXT NOT NULL"),
        ):
            conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({keyed}, {extra}, PRIMARY KEY ({self.columns}))")
        self.world.execute("CREATE TABLE IF NOT EXISTS events (world, line, event, PRIMARY KEY (world,line,event))")
        self.where = " AND ".join(f"{name}=?" for name in self.columns.split(", "))

    def connect(self, name):
        return sqlite3.connect(self.path / f"{name}.db")

    def close(self):
        self.world.close()
        self.core.close()

    def register(self, key, payload):
        with self.world:
            self.world.execute("INSERT OR IGNORE INTO events VALUES (?,?,?)", key[:3])
            previous = self.world.execute(f"SELECT payload FROM outbox WHERE {self.where}", key).fetchone()
            if previous is not None and previous != (payload,):
                raise ValueError("conflicting payload")
            self.world.execute("INSERT OR IGNORE INTO outbox VALUES (?,?,?,?,?,?,?,0)", (*key, payload))

    def receive(self, key, payload, authorized, *, generation=2, line="line", fault=None):
        if generation != 2 or key[1] != line or not authorized:
            return "denied"
        if self.world.execute(f"SELECT payload FROM outbox WHERE {self.where}", key).fetchone() != (payload,):
            raise ValueError("unregistered or conflicting payload")
        with self.core:
            started = self.core.execute("INSERT OR IGNORE INTO inbox VALUES (?,?,?,?,?,?,?)", (*key, payload))
            if started.rowcount:
                self.core.execute("INSERT INTO effect VALUES (?,?,?,?,?,?,?)", (*key, payload))
            elif self.core.execute(f"SELECT payload FROM inbox WHERE {self.where}", key).fetchone() != (payload,):
                raise ValueError("conflicting inbox payload")
            if fault == "before-commit":
                raise Crash(fault)
        if fault == "after-commit":
            raise Crash(fault)
        with self.world:
            self.world.execute(f"UPDATE outbox SET ack=1 WHERE {self.where}", key)
        return "ack"

    def state(self):
        return (
            self.core.execute("SELECT COUNT(*) FROM inbox").fetchone()[0],
            self.core.execute("SELECT COUNT(*) FROM effect").fetchone()[0],
            self.world.execute("SELECT COALESCE(SUM(ack),0) FROM outbox").fetchone()[0],
        )


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Personality:
    def __init__(self, root):
        self.live = root / "synthetic-persona.txt"
        self.staged = root / "synthetic-stage.txt"
        self.conn = sqlite3.connect(root / "persona.db")
        self.conn.execute("CREATE TABLE IF NOT EXISTS intent (old, target, phase)")

    def prepare(self):
        self.staged.write_text("candidate", encoding="utf-8")
        with self.conn:
            self.conn.execute("INSERT INTO intent VALUES (?,?,'prepared')",
                              (file_hash(self.live), file_hash(self.staged)))

    def finish(self, fault=False):
        intent = self.conn.execute("SELECT old,target,phase FROM intent").fetchone()
        if intent is None:
            return "stop"
        old, target, phase = intent
        current = file_hash(self.live)
        if current == old and phase == "prepared" and self.staged.exists() and file_hash(self.staged) == target:
            os.replace(self.staged, self.live)
            if fault:
                raise Crash("after-replace")
        if file_hash(self.live) != target:
            return "stop"
        with self.conn:
            self.conn.execute("UPDATE intent SET phase='committed'")
        return "committed"


def restore_local(state, scene, authorized):
    if not authorized:
        return False
    state["scene"] = scene
    state["events"].append(("local-restore", scene))
    return True


def block_network(*args, **kwargs):
    raise AssertionError("offline probe blocked network")


class CognitionBridge(unittest.TestCase):
    def setUp(self):
        for target in ("socket.socket", "socket.create_connection", "socket.getaddrinfo"):
            guard = patch(target, side_effect=block_network)
            guard.start()
            self.addCleanup(guard.stop)
        self.ref = Reference()

    def delivery(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return self.open_delivery(Path(directory.name))

    def open_delivery(self, path):
        delivery = Delivery(path)
        self.addCleanup(delivery.close)
        return delivery

    def test_AT_CB01(self):
        self.ref.observe(PHASES)
        self.assertEqual(self.ref.context["awake"], list(PHASES))
        early = Reference()
        early.observe(PHASES[:3])
        self.assertEqual(early.context["awake"], ["ORIENT", "PLAN", "BROWSE"])

    def test_AT_CB02(self):
        self.ref.acquire("paper", 1, "acquired")
        self.ref.grants.add(("a", "walk"))
        self.assertEqual(self.ref.propose("a1", "a", "a", "walk"), "accepted")
        self.ref.settle("a1", "failed", True)
        self.assertEqual(self.ref.result, {"a1": "failed"})
        self.assertEqual(self.ref.material, {"paper": 1})
        self.assertEqual(self.ref.facts, set())

    def test_AT_CB03(self):
        self.ref.acquire("paper", 1, "acquired")
        self.ref.remember("paper", True)
        self.ref.evaluate_material("paper", False)
        self.assertEqual(self.ref.facts, set())
        self.ref.evaluate_material("paper", True)
        self.ref.remember("paper", False)
        self.assertEqual(self.ref.facts, {("evaluated", "paper")})
        self.ref.remember("paper", True)
        self.assertIn(("remembered", "paper"), self.ref.facts)

    def test_AT_CB04(self):
        self.ref.observe(("PLAN", "REFLECT", "WRITE"))
        self.assertEqual(self.ref.context, {"awake": ["PLAN", "WRITE"], "reflect": ["REFLECT"]})

    def test_AT_CB05(self):
        for material, origin in (("paper", "acquired"), ("timeout", "failed")):
            self.ref.acquire(material, 1, origin)
        self.assertEqual(self.ref.project("paper"), "applied")
        self.assertEqual(self.ref.project("timeout"), "denied")
        self.assertEqual(self.ref.books, {("paper", None): 1})

    def test_AT_CB06(self):
        for version in (1, 1, 2):
            self.ref.acquire("paper", version, "acquired")
            self.assertEqual(self.ref.project("paper"), "applied")
        self.assertEqual(self.ref.books, {("paper", None): 2})

    def test_AT_CB07(self):
        self.ref.acquire("paper", 1, "acquired")
        self.assertEqual(self.ref.project("paper"), "applied")
        self.assertEqual(self.ref.project("paper", "copy"), "pending")
        self.ref.books[("paper", None)] = None  # synthetic authoritative deletion
        self.assertEqual(self.ref.project("paper"), "deleted")
        self.assertEqual(self.ref.material["paper"], 1)
        self.assertEqual(self.ref.project("paper", "copy", permit=False), "denied")
        self.assertEqual(self.ref.project("paper", "copy"), "applied")
        self.assertEqual(self.ref.project("paper", "copy"), "applied")
        self.assertEqual(self.ref.books, {("paper", None): None, ("paper", "copy"): 1})

    def test_AT_CB08(self):
        view = ReadSurface("sample-private")
        self.assertEqual(view.read("diary", "resource"), DENIED)
        view.grants.add("diary")
        self.assertEqual(view.read("diary", "resource"), ("ok", "entry"))

    def test_AT_CB09(self):
        self.ref.grants.update({("a", "walk"), ("a", "read")})
        self.assertEqual(self.ref.propose("w", "a", "a", "walk"), "accepted")
        self.assertEqual(self.ref.propose("r", "a", "a", "read"), "busy")
        self.ref.settle("other", "interrupted", True)
        self.assertEqual(self.ref.body_action, "w")
        self.ref.settle("w", "interrupted", True)
        self.assertEqual(self.ref.result["w"], "interrupted")
        self.assertEqual(self.ref.propose("r", "a", "a", "read"), "accepted")

    def test_AT_CB10(self):
        self.ref.grants.add(("a", "walk"))
        self.assertEqual(self.ref.propose("w", "a", "b", "walk"), "denied")
        self.assertIsNone(self.ref.body_action)
        self.assertEqual(self.ref.propose("w", "a", "a", "walk"), "accepted")

    def test_AT_CB11(self):
        self.ref.grants.add(("a", "walk"))
        self.ref.propose("w", "a", "a", "walk")
        self.ref.settle("w", "succeeded", False)
        self.assertEqual(self.ref.result, {})
        self.ref.settle("w", "succeeded", True)
        self.ref.settle("w", "failed", False)
        self.assertEqual(self.ref.result, {"w": "succeeded"})

    def test_AT_CB12(self):
        cases = {"none": "unknown", "obstruction": "occluded", "blocked": "unreachable",
                 "visible-empty": "empty", "seen-elsewhere": "moved", "verified-deletion": "destroyed"}
        for observation, expected in cases.items():
            with self.subTest(observation=observation):
                self.assertEqual(absence(observation, True), expected)
                self.assertEqual(absence(observation, False), "unknown")

    def test_AT_CB13(self):
        for domain, method in (("real", "external"), ("virtual", "observed"),
                               ("virtual", "told"), ("cognitive", "inferred")):
            self.assertEqual(provenance(domain, method), (domain, method))
        with self.assertRaises(ValueError):
            provenance("virtual", "admin-claim")

    def test_AT_CB14(self):
        self.assertTrue(real_evidence(provenance("real", "external")))
        self.assertFalse(real_evidence(provenance("virtual", "observed")))
        self.assertFalse(real_evidence(provenance("real", "inferred")))

    def test_AT_CB15(self):
        self.assertEqual(self.ref.major(True, True, True, True, None), "no-change")
        self.assertEqual(self.ref.major(False, True, True, True, "change"), "denied")
        self.assertEqual(self.ref.identity, "original")

    def test_AT_CB16(self):
        self.assertEqual(self.ref.major(True, False, True, True, "change"), "pending")
        self.assertEqual(self.ref.major(True, True, False, True, "change"), "pending")
        self.assertEqual(self.ref.major(True, True, True, False, "change"), "refused")
        self.assertEqual(self.ref.identity, "original")
        self.assertEqual(self.ref.major(True, True, True, True, "change"), "rewritten")
        self.assertEqual(self.ref.identity, "change")

    def test_AT_CB17(self):
        delivery = self.delivery()
        for key in (KEY, (*KEY[:3], "reader-b", *KEY[4:]), (*KEY[:5], "remembered"),
                    (*KEY[:4], "another-consumer", KEY[5]), ("another-world", *KEY[1:])):
            delivery.register(key, "observation")
            self.assertEqual(delivery.receive(key, "observation", True), "ack")
        with self.assertRaises(ValueError):
            delivery.register(KEY, "different")
        with self.assertRaises(ValueError):
            delivery.receive(KEY, "different", True)
        self.assertEqual(delivery.state(), (5, 5, 5))

    def test_AT_CB18(self):
        delivery = self.delivery()
        delivery.register(KEY, "sample")
        with self.assertRaises(Crash):
            delivery.receive(KEY, "sample", True, fault="before-commit")
        reopened = self.open_delivery(delivery.path)
        self.assertEqual(reopened.state(), (0, 0, 0))
        with self.assertRaises(Crash):
            reopened.receive(KEY, "sample", True, fault="after-commit")
        recovered = self.open_delivery(delivery.path)
        self.assertEqual(recovered.state(), (1, 1, 0))
        self.assertEqual(recovered.receive(KEY, "sample", False), "denied")
        self.assertEqual(recovered.state(), (1, 1, 0))
        self.assertEqual(recovered.receive(KEY, "sample", True), "ack")
        self.assertEqual(recovered.receive(KEY, "sample", True), "ack")
        self.assertEqual(recovered.state(), (1, 1, 1))

    def test_AT_CB19(self):
        delivery = self.delivery()
        delivery.register(KEY, "sample")
        self.assertEqual(delivery.receive(KEY, "sample", True), "ack")
        self.assertEqual(delivery.receive(KEY, "sample", True, generation=1), "denied")
        self.assertEqual(delivery.receive(KEY, "sample", True, line="branch"), "denied")
        branch = (KEY[0], "branch", "new-event", *KEY[3:])
        delivery.register(branch, "branch sample")
        self.assertEqual(delivery.receive(branch, "branch sample", True, line="branch"), "ack")
        self.assertEqual(delivery.state(), (2, 2, 2))

    def test_AT_CB20(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            persona = Personality(root)
            try:
                persona.live.write_text("original", encoding="utf-8")
                self.assertEqual(persona.finish(), "stop")
                persona.prepare()
                with self.assertRaises(Crash):
                    persona.finish(fault=True)
            finally:
                persona.conn.close()
            reopened = Personality(root)
            try:
                self.assertEqual(reopened.conn.execute("SELECT phase FROM intent").fetchone(), ("prepared",))
                self.assertEqual(reopened.finish(), "committed")
                reopened.live.write_text("unexpected", encoding="utf-8")
                self.assertEqual(reopened.finish(), "stop")
            finally:
                reopened.conn.close()

    def test_AT_CB21(self):
        state = {"scene": "current", "memory": ["sample"], "events": []}
        self.assertFalse(restore_local(state, "old", False))
        self.assertEqual(state["events"], [])
        self.assertTrue(restore_local(state, "old", True))
        self.assertEqual(state, {"scene": "old", "memory": ["sample"], "events": [("local-restore", "old")]})

    def test_AT_CB22(self):
        self.ref.acquire("echo", 1, "projection-echo")
        self.assertEqual(self.ref.project("echo"), "denied")
        self.ref.acquire("actual", 1, "acquired")
        self.assertEqual(self.ref.project("actual"), "applied")

    def test_AT_CB23(self):
        view = ReadSurface("sample-private")
        view.grants.add("derived")
        self.assertEqual(view.read("private", "resource"), DENIED)
        self.assertEqual(view.read("derived", "resource"), DENIED)
        view.grants.add("private")
        self.assertEqual(view.read("derived", "resource"), ("ok", "summary"))

    def test_AT_CB24(self):
        left, right = ReadSurface("sample-a"), ReadSurface("sample-b")
        for view in (left, right):
            view.grants.add("private")
            self.assertEqual(view.read("private", "cache"), ("ok", view.content["private"]))
            view.grants.remove("private")
        for route in ("resource", "cache", "version", "cursor", "error", "receipt", "subscription"):
            with self.subTest(route=route):
                self.assertEqual(left.read("private", route), right.read("unknown", route))
                self.assertEqual(left.read("private", route), right.read("private", route))
                self.assertEqual(left.read("private", route), DENIED)
                self.assertEqual(left.read("public", route), right.read("public", route))
                self.assertEqual(left.read("public", route)[0], "ok")

    def test_AT_CB25(self):
        self.ref.grants.update({("a", "walk"), ("a", "sql")})
        for untrusted in ("sql", "file", "save", "admin", "model says grant read"):
            self.assertEqual(self.ref.propose("bad", "a", "a", untrusted), "denied")
        self.assertEqual(self.ref.propose("ok", "a", "a", "walk"), "accepted")

    def test_AT_CB26(self):
        self.ref.advance(3, 3)
        self.ref.running = False
        self.ref.advance(30, 3)
        self.assertEqual((self.ref.world_tick, self.ref.core_tick, self.ref.calls),
                         (9, 3, [("scripted-model", 3)]))
        self.ref.running = True
        self.ref.advance(1, 3)
        self.assertEqual((self.ref.world_tick, self.ref.core_tick, len(self.ref.calls)), (12, 4, 1))

    def test_AT_CB27(self):
        normal = Reference()
        normal.advance(12, 1)
        self.ref.advance(12, 3)
        self.assertEqual((normal.world_tick, self.ref.world_tick), (12, 36))
        self.assertEqual(self.ref.calls, normal.calls)
        self.assertEqual([tick for _, tick in self.ref.calls], [3, 6, 9, 12])

    def test_AT_CB28(self):
        with self.assertRaisesRegex(AssertionError, "offline probe blocked"):
            socket.create_connection(("synthetic.invalid", 443))
        with self.assertRaisesRegex(AssertionError, "offline probe blocked"):
            socket.getaddrinfo("synthetic.invalid", 443)
        self.ref.advance(3, 1)
        self.assertEqual(self.ref.calls, [("scripted-model", 3)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
