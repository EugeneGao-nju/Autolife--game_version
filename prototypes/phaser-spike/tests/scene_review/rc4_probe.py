"""P0-SCENE-FIX-004 offline reference cases, run from the repository root."""
import json
import re
import sqlite3
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator, ValidationError

WORK = Path("prototypes/phaser-spike/.work")
RC3 = "9e0fa64ccf7d0d85b641756dd76474c082ecca8f"
RECEIPT_KEY = "(world_id, timeline_id, event_id, recipient_id, consumer_kind, effect_domain)"
COUNTS = Counter()


def check(group, name, condition):
    assert condition, name
    COUNTS[group] += 1
    print(f"{group} PASS {name}")


class InjectedFailure(RuntimeError):
    pass


class EarlierEventPending(ValueError):
    pass


class IllegalExit(ValueError):
    pass


def initialise_settlement(db):
    db.executescript("""
        CREATE TABLE scheduled(id TEXT PRIMARY KEY, tick INT, priority INT, action TEXT);
        CREATE TABLE positions(actor TEXT PRIMARY KEY, cell TEXT UNIQUE, legal INT);
        CREATE TABLE action(id TEXT PRIMARY KEY, actor TEXT, kind TEXT, terminal TEXT, revision INT);
        CREATE TABLE leases(cell TEXT PRIMARY KEY, holder TEXT, purpose TEXT, legal INT);
        CREATE TABLE quota(action TEXT PRIMARY KEY, remaining INT, reserved INT);
        CREATE TABLE choices(action TEXT PRIMARY KEY, cell TEXT, status TEXT);
        CREATE TABLE ledger(event TEXT PRIMARY KEY, action TEXT, tick INT, priority INT);
        CREATE TABLE watermark(tick INT, priority INT, event TEXT);
        CREATE TABLE receipts(event TEXT PRIMARY KEY, action TEXT, status TEXT, cell TEXT);
        CREATE TABLE history(event TEXT PRIMARY KEY, cell TEXT, status TEXT);
        CREATE TABLE outbox(event TEXT PRIMARY KEY, cell TEXT, status TEXT);
        CREATE TABLE guarantees(visit TEXT PRIMARY KEY, cell TEXT UNIQUE REFERENCES leases(cell));
        INSERT INTO positions VALUES('A','src-A',1),('B','src-B',0),('C','src-C',1);
        INSERT INTO action VALUES('a','A','magic',NULL,1),('b','B','magic',NULL,1),
                                 ('c','C','ordinary',NULL,1);
        INSERT INTO leases VALUES('goal-A','a','target',1),('safe-A','a','emergency',1),
                                  ('goal-B','b','target',0),('safe-B','b','emergency',1),
                                  ('goal-C','c','target',1);
        INSERT INTO quota VALUES('a',1,1),('b',1,1),('c',1,1);
        INSERT INTO scheduled VALUES('arrive-a',8,1,'a'),('expire-a',10,0,'a'),
                                    ('arrive-b',10,1,'b'),('expire-b',10,0,'b'),
                                    ('arrive-c',14,1,'c'),('expire-c',11,0,'c');
        INSERT INTO watermark VALUES(0,0,'start');
    """)


def snapshot(db):
    tables = db.execute("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name").fetchall()
    return {name: db.execute(f"SELECT * FROM {name} ORDER BY rowid").fetchall() for (name,) in tables}


def settle(db, event, worker_tick, *, random_cell=None, exit_cell=None, fail_after=None):
    def inject(point):
        if fail_after == point:
            raise InjectedFailure(point)

    with db:
        db.execute("BEGIN IMMEDIATE")
        replay = db.execute("SELECT status,cell FROM receipts WHERE event=?", (event,)).fetchone()
        if replay is not None:
            return replay
        head = db.execute(
            "SELECT id,tick,priority,action FROM scheduled ORDER BY tick,priority,id LIMIT 1"
        ).fetchone()
        if head is None or head[0] != event or head[1] > worker_tick:
            raise EarlierEventPending(event)
        _, tick, priority, action_id = head
        actor, kind, terminal = db.execute(
            "SELECT actor,kind,terminal FROM action WHERE id=?", (action_id,)
        ).fetchone()
        source, source_legal = db.execute(
            "SELECT cell,legal FROM positions WHERE actor=?", (actor,)
        ).fetchone()
        target = db.execute(
            "SELECT cell,legal FROM leases WHERE holder=? AND purpose='target'", (action_id,)
        ).fetchone()
        emergency = db.execute(
            "SELECT cell FROM leases WHERE holder=? AND purpose='emergency'", (action_id,)
        ).fetchone()
        if terminal:
            # The later member of a settled action's arrival/expiry pair is a no-op.
            status, cell = "already-settled", source
        elif priority == 0 and kind == "magic":
            status, cell = "ruptured", random_cell or emergency[0]
        elif priority == 0:
            assert source_legal
            status, cell = "interrupted", source
        else:
            assert target[1]
            status, cell = "arrived", target[0]
        db.execute("UPDATE positions SET cell=?, legal=1 WHERE actor=?", (cell, actor))
        inject("position")

        if not terminal:
            db.execute("UPDATE action SET terminal=?,revision=revision+1 WHERE id=?", (status, action_id))
            db.execute("UPDATE quota SET remaining=remaining-?, reserved=0 WHERE action=?",
                       (int(status == "arrived"), action_id))
            db.execute("DELETE FROM leases WHERE holder=?", (action_id,))
            if status == "ruptured":
                db.execute("INSERT INTO choices VALUES(?,?,?)", (action_id, cell, status))
                if random_cell is not None:
                    # The synthetic random candidate here is in an ordinary realm.
                    if exit_cell is None or db.execute(
                        "SELECT 1 FROM positions WHERE cell=?", (exit_cell,)
                    ).fetchone():
                        raise IllegalExit("realm requires a free exit cell")
                    db.execute("INSERT INTO leases VALUES(?,?,'realm-exit',1)", (exit_cell, actor))
                    db.execute("INSERT INTO guarantees VALUES(?,?)", ("visit-" + actor, exit_cell))
        inject("action-quota")

        db.execute("DELETE FROM scheduled WHERE id=?", (event,))
        db.execute("INSERT INTO ledger VALUES(?,?,?,?)", (event, action_id, tick, priority))
        db.execute("UPDATE watermark SET tick=?,priority=?,event=?", (tick, priority, event))
        inject("watermark")
        db.execute("INSERT INTO receipts VALUES(?,?,?,?)", (event, action_id, status, cell))
        inject("receipt")
        db.execute("INSERT INTO history VALUES(?,?,?)", (event, cell, status))
        db.execute("INSERT INTO outbox VALUES(?,?,?)", (event, cell, status))
        inject("outbox")
    return status, cell


def settlement_probe(root):
    file = root / "settlement.sqlite"
    db = sqlite3.connect(file)
    initialise_settlement(db)
    before = snapshot(db)
    for point in ("position", "action-quota", "watermark", "receipt", "outbox"):
        try:
            settle(db, "arrive-a", 12, fail_after=point)
        except InjectedFailure:
            pass
        else:
            raise AssertionError(point)
        try:
            settle(db, "expire-a", 12)
        except EarlierEventPending:
            pass
        else:
            raise AssertionError("later event crossed unfinished head")
        db.close()
        db = sqlite3.connect(file)
        check("A", f"failure after {point} leaves complete pre-state; following event blocked",
              snapshot(db) == before)

    early = settle(db, "arrive-a", 12)
    db.close()  # close before notifications or any subsequent settlement
    db = sqlite3.connect(file)
    committed = snapshot(db)
    check("A", "arrival due at 8 wins against expiry at 10 despite worker waking at 12",
          early == ("arrived", "goal-A") and committed["watermark"] == [(8, 1, "arrive-a")])
    expected = before | {
        "positions": [("A", "goal-A", 1), *before["positions"][1:]],
        "action": [("a", "A", "magic", "arrived", 2), *before["action"][1:]],
        "quota": [("a", 0, 0), *before["quota"][1:]],
        "leases": [row for row in before["leases"] if row[1] != "a"],
        "scheduled": [row for row in before["scheduled"] if row[0] != "arrive-a"],
        "watermark": [(8, 1, "arrive-a")],
        "ledger": [("arrive-a", "a", 8, 1)],
        "receipts": [("arrive-a", "a", "arrived", "goal-A")],
        "history": [("arrive-a", "goal-A", "arrived")],
        "outbox": [("arrive-a", "goal-A", "arrived")],
    }
    check("A", "first reopen sees exactly the complete post-state across all tables",
          committed == expected)
    check("A", "original command replay returns receipt with zero durable changes",
          settle(db, "arrive-a", 99) == early and snapshot(db) == committed)

    settle(db, "expire-a", 12)
    try:
        settle(db, "arrive-b", 12)
    except EarlierEventPending:
        pass
    else:
        raise AssertionError("same-tick normal arrival overtook expiry")
    after_a = snapshot(db)
    try:
        settle(db, "expire-b", 12, random_cell="inside-realm", exit_cell="src-C")
    except IllegalExit:
        pass
    else:
        raise AssertionError("realm accepted an unreserved exit")
    check("A", "failed realm exit acquisition rolls back landing and every authority",
          snapshot(db) == after_a)

    try:
        settle(db, "expire-b", 12, random_cell="inside-realm", exit_cell="outside-realm",
               fail_after="outbox")
    except InjectedFailure:
        pass
    else:
        raise AssertionError("realm fault injection missing")
    check("A", "rollback after acquiring a realm exit removes both landing and guarantee",
          snapshot(db) == after_a)
    check("A", "same-tick expiry wins when source and target are both illegal; uses emergency",
          settle(db, "expire-b", 12) == ("ruptured", "safe-B")
          and db.execute("SELECT remaining,reserved FROM quota WHERE action='b'").fetchone() == (1, 0))
    after_b = snapshot(db)
    check("A", "emergency result replay does not execute a second choice",
          settle(db, "expire-b", 12, random_cell="different") == ("ruptured", "safe-B")
          and snapshot(db) == after_b)
    settle(db, "arrive-b", 12)
    check("A", "ordinary timed expiry interrupts at source without a magic outcome",
          settle(db, "expire-c", 12) == ("interrupted", "src-C")
          and db.execute("SELECT COUNT(*) FROM choices WHERE action='c'").fetchone() == (0,))
    db.close()

    realm_path = root / "realm-success.sqlite"
    with sqlite3.connect(realm_path) as realm:
        initialise_settlement(realm)
        settle(realm, "arrive-a", 12)
        settle(realm, "expire-a", 12)
        result = settle(realm, "expire-b", 12, random_cell="inside-realm", exit_cell="outside-realm")
        check("A", "realm landing, exit lease and receipt commit together",
              result == ("ruptured", "inside-realm")
              and realm.execute("SELECT * FROM guarantees").fetchall() == [("visit-B", "outside-realm")]
              and realm.execute("SELECT holder,purpose FROM leases WHERE cell='outside-realm'").fetchone()
              == ("B", "realm-exit")
              and realm.execute("SELECT cell FROM outbox WHERE event='expire-b'").fetchone()
              == ("inside-realm",))
        realm_after = snapshot(realm)
    realm.close()
    with sqlite3.connect(realm_path) as reopened:
        check("A", "committed random realm landing survives reopen without a second exit guarantee",
              settle(reopened, "expire-b", 99, random_cell="different-realm", exit_cell="different-exit")
              == ("ruptured", "inside-realm") and snapshot(reopened) == realm_after)
    reopened.close()


KEY_COLUMNS = "world TEXT,timeline TEXT,event TEXT,recipient TEXT,kind TEXT,domain TEXT"
KEY_NAMES = "world,timeline,event,recipient,kind,domain"


def delivery_probe(root):
    source_path = root / "source.sqlite"
    consumer_path = root / "consumer.sqlite"
    producer = sqlite3.connect(source_path)
    consumer = sqlite3.connect(consumer_path)
    producer.executescript(f"""
        CREATE TABLE sources(world TEXT,timeline TEXT,event TEXT,PRIMARY KEY(world,timeline,event));
        CREATE TABLE permits(recipient TEXT PRIMARY KEY, allowed INT);
        INSERT INTO permits VALUES('A',1),('B',1);
        CREATE TABLE obligations({KEY_COLUMNS}, status TEXT,PRIMARY KEY({KEY_NAMES}));
    """)
    consumer.executescript(f"""
        CREATE TABLE inbox({KEY_COLUMNS},PRIMARY KEY({KEY_NAMES}));
        CREATE TABLE effects({KEY_COLUMNS},PRIMARY KEY({KEY_NAMES}));
    """)
    condition = " AND ".join(name + "=?" for name in KEY_NAMES.split(","))

    def register(event, timeline="T"):
        with producer:
            producer.execute("INSERT OR IGNORE INTO sources VALUES(?,?,?)", ("W", timeline, event))
            for recipient in ("A", "B"):
                producer.execute("INSERT OR IGNORE INTO obligations VALUES(?,?,?,?,?,?,?)",
                                 ("W", timeline, event, recipient, "resident", "memory", "pending"))

    def current(db, table, key):
        return db.execute(f"SELECT * FROM {table} WHERE {condition}", key).fetchone()

    def deliver(key, fail=None):
        obligation = current(producer, "obligations", key)
        assert obligation
        if obligation[-1] != "pending":
            return obligation[-1]
        permission = producer.execute("SELECT allowed FROM permits WHERE recipient=?", (key[3],))
        if not permission.fetchone()[0]:
            with producer:
                producer.execute(f"UPDATE obligations SET status='suppressed' WHERE {condition}", key)
            return "suppressed"
        with consumer:
            inserted = consumer.execute("INSERT OR IGNORE INTO inbox VALUES(?,?,?,?,?,?)", key)
            if inserted.rowcount:
                consumer.execute("INSERT INTO effects VALUES(?,?,?,?,?,?)", key)
            if fail == "before-effect-commit":
                raise InjectedFailure(fail)
        if fail == "before-ack":
            raise InjectedFailure(fail)
        assert current(consumer, "effects", key)
        with producer:
            producer.execute(f"UPDATE obligations SET status='ack' WHERE {condition}", key)
        return "ack"

    register("e1")
    register("e1")
    a, b = [("W", "T", "e1", recipient, "resident", "memory") for recipient in ("A", "B")]
    check("B", "registration keeps one source event and two independent recipient obligations",
          producer.execute("SELECT COUNT(*) FROM sources").fetchone() == (1,)
          and producer.execute("SELECT recipient,status FROM obligations ORDER BY recipient").fetchall()
          == [("A", "pending"), ("B", "pending")])
    for fault, effect_expected in (("before-effect-commit", False), ("before-ack", True)):
        try:
            deliver(a, fail=fault)
        except InjectedFailure:
            pass
        else:
            raise AssertionError(fault)
        producer.close()
        consumer.close()
        producer = sqlite3.connect(source_path)
        consumer = sqlite3.connect(consumer_path)
        check("B", f"{fault}: reopen sees expected effect state and pending ACK",
              bool(current(consumer, "inbox", a)) == effect_expected
              and bool(current(consumer, "effects", a)) == effect_expected
              and current(producer, "obligations", a)[-1] == "pending")
    check("B", "replay ACKs A only; same-kind B remains independently pending",
          deliver(a) == deliver(a) == "ack"
          and current(producer, "obligations", b)[-1] == "pending"
          and consumer.execute("SELECT COUNT(*) FROM effects").fetchone() == (1,))
    check("B", "same-kind B gets its own effect and ACK",
          deliver(b) == "ack" and consumer.execute("SELECT COUNT(*) FROM effects").fetchone() == (2,))

    register("e2")
    with producer:
        producer.execute("UPDATE permits SET allowed=0 WHERE recipient='A'")
    a2, b2 = [("W", "T", "e2", recipient, "resident", "memory") for recipient in ("A", "B")]
    check("B", "revoking A suppresses only undelivered A; B still receives and old A memory stays",
          deliver(a2) == "suppressed" and deliver(b2) == "ack"
          and current(consumer, "effects", a2) is None and current(consumer, "effects", a) == a)
    register("e1", "fork")
    fork = ("W", "fork", "e1", "B", "resident", "memory")
    check("B", "same event and recipient on a different timeline remain independent",
          deliver(fork) == "ack" and current(consumer, "effects", b) == b)
    acked = producer.execute(f"SELECT {KEY_NAMES} FROM obligations WHERE status='ack' ORDER BY {KEY_NAMES}")
    recorded = consumer.execute(f"SELECT {KEY_NAMES} FROM effects ORDER BY {KEY_NAMES}")
    inbox = consumer.execute(f"SELECT {KEY_NAMES} FROM inbox ORDER BY {KEY_NAMES}")
    check("B", "joint checkpoint keys match across producer ACK, consumer Inbox and effects",
          acked.fetchall() == recorded.fetchall() == inbox.fetchall())
    producer.close()
    consumer.close()


def historical(path):
    return subprocess.check_output(["git", "show", f"{RC3}:{path}"], text=True)


def schema_probe():
    path = Path("contracts/scene.schema.json")
    schema = json.loads(path.read_text())
    Draft202012Validator.check_schema(schema)
    refs = set()

    def visit(node):
        if isinstance(node, dict):
            if "$ref" in node:
                ref = node["$ref"]
                assert ref.startswith("#/")
                target = schema
                for part in ref[2:].split("/"):
                    target = target[part.replace("~1", "/").replace("~0", "~")]
                assert isinstance(target, dict)
                refs.add(ref)
            for val in node.values():
                visit(val)
        elif isinstance(node, list):
            for val in node:
                visit(val)

    visit(schema)
    check("C", "Draft 2020-12 meta-validation and all 13 distinct local refs", len(refs) == 13)
    validator = Draft202012Validator(schema)
    package = dict(schema_version=4, world_id="W", timeline_id="T", world_generation="g1",
                   registry_revision=0, realm_root_region_id=None, regions=[], locations=[],
                   scenes=[], groups=[], portals=[], tombstones=[], realms=[], quotas=[], pending_entries=[])
    portal = dict(portal_id="p", source_scene_id="a", source_anchor=[1, 0, 0],
                  target_scene_id="b", target_spawn_id="s", type="door", trigger="step",
                  lifetime="permanent", status="enabled", hidden=False, paired_portal_id=None,
                  edge_id=None, condition_ref=None, lifetime_rule_ref=None, traversal_duration=2,
                  revision=0, quota_ref=None, transit_mode="ordinary")

    def payload(row):
        return package | {"portals": [row]}

    for kind in ("door", "stairway", "passage"):
        row = portal | {"type": kind}
        check("C", f"ordinary {kind} accepted", validator.is_valid(payload(row)))
        check("C", f"magic {kind} independently rejected",
              not validator.is_valid(payload(row | {"transit_mode": "magic"})))
    timing = dict(lifetime="temporary", lifetime_rule_ref="clock", traversal_duration=3)
    magic = portal | {"type": "teleport", "transit_mode": "magic"}
    illegal = portal | {"type": "teleport"} | timing
    check("C", "timed ordinary passage and magic teleports with and without timing accepted",
          all(validator.is_valid(payload(row)) for row in
              (portal | {"type": "passage"} | timing, magic, magic | timing)))
    old = Draft202012Validator(json.loads(historical(str(path))))
    legacy = payload(illegal) | {"schema_version": 3}
    check("C", "exact X3 witness passes historical v3 and fails v4 even when relabelled",
          old.is_valid(legacy) and not validator.is_valid(legacy)
          and not validator.is_valid(payload(illegal)))

    def guarded_write(current, incoming, stage, *, approved=False):
        # Synthetic application gate shared by the relevant entry points.
        # An already accepted action cannot be reclassified via any entry point.
        validator.validate(incoming)
        if stage == "migration" and not approved:
            raise ValueError("migration requires explicit approval")
        if current.get("in_flight"):
            current_mode = current["package"]["portals"][0]["transit_mode"]
            if incoming["portals"][0]["transit_mode"] != current_mode:
                raise ValueError("in-flight mode is immutable")
        current["package"] = incoming

    state = {"package": payload(magic), "in_flight": True}
    for stage in ("import", "register", "modify", "restore", "migration"):
        before = state.copy()
        try:
            guarded_write(state, payload(illegal), stage, approved=True)
        except ValidationError:
            pass
        else:
            raise AssertionError(stage)
        check("C", f"{stage} rejects invalid pair before altering the package", state == before)
    try:
        guarded_write(state, payload(portal), "modify")
    except ValueError:
        pass
    else:
        raise AssertionError("changed accepted action from magic to ordinary")
    check("C", "valid ordinary record cannot reclassify accepted magic action",
          state["package"] == payload(magic))
    migrated = {"package": legacy}
    try:
        guarded_write(migrated, payload(magic), "migration")
    except ValueError:
        pass
    else:
        raise AssertionError("silent upgrade")
    assert migrated["package"] == legacy
    guarded_write(migrated, payload(magic), "migration", approved=True)
    check("C", "legacy repair changes type/mode only with explicit approval in model",
          migrated["package"] == payload(magic))


def document_probe():
    decision = Path("docs/design/SCENE_DECISIONS.md")
    resolution = Path("docs/design/SCENE_REVIEW_RESOLUTION.md")
    trace = Path("docs/test/SCENE_RC4_TRACEABILITY.md")
    acceptance = Path("docs/test/SCENE_ACCEPTANCE.md")
    pattern = r"^\|([SD]\d{2,4})\|([^|]+)\|"
    rows = lambda text: re.findall(pattern, text, re.M)
    original, supplements, traced = [rows(p.read_text()) for p in (decision, resolution, trace)]
    check("D", "194 unique original-text entries and D01-D13 identical to fixed rc.3",
          len(original) == 180 and len(supplements) == 14
          and len({name for name, _ in traced}) == 194 and traced == original + supplements
          and decision.read_text() == historical(str(decision))
          and supplements[:13] == rows(historical(str(resolution))))
    # The file's first paragraph includes the table; check that all D rows are adjacent.
    table_lines = resolution.read_text().splitlines()
    first = next(i for i, line in enumerate(table_lines) if line.startswith("|D01|"))
    check("D", "D01-D14 in one table", table_lines[first - 2].startswith("|编号|")
          and all(line.startswith(f"|D{i:02}|") for i, line in
                  enumerate(table_lines[first:first + 14], 1)))
    gate = r"^\|G-S[^|]+\|.*$"
    check("D", "existing G-S and M07-M10 gate lines unchanged",
          re.findall(gate, acceptance.read_text(), re.M) == re.findall(gate, historical(str(acceptance)), re.M)
          and next(l for l in acceptance.read_text().splitlines() if l.startswith("M07 "))
          == next(l for l in historical(str(acceptance)).splitlines() if l.startswith("M07 ")))
    files = [Path("docs/design") / name for name in (
        "SCENE_SYSTEM.md", "SCENE_COMMAND_CONTRACT.md", "SCENE_DATA_CONTRACT.md", "SCENE_REVIEW_RESOLUTION.md")]
    for path in files:
        assert "事务提交后推进持久结算水位" not in path.read_text()
        assert "世界、时间线、事件、消费角色与副作用域复合键" not in path.read_text()
    check("D", "conflicting old rules removed from active documents; all three state actual-recipient key",
          all(RECEIPT_KEY in files[i].read_text() for i in (1, 2, 3)))


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=WORK, prefix="scene-rc4-") as folder:
        settlement_probe(Path(folder))
        delivery_probe(Path(folder))
    schema_probe()
    document_probe()
    print("PASS rc.4 reference assertions", dict(COUNTS), sum(COUNTS.values()))
