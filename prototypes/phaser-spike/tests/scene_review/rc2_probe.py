"""Offline P0 scene design probes. Run from the repository root."""
import json
import re
import sqlite3
import subprocess
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
from importlib.metadata import version
from itertools import permutations
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator

CANDIDATE = "80fade6a9ecc68b70295273d62d1003c5e5c0a7e"
RC1 = "624e382c946cabac3d71c6cb93f9ee60816c7e76"
REVIEW = "8cc2e425eb4daab0f5e93f5fde2a86c7811b7c00"
MAX_REV = 2**53 - 1


def git_text(sha, path):
    return subprocess.check_output(["git", "show", f"{sha}:{path}"], text=True)


def js(expression):
    return json.loads(subprocess.check_output(["node", "-p", expression], text=True))


def schema_probes():
    schema = json.loads(git_text(CANDIDATE, "contracts/scene.schema.json"))
    Draft202012Validator.check_schema(schema)
    refs = set()

    def inspect(node):
        if isinstance(node, dict):
            if "$ref" in node:
                ref = node["$ref"]
                assert ref.startswith("#/")
                target = schema
                for token in ref[2:].split("/"):
                    target = target[token.replace("~1", "/").replace("~0", "~")]
                assert isinstance(target, dict)
                refs.add(ref)
            for value in node.values():
                inspect(value)
        elif isinstance(node, list):
            for value in node:
                inspect(value)

    inspect(schema)
    validator = Draft202012Validator(schema)
    scene = dict(scene_id="A", location_id="L", map_instance_id="mA", name="same",
                 shape="indoor", tags=[], origin="initial", existence="existing",
                 runtime="active", scene_revision=0, policy_ref=None, environment_ref=None)
    portal = dict(portal_id="p", source_scene_id="A", source_anchor=[-2**31, 2**31 - 1, 0],
                  target_scene_id="B", target_spawn_id="s", type="teleport", trigger="step",
                  lifetime="permanent", status="enabled", hidden=True, paired_portal_id=None,
                  edge_id=None, condition_ref=None, lifetime_rule_ref=None, traversal_duration=0,
                  revision=0, quota_ref=None)
    record = dict(schema_version=2, world_id="w", timeline_id="t", world_generation="g",
                  registry_revision=0, realm_root_region_id=None,
                  regions=[dict(region_id="R", name="region", kind="normal")],
                  locations=[dict(location_id="L", region_id="R", name="location", kind="normal")],
                  scenes=[scene, scene | dict(scene_id="B", map_instance_id="mB")],
                  groups=[], portals=[portal], tombstones=[], realms=[], quotas=[])
    counts = Counter()

    def trial(category, label, edit, expected=None):
        data = deepcopy(record)
        edit(data)
        errors = list(validator.iter_errors(data))
        if expected is None:
            assert not errors, (label, errors)
        else:
            assert expected in {error.validator for error in errors}, (label, errors)
        counts[category] += 1
        paths = ", ".join(dict.fromkeys(
            "/" + "/".join(map(str, error.absolute_path)) + " " + error.validator
            for error in errors))
        print(category, label, paths or "L1 accepted")

    def two_portals(data, shared):
        data["portals"][0].update(lifetime="single_use", quota_ref="Q1", paired_portal_id="p2")
        data["portals"].append(data["portals"][0] | dict(
            portal_id="p2", source_scene_id="B", target_scene_id="A",
            paired_portal_id="p", quota_ref="Q1" if shared else "Q2"))
        data["quotas"] = [dict(quota_id=ident, remaining=1, reserved=0, revision=MAX_REV)
                          for ident in (("Q1",) if shared else ("Q1", "Q2"))]

    def realms(data):
        data.update(realm_root_region_id="R")
        data["regions"][0]["kind"] = data["locations"][0]["kind"] = "realm"
        data["realms"].append(dict(realm_id="realm", location_id="L", scene_ids=["A", "B"],
                                   exit_policy_ref="policy", generation_event_id="event"))

    def tombstone(kind, ident):
        return dict(object_type=kind, object_id=ident, last_known_name="old",
                    deleted_event_id="deleted", successor_scene_ids=[], archive_ref=None)

    def empty(data):
        for field in ("regions", "locations", "scenes", "portals"):
            data[field].clear()

    print("META", len(refs), "local refs", "jsonschema", version("jsonschema"))
    trial("POS", "same names and int32 extrema", lambda d: None)
    trial("POS", "empty registry", empty)
    trial("POS", "dormant archive", lambda d: (
        d["scenes"][1].update(existence="archived", runtime="dormant"), d["portals"].clear()))
    for trigger in ("step", "conditional", "forced"):
        trial("POS", f"periodic {trigger}", lambda d: d["portals"][0].update(
            trigger=trigger, condition_ref="c" if trigger != "step" else None,
            lifetime="periodic", lifetime_rule_ref="clock"))
    for shared in (False, True):
        trial("POS", f"paired quota shared={shared}", lambda d: two_portals(d, shared))
    trial("POS", "realm root and complete member list", realms)
    trial("POS", "three tombstone kinds", lambda d: d["tombstones"].extend(
        tombstone(kind, kind + "-old") for kind in ("region", "location", "scene")))
    trial("POS", "all revision maxima", lambda d: (
        two_portals(d, True), d.update(registry_revision=MAX_REV),
        d["scenes"][0].update(scene_revision=MAX_REV),
        d["portals"][0].update(revision=MAX_REV, traversal_duration=MAX_REV)))

    invalid = [
        ("schema_version=1", lambda d: d.update(schema_version=1), "const"),
        ("unexpected root", lambda d: d.update(privileged=True), "additionalProperties"),
        ("unexpected scene attribute", lambda d: d["scenes"][0].update(extra=1), "additionalProperties"),
        ("missing generation", lambda d: d.pop("world_generation"), "required"),
        ("missing spawn", lambda d: d["portals"][0].pop("target_spawn_id"), "required"),
        ("unknown trigger", lambda d: d["portals"][0].update(trigger="other"), "enum"),
        ("missing time rule", lambda d: d["portals"][0].update(lifetime="temporary"), "type"),
        ("blank ID", lambda d: d["scenes"][0].update(scene_id=" \t "), "pattern"),
        ("archived active", lambda d: d["scenes"][1].update(existence="archived"), "const"),
        ("permanent expired", lambda d: d["portals"][0].update(status="expired"), "enum"),
        ("permanent consumed", lambda d: d["portals"][0].update(status="consumed"), "enum"),
        ("single_use missing quota", lambda d: d["portals"][0].update(lifetime="single_use"), "type"),
        ("non-single_use quota", lambda d: d["portals"][0].update(quota_ref="Q1"), "type"),
        ("empty realm", lambda d: (realms(d), d["realms"][0].update(scene_ids=[])), "minItems"),
        ("exact duplicate", lambda d: d["scenes"].append(d["scenes"][0]), "uniqueItems"),
        ("old tombstone field", lambda d: d["tombstones"].append({"scene_id": "old"}), "required"),
        ("typed realm root", lambda d: d.update(realm_root_region_id=50), "anyOf"),
    ]
    for trigger in ("conditional", "forced"):
        invalid.append((trigger + " null rule", lambda d, trigger=trigger:
                        d["portals"][0].update(trigger=trigger), "type"))
    for coordinate, keyword in (([2**31, 0, 0], "maximum"), ([-2**31-1, 0, 0], "minimum"),
                                ([0.5, 0, 0], "type"), ([True, 0, 0], "type"),
                                ([0, 0, 1], "const"), ([0, 0, 0, 0], "items")):
        invalid.append((str(coordinate), lambda d, coordinate=coordinate:
                        d["portals"][0].update(source_anchor=coordinate), keyword))
    selectors = [("registry_revision", lambda d: d), ("scene_revision", lambda d: d["scenes"][0]),
                 ("revision", lambda d: d["portals"][0]),
                 ("traversal_duration", lambda d: d["portals"][0])]
    for field, selector in selectors:
        for value, keyword in ((-1, "minimum"), (MAX_REV + 1, "maximum")):
            invalid.append((f"{field}={value}", lambda d, f=field, s=selector, v=value:
                            s(d).update({f: v}), keyword))
    for field in ("remaining", "reserved", "revision"):
        invalid.append((f"quota {field} too high", lambda d, f=field: (
            two_portals(d, True), d["quotas"][0].update({f: MAX_REV + 1})), "maximum"))
    for label, edit, expected in invalid:
        trial("NEG", label, edit, expected)

    boundary = [
        ("duplicate stable ID", lambda d: d["scenes"].append(scene | dict(name="other"))),
        ("orphan parent", lambda d: d["locations"][0].update(region_id="missing")),
        ("shared map", lambda d: d["scenes"][1].update(map_instance_id="mA")),
        ("enabled into archive", lambda d:
         d["scenes"][1].update(existence="archived", runtime="dormant")),
        ("dangling pair and spawn", lambda d:
         d["portals"][0].update(paired_portal_id="missing", target_spawn_id="missing")),
        ("live identity tombstoned", lambda d: d["tombstones"].append(tombstone("scene", "A"))),
        ("realm root points at normal region", lambda d: d.update(realm_root_region_id="R")),
        ("realm membership incomplete", lambda d: (realms(d), d["realms"][0].update(scene_ids=["B"]))),
        ("quota missing", lambda d: (two_portals(d, True), d["quotas"].clear())),
        ("quota overreserved", lambda d: (two_portals(d, True), d["quotas"][0].update(reserved=2))),
        ("expired single_use no lifetime rule", lambda d: (
            two_portals(d, True), d["portals"][0].update(status="expired"))),
    ]
    for label, edit in boundary:
        trial("SEM", label, edit)
    # A JS parse can erase the fraction before schema validation.
    fractional = json.loads("9007199254740991.1", parse_float=Decimal)
    assert not fractional == MAX_REV
    assert js("JSON.stringify(JSON.parse('9007199254740991.1'))") == MAX_REV
    assert js("JSON.parse('9007199254740992') === JSON.parse('9007199254740993')")
    assert js(r"JSON.stringify(/\S/.test('\u0085'))") and not re.search(r"\S", "\u0085")
    print("C01 maximum fixed at L1; raw fractional JSON and whitespace diff remain")
    print("SCHEMA COUNTS", dict(counts))


def reachable(edges, start):
    visited = set()
    pending = [start]
    while pending:
        node = pending.pop()
        if node not in visited:
            visited.add(node)
            pending.extend(b for a, b in edges if a == node)
    return visited


def realm_and_route():
    baseline = {("O", "A"), ("A", "B"), ("A", "O")}
    assert "O" in reachable(baseline, "A") and "O" not in reachable(baseline, "B")
    # Distinct entry and exit anchors in one scene represent the intervening floor/wall.
    edges = {("O", "A-in"), ("A-in", "A-out"), ("A-out", "O"), ("B", "A-in")}
    assert all("O" in reachable(edges, state) for state in ("A-in", "A-out", "B"))
    for changed in (("A-in", "A-out"), ("A-out", "O")):
        assert "O" not in reachable(edges - {changed}, "B")
    assert "O" in reachable(edges - {("O", "A-in")}, "B")  # expired arrival edge only
    assert "O" not in reachable(set(), "A-in")            # expired arrival and only exit
    assert "O" in reachable({("B", "O")}, "B")            # no way in, independent way out
    # Every occupant individually has a path, but two require the same one-shot claim.
    occupants = ("A-in", "B")
    eligible_exits = {actor: {"single-claim"} if "O" in reachable(edges, actor) else set()
                      for actor in occupants}
    assert all(eligible_exits.values())
    assert not any(a != b for a in eligible_exits["A-in"] for b in eligible_exits["B"])

    def can_interact(state, distance, visible):
        return state == "confirmed_road" and distance <= 1 and visible

    assert can_interact("confirmed_road", 1, True)
    assert not can_interact("abstract_transit", 1, True)
    assert not can_interact("confirmed_road", 1, False)
    assert "O" not in reachable({("B", "A-in"), ("A-out", "O")}, "B")
    assert "O" not in reachable({("B", "A-in")}, "B")  # never add authority-only shortcut
    print("C02/C03 graph: one-way dead end, walls/locks, permission/entry expiry, external exit, no entry")
    print("N01 per-actor reachability over a single remaining claim fails a two-actor joint guarantee")
    print("RC2-12 road/abstract and graph/local/known-route model")


def sqlite_transit():
    work = Path("prototypes/phaser-spike/.work")
    work.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=work, prefix="scene-rc2-") as tmp:
        db_file = Path(tmp) / "transit.sqlite"
        db = sqlite3.connect(db_file)
        db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE scene(id TEXT PRIMARY KEY);
            INSERT INTO scene VALUES('src'),('dst');
            CREATE TABLE cells(scene TEXT REFERENCES scene(id), pos INTEGER, actor TEXT,
                               mode TEXT CHECK(mode IN ('confirmed','held','reserved')),
                               PRIMARY KEY(scene,pos));
            CREATE UNIQUE INDEX one_claim_per_mode ON cells(actor,mode);
            CREATE TABLE actions(id TEXT PRIMARY KEY, actor TEXT, generation TEXT, state TEXT);
            INSERT INTO cells VALUES('src',0,'hero','confirmed'),('dst',1,'other','confirmed');
        """)

        def rejected(sql):
            try:
                with db:
                    db.execute(sql)
            except sqlite3.IntegrityError:
                return
            raise AssertionError(sql)

        try:
            with db:
                db.execute("DELETE FROM cells WHERE actor='hero'")
                db.execute("INSERT INTO cells VALUES('src',0,'other2','confirmed')")
                db.execute("INSERT INTO cells VALUES('src',0,'hero','confirmed')")
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("rc.1 lost source should reproduce C04")

        def accept(action, target=0):
            with db:
                if not db.execute("INSERT OR IGNORE INTO actions VALUES(?,'hero','g','transit')",
                                  (action,)).rowcount:
                    return False
                assert db.execute(
                    "UPDATE cells SET mode='held' WHERE actor='hero' AND mode='confirmed'"
                ).rowcount == 1
                db.execute("INSERT INTO cells VALUES('dst',?,'hero','reserved')", (target,))
            return True

        def finish(action, generation, arrive, injected=False):
            with db:
                phase = "arrived" if arrive else "cancelled"
                if not db.execute("UPDATE actions SET state=? WHERE id=? AND generation=? AND state='transit'",
                                  (phase, action, generation)).rowcount:
                    return False
                primary, replacement = ("held", "reserved") if arrive else ("reserved", "held")
                assert db.execute("DELETE FROM cells WHERE actor='hero' AND mode=?", (primary,)).rowcount == 1
                if injected:
                    raise RuntimeError("injected between release and commit")
                assert db.execute("UPDATE cells SET mode='confirmed' WHERE actor='hero' AND mode=?",
                                  (replacement,)).rowcount == 1
            return True

        try:
            accept("occupied", 1)
        except sqlite3.IntegrityError:
            assert db.execute("SELECT count(*) FROM actions").fetchone() == (0,)
        else:
            raise AssertionError("occupied target admitted")
        assert accept("first") and not accept("first")
        rejected("INSERT INTO cells VALUES('src',0,'rival','confirmed')")
        rejected("INSERT INTO cells VALUES('dst',0,'rival','confirmed')")
        rejected("DELETE FROM scene WHERE id='src'")
        rejected("DELETE FROM scene WHERE id='dst'")
        db.close()
        db = sqlite3.connect(db_file)
        db.execute("PRAGMA foreign_keys=ON")
        assert not finish("first", "old", False)
        try:
            finish("first", "g", True, injected=True)
        except RuntimeError:
            assert db.execute("SELECT state FROM actions WHERE id='first'").fetchone() == ("transit",)
            assert db.execute("SELECT count(*) FROM cells WHERE actor='hero'").fetchone() == (2,)
        else:
            raise AssertionError("missing rollback test")
        assert finish("first", "g", False) and not finish("first", "g", True)
        assert db.execute("SELECT scene, mode FROM cells WHERE actor='hero'").fetchall() == [("src", "confirmed")]
        assert accept("second") and not finish("first", "g", False)
        assert finish("second", "g", True) and not finish("second", "g", True)
        assert db.execute("SELECT scene, mode FROM cells WHERE actor='hero'").fetchall() == [("dst", "confirmed")]
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        db.close()
    print("C04 SQLite: old conflict; held source, occupied target, delete rejection, reopen, replay, rollback, arrive/cancel")


def archive_model():
    current = {
        "npc": ("src", 0, {"body": "b1", "inventory": ["bag", ["book"]], "memory": ["m"], "remaining": 2}),
        "smart": ("src", 1, {"body": "b2", "inventory": [], "memory": ["m2"], "remaining": 3}),
        "zero": ("src", 2, {"body": "b0", "inventory": ["journal"], "memory": ["m0"]}),
        "explorer": ("src", 3, {"body": "b3", "inventory": [], "memory": []}),
    }

    def plan(options, shared=False):
        if shared:
            return None
        for a, b in permutations(sorted(set().union(*options.values())), 2):
            if a in options["zero"] and b in options["explorer"]:
                return {"zero": a, "explorer": b}
        return None

    def archive(options, shared=False):
        allocation = plan(options, shared)
        if allocation is None:
            return None
        after = deepcopy(current)
        for name in ("npc", "smart"):
            _, _, payload = after[name]
            after[name] = (None, None, payload | {"mode": "frozen"})
        for name, (scene_id, cell) in allocation.items():
            after[name] = (scene_id, cell, after[name][2])
        return after

    x, y = ("nearest-scene", 0), ("nearest-scene", 1)
    options = {"zero": {x, y}, "explorer": {x}}
    first_fit = min(options["zero"])
    assert first_fit == x and not (options["explorer"] - {first_fit}) and plan(options)
    old = deepcopy(current)
    assert archive({"zero": {x}, "explorer": {x}}) is None and current == old
    assert archive(options, shared=True) is None and current == old
    after = archive(options)
    assert after["zero"][:2] == y and after["explorer"][:2] == x
    for name in ("npc", "smart"):
        assert after[name][:2] == (None, None) and after[name][2]["mode"] == "frozen"
        assert all(after[name][2][k] == old[name][2][k] for k in ("body", "memory", "inventory", "remaining"))
    # Resume only remaining world-clock time; no new experience during freeze.
    resumed = deepcopy(after)
    frozen = resumed["npc"][2]
    assert 80 + frozen["remaining"] == 82 and frozen["memory"] == ["m"]
    resumed["npc"] = ("src", 0, {k: v for k, v in frozen.items() if k != "mode"})
    assert resumed["npc"][2]["body"] == "b1" and resumed["zero"] == after["zero"]
    moved = "journal" in resumed["zero"][2]["inventory"] and resumed["zero"][0] != "src"
    assert moved  # C05: local archive-era snapshot cannot reattach this item to src.
    print("D04 model: frozen same identity/body/memory/inventory and remaining time; valid distinct ancestor landings")
    print("N02 deterministic greedy may reject feasible archive; no-place/shared-object cases roll back; C05 retained")


def rupture_model():
    clock, expiry, arrival = 10, 10, 10
    assert not 9 >= expiry and clock >= expiry  # paused/stopped clock stays at 9
    def scheduled_first(due, expires):
        return "rupture" if expires <= due else "arrive"

    assert scheduled_first(arrival, expiry) == "rupture"
    late_worker = 12
    snapshot_first = "rupture" if late_worker >= expiry else "arrive"
    assert scheduled_first(8, expiry) == "arrive" and snapshot_first == "rupture"
    good = dict(id="safe", live=True, same_timeline=True, walkable=True, permitted=True,
                free=True, unreserved=True, exits=True)
    options = [good, good | {"id": "also-safe"}]
    options += [good | {key: False, "id": key} for key in good if key != "id"]

    def eligible(rows):
        return sorted(row["id"] for row in rows if all(v for k, v in row.items() if k != "id"))

    receipts, effects, held = {}, [], {"Q": "flight"}

    def settle(command, rows, invalidated=None):
        if command in receipts:
            return receipts[command]
        candidates = eligible(rows)
        if invalidated is not None:
            candidates = eligible([row for row in rows if row["id"] != invalidated])
        result = Random(5).choice(candidates) if candidates else "source-held"
        held.pop("Q", None)
        effects.append(("rupture", result))
        receipts[command] = result
        return result

    assert eligible(options) == ["also-safe", "safe"]
    assert settle("flight", options, invalidated="safe") == "also-safe"
    saved = json.dumps(receipts)
    receipts.clear()
    receipts.update(json.loads(saved))
    assert settle("flight", []) == "also-safe" and len(effects) == 1 and not held
    assert settle("empty", options[2:]) == "source-held"
    assert len(effects) == 2
    animation_failed = True
    authorized_observer = False
    assert animation_failed and receipts["flight"] == "also-safe"
    assert [event for event in effects if authorized_observer] == []
    shared, independent = ("Q", "Q"), ("Q1", "Q2")
    assert len(set(shared)) == 1 and len(set(independent)) == 2
    # The candidate description admits engines using current tick or settlement order
    # unless the delayed-due case is specified.
    assert late_worker >= expiry > 8
    # Empty authorized set plus a source that cannot legally remain requires a joint policy.
    legal_after_hard_revoke = eligible(options[2:])
    assert not legal_after_hard_revoke and "source-held" not in legal_after_hard_revoke
    print("D06 model: tie, paused clock, legal candidate filters, stale candidate, replay, empty return, privacy")
    print("N03 delayed worker due=8/expiry=10/worker=12 leaves semantic ordering to specify")
    print("N03 geometric source claim alone cannot prove a hard-revocation fallback")
    print("D07 model: shared versus independent account IDs; rupture releases an unconsumed reservation")


def projection_and_delivery():
    a = dict(world_revision=12, hidden=["X"], visible=["S"])
    b = dict(world_revision=13, hidden=["X", "Y"], visible=["S"])

    def public(world, principal="player", active=True, query="scene"):
        allowed = world["visible"] if active else []
        data = {"visible": allowed}
        digest = sha256(json.dumps([principal, active, data], sort_keys=True).encode()).hexdigest()
        return dict(body=data, version=digest, cursor=digest, etag=digest,
                    status=200 if query == "scene" and active else 404,
                    error=None if query == "scene" and active else "NOT_FOUND",
                    path=1 if query == "scene" and active else None,
                    preload=["/authorized/S"] if active else [],
                    receipt=["S"] if active else [], cache_partition=(principal, active))

    assert ({"visible": a["visible"], "v": a["world_revision"]} !=
            {"visible": b["visible"], "v": b["world_revision"]})
    for query in ("scene", "unknown", "forbidden"):
        assert public(a, query=query) == public(b, query=query)
    assert public(a, query="unknown") == public(a, query="forbidden")
    assert public(a)["etag"] != public(a, active=False)["etag"]
    assert public(a, active=False)["receipt"] == public(a, active=False)["preload"] == []
    assert public(a, "admin")["cache_partition"] != public(a)["cache_partition"]
    # Cached or bearer-only asset access bypasses a perfectly filtered list.
    stale_url = public(a)["preload"][0]
    assert stale_url in public(a)["preload"] and stale_url not in public(a, active=False)["preload"]
    issued_assets = {stale_url: 120}
    request_time = 90
    bearer_only = request_time < issued_assets[stale_url]
    reauthorized = bearer_only and stale_url in public(a, active=False)["preload"]
    assert bearer_only and not reauthorized
    # Current view equality does not imply generation-safe or scope-safe write tokens.
    restored = a | {"world_revision": 0, "generation": "new"}
    assert public(a)["version"] == public(restored)["version"]

    # Under a shared consumer role and effect domain, two residents collide unless
    # the inbox or consumer key is also scoped to the actual recipient.
    event = ("w", "t", "e", "resident", "memory")
    persisted = {event}
    assert event in persisted and ("w", "fork", *event[2:]) not in persisted
    intended = {(event, "resident-a"), (event, "resident-b")}
    assert len(intended) == 2 and len({key for key, _ in intended}) == 1
    print("C06 public-view differential: equal body/version/cursor/status/error/ETag/path/cache/preload/receipt")
    print("N04 old asset URL, old generation write token and current visibility need separate validation")
    print("N05 dedup consumer role alone has a collision for two recipients on a shared inbox")


def quota_and_projection_contract():
    def accept(quotas, ident):
        q = quotas[ident]
        if q["reserved"] >= q["remaining"]:
            return False
        q["reserved"] += 1
        return True

    quotas = {"Q": {"remaining": 1, "reserved": 0}, "Q2": {"remaining": 1, "reserved": 0}}
    assert accept(quotas, "Q") and not accept(quotas, "Q") and accept(quotas, "Q2")
    quotas["Q"]["reserved"] -= 1  # rupture does not consume the available count
    assert accept(quotas, "Q")
    quotas["Q"]["reserved"] -= 1
    quotas["Q"]["remaining"] -= 1
    assert quotas["Q"] == {"remaining": 0, "reserved": 0}

    portal = dict(id="p", position=[0, 0, 0], target_scene="B", target_spawn="spawn")
    map_schema = json.loads(git_text(CANDIDATE, "contracts/map.schema.json"))
    map_portal = map_schema["properties"]["portals"]["items"]
    assert Draft202012Validator(map_portal).is_valid(portal)
    assert not Draft202012Validator(map_portal).is_valid(portal | {"registry_revision": 4})
    extensions = [portal | {"hidden": True, "trigger": "forced"}, portal | {"hidden": False, "trigger": "step"}]
    assert {key: extensions[0][key] for key in portal} == {key: extensions[1][key] for key in portal}
    print("R04 frozen template Portal shape accepts legacy fields; different authoritative extensions project identically")
    print("D07 quota reference model: shared capacity blocks second, independent accepts, release/consume separated")


def trace_and_gates():
    acceptance = git_text(CANDIDATE, "docs/test/SCENE_ACCEPTANCE.md")
    trace = git_text(CANDIDATE, "docs/test/SCENE_RC2_TRACEABILITY.md")
    resolution = git_text(CANDIDATE, "docs/design/SCENE_REVIEW_RESOLUTION.md")
    command = git_text(CANDIDATE, "docs/design/SCENE_COMMAND_CONTRACT.md")
    decisions_path = "docs/design/SCENE_DECISIONS.md"
    decisions = git_text(CANDIDATE, decisions_path)
    assert decisions == git_text(RC1, decisions_path)
    ids = re.findall(r"^\|(S\d{4})\|", decisions, re.M)
    original = git_text(REVIEW, "docs/test/SCENE_DECISION_TRACEABILITY.md")
    current = re.findall(r"^\|(S\d{4})\|([^|]+)\|([^|]+)\|([^|]+)\|", trace, re.M)
    rc_cases = set(re.findall(r"^\|(RC2-\d{2})\|", acceptance, re.M))
    supplements = re.findall(r"^\|(D\d{2})\|", resolution, re.M)
    assert len(set(ids)) == len(ids) == 180 and [row[0] for row in current] == ids
    assert list(Counter(item[:3] for item in ids).values()) == [8, 12, 16, 18, 18, 22, 22, 20, 22, 22]
    assert supplements == [f"D{i:02d}" for i in range(1, 9)]
    assert rc_cases == {f"RC2-{i:02d}" for i in range(1, 17)}
    original_rows = dict(re.findall(r"^\| (S\d{4}) [^|]*\|[^|]*\|[^|]*\| ([DPOB] · [^|]+)\|", original, re.M))
    assert len(original_rows) == 180
    statuses = Counter()
    used = set()
    for decision, _, tests, finding in current:
        assert finding.strip() == original_rows[decision].strip()
        statuses[finding[0]] += 1
        actual_tests = set(re.findall(r"RC2-\d{2}", tests))
        assert actual_tests <= rc_cases
        if finding[0] in "PBO":
            assert actual_tests
        used |= actual_tests
    assert statuses == Counter(D=64, P=101, B=13, O=2)
    assert "RC2-12" in next(row[2] for row in current if row[0] == "S0416")
    assert "RC2-12" in next(row[2] for row in current if row[0] == "S0410")
    assert "G-S04A 未过不开放真实查询、预取或相关回执" in command
    assert re.search(r"^\|G-S04A\|P2.*\|任何真实角色查询/预取/相关回执\|", acceptance, re.M)
    assert re.search(r"^\|G-S04B\|P3.*依赖 G-S04A", acceptance, re.M)
    assert "P3 合成 tombstone" in acceptance and "完整联合恢复、局部恢复、独立分支分别验证" in acceptance
    # Validate spellings and map semantics of internal example envelopes.
    examples = [json.loads(raw) for raw in re.findall(r"(\{.*\})$", resolution, re.M)]
    assert len(examples) == 5 and all("world_generation" in e for e in examples)
    single, multiple, applied, rejected, accepted = examples
    assert "expected_revision" in single and "expected_scene_revisions" not in single
    assert "expected_scene_revisions" in multiple and "expected_revision" not in multiple
    assert "expected_dependencies" in multiple and "scene_revisions" in applied
    assert rejected["error_code"] == "REVISION_CONFLICT" and accepted["status"] == "accepted"
    print("TRACE", len(ids), dict(statuses), len(supplements), len(rc_cases),
          "RC2 IDs not named by decision rows", sorted(rc_cases - used))
    print("GATES G-S04A before role APIs; G-S04B depends on A; synthetic P3; three P6 modes")
    print("WIRE five internal JSON examples conform on map field names present")


if __name__ == "__main__":
    schema_probes()
    realm_and_route()
    sqlite_transit()
    archive_model()
    rupture_model()
    projection_and_delivery()
    quota_and_projection_contract()
    trace_and_gates()
    print("PASS offline probes including deliberately reproduced counterexamples")
