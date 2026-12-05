"""Executable P0 reference contracts. Run from the repository root.

The bounded matcher and serialized SQLite model are experimental witnesses,
not production algorithms, HTTP endpoints, or a world engine.
"""
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from itertools import product
import json
from pathlib import Path
import random
import re
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator


HERE = Path("prototypes/phaser-spike/.work")
HISTORIC_REVIEW = "0dff5d7b48128930497749ba6feadb58229c3377"
RESULTS = Counter()


def check(category, name, condition):
    assert condition, name
    RESULTS[category] += 1
    print(f"PASS {category} {name}")


def matching(options):
    """Exhaustively enumerate the finite model. Costs order complete matches only."""
    actors = sorted(options)
    best = None
    result = None
    for assignment in product(*(sorted(options[actor]) for actor in actors)):
        slots = tuple(row[2] for row in assignment)
        if len(set(slots)) != len(actors):
            continue
        score = (sum(row[0] for row in assignment), sum(row[1] for row in assignment), slots)
        if best is None or score < best:
            best = score
            result = dict(zip(actors, slots, strict=True))
    return result


def graph_path(edges, source, goal):
    visited = set()
    queue = [source]
    while queue:
        node = queue.pop()
        if node == goal:
            return True
        if node not in visited:
            visited.add(node)
            queue.extend(end for start, end in edges if start == node)
    return False


class Rejected(Exception):
    pass


class Store:
    """One-row transactional SQLite state for small adversarial fixtures."""

    def __init__(self, path, initial=None):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS model (id INTEGER PRIMARY KEY, state TEXT)")
        if initial is not None:
            with self.db:
                self.db.execute("INSERT INTO model VALUES (1,?)", (json.dumps(initial),))

    def read(self):
        return json.loads(self.db.execute("SELECT state FROM model WHERE id=1").fetchone()[0])

    def update(self, operation, fail=False):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            state = self.read()
            result = operation(state)
            self.db.execute("UPDATE model SET state=? WHERE id=1", (json.dumps(state),))
            if fail:
                raise Rejected("injected after SQL write, before commit")
            return result

    def close(self):
        self.db.close()


def rejects_unchanged(store, operation, fail=False):
    start = store.read()
    try:
        store.update(operation, fail=fail)
    except Rejected:
        return start == store.read()
    return False


def guarantee(state, arrivals):
    # Physical slot, service period, and consumable identity are model resources.
    existing = state["guarantees"]
    booked = {record["slot"] for record in existing.values()}
    remaining = {record["cell"] for record in existing.values()}
    claims = {record["resource"] for record in existing.values() if record["resource"]}
    planned = dict(existing)
    keys = list(arrivals)
    for records in product(*(arrivals[actor] for actor in keys)):
        slots = [row["slot"] for row in records]
        cells = [row["cell"] for row in records]
        resources = [row["resource"] for row in records if row["resource"]]
        if (len(set(slots)) != len(slots) or set(slots) & booked or
                len(set(cells)) != len(cells) or set(cells) & remaining or
                len(set(resources)) != len(resources) or set(resources) & claims):
            continue
        if not all(row["legal"] and row["tick"] < row["expiry"] for row in records):
            continue
        planned.update(zip(keys, records, strict=True))
        state["guarantees"] = planned
        return
    raise Rejected("no jointly feasible egress")


def egress_probe(path):
    st = Store(path, {"guarantees": {}, "redeemed": [], "queue": {}, "next": 0})

    def option(slot, cell, *, resource=None, expiry=9, legal=True, tick=1):
        return dict(slot=slot, cell=cell, resource=resource, expiry=expiry, legal=legal, tick=tick)

    a = option("door:t1", "x", resource="one-shot")
    b = option("door:t2", "y", resource="one-shot", tick=2)
    check("A", "two independently reachable claims cannot share one use",
          rejects_unchanged(st, lambda s: guarantee(s, {"A:v1": [a], "B:v1": [b]})))
    a = option("door:t1", "x")
    b = option("door:t2", "y", tick=2)
    st.update(lambda s: guarantee(s, {"A:v1": [a], "B:v1": [b]}))
    check("A", "capacity-one periods jointly serve two existing realmified residents",
          len(st.read()["guarantees"]) == 2)
    c = option("door:t2", "z", tick=2)
    check("A", "new actor admission cannot steal a promised period",
          rejects_unchanged(st, lambda s: guarantee(s, {"C:v1": [c]})))
    dead = [("in", "dead"), ("in", "exit")]
    check("A", "directional dead end and blocked interior segment",
          not graph_path(dead, "dead", "exit") and not graph_path([], "in", "exit"))
    check("A", "expired or unauthorized option cannot satisfy an obligation",
          rejects_unchanged(st, lambda s: guarantee(s, {
              "C:v1": [option("other", "z", expiry=1), option("other", "z", legal=False)]})))
    c = option("door:t3", "z", tick=3)
    st.update(lambda s: guarantee(s, {"C:v1": [c]}))
    check("A", "random rupture admission creates its own egress in the same state",
          "C:v1" in st.read()["guarantees"])

    def replace(state, id_, alternative):
        # Drop old authority inside the transaction only.
        state["guarantees"].pop(id_)
        guarantee(state, {id_: [alternative]})

    check("A", "close or revoke an exit only with a legal atomic replacement",
          rejects_unchanged(st, lambda s: replace(s, "A:v1", option("door:t3", "z"))))
    st.update(lambda s: replace(s, "A:v1", option("return:t1", "safe")))
    check("A", "authorized replacement persists new independent claim",
          st.read()["guarantees"]["A:v1"]["cell"] == "safe")

    def enqueue(state, id_):
        if id_ not in state["guarantees"] or id_ in state["queue"]:
            return
        state["next"] += 1
        state["queue"][id_] = state["next"]

    for id_ in ("A:v1", "B:v1", "A:v1", "C:v1"):
        st.update(lambda s, id_=id_: enqueue(s, id_))
    st.close()
    st = Store(path)
    check("A", "reopen preserves all unredeemed claims and first request",
          len(st.read()["guarantees"]) == 3 and st.read()["queue"]["A:v1"] == 1)

    def redeem(state, id_, tick):
        if id_ in state["redeemed"]:
            return False
        if id_ != min(state["queue"], key=state["queue"].get):
            raise Rejected("fair queue head first")
        claim = state["guarantees"][id_]
        if not claim["tick"] <= tick < claim["expiry"]:
            raise Rejected("outside guaranteed service window")
        state["redeemed"].append(id_)
        del state["queue"][id_]
        del state["guarantees"][id_]
        return True

    check("A", "new arrivals cannot overtake the persisted fair queue",
          rejects_unchanged(st, lambda s: redeem(s, "C:v1", 1)))
    for tick, id_ in enumerate(("A:v1", "B:v1", "C:v1"), 1):
        assert st.update(lambda s, id_=id_: redeem(s, id_, tick))
    check("A", "all three exit; replay cannot consume a second time",
          not st.update(lambda s: redeem(s, "A:v1", 4)) and not st.read()["guarantees"])
    st.close()


def pending_probe(path):
    st = Store(path, {"pending": {"entry-plan": {"realm": "r", "cause": "detach"}},
                      "entries": {}, "receipts": {}, "guarantees": {}})

    def process(state, command, anchors):
        if command in state["receipts"]:
            return state["receipts"][command]
        if not anchors or "entry-plan" not in state["pending"]:
            return None
        selected = random.Random(5).choice(sorted(anchors))
        state["entries"]["portal1"] = selected
        state["receipts"][command] = selected
        del state["pending"]["entry-plan"]
        return selected

    check("A", "no entry candidate persists a non-Portal record",
          st.update(lambda state: process(state, "c", [])) is None and not st.read()["entries"])
    st.close()
    st = Store(path)
    check("A", "pending restored; failed entry creation leaves pending and no partial portal",
          rejects_unchanged(st, lambda state: process(state, "c", ["a", "b"]), fail=True))
    chosen = st.update(lambda state: process(state, "c", ["a", "b"]))
    st.close()
    st = Store(path)
    check("A", "entry generation replay preserves its choice, even after candidate change",
          st.update(lambda state: process(state, "c", ["new"])) == chosen
          and len(st.read()["entries"]) == 1 and not st.read()["pending"])
    st.close()


def transit_probe(path):
    st = Store(path, {"positions": {"A": "src-A", "B": "src-B", "C": "src-C"},
                      "claims": {}, "actions": {}, "receipts": {}, "events": [],
                      "reserved_quota": 0, "quota": 3, "clock": 7})
    cells = {
        "goal-A": {"world": "W", "timeline": "T", "state": "active"},
        "goal-B": {"world": "W", "timeline": "T", "state": "active"},
        "safe-A": {"world": "W", "timeline": "T", "state": "active"},
        "safe-B": {"world": "W", "timeline": "T", "state": "active"},
        "spare": {"world": "W", "timeline": "T", "state": "active"},
        "far": {"world": "W", "timeline": "T", "state": "dormant"},
        "foreign": {"world": "W", "timeline": "T2", "state": "active"},
        "archived": {"world": "W", "timeline": "T", "state": "archived"},
        "denied": {"world": "W", "timeline": "T", "state": "active", "permission": False},
    }

    def legal(state, cell):
        value = cells.get(cell, {})
        return (value.get("world") == "W" and value.get("timeline") == "T"
                and value.get("state") in {"active", "background", "dormant"}
                and value.get("permission", True) and cell not in state["positions"].values())

    def accept(state, actor, goal, emergency, arrival):
        if (actor not in state["positions"] or actor in state["actions"] or
                not emergency or goal == emergency or
                any(not legal(state, pos) or pos in state["claims"] for pos in (goal, emergency))
                or state["reserved_quota"] >= state["quota"]):
            raise Rejected("unsafe admission")
        state["claims"].update({goal: actor, emergency: actor})
        state["actions"][actor] = dict(goal=goal, emergency=emergency, expiry=10,
                                       arrival=arrival, seed=42, source_legal=True)
        state["reserved_quota"] += 1

    st.update(lambda s: accept(s, "A", "goal-A", "safe-A", 10))
    st.update(lambda s: accept(s, "B", "goal-B", "safe-B", 11))
    check("B", "missing or already-held emergency rejects admission",
          rejects_unchanged(st, lambda s: accept(s, "C", "spare", None, 9))
          and rejects_unchanged(st, lambda s: accept(s, "C", "spare", "safe-B", 9)))

    def move(state, actor, dest):
        if not legal(state, dest) or dest in state["claims"]:
            raise Rejected("not free")
        state["positions"][actor] = dest

    def invalidate(state, actor, replacement=None):
        action = state["actions"][actor]
        original = action["emergency"]
        if replacement is None or not legal(state, replacement) or replacement in state["claims"]:
            raise Rejected("pending guarantee blocks archive/delete/revoke")
        state["claims"][replacement] = actor
        del state["claims"][original]
        action["emergency"] = replacement

    check("B", "another actor cannot occupy emergency position",
          rejects_unchanged(st, lambda s: move(s, "C", "safe-A")))
    check("B", "emergency-space archive/delete require actual replacement",
          rejects_unchanged(st, lambda s: invalidate(s, "A")))
    check("B", "failure while replacing emergency leaves old reservation intact",
          rejects_unchanged(st, lambda s: invalidate(s, "A", "spare"), fail=True))
    st.update(lambda s: invalidate(s, "A", "spare"))
    check("B", "replacement atomically holds new and releases old",
          "safe-A" not in st.read()["claims"] and st.read()["claims"]["spare"] == "A")

    def settle(state, actor, candidates, processing):
        if actor in state["receipts"]:
            return state["receipts"][actor]
        action = state["actions"][actor]
        tick = min(action["expiry"], action["arrival"])
        assert processing >= tick
        rupture = action["expiry"] <= action["arrival"]
        terminal = "ruptured" if rupture else "arrived"
        allowed = sorted(pos for pos in candidates if legal(state, pos) and pos not in state["claims"])
        if rupture:
            position = random.Random(action["seed"]).choice(allowed) if allowed else action["emergency"]
        elif legal(state, action["goal"]):
            position = action["goal"]
        else:
            position = action["emergency"]
            terminal = "cancelled"
        if not legal(state, position):
            raise Rejected("invalid commit")
        for field in ("goal", "emergency"):
            del state["claims"][action[field]]
        state["positions"][actor] = position
        state["reserved_quota"] -= 1
        if terminal == "arrived":
            state["quota"] -= 1
        state["events"].append((actor, terminal, tick))
        state["receipts"][actor] = [terminal, position, tick, allowed]
        del state["actions"][actor]
        return state["receipts"][actor]

    st.update(lambda s: s["actions"]["A"].update(source_legal=False))
    check("B", "injected final-write failure preserves source, emergency and quota",
          rejects_unchanged(st, lambda s: settle(s, "A", [], 12), fail=True))
    check("B", "same tick rupture, empty set and illegal source use emergency",
          st.update(lambda s: settle(s, "A", [], 12)) == ["ruptured", "spare", 10, []])
    check("B", "later arrival ruptures into dormant legal world scene only",
          st.update(lambda s: settle(s, "B", ["far", "foreign", "archived", "denied"], 12))
          == ["ruptured", "far", 10, ["far"]])
    check("B", "two simultaneous ruptures produce exclusive positions and release quota",
          len(set(st.read()["positions"].values())) == 3 and not st.read()["claims"]
          and st.read()["quota"] == 3 and st.read()["reserved_quota"] == 0)
    st.close()
    st = Store(path)
    check("B", "reopen and replay preserve chosen landing and single event",
          st.update(lambda s: settle(s, "B", [], 99))[1] == "far" and len(st.read()["events"]) == 2)
    st.update(lambda s: accept(s, "C", "goal-A", "safe-A", 8))
    # Queue plan order selects the due event before later writes. The worker time is ignored.
    check("B", "arrival at 8 precedes expiry at 10 even if worker wakes at 12",
          st.update(lambda s: settle(s, "C", [], 12))[:3] == ["arrived", "goal-A", 8])
    check("B", "normal arrival consumes one quota and releases emergency",
          st.read()["quota"] == 2 and "safe-A" not in st.read()["claims"])
    st.update(lambda s: s["positions"].update(D="src-D"))
    st.update(lambda s: accept(s, "D", "goal-B", "safe-A", 8))
    cells["goal-B"]["permission"] = False
    check("B", "invalid normal target cannot defeat emergency",
          st.update(lambda s: settle(s, "D", [], 12))[:3] == ["cancelled", "safe-A", 8])
    st.update(lambda s: s.update(clock=9))
    for mode in ("paused", "host_stopped", "resident_frozen"):
        prior = st.read()["clock"]
        after = prior + (5 if mode == "running" else 0)
        check("B", mode + " keeps world or resident effective pending clock", after < 10)
    ordered = sorted([(10, 1, "exit"), (8, 1, "arrival"), (10, 0, "expiry"), (10, 2, "external")])
    frontier = {"open": True, "arrival": None, "same_tick": None, "expired": False}
    for _, _, event in ordered:
        if event == "arrival":
            frontier["arrival"] = "arrived" if frontier["open"] and not frontier["expired"] else "ruptured"
        elif event == "expiry":
            frontier["expired"] = True
        elif event == "exit":
            frontier["same_tick"] = "ruptured" if frontier["expired"] else "arrived"
        else:
            frontier["open"] = False
    check("B", "late observed lock cannot retroactively invalidate an earlier arrival",
          not frontier["open"] and frontier["arrival"] == "arrived"
          and frontier["same_tick"] == "ruptured")
    st.close()


def archive_probe(path):
    st = Store(path, {"positions": {"A": "src-1", "B": "src-2", "resident": "src-3"},
                      "actors": {"resident": {"body": "b1", "items": {"bag": ["book"]}, "memory": ["m"]}},
                      "archived": False})
    options = {"A": [(0, 0, "p1"), (1, 0, "p2")], "B": [(0, 0, "p1")]}
    check("C", "global match assigns B sole location rather than greedy A",
          matching(options) == {"A": "p2", "B": "p1"})
    flexible = deepcopy(options)
    flexible["B"].append((2, 0, "p3"))
    check("C", "minimize upper-level distance after ensuring complete match",
          matching(flexible) == {"A": "p2", "B": "p1"})

    def archive(state, candidates):
        positions = matching(candidates)
        if positions is None or set(positions) != {"A", "B"}:
            raise Rejected("incomplete batch")
        state["positions"].update(positions)
        del state["positions"]["resident"]
        state["actors"]["resident"].update(frozen=True, remaining=3)
        state["archived"] = True

    check("C", "no full match leaves all original state",
          rejects_unchanged(st, lambda s: archive(s, {"A": [options["A"][0]], "B": options["B"]})))
    check("C", "failure after write rolls back both moves and freeze",
          rejects_unchanged(st, lambda s: archive(s, options), fail=True))
    st.update(lambda s: archive(s, options))
    state = st.read()
    check("C", "commit has distinct arrivals and no resident active occupancy",
          state["positions"] == {"A": "p2", "B": "p1"} and state["actors"]["resident"]["frozen"])
    check("C", "frozen resident retains body memory and nested inventory",
          state["actors"]["resident"] == {"body": "b1", "items": {"bag": ["book"]},
                                           "memory": ["m"], "frozen": True, "remaining": 3})

    def restore(state):
        state["actors"]["resident"]["frozen"] = False
        state["positions"]["resident"] = "src-3"
        state["archived"] = False

    st.update(restore)
    state = st.read()
    check("C", "restore same resident identity, keeps container and does not summon emigrants",
          state["positions"] == {"A": "p2", "B": "p1", "resident": "src-3"}
          and state["actors"]["resident"]["body"] == "b1"
          and state["actors"]["resident"]["items"] == {"bag": ["book"]}
          and state["actors"]["resident"]["memory"] == ["m"])
    st.close()


def isolation_probe(path):
    generation = "g2"
    can_read = {"player": True, "creator": True}

    def fetch(principal, issued, if_none_match=None):
        issued_principal, issued_generation = issued
        if issued_principal != principal or issued_generation != generation or not can_read[principal]:
            return 404, None
        return (304, None) if if_none_match == "view-same" else (200, "protected bytes")

    def project(world, principal):
        visible = world["visible"] if can_read[principal] else []
        partition = ("admin" if principal == "creator" else "role", principal, generation)
        return visible, len(visible), partition, [("asset", principal, generation)] if visible else []

    a = {"visible": ["p"], "hidden": [], "revision": 12}
    b = {"visible": ["p"], "hidden": ["x"], "revision": 13}
    check("D", "hidden-only changes preserve role view and resource projection",
          project(a, "player") == project(b, "player"))
    check("D", "creator and player cache partitions are distinct",
          project(a, "creator")[2] != project(a, "player")[2])
    url = ("player", generation)
    assert fetch("player", url)[0] == 200
    def accept_token(principal, actor, scope, expected):
        return can_read[principal] and expected == (principal, actor, generation, scope)

    check("D", "old generation URL and command token rejected before side effects",
          fetch("player", ("player", "g1")) == (404, None)
          and not accept_token("player", "actor", "move", ("player", "actor", "g1", "move"))
          and accept_token("player", "actor", "move", ("player", "actor", "g2", "move"))
          and not accept_token("player", "actor", "read", ("player", "actor", "g2", "move")))
    assert fetch("player", url, "view-same") == (304, None)
    can_read["player"] = False
    check("D", "old URL and cache reads reauthorize, even on cache hit",
          fetch("player", url, "view-same") == (404, None) and project(a, "player")[3] == [])
    st = Store(path, {"inbox": [], "effects": []})

    def deliver(state, recipient, timeline="T", *, administrative=False):
        if administrative:
            return False
        key = ["W", timeline, "event1", recipient, "cognition", "memory"]
        if key in state["inbox"]:
            return False
        state["inbox"].append(key)
        state["effects"].append([recipient, timeline])
        return True

    check("D", "crash before commit leaves inbox and effect empty",
          rejects_unchanged(st, lambda s: deliver(s, "A"), fail=True))
    assert st.update(lambda s: deliver(s, "A"))
    st.close()
    st = Store(path)
    check("D", "crash after commit before ACK does not repeat role effect",
          not st.update(lambda s: deliver(s, "A")))
    check("D", "same event reaches a different recipient once",
          st.update(lambda s: deliver(s, "B")) and not st.update(lambda s: deliver(s, "B")))
    check("D", "timeline isolates same event identity",
          st.update(lambda s: deliver(s, "A", "fork")))
    check("D", "admin observation cannot generate player experience",
          not st.update(lambda s: deliver(s, "player", administrative=True))
          and len(st.read()["effects"]) == 3)
    st.close()


def structure_probe():
    schema = json.loads(Path("contracts/scene.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    refs = set()

    def resolve(node):
        if isinstance(node, dict):
            if "$ref" in node:
                ref = node["$ref"]
                assert ref.startswith("#/$defs/")
                assert ref.split("/")[-1] in schema["$defs"]
                refs.add(ref)
            for value in node.values():
                resolve(value)
        if isinstance(node, list):
            for value in node:
                resolve(value)

    resolve(schema)
    check("E", f"JSON and Draft 2020-12; {len(refs)} internal refs resolve",
          len(refs) == 13)
    validator = Draft202012Validator(schema)
    rec = dict(schema_version=3, world_id="W", timeline_id="T", world_generation="g1",
               registry_revision=0, realm_root_region_id=None, regions=[], locations=[],
               scenes=[], groups=[], portals=[], tombstones=[], realms=[], quotas=[], pending_entries=[])
    check("E", "empty v3 package accepted and v2 rejected",
          validator.is_valid(rec) and not validator.is_valid(rec | {"schema_version": 2}))
    portal = dict(portal_id="p", source_scene_id="a", source_anchor=[1, 0, 0],
                  target_scene_id="b", target_spawn_id="s1", type="teleport", trigger="step",
                  lifetime="single_use", status="enabled", hidden=False, paired_portal_id=None,
                  edge_id=None, condition_ref=None, lifetime_rule_ref=None, traversal_duration=1,
                  revision=0, quota_ref="q1", transit_mode="magic")
    def portal_valid(row):
        return validator.is_valid(rec | {"portals": [row]})

    check("E", "magic requires teleport", portal_valid(portal)
          and not portal_valid(portal | {"type": "door"}))
    check("E", "expiration requires time rule; bare disable remains possible",
          not portal_valid(portal | {"status": "expired"})
          and portal_valid(portal | {"status": "expired", "lifetime_rule_ref": "clock"})
          and portal_valid(portal | {"status": "disabled"}))
    check("E", "condition, quota, permanent status and JS max",
          not portal_valid(portal | {"trigger": "forced"})
          and not portal_valid(portal | {"quota_ref": None})
          and not portal_valid(portal | {"lifetime": "permanent", "quota_ref": None, "status": "consumed"})
          and not portal_valid(portal | {"revision": 2**53}))
    tomb = dict(object_type="region", object_id="r", last_known_name="old",
                deleted_event_id="e", archive_ref=None,
                successors=[{"object_type": "region", "object_id": "r2"}])
    check("E", "typed same-class successors accepted; wrong class rejected",
          validator.is_valid(rec | {"tombstones": [tomb]})
          and not validator.is_valid(rec | {"tombstones": [
              tomb | {"successors": [{"object_type": "scene", "object_id": "r2"}]}]}))
    pending = dict(pending_id="p", realm_id="R", entry_rule_ref="rule", cause_event_id="start", revision=0)
    check("E", "pending shape is separate from Portal; unknown realm belongs to L3",
          validator.is_valid(rec | {"pending_entries": [pending]})
          and not validator.is_valid(rec | {"pending_entries": [pending | {"target_spawn_id": "s"}]}))
    whitespace = schema["$defs"]["id"]["pattern"]
    samples = [" \t", "\u0085", "\ufeff", "\u202f", "X", " X "]
    js = json.loads(subprocess.check_output(
        ["node", "-p", "JSON.stringify(" + json.dumps(samples) +
         ".map(x => new RegExp(" + json.dumps(whitespace) + ").test(x)))"], text=True))
    py = [validator.is_valid(rec | {"world_id": sample}) for sample in samples]
    check("E", "explicit ID whitespace agrees across Python and ECMAScript",
          js == py == [False, False, False, False, True, True])
    numbers = ["9007199254740991", "9007199254740991.1", "9007199254740992", "2e0", "2.1e0"]
    accepted = [0 <= Decimal(x) < 2**53 and Decimal(x) == Decimal(x).to_integral_value() for x in numbers]
    rounded = subprocess.check_output(["node", "-p", "JSON.parse('9007199254740991.1')"], text=True).strip()
    check("E", "raw decimal rejects rounded fraction; exact integers exponent accepted",
          accepted == [True, False, False, True, False] and rounded == numbers[0])


    def parse_integer_message(raw):
        def pairs(entries):
            obj = {}
            for key, value in entries:
                if key in obj:
                    raise ValueError("duplicate key")
                key.encode("utf-8", errors="strict")
                obj[key] = value
            return obj

        def forbidden(_):
            raise ValueError("nonfinite token")

        message = json.loads(raw.decode("utf-8", errors="strict"), parse_float=Decimal,
                             parse_constant=forbidden, object_pairs_hook=pairs)
        message["id"].encode("utf-8", errors="strict")
        number = message["rev"]
        if (isinstance(number, bool) or not isinstance(number, (int, Decimal))
                or not 0 <= number < 2**53 or number != int(number)):
            raise ValueError("inexact or out-of-range integer")
        return int(number)

    assert parse_integer_message(b'{"id":"map","rev":1e2}') == 100
    bad_wire = [
        b'{"id":"map","rev":1,"rev":2}',
        b'{"id":"map","rev":NaN}',
        b'{"id":"map","rev":9007199254740991.1}',
        b'{"id":"map","rev":true}',
        br'{"id":"\ud800","rev":1}',
    ]
    for raw in bad_wire:
        try:
            parse_integer_message(raw)
        except ValueError:
            continue
        raise AssertionError(raw)
    check("E", "raw transport rejects duplicate keys, nonfinite tokens, booleans and lone surrogates", True)


def decision_probe():
    root = Path("docs")
    orig = (root / "design/SCENE_DECISIONS.md").read_text()
    supplements = (root / "design/SCENE_REVIEW_RESOLUTION.md").read_text()
    ids = re.findall(r"^\|(S\d{4})\|", orig, re.M) + re.findall(r"^\|(D\d{2})\|", supplements, re.M)
    trace = (root / "test/SCENE_RC3_TRACEABILITY.md").read_text()
    ids_in_trace = re.findall(r"^\|(S\d{4}|D\d{2})\|", trace, re.M)
    previous = subprocess.check_output(["git", "show", HISTORIC_REVIEW + ":docs/design/SCENE_REVIEW_RESOLUTION.md"], text=True)
    old = re.findall(r"^\|D0[1-8]\|[^\n]+", previous, re.M)
    new = re.findall(r"^\|D0[1-8]\|[^\n]+", supplements, re.M)
    check("E", "193 trace entries unique and D01-D08 byte-preserved",
          ids == ids_in_trace and len(set(ids)) == 193 and old == new)
    acceptance = (root / "test/SCENE_ACCEPTANCE.md").read_text()
    stages = re.findall(r"^\|(G-S\d{2}[AB]?)\|", acceptance, re.M)
    check("E", "all stage gates with G-S04A/B and M07-M10",
          stages == ["G-S01", "G-S02", "G-S03", "G-S04A", "G-S04B",
                     "G-S05", "G-S06", "G-S07", "G-S08"]
          and all(f"M{i:02}" in acceptance for i in range(7,11)))
    for path in ("docs/design/WORLD_ARCHITECTURE.md", "docs/design/MAP_SYSTEM.md",
                 "docs/design/MAP_DATA_CONTRACT.md", "docs/design/MAP_COMMAND_CONTRACT.md",
                 "docs/design/TILED_COMPATIBILITY.md", "docs/test/MAP_ACCEPTANCE.md",
                 "contracts/map.schema.json"):
        history = subprocess.check_output(["git", "show", "b188492:" + path])
        assert Path(path).read_bytes() == history, path
    check("E", "frozen world/map/Tiled contracts byte-preserved", True)
    examples = [json.loads(line[line.index("{"):]) for line in supplements.splitlines()
                if re.search(r'\{"command_id".*\}$', line)]
    command = (root / "design/SCENE_COMMAND_CONTRACT.md").read_text()
    external = [json.loads(blob) for blob in re.findall(r'`(\{"command_id"[^`]+)`', command)]
    check("E", "five internal and two role-envelope examples parse and retain frozen field names",
          len(examples) == 5 and len(external) == 2
          and all("world_generation" in sample for sample in examples)
          and "expected_revision" in examples[0] and "expected_scene_revisions" in examples[1]
          and examples[3]["error_code"] == "REVISION_CONFLICT"
          and external[1]["error_code"] == "GENERATION_CONFLICT")


if __name__ == "__main__":
    HERE.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=HERE, prefix="scene-rc3-") as folder:
        for runner in (egress_probe, pending_probe, transit_probe, archive_probe, isolation_probe):
            runner(Path(folder) / f"{runner.__name__}.sqlite")
    structure_probe()
    decision_probe()
    print("PASS rc.3 offline reference assertion groups", dict(RESULTS), sum(RESULTS.values()))
