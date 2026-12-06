"""Small offline models for the P0 probes. All records and paths are synthetic."""

import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path


class Rejected(Exception):
    pass


class Interrupted(Exception):
    pass


KEY = "world, timeline, event, recipient, consumer, domain"
KEY_COLUMNS = ", ".join(f"{name.strip()} TEXT NOT NULL" for name in KEY.split(","))
KEY_FILTER = " AND ".join(f"{name.strip()}=?" for name in KEY.split(","))
KEY_VALUES = ", ".join("?" for _ in KEY.split(","))


@contextmanager
def database(path):
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA synchronous=FULL")
        yield connection
    finally:
        connection.close()


def create_world(connection):
    connection.executescript(f"""
        CREATE TABLE state(id INTEGER PRIMARY KEY, position TEXT, phase TEXT,
            quota INTEGER, revision INTEGER, water INTEGER, generation TEXT, timeline TEXT);
        INSERT INTO state VALUES(1, 'source', 'transit', 1, 0, 0, 'g1', 't');
        CREATE TABLE leases(cell TEXT PRIMARY KEY, owner TEXT, purpose TEXT);
        INSERT INTO leases VALUES('source','a','source'), ('target','a','target'),
            ('emergency','a','emergency'), ('exit','a','exit');
        CREATE TABLE agenda(seq INTEGER PRIMARY KEY, tick INTEGER, priority INTEGER,
            acceptance INTEGER, event TEXT UNIQUE);
        INSERT INTO agenda VALUES(1, 10, 0, 1, 'e1'), (2, 10, 1, 1, 'e2');
        CREATE TABLE settled(seq INTEGER PRIMARY KEY REFERENCES agenda, event TEXT UNIQUE,
            random_result TEXT);
        CREATE TABLE history(event TEXT PRIMARY KEY REFERENCES settled(event));
        CREATE TABLE replay(generation TEXT, caller TEXT, cmd TEXT, digest TEXT,
            PRIMARY KEY(generation, caller, cmd));
        CREATE TABLE receipt(generation TEXT, caller TEXT, cmd TEXT, result TEXT,
            PRIMARY KEY(generation, caller, cmd),
            FOREIGN KEY(generation, caller, cmd) REFERENCES replay);
        CREATE TABLE outbox({KEY_COLUMNS}, payload TEXT, stage TEXT,
            PRIMARY KEY({KEY}), FOREIGN KEY(event) REFERENCES history(event));
        CREATE TABLE grant_for(recipient TEXT PRIMARY KEY, allowed INTEGER);
        INSERT INTO grant_for VALUES('A',1),('B',1);
    """)


def create_cognition(connection):
    connection.executescript(f"""
        CREATE TABLE inbox({KEY_COLUMNS}, digest TEXT NOT NULL, PRIMARY KEY({KEY}));
        CREATE TABLE effects({KEY_COLUMNS}, payload TEXT NOT NULL,
            PRIMARY KEY({KEY}), FOREIGN KEY({KEY}) REFERENCES inbox);
        CREATE TABLE persona(version INTEGER, pending INTEGER);
        INSERT INTO persona VALUES(1,0);
        CREATE TABLE persona_history(version INTEGER PRIMARY KEY, data TEXT, digest TEXT);
        CREATE TABLE persona_intent(version INTEGER PRIMARY KEY, approved INTEGER);
    """)


def digest(content):
    return hashlib.sha256(content).hexdigest()


def cut(at, phase):
    if at == phase:
        raise Interrupted(phase)


def settle(connection, seq=1, generation="g1", command="c1", body="fixture",
           fail=None, disclose=True):
    """The fixture agenda supplies one total order and the handler a complete write set."""
    key = generation, "trusted-A", command
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        current_generation, timeline, water = connection.execute(
            "SELECT generation, timeline, water FROM state"
        ).fetchone()
        if current_generation != generation:
            raise Rejected("generation")
        old = connection.execute("SELECT digest FROM replay WHERE "
                                 "generation=? AND caller=? AND cmd=?", key).fetchone()
        if old is not None:
            if old[0] != body:
                raise Rejected("command reuse")
            receipt = connection.execute("SELECT result FROM receipt WHERE "
                                         "generation=? AND caller=? AND cmd=?", key).fetchone()
            return receipt[0] if receipt and disclose else None
        next_event = connection.execute(
            "SELECT seq,event FROM agenda WHERE seq>? ORDER BY tick,priority,acceptance,event LIMIT 1",
            (water,),
        ).fetchone()
        if next_event is None or next_event[0] != seq:
            raise Rejected("prior settlement")
        event = next_event[1]
        connection.execute("UPDATE state SET position='emergency' WHERE id=1")
        cut(fail, "position")
        connection.execute("UPDATE state SET phase='ruptured', quota=0, revision=revision+1")
        connection.execute("DELETE FROM leases WHERE purpose IN ('source','target','exit')")
        connection.execute("UPDATE leases SET purpose='confirmed' WHERE cell='emergency'")
        cut(fail, "leases")
        connection.execute("INSERT INTO settled VALUES(?,?,?)", (seq, event, "emergency"))
        connection.execute("INSERT INTO history VALUES(?)", (event,))
        connection.execute("UPDATE state SET water=?", (seq,))
        cut(fail, "water")
        connection.execute("INSERT INTO replay VALUES(?,?,?,?)", (*key, body))
        connection.execute("INSERT INTO receipt VALUES(?,?,?,?)", (*key, "applied"))
        cut(fail, "receipt")
        for recipient in ("A", "B"):
            for domain in ("memory", "index"):
                out_key = ("w", timeline, event, recipient, "cognition", domain)
                connection.execute(f"INSERT INTO outbox VALUES({KEY_VALUES},?,?)",
                                   (*out_key, "synthetic payload", "pending"))
        if fail == "outbox constraint":
            connection.execute(f"INSERT INTO outbox VALUES({KEY_VALUES},?,?)",
                               (*out_key, "duplicate", "pending"))
        cut(fail, "outbox")
    cut(fail, "after commit")
    return "applied"


def deliver(world, cognition, key, gate, fail=None):
    """A local ordering gate stands in for a coordinated authorization boundary."""
    with gate:
        row = world.execute(f"SELECT payload,stage FROM outbox WHERE {KEY_FILTER}", key).fetchone()
        if row is None:
            raise Rejected("missing obligation")
        payload, stage = row
        consumed = cognition.execute(f"SELECT digest FROM inbox WHERE {KEY_FILTER}", key).fetchone()
        if stage == "denied":
            if consumed:
                raise Rejected("consumed denial")
            return "denied"
        if consumed is None:
            allowed = world.execute("SELECT allowed FROM grant_for WHERE recipient=?",
                                    (key[3],)).fetchone()
            if not allowed or not allowed[0]:
                with world:
                    world.execute(f"UPDATE outbox SET stage='denied' WHERE {KEY_FILTER}", key)
                return "denied"
            with cognition:
                cognition.execute(f"INSERT INTO inbox VALUES({KEY_VALUES},?)",
                                  (*key, digest(payload.encode())))
                cut(fail, "inbox")
                cognition.execute(f"INSERT INTO effects VALUES({KEY_VALUES},?)", (*key, payload))
                cut(fail, "effect")
        elif consumed[0] != digest(payload.encode()):
            raise Rejected("payload changed")
        cut(fail, "before ack")
        with world:
            world.execute(f"UPDATE outbox SET stage='acked' WHERE {KEY_FILTER}", key)
        return "acked"


def validate_cut(world, cognition):
    for db in (world, cognition):
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise Rejected("integrity")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise Rejected("foreign key")
    obligations = {tuple(row[:6]): row[6:] for row in world.execute("SELECT * FROM outbox")}
    inbox = {tuple(row[:6]): row[6] for row in cognition.execute("SELECT * FROM inbox")}
    effects = {tuple(row[:6]): row[6] for row in cognition.execute("SELECT * FROM effects")}
    if inbox.keys() != effects.keys() or not inbox.keys() <= obligations.keys():
        raise Rejected("orphan consumption")
    for key, (payload, stage) in obligations.items():
        if (stage == "acked" and key not in inbox) or (stage == "denied" and key in inbox):
            raise Rejected("invalid acknowledgment")
        if key in inbox and (payload != effects[key] or digest(payload.encode()) != inbox[key]):
            raise Rejected("inconsistent effect")
    if cognition.execute("SELECT pending FROM persona").fetchone()[0]:
        raise Rejected("unsettled personality")


def validate_scene(portal_type, mode, transit, ordinary_realm, claims, agenda, settled, water):
    if (portal_type, mode) not in {
        ("teleport", "magic"), ("door", "ordinary"), ("stairway", "ordinary"), ("passage", "ordinary")
    }:
        raise Rejected("D14")
    if mode == "magic" and transit:
        if not {"source", "target", "emergency"} <= claims.keys():
            raise Rejected("D10")
    if ordinary_realm and "exit" not in claims:
        raise Rejected("D09")
    if len(set(claims.values())) != len(claims):
        raise Rejected("overlapping guarantees")
    if set(agenda[:water]) != set(settled) or not 0 <= water <= len(agenda):
        raise Rejected("watermark gap")


def validate_projection(portals, projection, revision, projection_revision):
    expected = {key: (record["target"], record["spawn"]) for key, record in portals.items()}
    if expected != projection or revision != projection_revision:
        raise Rejected("stale Portal projection")


PERSONA_FILES = ("identity.md", "outlook.md")


def stage_persona(cognition, base, content, version):
    encoded = json.dumps(content, sort_keys=True)
    with cognition:
        cognition.execute("INSERT INTO persona_history VALUES(?,?,?)",
                          (version, encoded, digest(encoded.encode())))
        cognition.execute("INSERT INTO persona_intent VALUES(?,1)", (version,))
        cognition.execute("UPDATE persona SET pending=1")
    (base / f"v{version}").mkdir(exist_ok=True)


def publish_persona(cognition, base, version, fail=None):
    intent = cognition.execute("SELECT approved FROM persona_intent WHERE version=?",
                               (version,)).fetchone()
    if intent != (1,):
        raise Rejected("unapproved update")
    encoded, expected = cognition.execute(
        "SELECT data,digest FROM persona_history WHERE version=?", (version,)
    ).fetchone()
    if digest(encoded.encode()) != expected:
        raise Rejected("intent hash")
    content = json.loads(encoded)
    if set(content) != set(PERSONA_FILES):
        raise Rejected("incomplete intent")
    directory = base / f"v{version}"
    directory.mkdir(exist_ok=True)
    pointer = base / "current"
    if not pointer.exists() or pointer.read_text() != str(version):
        for name in PERSONA_FILES:
            (directory / name).write_text(content[name], encoding="utf-8")
            if name == PERSONA_FILES[0]:
                cut(fail, "partial files")
        if read_files(directory) != content:
            raise Rejected("staging mismatch")
        atomic_pointer(base, "current", str(version))
        cut(fail, "persona pointer")
    if read_files(directory) != content:
        raise Rejected("file set")
    with cognition:
        cognition.execute("UPDATE persona SET version=?,pending=0", (version,))


def read_files(directory):
    return {name: (directory / name).read_text(encoding="utf-8") for name in PERSONA_FILES}


def read_persona(cognition, base):
    version, pending = cognition.execute("SELECT version,pending FROM persona").fetchone()
    if pending or (base / "current").read_text() != str(version):
        raise Rejected("read barrier")
    actual = read_files(base / f"v{version}")
    expected = cognition.execute("SELECT digest FROM persona_history WHERE version=?",
                                 (version,)).fetchone()[0]
    if digest(json.dumps(actual, sort_keys=True).encode()) != expected:
        raise Rejected("file set")
    return actual


def atomic_pointer(base, name, value):
    pending = base / (name + ".tmp")
    pending.write_text(value, encoding="utf-8")
    pending.replace(base / name)


def check_path(raw):
    parts = raw.split("/")
    if len(raw) > 512 or any(
        not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9._-]*", part)
        or part.endswith(".")
        or re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])", part.split(".")[0])
        for part in parts
    ):
        raise Rejected("unsafe path")
    return parts


def validate_files(directory, entries, limit=1048576):
    seen = set()
    total = 0
    actual_files = {p.relative_to(directory).as_posix() for p in directory.rglob("*")
                    if p.is_file() or p.is_symlink()}
    for entry in entries:
        name = entry["path"]
        parts = check_path(name)
        if name.casefold() in seen:
            raise Rejected("duplicate path")
        seen.add(name.casefold())
        path = directory
        for part in parts:
            path = path / part
            if path.is_symlink():
                raise Rejected("symlink")
        if not path.is_file() or path.stat().st_nlink != 1:
            raise Rejected("invalid file")
        size = path.stat().st_size
        total += size
        if total > limit or size != entry["bytes"]:
            raise Rejected("file size")
        content = path.read_bytes()
        if digest(content) != entry["sha256"]:
            raise Rejected("file hash")
        if b"SYNTHETIC_SECRET_MARKER" in content:
            raise Rejected("secret marker")
    if actual_files != {entry["path"] for entry in entries}:
        raise Rejected("unexpected file")


def manifest_boundary(manifest):
    for field in ("snapshot_id", "world_id", "timeline_id", "world_generation"):
        if not isinstance(manifest[field], str) or not manifest[field].strip():
            raise Rejected("empty identity")
    revision = manifest["registry_revision"]
    if manifest["manifest_version"] != 1 or type(revision) is not int or not 0 <= revision <= 2**53-1:
        raise Rejected("version")
    files = {f["path"]: f["role"] for f in manifest["files"]}
    roles = list(files.values())
    if (roles.count("world_db") != 1 or roles.count("validation_report") != 1
            or not {"cognition_db", "personality_file"} <= set(roles)):
        raise Rejected("file roles")
    if files.get(manifest["validation_report"]) != "validation_report":
        raise Rejected("report reference")
    for cursor in manifest["cursors"]:
        if cursor["file"] not in files:
            raise Rejected("cursor reference")


def publish_snapshot(staging, published, manifest, check_cut, fail=None):
    manifest_boundary(manifest)
    validate_files(staging, manifest["files"])
    check_cut()
    cut(fail, "before publish")
    if published.exists():
        raise Rejected("already published")
    (staging / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    staging.rename(published)


def local_recover(connection, entity, cell, expected_revision):
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        stored = connection.execute("SELECT revision FROM state").fetchone()[0]
        if stored != expected_revision:
            raise Rejected("stale preview")
        if connection.execute("SELECT 1 FROM leases WHERE owner=? OR cell=?",
                              (entity, cell)).fetchone():
            raise Rejected("identity or placement conflict")
        connection.execute("INSERT INTO leases VALUES(?,?,'confirmed')", (cell, entity))
        connection.execute("UPDATE state SET revision=revision+1")
        connection.execute("INSERT INTO local_events VALUES(?,?)", (entity, cell))


def install_candidate(base, candidate, validate, fail=None):
    validate(candidate)
    atomic_pointer(base, "phase", "prepared")
    cut(fail, "prepared")
    atomic_pointer(base, "active", candidate)
    cut(fail, "pointer")
    atomic_pointer(base, "phase", "switched")
    cut(fail, "switched")
    atomic_pointer(base, "phase", "open")
    cut(fail, "opened")


def rollback_before_open(base):
    if (base / "phase").read_text() == "open":
        raise Rejected("write enabled")
    atomic_pointer(base, "active", "old")
    atomic_pointer(base, "phase", "rolled-back")


def manage_backup_catalog(connection, principal):
    if connection.execute("SELECT 1 FROM admins WHERE principal=?", (principal,)).fetchone() is None:
        raise Rejected("backup management denied")
    with connection:
        connection.execute("DELETE FROM archives WHERE tier_rank>tier_keep AND milestone=0 AND dependency=0")


def resume_fixture(world, audit, stopped_at, resumed_at):
    if resumed_at < stopped_at:
        raise Rejected("real clock order")
    with audit:
        audit.execute("INSERT INTO downtime VALUES(?,?)", (stopped_at, resumed_at))
    return world.execute("SELECT * FROM clocks").fetchone()
