"""Synthetic P0 semantics. No transport, persistence, or runtime integration."""

from collections import deque
from dataclasses import dataclass, field
from hashlib import sha256
import json


def edge(a, b):
    return frozenset((a, b))


def visible(start, target, *, radius=6, light=6, bounds=(-9, -9, 9, 9),
            opaque=(), walls=(), same_scene=True):
    def inside(point):
        x, y = point
        return (-(2**31) <= x < 2**31 and -(2**31) <= y < 2**31
                and bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3])

    if not same_scene or not inside(start) or not inside(target):
        return False
    dx, dy = target[0] - start[0], target[1] - start[1]
    nx, ny = abs(dx), abs(dy)
    if nx + ny > min(radius, light):
        return False
    sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
    x, y = start
    ix = iy = 0

    def open_edge(a, b):
        return inside(b) and edge(a, b) not in walls

    while (x, y) != target:
        here, side_x, side_y = (x, y), (x + sx, y), (x, y + sy)
        cross_x = (2 * ix + 1) * ny
        cross_y = (2 * iy + 1) * nx
        if ny == 0 or (ix < nx and cross_x < cross_y):
            if not open_edge(here, side_x):
                return False
            x, y = side_x
            ix += 1
        elif nx == 0 or (iy < ny and cross_y < cross_x):
            if not open_edge(here, side_y):
                return False
            x, y = side_y
            iy += 1
        else:
            diagonal = (x + sx, y + sy)
            if (not open_edge(here, side_x) or not open_edge(here, side_y)
                    or not open_edge(side_x, diagonal) or not open_edge(side_y, diagonal)
                    or side_x in opaque or side_y in opaque):
                return False
            x, y = diagonal
            ix += 1
            iy += 1
        if (x, y) in opaque and (x, y) != target:
            return False
    return True


def footprint(start, cells, **geometry):
    return tuple(cell for cell in cells if visible(start, cell, **geometry))


PUBLIC_FAILURE = ("unavailable", None)


@dataclass
class World:
    objects: dict
    events: tuple
    graph: dict
    generation: str = "g1"
    timeline: str = "t1"
    grants: dict = field(default_factory=dict)
    receipts: dict = field(default_factory=dict)

    def fields(self, actor, identifier):
        return self.grants.get(actor, {}).get(identifier, set())

    def project(self, actor, identifier):
        record = self.objects.get(identifier)
        allowed = self.fields(actor, identifier)
        if record is None or "name" not in allowed:
            return PUBLIC_FAILURE
        return ("ok", {key: value for key, value in record.items() if key in allowed})

    def token(self, actor, scope, epoch):
        return (actor, scope, self.timeline, self.generation, epoch)

    def resource(self, actor, identifier, token, epoch):
        if token != self.token(actor, "asset", epoch):
            return PUBLIC_FAILURE
        status, view = self.project(actor, identifier)
        return ("ok", view["asset"]) if status == "ok" and "asset" in view else PUBLIC_FAILURE

    def receipt(self, actor, command, token, epoch):
        if token != self.token(actor, "receipt", epoch):
            return PUBLIC_FAILURE
        return self.project(actor, self.receipts.get((actor, command)))

    def path(self, actor, start, target):
        if any(self.project(actor, node)[0] != "ok" for node in (start, target)):
            return PUBLIC_FAILURE
        queue = deque([(start,)])
        visited = {start}
        while queue:
            path = queue.popleft()
            if path[-1] == target:
                return ("ok", path)
            for node in self.graph.get(path[-1], ()):
                if node not in visited and self.project(actor, node)[0] == "ok":
                    visited.add(node)
                    queue.append(path + (node,))
        return PUBLIC_FAILURE

    def view(self, actor):
        projection = {identifier: view for identifier in sorted(self.objects)
                      for status, view in (self.project(actor, identifier),) if status == "ok"}
        canonical = json.dumps(projection, sort_keys=True).encode()
        digest = sha256(canonical).hexdigest()
        allowed_events = tuple(event for event, target in self.events
                               if self.project(actor, target)[0] == "ok")
        preload = tuple((identifier, view["asset"]) for identifier, view in projection.items()
                        if "asset" in view)
        return projection, len(projection), digest, digest, len(allowed_events), preload


def sample_world(hidden=False):
    objects = {"A": {"name": "room", "asset": "room-image"},
               "B": {"name": "hall"}, "C": {"name": "garden"},
               "book": {"name": "spine", "text": "variant" if hidden else "private"},
               "box": {"name": "cabinet", "contents": ("secret",) if hidden else ()}}
    graph = {"A": ("B",), "B": ("C",)}
    events = (("visible-event", "A"),)
    if hidden:
        objects["secret"] = {"name": "unknown", "asset": "hidden-image"}
        graph["A"] += ("secret",)
        graph["secret"] = ("C",)
        events += (("hidden-event", "secret"),)
    grants = {"reader": {"A": {"name", "asset"}, "B": {"name"}, "C": {"name"},
                         "book": {"name"}, "box": {"name"}}}
    return World(objects, events, graph, grants=grants,
                 receipts={("reader", "known"): "A", ("reader", "guess"): "secret"})


def special(position, *, executed, permitted, valid_time, private, in_scope=True):
    if not all((executed, permitted, valid_time, in_scope)) or private:
        return position, PUBLIC_FAILURE
    return position, ("ok", "limited-clue")


@dataclass
class Knowledge:
    records: dict = field(default_factory=dict)
    leads: dict = field(default_factory=dict)
    visits: set = field(default_factory=set)

    def learn(self, observer, subject, level, source, tick):
        self.records[observer, subject] = (level, source, tick)
        if level == "visited" and source == "experience":
            self.visits.add((observer, subject))

    def rumor(self, identifier, description):
        self.leads[identifier] = (description, "unverified")


def absence(old_cells, covered, *, observed=True, authorized=True, occluded=False,
            seen=None, old="original", disclosed_loss=False, restored=False):
    if not observed:
        return "unobserved"
    if not authorized:
        return "unconfirmed"
    if occluded:
        return "occluded"
    if not old_cells or not set(old_cells) <= set(covered):
        return "unconfirmed"
    if seen == old:
        return "restored" if restored else "moved"
    if disclosed_loss:
        return "confirmed-loss"
    return "absent"


@dataclass
class Deliveries:
    obligations: set = field(default_factory=set)
    inbox: set = field(default_factory=set)
    effects: list = field(default_factory=list)
    ack: set = field(default_factory=set)
    refused: set = field(default_factory=set)

    def register(self, world, timeline, event, recipients):
        self.obligations.update((world, timeline, event, recipient, "cognition", "observation")
                                for recipient in recipients)

    def deliver(self, key, *, authorized=True, committed=True, acknowledge=True):
        if key not in self.obligations or not committed:
            return
        if key not in self.inbox:
            if key in self.refused or not authorized:
                self.refused.add(key)
                return
            self.inbox.add(key)
            self.effects.append(key)
        if acknowledge:
            self.ack.add(key)


def can_observe(*, running=True, mode="Active", transit=False, diagnostic=False,
                scheduled=False, physical=False):
    return (running and not transit and not diagnostic
            and (mode == "Active" or (mode == "Background" and (scheduled or physical))))


def experience(*, event_time, observation_time, contemporaneous, committed):
    if not committed:
        return None
    return (event_time, observation_time, "experience" if contemporaneous else "report")


def prioritize(observations, budget):
    unique = {}
    for key, significance, authorized in observations:
        if authorized:
            unique[key] = max(significance, unique.get(key, significance))
    return sorted(unique, key=lambda key: (-unique[key], key))[:budget]


def summary(sources, allowed):
    return "summary" if set(sources) <= set(allowed) else None


def action_feedback(blocked):
    return ("blocked", None) if blocked else ("ok", None)


def tool_access(trusted_session):
    return {"read"} if trusted_session else set()
