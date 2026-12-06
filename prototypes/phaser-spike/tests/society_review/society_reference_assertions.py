"""Offline P0 candidate probes. Never import from runtime or production code."""

import argparse
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest


@dataclass
class Clock:
    running: int = 0
    world: int = 0
    online: bool = True

    def advance(self, seconds, multiplier=1):
        if self.online:
            self.running += seconds
            self.world += seconds * multiplier


@dataclass
class Resident:
    identity: str = "resident"
    level: str = "A2"
    body: str = "active"
    mode: str = "rule"
    occupancy: str | None = "legal-cell"
    epoch: int = 0
    memory: tuple = ("earlier experience",)
    remaining: int = 9
    grants: frozenset = frozenset()

    def upgrade(self, level, *, allowed, creator_approved=False, budget=False):
        if not allowed or (self.level, level) not in {("A1", "A2"), ("A2", "A3")}:
            return False
        if level == "A3" and not (creator_approved and budget):
            return False
        self.level = level
        self.epoch += 1
        return True

    def archive(self):
        self.body, self.mode, self.occupancy = "frozen", "waiting", None
        self.epoch += 1

    def restore(self, legal_cell):
        if self.body != "frozen" or not legal_cell:
            return False
        self.body, self.mode, self.occupancy = "active", "rule", legal_cell
        self.epoch += 1
        return True


def create(level, *, allowed, legal_location, approved=False, budget=False):
    if level not in {"A1", "A2", "A3"} or not allowed or not legal_location:
        return None
    if level == "A3" and not (approved and budget):
        return None
    return Resident(level=level)


class PaidTrap:
    calls = 0

    def __call__(self):
        self.calls += 1
        raise AssertionError("Paid transport reached")


@dataclass
class FreeStub:
    response: object = field(default_factory=lambda: {"intent": "speak"})
    calls: int = 0

    def __call__(self):
        self.calls += 1
        return self.response


@dataclass
class Attempt:
    resident: str
    epoch: int
    generation: str
    chain: str
    trigger: str
    deadline: int
    terminal: str = "reserved"


class ModelGate:
    def __init__(self, clock, free=None, route="free", daily=100):
        self.clock = clock
        self.free = free
        self.paid = PaidTrap()
        self.route = route
        self.daily = daily
        self.generation = "g1"
        self.attempts = []
        self.last = {}

    def begin(self, resident, chain="chain", trigger="trigger", recursive=False):
        resident.mode = "rule" if self.clock.online and resident.body == "active" else "waiting"
        if resident.mode == "waiting" or resident.level != "A2":
            return None
        if self.route != "free" or self.free is None or recursive:
            return None
        if any(a.trigger == trigger or a.terminal == "reserved" for a in self.attempts):
            return None
        if sum(a.chain == chain for a in self.attempts) >= 2 or len(self.attempts) >= self.daily:
            return None
        own = [a for a in self.attempts if a.resident == resident.identity]
        now = self.clock.running
        if len(own) >= 24 or now - self.last.get(resident.identity, -120) < 120:
            return None
        attempt = Attempt(resident.identity, resident.epoch, self.generation, chain, trigger, now + 15)
        self.attempts.append(attempt)
        self.last[resident.identity] = now
        return attempt

    def finish(self, resident, attempt, response):
        if attempt.terminal != "reserved":
            return None
        current = (
            self.clock.online and resident.body == "active"
            and (resident.identity, resident.epoch) == (attempt.resident, attempt.epoch)
            and attempt.generation == self.generation and self.clock.running < attempt.deadline
        )
        if not current:
            attempt.terminal = "stale"
            return None
        if response == 429:
            attempt.terminal = "rate-limited"
            return None
        if not isinstance(response, dict) or set(response) != {"intent"} or response["intent"] != "speak":
            attempt.terminal = "invalid"
            return None
        attempt.terminal = "proposed"
        resident.mode = "light"
        return response["intent"]

    def run(self, resident, **trigger):
        attempt = self.begin(resident, **trigger)
        if attempt is None:
            return None
        return self.finish(resident, attempt, self.free())


def authenticate(principal_actor, requested_actor):
    return principal_actor is not None and principal_actor == requested_actor


def delegate(delegable, requested):
    return bool(requested) and requested <= delegable


def authorize(real_grants, action, *, hard=True, root=True, global_rule=True,
              local=True, social=True, violation_allowed=False):
    return (
        action in real_grants and hard and root and global_rule and local
        and (social or violation_allowed)
    )


@dataclass
class Guild:
    members: set = field(default_factory=set)
    active: bool = True

    def join(self, member):
        if not self.active or member in self.members:
            return False
        self.members.add(member)
        return True

    def dissolve(self, dependencies, resolved):
        if not dependencies <= resolved:
            return False
        self.members.clear()
        self.active = False
        return True


def executable_reference(reference):
    return isinstance(reference, str) and reference in {"meeting-hours-v1"}


@dataclass
class Ballot:
    voters: frozenset
    policy_revision: int = 1
    votes: dict = field(default_factory=dict)

    def vote(self, voter, yes):
        if voter not in self.voters or voter in self.votes:
            return False
        self.votes[voter] = yes
        return True

    def approved(self):
        return sum(self.votes.values()) * 2 > len(self.voters)

    def activate(self, current_revision, permitted):
        return self.approved() and current_revision == self.policy_revision and permitted


@dataclass
class ExitPolicy:
    exits: dict

    def change(self, proposed):
        # Minimal dependency oracle: proposed grants have already been checked
        # for individual path/time legality by the hypothetical SCENE provider.
        if proposed.keys() != self.exits.keys() or None in proposed.values():
            return False
        if len(set(proposed.values())) != len(proposed):
            return False
        self.exits = proposed.copy()
        return True


@dataclass(frozen=True)
class Evidence:
    event: str
    source: str
    kind: str


@dataclass
class Promise:
    state: str = "proposed"

    def accept(self, consents, parties):
        if self.state == "proposed" and parties and consents == parties:
            self.state = "accepted"
            return True
        return False

    def breach(self, evidence):
        if self.state == "accepted" and evidence.source == "world" and evidence.kind == "verified-breach":
            self.state = "breached"
            return True
        return False


@dataclass
class Relations:
    values: dict = field(default_factory=dict)
    seen: set = field(default_factory=set)

    def record(self, subject, target, evidence):
        pair = subject, target
        key = pair, evidence.event, evidence.kind
        if evidence.source != "world" or key in self.seen:
            return
        changes = {"exchange": (1, 0), "cooperation": (0, 2), "verified-breach": (0, -5)}
        if evidence.kind not in changes:
            return
        familiar, trust = self.values.get(pair, (0, 0))
        df, dt = changes[evidence.kind]
        self.values[pair] = max(0, min(100, familiar + df)), max(-100, min(100, trust + dt))
        self.seen.add(key)


@dataclass(frozen=True)
class Share:
    evidence: Evidence
    delivery: str


def share(evidence, can_read, can_redistribute):
    if not (can_read and can_redistribute):
        return None
    return Share(evidence, "reported")


def authorized_view(records, visible, requested, receipt_id="cmd"):
    projection = {key: records[key] for key in sorted(visible & records.keys())}
    encoded = json.dumps(projection, sort_keys=True)
    tag = hashlib.sha256(encoded.encode()).hexdigest()
    permitted = requested in projection
    return {
        "body": encoded, "etag": tag, "view_revision": tag,
        "cursor": sorted(projection)[-1:] or [],
        "resources": ["/fixture/" + key for key in projection],
        "preload": list(projection),
        "status": 200 if permitted else 404,
        "resource": projection.get(requested),
        "diagnostic": None if permitted else "unavailable",
        "receipt": (receipt_id, projection[requested]) if permitted else None,
    }


def receipt(generation, current_generation, receipts, key):
    if generation != current_generation:
        return "generation-conflict"
    return receipts.get(key)


class Settlement:
    TABLES = ("state", "events", "watermark", "receipts", "outbox", "dedup")

    def __init__(self, path):
        self.db = sqlite3.connect(path)
        with self.db:
            for table in self.TABLES:
                self.db.execute(f"CREATE TABLE IF NOT EXISTS {table} (seq INTEGER PRIMARY KEY)")
            self.db.execute("INSERT INTO watermark SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM watermark)")

    def read(self):
        return {table: [row[0] for row in self.db.execute(f"SELECT seq FROM {table} ORDER BY seq")]
                for table in self.TABLES}

    def commit(self, seq, fail_after=None):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("SELECT 1 FROM receipts WHERE seq = ?", (seq,)).fetchone():
                return "replayed"
            cursor = self.db.execute("SELECT seq FROM watermark").fetchone()[0]
            if seq != cursor + 1:
                return "blocked"
            for table in self.TABLES:
                if table == "watermark":
                    self.db.execute("UPDATE watermark SET seq = ?", (seq,))
                else:
                    self.db.execute(f"INSERT INTO {table} VALUES (?)", (seq,))
                if table == fail_after:
                    raise sqlite3.OperationalError("injected before commit")
        return "applied"


class DeliveryLedger:
    def __init__(self, db):
        self.db = db
        key = "world, line, event, recipient, kind, domain"
        for table in ("outbox", "inbox", "effect", "ack"):
            db.execute(f"CREATE TABLE {table} ({key}, PRIMARY KEY ({key}))")

    def enqueue(self, key):
        with self.db:
            self.db.execute("INSERT INTO outbox VALUES (?, ?, ?, ?, ?, ?)", key)

    def deliver(self, key, grants, *, lose_ack=False):
        where = "world=? AND line=? AND event=? AND recipient=? AND kind=? AND domain=?"
        if not self.db.execute(f"SELECT 1 FROM outbox WHERE {where}", key).fetchone():
            return "unknown"
        prior = self.db.execute(f"SELECT 1 FROM inbox WHERE {where}", key).fetchone()
        if not prior and key[3] not in grants:
            return "denied"
        with self.db:
            if not prior:
                self.db.execute("INSERT INTO inbox VALUES (?, ?, ?, ?, ?, ?)", key)
                self.db.execute("INSERT INTO effect VALUES (?, ?, ?, ?, ?, ?)", key)
        if not lose_ack:
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO ack VALUES (?, ?, ?, ?, ?, ?)", key)
        return "duplicate" if prior else "delivered"

    def rows(self, table):
        return set(self.db.execute(f"SELECT * FROM {table}"))


class Probes(unittest.TestCase):
    def check(self, actual, expected):
        self.assertEqual(actual, expected)
        self.actual = actual

    def tearDown(self):
        if hasattr(self, "actual"):
            print(f"SOC-{self._testMethodName[5:]} actual={self.actual!r}", flush=True)

    def test_T01(self):
        gate = ModelGate(Clock(), FreeStub())
        r = Resident(level="A1")
        self.check((gate.run(r), r.mode, gate.free.calls, gate.paid.calls), (None, "rule", 0, 0))

    def test_T02(self):
        gate = ModelGate(Clock())
        r = Resident()
        self.check((gate.run(r), r.identity, r.level, r.mode, len(gate.attempts), gate.paid.calls),
                   (None, "resident", "A2", "rule", 0, 0))

    def test_T03(self):
        gate = ModelGate(Clock(), FreeStub(429))
        r = Resident()
        first, retry = gate.run(r), gate.run(r)
        self.check((first, retry, gate.free.calls, gate.attempts[0].terminal, r.mode, gate.paid.calls),
                   (None, None, 1, "rate-limited", "rule", 0))

    def test_T04(self):
        gate = ModelGate(Clock(), FreeStub({"intent": "speak", "tool": "web"}))
        self.check((gate.run(Resident()), gate.free.calls, gate.attempts[0].terminal),
                   (None, 1, "invalid"))

    def test_T05(self):
        free = FreeStub()
        blocked = []
        for route in ("paid", "unknown-price"):
            gate = ModelGate(Clock(), free, route=route)
            blocked.append((gate.run(Resident()), len(gate.attempts), gate.paid.calls))
        self.check((blocked, free.calls), ([(None, 0, 0), (None, 0, 0)], 0))

    def test_T06(self):
        gate = ModelGate(Clock(), FreeStub())
        r = Resident()
        results = [gate.run(r, recursive=True)]
        for trigger in ("a", "b", "c"):
            results.append(gate.run(r, trigger=trigger))
            gate.clock.advance(120)
        self.check((results, gate.free.calls), ([None, "speak", "speak", None], 2))

    def test_T07(self):
        gate = ModelGate(Clock(), FreeStub())
        r = Resident()
        attempt = gate.begin(r)
        reply = gate.free()
        r.archive()
        frozen = gate.finish(r, attempt, reply)
        r.restore("new-legal-cell")
        replay = gate.finish(r, attempt, reply)
        second = gate.begin(r, trigger="second")
        self.assertIsNone(second)  # real-running cooldown survives freeze.
        self.check((frozen, replay, attempt.terminal, r.memory), (None, None, "stale", ("earlier experience",)))

    def test_T08(self):
        unapproved = create("A3", allowed=True, legal_location=True, budget=True)
        no_budget = create("A3", allowed=True, legal_location=True, approved=True)
        ordinary = create("A1", allowed=True, legal_location=True)
        self.check((unapproved, no_budget, ordinary.level), (None, None, "A1"))

    def test_T09(self):
        self.check((authenticate("a", "b"), authenticate(None, "b"), authenticate("b", "b")),
                   (False, False, True))

    def test_T10(self):
        self.check((delegate({"use"}, {"use", "manage"}), delegate({"use"}, {"use"})), (False, True))

    def test_T11(self):
        guild = Guild()
        self.check((guild.join("a"), guild.join("a"), sorted(guild.members)), (True, False, ["a"]))

    def test_T12(self):
        r = Resident()
        relations = Relations({("resident", "leader"): (100, 100)})
        self.check((relations.values[("resident", "leader")][1], authorize(r.grants, "manage")), (100, False))

    def test_T13(self):
        r = Resident(level="A1")
        self.check((r.upgrade("A2", allowed=True), r.identity, r.level, r.memory),
                   (True, "resident", "A2", ("earlier experience",)))

    def test_T14(self):
        r = Resident(level="A1", grants=frozenset({"use"}))
        upgraded = r.upgrade("A2", allowed=True)
        self.check((upgraded, sorted(r.grants), authorize(r.grants, "create")), (True, ["use"], False))

    def test_T15(self):
        guild = Guild({"a"})
        rejected = guild.dissolve({"asset", "promise"}, {"asset"})
        preserved = guild.active and guild.members == {"a"}
        settled = guild.dissolve({"asset", "promise"}, {"asset", "promise"})
        self.check((rejected, preserved, settled, guild.active, len(guild.members)), (False, True, True, False, 0))

    def test_T16(self):
        self.check((executable_reference("DROP TABLE records"), executable_reference({"code": "exec"}),
                    executable_reference("meeting-hours-v1")), (False, False, True))

    def test_T17(self):
        ballot = Ballot(frozenset({"a", "b"}))
        self.check((ballot.vote("a", True), ballot.vote("a", False), ballot.vote("c", True), ballot.votes),
                   (True, False, False, {"a": True}))

    def test_T18(self):
        ballot = Ballot(frozenset({"a", "b", "c", "d"}))
        ballot.vote("a", True)
        ballot.vote("b", True)
        abstention = ballot.approved()
        ballot.vote("c", False)
        ballot.vote("d", False)
        winning = Ballot(frozenset({"a", "b", "c"}), votes={"a": True, "b": True})
        self.check((abstention, ballot.approved(), winning.approved()), (False, False, True))

    def test_T19(self):
        ballot = Ballot(frozenset({"a"}))
        ballot.vote("a", True)
        self.check((ballot.approved(), ballot.activate(2, True), ballot.activate(1, False),
                    ballot.activate(1, True)), (True, False, False, True))

    def test_T20(self):
        access = {"visit"}
        blocked = [authorize(access, "visit", **{layer: False}) for layer in ("hard", "root", "global_rule", "local")]
        self.check((blocked, authorize(access, "visit", social=False),
                    authorize(access, "visit", social=False, violation_allowed=True),
                    authorize(access, "visit", hard=False, violation_allowed=True)),
                   ([False] * 4, False, True, False))

    def test_T21(self):
        policy = ExitPolicy({"a": "x", "b": "y"})
        dropped = policy.change({"a": "x"})
        collision = policy.change({"a": "z", "b": "z"})
        after_failure = policy.exits.copy()
        moved = policy.change({"a": "z", "b": "y"})
        self.check((dropped, collision, after_failure, moved, policy.exits),
                   (False, False, {"a": "x", "b": "y"}, True, {"a": "z", "b": "y"}))

    def test_T22(self):
        promise = Promise()
        fact = Evidence("e", "world", "verified-breach")
        early = promise.breach(fact)
        accepted = promise.accept({"a", "b"}, {"a", "b"})
        rumor = promise.breach(Evidence("r", "rumor", "verified-breach"))
        previous = promise.state
        confirmed = promise.breach(fact)
        self.check((early, accepted, rumor, previous, confirmed, promise.state),
                   (False, True, False, "accepted", True, "breached"))

    def test_T23(self):
        relations = Relations({("a", "b"): (100, 99)})
        exchange = Evidence("talk", "world", "exchange")
        cooperation = Evidence("work", "world", "cooperation")
        breach = Evidence("late", "world", "verified-breach")
        for event in (exchange, cooperation, breach, breach):
            relations.record("a", "b", event)
        self.check((relations.values[("a", "b")], len(relations.seen)), ((100, 95), 3))

    def test_T24(self):
        relations = Relations()
        relations.record("a", "b", Evidence("work", "world", "cooperation"))
        self.check(relations.values, {("a", "b"): (0, 2)})

    def test_T25(self):
        relations = Relations({("a", "0"): (10, 4)})
        observation = share(Evidence("disagreed", "statement", "difference"), True, True)
        relations.record("a", "0", observation.evidence)
        gate = ModelGate(Clock(), FreeStub({"intent": "speak", "persona": "forced view"}))
        intent = gate.run(Resident())
        self.check((relations.values[("a", "0")], observation.evidence.source,
                    intent, gate.attempts[0].terminal),
                   ((10, 4), "statement", None, "invalid"))

    def test_T26(self):
        counts, ticks = [], []
        for ratio in (1, 3):
            gate = ModelGate(Clock(), FreeStub())
            r = Resident()
            for step in (0, 60, 120):
                gate.run(r, chain=str(step), trigger=str(step))
                gate.clock.advance(60, multiplier=ratio)
            counts.append(gate.free.calls)
            ticks.append(gate.clock.world)
        self.check((counts, ticks), ([2, 2], [180, 540]))

    def test_T27(self):
        clock = Clock()
        gate = ModelGate(clock, FreeStub())
        clock.advance(10)
        clock.online = False
        clock.advance(3600, multiplier=3)
        r = Resident()
        self.check((clock.world, clock.running, gate.run(r), r.mode, gate.free.calls, len(gate.attempts)),
                   (10, 10, None, "waiting", 0, 0))

    def test_T28(self):
        resident = Resident()
        gate = ModelGate(Clock(), FreeStub())
        resident.archive()
        self.check((resident.body, resident.occupancy, resident.memory, resident.remaining,
                    gate.run(resident), gate.free.calls), ("frozen", None, ("earlier experience",), 9, None, 0))

    def test_T29(self):
        resident = Resident()
        resident.archive()
        bad = resident.restore(None)
        good = resident.restore("legal-restoration-cell")
        self.check((bad, good, resident.identity, resident.occupancy, resident.memory, resident.remaining),
                   (False, True, "resident", "legal-restoration-cell", ("earlier experience",), 9))

    def test_T30(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "settlement.sqlite"
            ledger = Settlement(path)
            before = ledger.read()
            rolled_back = []
            for table in ledger.TABLES:
                with self.assertRaisesRegex(sqlite3.OperationalError, "injected"):
                    ledger.commit(1, fail_after=table)
                self.assertEqual(ledger.read(), before)
                self.assertEqual(ledger.commit(2), "blocked")
                rolled_back.append(table)
            applied = ledger.commit(1)
            ledger.db.close()
            reopened = Settlement(path)
            replayed = reopened.commit(1)
            after = reopened.read()
            reopened.db.close()
        self.check((rolled_back, applied, replayed, after),
                   (list(Settlement.TABLES), "applied", "replayed", dict.fromkeys(Settlement.TABLES, [1])))

    def test_T31(self):
        gate = ModelGate(Clock(), FreeStub())
        r = Resident()
        attempt = gate.begin(r)
        reply = gate.free()
        gate.generation = "g2"
        self.check((receipt("g1", "g2", {"cmd": "applied"}, "cmd"),
                    receipt("g2", "g2", {"cmd": "applied"}, "cmd"),
                    gate.finish(r, attempt, reply), attempt.terminal),
                   ("generation-conflict", "applied", None, "stale"))

    def test_T32(self):
        with TemporaryDirectory() as folder:
            budget = sqlite3.connect(Path(folder) / "budget.sqlite")
            world = sqlite3.connect(Path(folder) / "world.sqlite")
            snapshot = sqlite3.connect(Path(folder) / "snapshot.sqlite")
            budget.execute("CREATE TABLE attempts (id TEXT PRIMARY KEY, status TEXT)")
            world.execute("CREATE TABLE state (generation TEXT)")
            with world:
                world.execute("INSERT INTO state VALUES ('g1')")
            world.backup(snapshot)
            with budget:
                budget.execute("INSERT INTO attempts VALUES ('req', 'uncertain')")
            with world:
                world.execute("UPDATE state SET generation='g2'")
            snapshot.backup(world)
            with world:
                world.execute("UPDATE state SET generation='g3'")
            actual = (world.execute("SELECT generation FROM state").fetchone()[0],
                      budget.execute("SELECT * FROM attempts").fetchall())
            for db in (world, snapshot, budget):
                db.close()
        self.check(actual, ("g3", [("req", "uncertain")]))

    def test_T33(self):
        material = Evidence("book", "reality-source", "document")
        delivered = share(material, True, True)
        self.check((share(material, False, True), share(material, True, False),
                    delivered.delivery, delivered.evidence.source, delivered.evidence.event),
                   (None, None, "reported", "reality-source", "book"))

    def test_T34(self):
        a = {"public": "hello", "hidden": "first"}
        b = {"public": "hello", "hidden": "second", "extra-hidden": "added"}
        self.assertEqual(authorized_view(a, {"public"}, "public"), authorized_view(b, {"public"}, "public"))
        self.assertEqual(authorized_view(a, {"public"}, "missing"), authorized_view(b, {"public"}, "hidden"))
        permitted = authorized_view(b, {"public", "hidden"}, "hidden")
        revoked = authorized_view(b, {"public"}, "hidden")
        self.check((permitted["status"], revoked["status"], revoked["receipt"], revoked["resources"]),
                   (200, 404, None, ["/fixture/public"]))

    def test_T35(self):
        db = sqlite3.connect(":memory:")
        ledger = DeliveryLedger(db)
        a = ("world", "line", "event", "a", "memory", "knowledge")
        b = ("world", "line", "event", "b", "memory", "knowledge")
        branch = ("world", "branch", "event", "a", "memory", "knowledge")
        for key in (a, b, branch):
            ledger.enqueue(key)
        results = [ledger.deliver(a, {"a", "b"}, lose_ack=True), ledger.deliver(a, {"a", "b"}),
                   ledger.deliver(b, {"a", "b"}), ledger.deliver(branch, {"a", "b"})]
        effects, acknowledgements = ledger.rows("effect"), ledger.rows("ack")
        db.close()
        self.check((results, sorted(effects), sorted(acknowledgements)),
                   (["delivered", "duplicate", "delivered", "delivered"], sorted([a, b, branch]),
                    sorted([a, b, branch])))

    def test_T36(self):
        db = sqlite3.connect(":memory:")
        ledger = DeliveryLedger(db)
        a = ("world", "line", "event", "a", "memory", "knowledge")
        b = ("world", "line", "event", "b", "memory", "knowledge")
        earlier = ("world", "line", "old-event", "a", "memory", "knowledge")
        for key in (a, b, earlier):
            ledger.enqueue(key)
        ledger.deliver(earlier, {"a", "b"})
        results = [ledger.deliver(a, {"b"}), ledger.deliver(b, {"b"})]
        effects, acknowledgements = ledger.rows("effect"), ledger.rows("ack")
        db.close()
        self.check((results, sorted(effects), sorted(acknowledgements)),
                   (["denied", "delivered"], sorted([b, earlier]), sorted([b, earlier])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*", help="Optional SOC-Txx or Txx IDs")
    options = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Probes)
    available = {case._testMethodName[5:]: case for case in suite}
    if options.ids:
        ids = [case.removeprefix("SOC-") for case in options.ids]
        unknown = set(ids) - available.keys()
        if unknown:
            parser.error(f"unknown probe IDs: {', '.join(sorted(unknown))}")
        suite = unittest.TestSuite(available[case] for case in ids)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
