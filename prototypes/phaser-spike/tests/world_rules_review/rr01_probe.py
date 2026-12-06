"""RR-01 reference cases for contingent rules and the settled rejection boundary."""

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from revision_probe import expect, feasible


@dataclass(frozen=True)
class Window:
    cell: str
    start: int
    end: int
    published: bool
    approval_linked: bool = False


def cells_at(windows, tick, approval, *, assume_pending_success=False):
    return {
        rule.cell for rule in windows
        if rule.start <= tick < rule.end
        and (rule.published or (approval and assume_pending_success))
        and (approval or not rule.approval_linked)
    }


def guarantee_checks():
    old = Window("F", 0, 20, True)
    pending = Window("F", 20, 40, False)
    fallback = Window("E", 0, 40, True)
    windows = (old, pending)
    for purpose in ("exit", "emergency"):
        leases = {purpose: [("F", None, 20), ("E", None, 20)]}
        def can_guarantee(rules, approval, **options):
            legal_cells = cells_at(rules, 20, approval, **options)
            return feasible(leases, legal_cells, {20: 1}, (purpose,))

        expect(f"RR-01 {purpose} sole pending route: former assumption, corrected admission, actual expiry",
               (can_guarantee(windows, True, assume_pending_success=True),
                can_guarantee(windows, True), can_guarantee(windows, False)),
               (True, False, False))
        expect(f"RR-01 {purpose} independent fallback, published window, published linked window after expiry",
               (can_guarantee((*windows, fallback), False),
                can_guarantee((old, Window("F", 20, 40, True)), False),
                can_guarantee((old, Window("F", 20, 40, True, True)), False)),
               (True, True, False))

    both = {"exit": [("E", None, 20)], "emergency": [("E", None, 20)]}
    expect("RR-01 relevant change cannot allocate the same fallback to both commitments",
           feasible(both, cells_at((*windows, fallback), 20, False), {20: 2}, tuple(both)), False)


# The ranks here are the sorted D13 keys of a fixed synthetic queue. The
# database uses the event ID plus the original command ID to retrieve a receipt.
EVENTS = (
    (20, 1, 1, "arrival", "arrival-cmd"),
    (20, 0, 9, "activation", "activation-cmd"),
    (20, 2, 1, "external", "external-cmd"),
    (20, 0, 8, "authorization-expiry", "expiry-cmd"),
)


def create_database(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE world (
            watermark INTEGER, approved INTEGER, published INTEGER, fallback TEXT
        )""")
        db.execute("INSERT INTO world VALUES (0, 1, 0, 'E')")
        db.execute("""CREATE TABLE settled (
            event TEXT PRIMARY KEY, command TEXT UNIQUE, outcome TEXT
        )""")
        db.execute("CREATE TABLE outbox (event TEXT PRIMARY KEY, outcome TEXT)")


def snapshot(path):
    with closing(sqlite3.connect(path)) as db:
        world = db.execute("SELECT * FROM world").fetchone()
        settled = db.execute("SELECT * FROM settled ORDER BY rowid").fetchall()
        outbox = db.execute("SELECT * FROM outbox ORDER BY rowid").fetchall()
    return world, settled, outbox


class InterruptedCommit(RuntimeError):
    pass


def settle(path, event, *, interrupt_before_commit=False):
    rank = sorted(EVENTS).index(event) + 1
    _, _, _, event_id, command = event
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT command, outcome FROM settled WHERE event = ?", (event_id,)).fetchone()
        if prior is not None:
            if prior[0] != command:
                raise AssertionError("event / command binding changed")
            return prior[1]
        watermark, approved, published, fallback = db.execute("SELECT * FROM world").fetchone()
        if rank != watermark + 1:
            return "blocked"
        if event_id == "authorization-expiry":
            approved, outcome = 0, "expired"
        elif event_id == "activation":
            if approved:
                published = 1
            outcome = "activated" if approved else "rejected-authorization-expired"
        elif event_id == "arrival":
            outcome = f"arrived-{'F' if published else fallback}"
        else:
            outcome = "applied"

        db.execute("INSERT INTO settled VALUES (?, ?, ?)", (event_id, command, outcome))
        db.execute("INSERT INTO outbox VALUES (?, ?)", (event_id, outcome))
        db.execute("UPDATE world SET watermark = ?, approved = ?, published = ?",
                   (rank, approved, published))
        if interrupt_before_commit:
            raise InterruptedCommit("synthetic failure before commit")
        return outcome


def settlement_checks(path):
    create_database(path)
    expiry, activation, arrival, external = sorted(EVENTS)
    expect("RR-01 effective tick / priority / acceptance order",
           tuple(event[3] for event in (expiry, activation, arrival, external)),
           ("authorization-expiry", "activation", "arrival", "external"))
    expect("RR-01 earlier expiry commits before activation",
           (settle(path, activation), settle(path, expiry)), ("blocked", "expired"))
    before = snapshot(path)
    try:
        settle(path, activation, interrupt_before_commit=True)
    except InterruptedCommit:
        pass
    else:
        raise AssertionError("fault injection was not reached")
    expect("RR-01 unknown before commit: reopen sees no rejection, no advance, no bypass",
           (snapshot(path) == before, snapshot(path)[0], settle(path, arrival),
            settle(path, external)), (True, (1, 0, 0, "E"), "blocked", "blocked"))

    settle(path, activation)  # Simulate lost ACK by discarding the reply.
    after = snapshot(path)
    rejection = ("activation", "activation-cmd", "rejected-authorization-expired")
    expect("RR-01 lost ACK: reopen finds atomic rejection, receipt, outbox and exact watermark",
           (after[0], after[1][-1], after[2][-1]),
           ((2, 0, 0, "E"), rejection, ("activation", rejection[2])))
    expect("RR-01 rejection replay and later lawful settlement",
           (settle(path, activation), snapshot(path) == after,
            settle(path, arrival), settle(path, external)),
           (rejection[2], True, "arrived-E", "applied"))
    final = snapshot(path)
    expect("RR-01 replay after later events does not duplicate or rewind",
           (settle(path, activation), snapshot(path) == final, final[0], len(final[1]), len(final[2])),
           (rejection[2], True, (4, 0, 0, "E"), 4, 4))


if __name__ == "__main__":
    guarantee_checks()
    work = Path(__file__).resolve().parents[2] / ".work"
    work.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="rr01-", dir=work) as directory:
        settlement_checks(Path(directory) / "settlement.sqlite")
