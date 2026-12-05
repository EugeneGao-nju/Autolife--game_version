"""Small independent extensions to the fixed rc.4 offline reference probe."""
import json
from pathlib import Path
import runpy
import sqlite3
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator


def check(name, passed):
    assert passed, name
    print(f"PASS {name}")


def delivery_namespaces():
    with sqlite3.connect(":memory:") as db:
        db.executescript("""
            CREATE TABLE source (
                world TEXT, timeline TEXT, event TEXT,
                PRIMARY KEY (world, timeline, event)
            );
            CREATE TABLE duties (
                world TEXT, timeline TEXT, event TEXT, recipient TEXT, kind TEXT, domain TEXT,
                PRIMARY KEY (world, timeline, event, recipient, kind, domain),
                FOREIGN KEY (world, timeline, event) REFERENCES source(world, timeline, event)
            );
            PRAGMA foreign_keys=ON;
        """)
        scopes = (("W1", "T1"), ("W1", "T2"), ("W2", "T1"))
        deliveries = [(world, timeline, "E", actor, "resident", "memory")
                      for world, timeline in scopes for actor in ("A", "B")]
        db.executemany("INSERT INTO source VALUES (?, ?, 'E')", scopes)
        db.executemany("INSERT OR IGNORE INTO duties VALUES (?, ?, ?, ?, ?, ?)", deliveries * 2)
        check("X2 same event/recipients in two worlds and two timelines yield six distinct duties",
              db.execute("SELECT * FROM duties ORDER BY world,timeline,recipient").fetchall() == deliveries)


def realm_and_notification(reference, directory):
    init, snapshot, settle = (reference[name] for name in ("initialise_settlement", "snapshot", "settle"))
    path = directory / "joint-realm.sqlite"
    db = sqlite3.connect(path)
    init(db)
    db.execute("PRAGMA foreign_keys=ON")
    with db:
        db.execute("INSERT INTO leases VALUES ('existing-exit','resident-X','realm-exit',1)")
        db.execute("INSERT INTO guarantees VALUES ('visit-X','existing-exit')")
    settle(db, "arrive-a", 12)
    settle(db, "expire-a", 12)
    before = snapshot(db)
    try:
        settle(db, "expire-b", 12, random_cell="realm-new", exit_cell="existing-exit")
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("two visits reserved the same exit cell")
    check("X1 realm arrival competing with an existing exit lease rolls back every table",
          snapshot(db) == before)
    result = settle(db, "expire-b", 12, random_cell="realm-new", exit_cell="new-exit")
    after = snapshot(db)
    check("X1 old and new visits have distinct exit leases committed with landing and outbox",
          result == ("ruptured", "realm-new")
          and db.execute("SELECT * FROM guarantees ORDER BY visit").fetchall()
          == [("visit-B", "new-exit"), ("visit-X", "existing-exit")]
          and db.execute("SELECT cell FROM outbox WHERE event='expire-b'").fetchone() == ("realm-new",))
    # Closing without delivering any notification models a post-commit dispatcher loss.
    db.close()
    with sqlite3.connect(path) as reopened:
        check("X1 authority survives loss of post-commit notification and request replay",
              snapshot(reopened) == after
              and settle(reopened, "expire-b", 99, random_cell="unused") == result
              and snapshot(reopened) == after)
    reopened.close()


def portal_type_matrix():
    schema = json.loads(Path("contracts/scene.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema | {"$ref": "#/$defs/portal",
                                               "required": [], "additionalProperties": True})
    template = dict(portal_id="p", source_scene_id="a", source_anchor=[0, 0, 0],
                    target_scene_id="b", target_spawn_id="s", trigger="step",
                    lifetime="temporary", status="enabled", hidden=False, paired_portal_id=None,
                    edge_id=None, condition_ref=None, lifetime_rule_ref="timed", traversal_duration=7,
                    revision=0, quota_ref=None)
    for kind in ("door", "stairway", "passage", "teleport"):
        allowed = [mode for mode in ("ordinary", "magic")
                   if validator.is_valid(template | {"type": kind, "transit_mode": mode})]
        check(f"X3 timed {kind}: {allowed}",
              allowed == (["magic"] if kind == "teleport" else ["ordinary"]))


if __name__ == "__main__":
    script = Path(__file__).with_name("rc4_probe.py")
    reference = runpy.run_path(str(script))
    work = Path("prototypes/phaser-spike/.work")
    work.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=work, prefix="scene-rc4-independent-") as tmp:
        realm_and_notification(reference, Path(tmp))
    delivery_namespaces()
    portal_type_matrix()
    print("PASS 8 independent rc.4 extension assertions")
