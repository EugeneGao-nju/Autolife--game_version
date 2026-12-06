"""Offline v0.1.0-proposed reference checks, with synthetic fixtures only."""
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import re
import sqlite3
import tempfile
import unittest

TICK_NS = 100_000_000


@dataclass
class FakeClock:
    monotonic: int = 0
    utc: int = 0

    def advance(self, nanoseconds, utc_adjustment=0):
        self.monotonic += nanoseconds
        self.utc += nanoseconds + utc_adjustment


@dataclass
class Runtime:
    clock: FakeClock
    rate: Fraction
    credit: Fraction = Fraction()
    cognition: int = 0
    committed: int = 0
    running: bool = True

    def __post_init__(self):
        self.reanchor()

    def reanchor(self):
        self.anchor = self.clock.monotonic

    def sample(self):
        elapsed = self.clock.monotonic - self.anchor
        self.reanchor()
        if self.running and 0 <= elapsed <= 2_000_000_000:
            if int(self.credit) - self.committed < 50:
                self.credit += Fraction(elapsed, TICK_NS) * self.rate
            self.cognition += elapsed

    def set_rate(self, rate):
        self.sample()
        self.rate = rate

    @property
    def calls(self):
        return self.cognition // 1_000_000_000


DDL = """
CREATE TABLE queue(tick INT, priority INT, suborder INT, seq INT, id TEXT PRIMARY KEY, kind TEXT);
CREATE TABLE boundary(sealed INT, tick INT, priority INT, suborder INT, seq INT, id TEXT);
INSERT INTO boundary VALUES (0, 0, 0, 0, 0, '');
CREATE TABLE order_format(version INT);
INSERT INTO order_format VALUES (2);
CREATE TABLE portal(open INT);
INSERT INTO portal VALUES (1);
CREATE TABLE position(cell TEXT);
INSERT INTO position VALUES ('source');
CREATE TABLE occupation(cell TEXT PRIMARY KEY);
INSERT INTO occupation VALUES ('source');
CREATE TABLE lease(cell TEXT PRIMARY KEY);
INSERT INTO lease VALUES ('target'), ('escape');
CREATE TABLE quota(remaining INT);
INSERT INTO quota VALUES (1);
CREATE TABLE action(phase TEXT);
INSERT INTO action VALUES ('transit');
CREATE TABLE history(id TEXT PRIMARY KEY, outcome TEXT);
CREATE TABLE receipt(id TEXT PRIMARY KEY, outcome TEXT);
CREATE TABLE outbox(id TEXT PRIMARY KEY, outcome TEXT);
CREATE TABLE active_context(world TEXT, timeline TEXT, generation TEXT);
INSERT INTO active_context VALUES ('w','main','g1');
CREATE TABLE inbox(world TEXT,line TEXT,event TEXT,recipient TEXT,kind TEXT,domain TEXT,
                   PRIMARY KEY(world,line,event,recipient,kind,domain));
CREATE TABLE correction(recovery TEXT PRIMARY KEY, item TEXT, level INT);
"""


def admit(db, tick, sequence, event, kind):
    if db.execute("SELECT version FROM order_format").fetchone() != (2,):
        raise ValueError("unverified old or unknown order format")
    category, suborder = {
        "expiry": (10, 0), "ordinary_expiry": (10, 0), "activate": (10, 1),
        "arrive": (20, 0), "lock": (30, 0),
    }[kind]
    key = tick, category, suborder, sequence, event
    sealed, *watermark = db.execute("SELECT * FROM boundary").fetchone()
    if key[0] <= sealed or key <= tuple(watermark):
        raise ValueError("sealed or passed")
    with db:
        db.execute("INSERT INTO queue VALUES(?,?,?,?,?,?)", (*key, kind))


def settle(db, stop_after=None):
    row = db.execute("SELECT * FROM queue ORDER BY tick,priority,suborder,seq,id LIMIT 1").fetchone()
    if row is None:
        return None
    tick, priority, suborder, seq, event, kind = row

    def write(stage, statement, params=()):
        db.execute(statement, params)
        if stage == stop_after:
            raise OSError(stage)

    with db:
        outcome = kind
        if kind == "activate":
            outcome = ("activated" if db.execute("SELECT open FROM portal").fetchone()[0]
                       else "rejected-authorization-expired")
        if kind in {"expiry", "lock"}:
            write("portal", "UPDATE portal SET open=0")
        if (kind in {"expiry", "arrive", "ordinary_expiry"}
                and db.execute("SELECT phase FROM action").fetchone()[0] == "transit"):
            current_open = db.execute("SELECT open FROM portal").fetchone()[0]
            if kind == "arrive" and current_open:
                outcome, cell = "success", "target"
                write("quota", "UPDATE quota SET remaining=remaining-1")
            elif kind == "ordinary_expiry":
                outcome, cell = "cancelled", "source"
            else:
                outcome, cell = "ruptured", "escape"
            write("position", "UPDATE position SET cell=?", (cell,))
            write("occupation", "UPDATE occupation SET cell=?", (cell,))
            write("lease", "DELETE FROM lease")
            write("action", "UPDATE action SET phase=?", (outcome,))
        write("watermark", "UPDATE boundary SET tick=?,priority=?,suborder=?,seq=?,id=?",
              (tick, priority, suborder, seq, event))
        write("receipt", "INSERT INTO receipt VALUES (?,?)", (event, outcome))
        write("history", "INSERT INTO history VALUES (?,?)", (event, outcome))
        write("outbox", "INSERT INTO outbox VALUES (?,?)", (event, outcome))
        write("queue", "DELETE FROM queue WHERE id=?", (event,))
        if not db.execute("SELECT 1 FROM queue WHERE tick=?", (tick,)).fetchone():
            write("seal", "UPDATE boundary SET sealed=?", (tick,))
    return outcome


def replay(db, identity, event):
    if identity != db.execute("SELECT * FROM active_context").fetchone():
        raise ValueError("old context")
    return db.execute("SELECT outcome FROM receipt WHERE id=?", (event,)).fetchone()


def read_confirmed(db):
    sealed, tick, *_ = db.execute("SELECT * FROM boundary").fetchone()
    if tick > sealed:
        return "TIME_SETTLING"
    return db.execute("SELECT cell FROM position").fetchone()[0]


def replacement(lease, boundary, candidate):
    """Minimal witness for a replacement spanning the affected service boundary."""
    if lease[0] <= boundary < lease[1]:
        return lease
    if candidate and candidate[0] <= boundary < candidate[1]:
        return candidate
    raise ValueError("unprotected obligation")


def correct(db, recovery, item, downtime, approved, level):
    allowed = re.fullmatch(r"decor\.plant\.[a-z0-9_]+", item)
    if not approved or not allowed or downtime is None or downtime <= 0:
        return False
    capped_hours = min(downtime, 24)
    with db:
        change = db.execute("INSERT OR IGNORE INTO correction VALUES (?,?,?)",
                            (recovery, item, level + min(capped_hours, 1)))
    return change.rowcount == 1


class Probe(unittest.TestCase):
    def database(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        path = Path(sandbox.name) / "synthetic.sqlite"
        db = sqlite3.connect(path)
        self.addCleanup(db.close)
        db.executescript(DDL)
        return db, path

    def test_versioned_hard_boundary_order_both_acceptance_orders(self):
        for expiry_seq, activation_seq in ((8, 9), (9, 8)):
            db, path = self.database()
            admit(db, 20, activation_seq, "activate", "activate")
            admit(db, 20, 1, "arrival", "arrive")
            admit(db, 20, expiry_seq, "expiry", "expiry")
            self.assertEqual(settle(db), "ruptured")
            self.assertEqual(settle(db), "rejected-authorization-expired")
            with sqlite3.connect(path) as reopened:
                self.assertEqual(reopened.execute("SELECT priority,suborder,seq,id FROM boundary").fetchone(),
                                 (10, 1, activation_seq, "activate"))
                self.assertEqual(replay(reopened, ("w", "main", "g1"), "activate"),
                                 ("rejected-authorization-expired",))
            with self.assertRaises(ValueError):
                admit(db, 20, 99, "past", "expiry")
            self.assertEqual(settle(db), "arrive")
            self.assertEqual(read_confirmed(db), "escape")
        with db:
            db.execute("UPDATE order_format SET version=1")
        with self.assertRaises(ValueError):
            admit(db, 30, 99, "legacy", "expiry")

    def test_equal_cognition_at_rates_and_utc_jumps(self):
        totals = []
        for rate in (1, 3):
            fake = FakeClock()
            runtime = Runtime(fake, Fraction(rate))
            for jump in (10**15, -2 * 10**15, 0):
                fake.advance(1_000_000_000, jump)
                runtime.sample()
                runtime.committed = int(runtime.credit)
            totals.append((runtime.credit, runtime.cognition, runtime.calls))
        self.assertEqual(totals, [(30, 3_000_000_000, 3), (90, 3_000_000_000, 3)])

    def test_fraction_across_rate_and_pause_or_discontinuity(self):
        fake = FakeClock()
        runtime = Runtime(fake, Fraction(1, 3))
        fake.advance(TICK_NS)
        runtime.set_rate(Fraction(2, 3))
        fake.advance(TICK_NS)
        runtime.sample()
        self.assertEqual(runtime.credit, 1)
        runtime.running = False
        fake.advance(TICK_NS)
        runtime.sample()
        runtime.running = True
        fake.advance(3_000_000_000)
        runtime.sample()
        self.assertEqual((runtime.credit, runtime.cognition), (1, 2 * TICK_NS))
        fake.monotonic = 1  # new runtime session; no old anchor comparison
        runtime.reanchor()
        fake.advance(TICK_NS)
        runtime.sample()
        self.assertEqual(runtime.credit, Fraction(5, 3))

    def test_backpressure_discards_uncredited_elapsed(self):
        fake = FakeClock()
        runtime = Runtime(fake, Fraction(3))
        fake.advance(2_000_000_000)
        runtime.sample()
        self.assertEqual(runtime.credit, 60)
        fake.advance(1_000_000_000)
        runtime.sample()
        self.assertEqual((runtime.credit, runtime.calls), (60, 3))
        runtime.committed = 60
        fake.advance(TICK_NS)
        runtime.sample()
        self.assertEqual(runtime.credit, 63)

    def test_dormant_deadlines_use_same_order(self):
        for arrival, expected in ((4, "success"), (5, "ruptured"), (6, "ruptured")):
            with self.subTest(arrival=arrival, scene_runtime="Dormant"):
                db, _ = self.database()
                admit(db, arrival, 1, "arrival", "arrive")
                admit(db, 5, 2, "expiry", "expiry")
                admit(db, 7, 3, "lock", "lock")
                self.assertEqual(settle(db), expected)
                while settle(db) is not None:
                    pass
                self.assertEqual(db.execute("SELECT phase FROM action").fetchone(), (expected,))

    def test_ordinary_expiry(self):
        db, _ = self.database()
        admit(db, 5, 1, "arrival", "arrive")
        admit(db, 5, 2, "expiry", "ordinary_expiry")
        self.assertEqual(settle(db), "cancelled")
        self.assertEqual(db.execute("SELECT cell FROM occupation").fetchone(), ("source",))

    def test_protected_boundaries(self):
        for reason in ("expiry", "activation", "rule_denial"):
            with self.subTest(reason=reason):
                with self.assertRaises(ValueError):
                    replacement((1, 5), 5, (6, 9))
                self.assertEqual(replacement((1, 5), 5, (4, 9)), (4, 9))

    def test_x1_faults_and_ack_loss(self):
        db, path = self.database()
        admit(db, 4, 1, "a", "arrive")
        admit(db, 5, 2, "b", "expiry")
        before = list(db.iterdump())
        for marker in ("position", "occupation", "lease", "action", "quota",
                       "watermark", "receipt", "history", "outbox", "queue", "seal"):
            with self.subTest(marker=marker):
                with self.assertRaises(OSError):
                    settle(db, marker)
                self.assertEqual(list(db.iterdump()), before)
        self.assertEqual(settle(db), "success")
        with sqlite3.connect(path) as reopened:
            self.addCleanup(reopened.close)
            self.assertEqual(replay(reopened, ("w", "main", "g1"), "a"), ("success",))
            self.assertEqual(reopened.execute("SELECT remaining FROM quota").fetchone(), (0,))
            self.assertEqual(reopened.execute("SELECT count(*) FROM outbox").fetchone(), (1,))
            with reopened:
                reopened.execute("UPDATE active_context SET generation='g2'")
            with self.assertRaises(ValueError):
                replay(reopened, ("w", "main", "g1"), "a")
            self.assertEqual(settle(reopened), "expiry")

    def test_open_tick_and_causal_insert(self):
        db, _ = self.database()
        admit(db, 4, 1, "a", "arrive")
        admit(db, 4, 2, "b", "lock")
        settle(db)
        self.assertEqual(read_confirmed(db), "TIME_SETTLING")
        with self.assertRaises(ValueError):
            admit(db, 4, 3, "bad", "expiry")
        admit(db, 4, 3, "c", "lock")
        settle(db)
        settle(db)
        self.assertEqual(read_confirmed(db), "target")
        with self.assertRaises(ValueError):
            admit(db, 4, 4, "late", "lock")

    def test_correction_is_bounded_and_isolated(self):
        db, _ = self.database()
        with db:
            db.execute("UPDATE boundary SET sealed=9")
        for item, duration, allowed in (
            ("decor.plant.reed\n", 90, True), ("resource.plant.reed", 90, True),
            ("decor.plant.reed", None, True), ("decor.plant.reed", 90, False),
        ):
            self.assertFalse(correct(db, "r", item, duration, allowed, 2))
        self.assertTrue(correct(db, "r", "decor.plant.reed", 90, True, 2))
        self.assertFalse(correct(db, "r", "decor.plant.other", 90, True, 3))
        self.assertEqual(db.execute("SELECT level FROM correction").fetchone(), (3,))
        self.assertEqual(db.execute("SELECT sealed FROM boundary").fetchone(), (9,))
        for table in ("queue", "history", "outbox"):
            self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone(), (0,))

    def test_six_dimensional_dedup(self):
        db, _ = self.database()
        key = ("w", "main", "e", "A", "cognition", "memory")
        insert = "INSERT OR IGNORE INTO inbox VALUES (?,?,?,?,?,?)"
        with db:
            self.assertEqual(db.execute(insert, key).rowcount, 1)
            self.assertEqual(db.execute(insert, key).rowcount, 0)
            for column, value in enumerate(("w2", "branch", "e2", "B", "perception", "audit")):
                variant = list(key)
                variant[column] = value
                self.assertEqual(db.execute(insert, variant).rowcount, 1)
        self.assertEqual(db.execute("SELECT count(*) FROM inbox").fetchone(), (7,))

    def test_async_result_and_non_rewindable_cost(self):
        db, _ = self.database()
        external_cost = sqlite3.connect(":memory:")
        self.addCleanup(external_cost.close)
        external_cost.execute("CREATE TABLE fee(request TEXT PRIMARY KEY, amount INT)")
        admit(db, 4, 1, "a", "arrive")
        launched = ("w", "main", "g1")
        self.assertEqual(settle(db), "success")  # model remains pending
        with db:
            db.execute("UPDATE active_context SET timeline='fork', generation='g2'")
        self.assertIsNone(external_cost.execute("SELECT sum(amount) FROM fee").fetchone()[0])
        external_cost.execute("INSERT INTO fee VALUES ('model-1', 17)")  # delayed result
        with self.assertRaises(ValueError):
            replay(db, launched, "a")
        self.assertEqual(external_cost.execute("SELECT sum(amount) FROM fee").fetchone(), (17,))


if __name__ == "__main__":
    unittest.main(verbosity=2)
