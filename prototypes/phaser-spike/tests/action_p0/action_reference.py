"""Small offline ACTION model. Domain inputs are synthetic stand-ins."""

import hashlib
import itertools
import json
import random
import sqlite3
from decimal import Decimal
from threading import RLock


TRANSITIONS = {
    "PROPOSED": {"ACCEPTED"},
    "ACCEPTED": {"QUEUED", "CANCELLED", "FAILED"},
    "QUEUED": {"RUNNING", "WAITING", "SUSPENDED", "CANCELLED", "FAILED"},
    "RUNNING": {"WAITING", "SUSPENDED", "SUCCEEDED", "FAILED", "CANCELLED"},
    "WAITING": {"QUEUED", "SUSPENDED", "FAILED", "CANCELLED"},
    "SUSPENDED": {"QUEUED", "FAILED", "CANCELLED"},
    "SUCCEEDED": set(),
    "FAILED": set(),
    "CANCELLED": set(),
}


def reject_constant(value):
    raise ValueError(value)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def canonical(raw):
    def exact(number):
        value = Decimal(number)
        if abs(value) > 9007199254740991 or value != value.to_integral_value():
            raise ValueError("integer outside fixture domain")
        return int(value)

    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs,
                      parse_int=exact, parse_float=exact, parse_constant=reject_constant)
    return json.dumps(data, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


class Actions:
    def __init__(self):
        self.generation = "g1"
        self.revision = 1
        self.hidden_revision = 0
        self.dependencies = {}
        self.accepted_dependencies = {}
        self.authorized = True
        self.records = {}
        self.states = {}
        self.effects = []
        self.sequence = 0
        self.lock = RLock()

    def submit(self, raw, principal="owl", world="grove", line="story"):
        data = json.loads(canonical(raw))
        with self.lock:
            if data["world_generation"] != self.generation:
                return "GENERATION_CONFLICT", None
            if data.get("actor_id", principal) != principal:
                return "UNAUTHORIZED", None
            if not self.authorized:
                return "UNAUTHORIZED", None
            normalized = {**data, "actor_id": principal}
            key = world, line, self.generation, principal, data["command_id"]
            content = hashlib.sha256(canonical(json.dumps(normalized).encode())).digest()
            if key in self.records:
                original, result = self.records[key]
                return result if original == content else ("COMMAND_ID_REUSED", None)
            if data["action"] != "step":
                result = "ACTION_NOT_SUPPORTED", None
            elif "priority" in data:
                result = "INVALID_SCHEMA", None
            elif (data["expected_revision"] != self.revision
                  or data.get("expected_dependencies", {}) != self.dependencies):
                result = "REVISION_CONFLICT", None
            else:
                self.sequence += 1
                self.states[self.sequence] = "ACCEPTED"
                self.accepted_dependencies[self.sequence] = self.dependencies.copy()
                result = "accepted", self.sequence
            self.records[key] = content, result
            return result

    def settle(self, number):
        if not self.authorized or self.dependencies != self.accepted_dependencies[number]:
            return self.transition(number, "FAILED")
        return self.transition(number, "SUCCEEDED")

    def transition(self, number, target):
        if target not in TRANSITIONS[self.states[number]]:
            return False
        self.states[number] = target
        if target == "SUCCEEDED":
            self.effects.append(number)
            self.revision += 1
            for key, (content, (_, action)) in self.records.items():
                if action == number:
                    self.records[key] = content, ("applied", number)
        return True

    def commit_stage(self, number, name):
        effect = number, name
        if self.states[number] != "RUNNING" or effect in self.effects:
            return False
        self.effects.append(effect)
        self.revision += 1
        return True

    def archive(self, key):
        digest, result = self.records[key]
        if self.states[result[1]] not in {"SUCCEEDED", "FAILED", "CANCELLED"}:
            return False
        self.records[key] = digest, ("archived", None)
        return True


def plan(steps):
    if len(steps) > 32 or any(step != "step" for step in steps):
        return ()
    return tuple(steps)


class Grid:
    def __init__(self):
        self.positions = {"owl": "A", "fox": "B"}
        self.leases = {}
        self.edges = {}

    def reserve(self, owner, cells, edge=None):
        occupied = set(self.positions.values()) | self.leases.keys()
        if occupied.intersection(cells) or (edge and edge[::-1] in self.edges):
            return False
        self.leases.update(dict.fromkeys(cells, owner))
        if edge:
            self.edges[edge] = owner
        return True

    def release(self, owner, cell):
        if self.leases.get(cell) != owner:
            return False
        del self.leases[cell]
        return True

    def cancel(self, owner):
        for cell, holder in list(self.leases.items()):
            if holder == owner:
                self.release(owner, cell)
        self.edges = {edge: holder for edge, holder in self.edges.items() if holder != owner}
        return self.positions[owner]


def stable_batch(entries):
    return sorted(entries, key=lambda entry: (entry[0], entry[1].encode(), entry[2].encode()))


def ordinary_timeout(effective_seconds, protected):
    return effective_seconds >= 30 and not protected


class Transit:
    def __init__(self, mode):
        self.mode = mode
        self.position = "source"
        self.leases = set()
        self.quota = 1
        self.quota_holder = None
        self.result = None
        self.draws = 0

    def accept(self, portal_type, emergency, realm_ready=True, actor="owl"):
        valid = {"teleport": "magic", "door": "ordinary",
                 "stairway": "ordinary", "passage": "ordinary"}
        if (valid.get(portal_type) != self.mode or not realm_ready
                or self.quota == 0 or self.quota_holder is not None
                or (self.mode == "magic" and not emergency)):
            return False
        self.leases = {"target", "source"}
        if self.mode == "magic":
            self.leases.add(emergency)
        self.quota_holder = actor
        return True

    def replace_emergency(self, legal_replacement):
        if not legal_replacement or legal_replacement in self.leases:
            return False
        self.leases.remove("emergency")
        self.leases.add(legal_replacement)
        return True

    def settle(self, arrival, expiry, candidates, emergency="emergency"):
        if self.result is not None:
            return self.result
        if arrival < expiry:
            self.result = "arrived", "target"
            self.quota -= 1
        elif self.mode == "magic":
            ordered = sorted(candidates)
            self.draws += bool(ordered)
            self.result = "ruptured", random.Random(13).choice(ordered) if ordered else emergency
        else:
            self.result = "interrupted", "source"
        self.position = self.result[1]
        self.leases.clear()
        self.quota_holder = None
        return self.result


class ExitQueue:
    def __init__(self):
        self.entries = {}

    def enter(self, visit, landing, time_slot):
        if any(landing == old[0] or time_slot == old[1] for old in self.entries.values()):
            return False
        self.entries[visit] = landing, time_slot, None
        return True

    def request(self, visit, sequence):
        landing, time_slot, prior = self.entries[visit]
        position = sequence if prior is None else prior
        self.entries[visit] = landing, time_slot, position
        return position

    def cancel_request(self, visit):
        landing, time_slot, _ = self.entries[visit]
        self.entries[visit] = landing, time_slot, None


def archive_match(candidates):
    actors = sorted(candidates)
    complete = []
    for assignment in itertools.product(*(candidates[actor] for actor in actors)):
        if len({cell for cell, _, _ in assignment}) == len(actors):
            complete.append(assignment)
    if not complete:
        return None
    best = min(complete, key=lambda items: (
        sum(item[1] for item in items), sum(item[2] for item in items),
        tuple(item[0] for item in items)))
    return {actor: choice[0] for actor, choice in zip(actors, best)}


# Distinct synthetic rows represent independently failing authoritative writes.
X1 = {
    "position": ("source", "landing"),
    "action_state": ("RUNNING", "FAILED"),
    "terminal": ("none", "ruptured"),
    "occupancy": ("source", "landing"),
    "reservation": ("target", "released"),
    "quota": ("reserved", "returned"),
    "emergency": ("held", "released"),
    "exit_obligation": ("none", "visit"),
    "random_result": ("none", "seed13:landing"),
    "versions": ("v1", "v2"),
    "settled": ("pending", "done"),
    "dedupe": ("none", "e1"),
    "watermark": ("0", "1"),
    "receipt": ("accepted", "ruptured"),
    "history": ("none", "ruptured"),
    "outbox": ("none", "pending"),
}


def seed_db(db):
    with db:
        db.execute("CREATE TABLE state (field TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.executemany("INSERT INTO state VALUES (?, ?)",
                       ((field, values[0]) for field, values in X1.items()))


def snapshot(db):
    return dict(db.execute("SELECT field, value FROM state"))


def settle_db(db, event, fail_at=None):
    if fail_at:
        if fail_at not in X1:
            raise ValueError(fail_at)
        # A real SQLite constraint rejects the selected write after earlier writes.
        db.execute(f"""CREATE TEMP TRIGGER fail_write BEFORE UPDATE ON state
                       WHEN OLD.field = '{fail_at}'
                       BEGIN SELECT RAISE(ABORT, 'fixture write failure'); END""")
    try:
        db.execute("BEGIN IMMEDIATE")
        current = int(snapshot(db)["watermark"])
        if event != current + 1:
            db.rollback()
            return "replayed" if event <= current else "pending predecessor"
        for field, values in X1.items():
            value = str(event) if field == "watermark" else values[1]
            db.execute("UPDATE state SET value = ? WHERE field = ?", (value, field))
        db.commit()
        return "committed"
    except sqlite3.IntegrityError:
        db.rollback()
        return "rolled back"
    finally:
        if fail_at:
            db.execute("DROP TRIGGER fail_write")


class Delivery:
    def __init__(self):
        self.pending = set()
        self.effects = set()
        self.acked = set()

    def publish(self, key):
        self.pending.add(key)

    def consume(self, key, observed=True, authorized=True, ack=True):
        if key not in self.pending or not observed or not authorized:
            return False
        self.effects.add(key)
        if ack:
            self.acked.add(key)
        return True


def stop_host(tick, pending, elapsed_real):
    if elapsed_real < 0:
        raise ValueError("elapsed real time must be non-negative")
    # TIME stand-in: elapsed wall time does not advance effective time.
    return tick, tuple(pending), 0


def restore_snapshot(snapshot, obligations):
    return set(obligations).issubset(snapshot)


class External:
    def __init__(self):
        self.attempts = set()
        self.effects = set()

    def submit(self, correlation):
        self.attempts.add(correlation)
        return "unknown"
