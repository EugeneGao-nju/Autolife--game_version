"""Small synthetic witnesses. No production interfaces, schemas or services."""
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
import json
from itertools import product


class Rejected(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


def integer(value, low=-(2**31), high=2**31-1):
    require(type(value) in (int, Decimal) and low <= value <= high
            and value == int(value), "integer")
    return int(value)


def exact_json(raw):
    def pairs(items):
        record = dict(items)
        require(len(record) == len(items), "duplicate key")
        return record

    return json.loads(raw, parse_float=Decimal, parse_constant=lambda _: None,
                      object_pairs_hook=pairs)


def cell(position):
    require(isinstance(position, list) and len(position) == 3, "position")
    x, y, z = map(integer, position)
    require(z == 0, "height")
    return x, y


def blueprint(raw, registry, *, limit=8):
    # Synthetic subset: already expanded placements. No template compiler.
    require(len(raw) <= 4096, "payload budget")
    try:
        data = exact_json(raw)
    except (ValueError, RecursionError) as error:
        raise Rejected("invalid JSON") from error
    require(isinstance(data, dict) and data.keys() == {"version", "parts"}, "shape")
    integer(data["version"], 1, 2**53-1)
    parts = data["parts"]
    require(isinstance(parts, list) and len(parts) <= limit, "capacity")
    local = set()
    for part in parts:
        require(isinstance(part, dict)
                and part.keys() == {"id", "definition", "version", "position"}, "part shape")
        name, definition = part["id"], part["definition"]
        require(type(name) is str and name.isidentifier() and name not in local, "local id")
        local.add(name)
        version = integer(part["version"], 1, 2**53-1)
        require(type(definition) is str and (definition, version) in registry, "definition")
        cell(part["position"])
    return data


@dataclass(frozen=True)
class Plot:
    origin: tuple
    size: tuple
    ground: frozenset


def expand(plot, origin, size, fill, *, budget=64):
    x, y = map(integer, origin)
    w, h = (integer(item, 1) for item in size)
    end_x, end_y = integer(x+w), integer(y+h)
    old_x, old_y = plot.origin
    old_w, old_h = plot.size
    require(x <= old_x and y <= old_y
            and end_x >= old_x+old_w and end_y >= old_y+old_h, "shrink")
    require(w*h <= budget, "area budget")
    for fx, fy in fill:
        require(x <= fx < end_x and y <= fy < end_y, "fill bounds")
        require(not (old_x <= fx < old_x+old_w and old_y <= fy < old_y+old_h),
                "fill only new")
    return Plot((x, y), (w, h), plot.ground | frozenset(fill))


def validate_space(ground, footprint, interaction, edge, blocked, occupied, reserved):
    # MAP/ENTITY stand-in. Real versions, rotations and closure are upstream.
    require(set(footprint) <= ground and not set(footprint) & blocked, "footprint")
    require(not set(footprint) & (occupied | reserved), "occupation")
    require(interaction in ground - blocked - set(footprint), "interaction")
    (x, y), (u, v) = sorted(edge)
    require(abs(x-u)+abs(y-v) == 1, "unit edge")
    adjacent = {(x, y), (x-1, y)} if x == u else {(x, y), (x, y-1)}
    require(bool(adjacent & ground), "edge ground")


def check_connection(parent, parents, source, spawn, ground, kind, mode):
    # SCENE stand-in. A parent and ground set are already authorized fixtures.
    require(parent in parents and parents[parent] == "location", "parent")
    require(source in ground and spawn in ground and source != spawn, "anchor")
    require((kind, mode) in {("teleport", "magic"), ("door", "ordinary"),
                             ("passage", "ordinary"), ("stairway", "ordinary")}, "portal")


def emergency(legal, source, target, fallback, protected):
    # legal already represents same-line, enterable non-realm standing cells.
    require(fallback in legal - {source, target} - protected, "emergency")


def jointly_payable(options):
    # Each choice is an authorized directed path witness reduced to
    # (exclusive landing, service opportunity). Finite resources share a key.
    # Upstream regressions exercise path search, expiry, continuity and fairness.
    for choices in product(*options):
        landings = {landing for landing, _ in choices}
        services = {service for _, service in choices}
        if len(landings) == len(choices) == len(services):
            return True
    return False


def authorize(authenticated, stated_actor, rights, needed):
    require(authenticated == stated_actor and needed in rights, "unauthorized")


def project(allowed, public, *, private):
    # Identical public outcome for absent and inaccessible records.
    return public if allowed else {"error": "unavailable"}


def elapsed(tick, delta, online):
    return tick + delta if online else tick


TABLES = (
    "meta", "stock", "projects", "leases", "map_state", "scene_state",
    "entities", "actions", "protections", "pending", "history", "receipts", "outbox", "mapped",
)


def fixture(db, timeline="line-a", generation="g1"):
    db.executescript("""
        CREATE TABLE meta (line TEXT, generation TEXT, watermark INTEGER);
        CREATE TABLE stock (qty INTEGER CHECK(qty >= 0));
        CREATE TABLE projects (id TEXT PRIMARY KEY, completed INTEGER, status TEXT);
        CREATE TABLE leases (id TEXT PRIMARY KEY, qty INTEGER);
        CREATE TABLE map_state (stage TEXT PRIMARY KEY, revision INTEGER);
        CREATE TABLE scene_state (stage TEXT PRIMARY KEY, revision INTEGER);
        CREATE TABLE entities (stage TEXT PRIMARY KEY);
        CREATE TABLE actions (stage TEXT PRIMARY KEY, terminal TEXT);
        CREATE TABLE protections (name TEXT PRIMARY KEY, cell TEXT UNIQUE);
        CREATE TABLE pending (seq INTEGER PRIMARY KEY, event_tick INTEGER, priority INTEGER,
                              project TEXT REFERENCES projects(id));
        CREATE TABLE history (stage TEXT PRIMARY KEY);
        CREATE TABLE receipts (line TEXT, generation TEXT, actor TEXT, command TEXT,
                               value TEXT, stage TEXT,
                               PRIMARY KEY(line, generation, actor, command));
        CREATE TABLE outbox (world TEXT, line TEXT, event TEXT, recipient TEXT,
                             kind TEXT, effect TEXT,
                             PRIMARY KEY(world, line, event, recipient, kind, effect));
        CREATE TABLE mapped (line TEXT, source TEXT, purpose TEXT,
                             PRIMARY KEY(line, source, purpose));
        INSERT INTO stock VALUES (3);
        INSERT INTO protections VALUES ('exit', 'old');
    """)
    db.execute("INSERT INTO meta VALUES (?, ?, 0)", (timeline, generation))
    db.commit()


@contextmanager
def write(db):
    db.execute("BEGIN IMMEDIATE")
    with db:
        yield


def snapshot(db):
    return {table: db.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
            for table in TABLES}


def reserve(db, project, quantity):
    with write(db):
        available, = db.execute(
            "SELECT qty - (SELECT coalesce(sum(qty), 0) FROM leases) FROM stock"
        ).fetchone()
        require(0 < quantity <= available, "resource")
        db.execute("INSERT INTO projects VALUES (?, 0, 'accepted')", (project,))
        db.execute("INSERT INTO leases VALUES (?, ?)", (project, quantity))


def cancel(db, project):
    with write(db):
        changed = db.execute("UPDATE projects SET status='cancelled' WHERE id=? "
                             "AND status IN ('accepted','executing')", (project,))
        require(changed.rowcount == 1, "project")
        db.execute("DELETE FROM leases WHERE id=?", (project,))
        db.execute("DELETE FROM pending WHERE project=?", (project,))


def settle(db, scope, actor, command, content, seq, now, *, allowed=True,
           fail_after=None, worker_online=True, expected=None, dependencies=None):
    """ACTION, TIME, RESOURCE and PERSISTENCE stand-ins in one SQLite commit."""
    packed = json.dumps(content, sort_keys=True, separators=(",", ":"))
    project, stage, cost, last = (content[k] for k in ("project", "stage", "cost", "last"))

    def fail(step):
        if step == fail_after:
            raise RuntimeError(step)

    with write(db):
        current = db.execute("SELECT line, generation FROM meta").fetchone()
        require(current == scope, "scope")
        receipt = db.execute(
            "SELECT value, stage FROM receipts WHERE line=? AND generation=? AND actor=? AND command=?",
            (*scope, actor, command),
        ).fetchone()
        require(allowed, "unauthorized")
        if receipt:
            require(receipt[0] == packed, "command reused")
            return receipt[1]
        require(expected == dependencies, "dependencies")
        first = db.execute("SELECT seq, event_tick, project FROM pending "
                           "ORDER BY event_tick, priority, seq LIMIT 1").fetchone()
        require(worker_online and first is not None and first[0] == seq and first[1] <= now
                and first[2] == project,
                "effective order")
        lease = db.execute("SELECT qty FROM leases WHERE id=?", (project,)).fetchone()
        require(lease and 0 < cost <= lease[0], "lease")
        if "source" in content:
            db.execute("INSERT INTO mapped VALUES (?, ?, 'book')", (scope[0], content["source"]))
        db.execute("INSERT INTO map_state VALUES (?, ?)", (stage, seq))
        db.execute("INSERT INTO scene_state VALUES (?, ?)", (stage, seq))
        db.execute("INSERT INTO entities VALUES (?)", (stage,))
        fail("world")
        db.execute("UPDATE stock SET qty=qty-?", (cost,))
        db.execute("UPDATE leases SET qty=qty-? WHERE id=?", (cost, project))
        if last:
            db.execute("DELETE FROM leases WHERE id=?", (project,))
        db.execute("UPDATE projects SET completed=completed+1, status=? WHERE id=?",
                   ("completed" if last else "executing", project))
        db.execute("INSERT INTO actions VALUES (?, 'applied')", (stage,))
        db.execute("UPDATE protections SET cell=? WHERE name='exit'", (stage,))
        fail("state")
        db.execute("DELETE FROM pending WHERE seq=?", (seq,))
        db.execute("UPDATE meta SET watermark=watermark+1")
        db.execute("INSERT INTO history VALUES (?)", (stage,))
        fail("watermark")
        db.execute("INSERT INTO receipts VALUES (?, ?, ?, ?, ?, ?)",
                   (*scope, actor, command, packed, stage))
        fail("receipt")
        for recipient in ("reader-a", "reader-b"):
            db.execute("INSERT INTO outbox VALUES ('world', ?, ?, ?, 'observation', 'fact')",
                       (scope[0], stage, recipient))
        fail("outbox")
    return stage


def mapping_source(event, registered):
    require(event["kind"] in registered and event["actual"] is True, "source")
    return event["id"]
