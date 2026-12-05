"""P0-SCENE-REVIEW-003: independent, offline decision and transaction witnesses."""
import json
import re
import sqlite3
import subprocess
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator


HEAD = "9e0fa64ccf7d0d85b641756dd76474c082ecca8f"
RC2 = "80fade6a9ecc68b70295273d62d1003c5e5c0a7e"
MAIN = "b188492ac45a654e62c5aed7e5f8c1a18576d41d"
WORK = Path("prototypes/phaser-spike/.work")
results = []


def exact(revision, path):
    return subprocess.check_output(["git", "show", f"{revision}:{path}"]).decode()


def ok(label, value):
    assert value, label
    results.append(label)
    print(label)


def expected_conflict(operation):
    try:
        operation()
    except sqlite3.IntegrityError:
        return True
    return False


def rollback_witnesses(root):
    db_file = root / "ledger.sqlite"
    with sqlite3.connect(db_file) as db:
        db.executescript("""
            CREATE TABLE cell(scene TEXT, x INTEGER, owner TEXT, purpose TEXT,
                              PRIMARY KEY(scene,x));
            CREATE TABLE rights(visit TEXT PRIMARY KEY, resource TEXT UNIQUE, turn INTEGER UNIQUE,
                                settled INTEGER DEFAULT 0);
            INSERT INTO cell VALUES('managed',1,'A','exit'),('managed',2,'B','emergency'),
                                   ('managed',3,'C','emergency');
            INSERT INTO rights VALUES('A/v1','one-shot',1,0),('D/v1','service-2',2,0);
        """)
        ok("A01 exit and emergency contend in both directions",
           expected_conflict(lambda: db.execute(
               "INSERT INTO cell VALUES('managed',1,'B','emergency')")) and
           expected_conflict(lambda: db.execute(
               "INSERT INTO cell VALUES('managed',2,'D','exit')")))
        ok("A02 unrepeatable exit resource cannot be assigned twice",
           expected_conflict(lambda: db.execute("INSERT INTO rights VALUES('F/v1','one-shot',3,0)")))
        ok("A03 ordinary occupancy and archive landing share the same exclusion",
           expected_conflict(lambda: db.execute("INSERT INTO cell VALUES('managed',2,'Z','confirmed')"))
           and expected_conflict(lambda: db.execute("INSERT INTO cell VALUES('managed',1,'T','archive')")))
        try:
            with db:
                db.execute("UPDATE cell SET x=4 WHERE owner='B'")
                db.execute("UPDATE cell SET x=1 WHERE owner='C'")
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("replacement must fail")
        ok("B01 failed batch replacement retains both old emergency reservations",
           db.execute("SELECT owner,x FROM cell WHERE purpose='emergency' ORDER BY owner").fetchall()
           == [("B", 2), ("C", 3)])
        with db:
            db.execute("UPDATE cell SET x=4 WHERE owner='B'")
            db.execute("UPDATE cell SET x=5 WHERE owner='C'")
    with sqlite3.connect(db_file) as db:
        ok("A04 reopen retains exit identity, durable order and both atomic replacements",
           db.execute("SELECT visit FROM rights ORDER BY turn").fetchall() == [("A/v1",), ("D/v1",)]
           and db.execute("SELECT x FROM cell WHERE purpose='emergency' ORDER BY x").fetchall()
           == [(4,), (5,)])
        with db:
            one = db.execute("UPDATE rights SET settled=1 WHERE visit='A/v1' AND settled=0").rowcount
            replay = db.execute("UPDATE rights SET settled=1 WHERE visit='A/v1' AND settled=0").rowcount
        ok("A05 a redeemed visit cannot consume twice", (one, replay) == (1, 0))

    # A schedule that is feasible when independently assigning windows can be
    # infeasible under FIFO if windows/slots are bound and requests arrive reversed.
    windows = {"A": {1}, "B": {2}}
    schedules = [(first, second) for first in windows["B"] for second in windows["A"] if first < second]
    ok("A06 reversed readiness requires rematching or the specified independent fallback",
       not schedules and min(windows["A"]) < min(windows["B"]))

    # The first actor needs two alternative sites (e.g. two ancestor levels).
    options = {"zero": {4, 6}, "visitor": {4, 5}}
    blocked = {5}  # active emergency claim
    plans = [(a, b) for a in options["zero"] - blocked
             for b in options["visitor"] - blocked if a != b]
    ok("D01 complete archive match is (6,4) after protected slots are removed", plans == [(6, 4)])


def timing(root):
    db_file = root / "time.sqlite"
    with sqlite3.connect(db_file) as db:
        db.executescript("""
            CREATE TABLE state(k TEXT PRIMARY KEY, n INTEGER);
            CREATE TABLE applied(id TEXT PRIMARY KEY);
            CREATE TABLE outbox(id TEXT PRIMARY KEY);
            INSERT INTO state VALUES('door',1),('watermark',0),('arrived',0);
        """)

        def commit(id_, tick, effect, *, fail=False):
            with db:
                if not db.execute("INSERT OR IGNORE INTO applied VALUES(?)", (id_,)).rowcount:
                    return False
                effect()
                db.execute("INSERT INTO outbox VALUES(?)", (id_,))
                db.execute("UPDATE state SET n=? WHERE k='watermark'", (tick,))
                if fail:
                    raise RuntimeError("injected before commit")
            return True

        def arrive():
            if db.execute("SELECT n FROM state WHERE k='door'").fetchone()[0]:
                db.execute("UPDATE state SET n=n+1 WHERE k='arrived'")

        try:
            commit("arrive", 8, arrive, fail=True)
        except RuntimeError:
            pass
        ok("C01 abort does not advance watermark or leave effect, receipt or outbox",
           db.execute("SELECT n FROM state WHERE k='watermark'").fetchone() == (0,)
           and db.execute("SELECT count(*) FROM applied").fetchone() == (0,)
           and db.execute("SELECT count(*) FROM outbox").fetchone() == (0,))
        # A late worker receives close before arrival, but sorts before writing.
        for tick, rank, id_ in sorted([(10, 0, "close"), (8, 1, "arrive")]):
            effect = arrive if id_ == "arrive" else lambda: db.execute("UPDATE state SET n=0 WHERE k='door'")
            assert commit(id_, tick, effect)
        ok("C02 later close does not alter earlier arrival and causally follows it",
           db.execute("SELECT n FROM state WHERE k='arrived'").fetchone() == (1,)
           and db.execute("SELECT n FROM state WHERE k='door'").fetchone() == (0,))
        ok("C03 expiry wins same tick and later arrival",
           [min((t, 1, "arrive"), (10, 0, "expire"))[2] for t in (8, 10, 12)]
           == ["arrive", "expire", "expire"])
    with sqlite3.connect(db_file) as db:
        row = db.execute("INSERT OR IGNORE INTO applied VALUES('arrive')").rowcount
        ok("C04 after reopen replay no longer consumes; waterline and outbox agree",
           row == 0 and db.execute("SELECT n FROM state WHERE k='watermark'").fetchone() == (10,)
           and db.execute("SELECT count(*) FROM outbox").fetchone() == (2,))

    # Literal interpretation of "after transaction commit, advance durable watermark
    # and atomically write receipt/outbox": crash between the two commits.
    resolution = exact(HEAD, "docs/design/SCENE_REVIEW_RESOLUTION.md")
    command = exact(HEAD, "docs/design/SCENE_COMMAND_CONTRACT.md")
    assert "事务提交后推进持久结算水位并原子写回执/outbox" in resolution
    assert "同事务写状态版本历史回执outbox" in command
    crash_file = root / "split.sqlite"
    with sqlite3.connect(crash_file) as db:
        db.executescript("CREATE TABLE effect(id TEXT PRIMARY KEY); CREATE TABLE log(id TEXT PRIMARY KEY);")
        with db:
            db.execute("INSERT INTO effect VALUES('arrive')")
    with sqlite3.connect(crash_file) as db:
        ok("X1 split-commit crash leaves durable arrival with no durable publication",
           db.execute("SELECT id FROM effect").fetchall() == [("arrive",)]
           and not db.execute("SELECT id FROM log").fetchall())


def delivery(root):
    assert "跨库投递以世界、时间线、事件、消费角色与副作用域复合键去重" in exact(
        HEAD, "docs/design/SCENE_COMMAND_CONTRACT.md")
    assert "(world_id,timeline_id,event_id,recipient_id,consumer_kind,effect_domain)" in exact(
        HEAD, "docs/design/SCENE_DATA_CONTRACT.md")
    with sqlite3.connect(root / "inbox.sqlite") as db:
        db.executescript("""
            CREATE TABLE old(w,t,e,kind,domain, PRIMARY KEY(w,t,e,kind,domain));
            CREATE TABLE current(w,t,e,recipient,kind,domain,
                                 PRIMARY KEY(w,t,e,recipient,kind,domain));
        """)
        rows = [("W", "T", "event", actor, "resident", "memory") for actor in ("A", "B")]
        for w, t, e, actor, kind, domain in rows + rows[:1]:
            db.execute("INSERT OR IGNORE INTO old VALUES(?,?,?,?,?)", (w, t, e, kind, domain))
            db.execute("INSERT OR IGNORE INTO current VALUES(?,?,?,?,?,?)", (w, t, e, actor, kind, domain))
        ok("X2 command key drops B; data key preserves A and B and dedups A replay",
           db.execute("SELECT count(*) FROM old").fetchone() == (1,)
           and db.execute("SELECT recipient FROM current ORDER BY recipient").fetchall() == [("A",), ("B",)])
        db.execute("INSERT INTO current VALUES('W','T2','event','A','resident','memory')")
        db.execute("INSERT INTO current VALUES('W2','T','event','A','resident','memory')")
        ok("E01 world and timeline identities independently isolate effects",
           db.execute("SELECT count(*) FROM current").fetchone() == (4,))

    a = {"visible": ["p"], "hidden": ["secret"], "revision": 7}
    b = {"visible": ["p"], "hidden": [], "revision": 9}

    def observe(world, allowed, *, supplied_epoch, current_epoch):
        if not allowed or supplied_epoch != current_epoch:
            return (404, (), (), None, None, None)
        ids = tuple(world["visible"])
        return (200, ids, ids, "etag:p", "cursor:p", 1)

    ok("E02 equal public projections, revoke before conditional cache and old epoch denied",
       observe(a, True, supplied_epoch=2, current_epoch=2)
       == observe(b, True, supplied_epoch=2, current_epoch=2)
       and observe(a, False, supplied_epoch=2, current_epoch=2)[0] == 404
       and observe(a, True, supplied_epoch=1, current_epoch=2)[0] == 404)


def schema_and_trace():
    scene_path = "contracts/scene.schema.json"
    scene = json.loads(exact(HEAD, scene_path))
    Draft202012Validator.check_schema(scene)
    Draft202012Validator.check_schema(json.loads(exact(MAIN, "contracts/map.schema.json")))

    def refs(value):
        if isinstance(value, list):
            return set().union(*(refs(item) for item in value))
        if not isinstance(value, dict):
            return set()
        result = set().union(*(refs(item) for item in value.values()))
        if "$ref" in value:
            ref = value["$ref"]
            assert ref.startswith("#/")
            target = scene
            for part in ref[2:].split("/"):
                target = target[part.replace("~1", "/").replace("~0", "~")]
            assert isinstance(target, dict)
            result.add(ref)
        return result

    ok("F01 scene and map Draft 2020-12, 13 scene references resolve", len(refs(scene)) == 13)
    validate = Draft202012Validator(scene)
    base = dict(schema_version=3, world_id="W", timeline_id="T", world_generation="G",
                registry_revision=0, realm_root_region_id=None, regions=[], locations=[], scenes=[],
                groups=[], portals=[], tombstones=[], realms=[], quotas=[], pending_entries=[])
    ok("F02 v3 accepted; v2, whitespace ID and unsafe revision rejected",
       validate.is_valid(base) and not validate.is_valid(base | {"schema_version": 2})
       and not validate.is_valid(base | {"world_id": "\u0085"})
       and not validate.is_valid(base | {"registry_revision": 2**53}))
    p = dict(portal_id="p", source_scene_id="a", source_anchor=[1, 0, 0],
             target_scene_id="b", target_spawn_id="s", type="teleport", trigger="step",
             lifetime="temporary", status="enabled", hidden=False, paired_portal_id=None,
             edge_id=None, condition_ref=None, lifetime_rule_ref="clock", traversal_duration=20,
             revision=0, quota_ref=None, transit_mode="ordinary")
    is_portal = lambda row: validate.is_valid(base | {"portals": [row]})
    ok("F03 timed ordinary teleport accepted by L1; magic non-teleport rejected",
       is_portal(p) and not is_portal(p | {"transit_mode": "magic", "type": "door"}))
    # Compare the effective behavior boundary, rather than treating schema syntax
    # alone as evidence that a timed ordinary teleport is a valid game action.
    magic_scope = "魔法门在途到期进入 D06" in exact(HEAD, "docs/design/SCENE_REVIEW_RESOLUTION.md")
    ok("X3 ordinary timed teleport passes L1 but magic-only settlement clause does not select it",
       is_portal(p) and magic_scope and p["transit_mode"] == "ordinary")
    ok("F04 required time/condition/quota refs and timed status are enforced at L1",
       not is_portal(p | {"lifetime_rule_ref": None})
       and not is_portal(p | {"trigger": "conditional"})
       and not is_portal(p | {"lifetime": "single_use"})
       and not is_portal(p | {"lifetime": "permanent", "status": "expired"}))
    ok("F05 L1 accepts dangling references, correctly leaves them to L3",
       is_portal(p) and not base["scenes"])
    ok("F06 exact decimal sees pre-rounded fractional boundary",
       Decimal("9007199254740991.1") != Decimal("9007199254740991")
       and float("9007199254740991.1") == 9007199254740991)
    decision_path = "docs/design/SCENE_DECISIONS.md"
    res_path = "docs/design/SCENE_REVIEW_RESOLUTION.md"
    trace = exact(HEAD, "docs/test/SCENE_RC3_TRACEABILITY.md")
    records = re.findall(r"^\|(S\d{4})\|([^|]+)\|", exact(HEAD, decision_path), re.M)
    supplements = re.findall(r"^\|(D\d{2})\|([^|]+)\|", exact(HEAD, res_path), re.M)
    traced = re.findall(r"^\|(S\d{4}|D\d{2})\|([^|]+)\|", trace, re.M)
    old = re.findall(r"^\|(D\d{2})\|([^|]+)\|", exact(RC2, res_path), re.M)
    ok("F07 all 193 decision IDs and texts match trace; 180 plus original eight preserved",
       traced == records + supplements and len({x[0] for x in traced}) == 193
       and old == supplements[:8] and exact(HEAD, decision_path) == exact(RC2, decision_path))
    markdown = exact(HEAD, res_path).splitlines()
    ok("F08 markdown separates D09-D13 from the preceding decision table",
       markdown[12] == "" and markdown[13].startswith("|D09|"))


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=WORK, prefix="rc3-independent-") as path:
        rollback_witnesses(Path(path))
        timing(Path(path))
        delivery(Path(path))
    schema_and_trace()
    print(f"{len(results)} independent witness assertions; X cases reproduce gaps, not engine failures.")
