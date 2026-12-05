"""Deterministic ENTITY probe. MAP, SCENE, RULES and TIME inputs are synthetic."""
from copy import deepcopy
from dataclasses import dataclass, field
from itertools import product


class Rejected(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


@dataclass
class Item:
    scope: tuple = ("world", "line")
    cost: int = 1
    capacity: int | None = None
    parent: str | None = None
    cell: str | None = None
    owner: str = "alice"
    revision: int = 0


DEPENDENCIES = {
    "Spatial": set(), "Physical": {"Spatial"}, "Render": set(),
    "Body": {"Spatial"}, "ActorBinding": {"Body"}, "Item": set(),
    "Container": set(), "Inventory": {"Body"}, "Interactable": set(),
    "Readable": {"ContentReference"}, "ContentReference": set(),
    "RestFacility": {"Spatial", "Interactable"}, "LightSource": set(),
    "Growth": set(),
}


@dataclass
class Model:
    generation: str = "g1"
    identities: dict = field(default_factory=dict)
    bindings: dict = field(default_factory=dict)
    binding_history: list = field(default_factory=list)
    modes: dict = field(default_factory=dict)
    positions: dict = field(default_factory=dict)
    definitions: dict = field(default_factory=dict)
    items: dict = field(default_factory=dict)
    tombstones: dict = field(default_factory=dict)
    templates: dict = field(default_factory=dict)
    legal: set = field(default_factory=lambda: {"a", "b", "c", "safe", "other"})
    transit: dict = field(default_factory=dict)
    guarantees: set = field(default_factory=set)
    history: list = field(default_factory=list)
    outbox: list = field(default_factory=list)
    receipts: dict = field(default_factory=dict)
    grants: dict = field(default_factory=dict)
    cognition: dict = field(default_factory=dict)
    effects: dict = field(default_factory=dict)
    tick: int = 0
    stopped: bool = False
    faults: frozenset = frozenset()

    def register(self, identity, actor, control, mind=None):
        require(identity not in self.identities, "identity")
        require(all(actor != row[0] for row in self.identities.values()), "actor")
        require(mind is None or all(mind != row[2] for row in self.identities.values()), "mind")
        self.identities[identity] = (actor, control, mind)

    def bind(self, identity, body):
        require(identity in self.identities and body in self.positions, "reference")
        require(self.modes.get(body) == "active", "body")
        if "binding" not in self.faults:
            require(identity not in self.bindings and body not in self.bindings.values(), "binding")
        self.bindings[identity] = body
        self.binding_history.append((identity, body, "bind"))

    def replace_body(self, identity, body, rules_ready=False):
        require(rules_ready, "unsupported")
        old = self.bindings[identity]

        def replace(draft):
            require(old not in draft.transit, "in transit")
            require(body != old, "body")
            del draft.bindings[identity]
            draft.modes[old] = "lost"
            del draft.positions[old]
            draft.binding_history.append((identity, old, "end"))
            draft.bind(identity, body)

        self.atomic(replace)

    def define(self, key, components, state=()):
        components = frozenset(components)
        require(key not in self.definitions, "immutable")
        require(components <= DEPENDENCIES.keys(), "unknown component")
        require(all(DEPENDENCIES[name] <= components for name in components), "dependency")
        require(not {"Body", "Item"} <= components, "exclusive")
        allowed = {"LightSource": {"powered"}, "Body": {"integrity"}}
        fields = set().union(*(allowed.get(name, set()) for name in components))
        require(set(state) <= fields, "unknown state")
        self.definitions[key] = components

    def change_grants(self, principal, ids):
        self.grants[principal] = set(ids)

    def project(self, principal, item):
        require(item in self.grants.get(principal, set()) and item in self.items, "unavailable")
        return deepcopy(self.items[item])

    def atomic(self, operation, *, fail=False):
        draft = deepcopy(self)
        result = operation(draft)
        if fail:
            if "atomicity" in self.faults:
                self.__dict__.update(draft.__dict__)
            raise Rejected("injected")
        self.__dict__.update(draft.__dict__)
        return result

    def command(self, principal, generation, key, payload, target, operation, *, fail=False):
        if "generation" not in self.faults:
            require(generation == self.generation, "generation")
        receipt_key = (principal, generation, key)
        if receipt_key in self.receipts:
            prior, prior_target, result = self.receipts[receipt_key]
            self.project(principal, prior_target)
            require((prior, prior_target) == (payload, target), "key reused")
            return result
        self.project(principal, target)

        def apply(draft):
            result = operation(draft)
            draft.history.append((key, target, payload))
            draft.outbox.append((key, target))
            draft.receipts[receipt_key] = (payload, target, result)
            return result

        return self.atomic(apply, fail=fail)

    def closure(self, root):
        pending = [root]
        seen = set()
        while pending:
            item = pending.pop()
            require(item not in seen, "cycle")
            seen.add(item)
            pending.extend(key for key, row in self.items.items() if row.parent == item)
        return seen

    def transfer(self, item, parent, *, rights, revision):
        row = self.items[item]
        require(row.revision == revision, "revision")
        target = self.items.get(parent)
        require(target is not None and target.capacity is not None, "parent")
        require(row.scope == target.scope, "scope")
        closure = self.closure(item)
        if "cycle" not in self.faults:
            require(parent not in closure, "cycle")
        require(closure | {parent} <= rights, "rights")
        if parent == row.parent:
            return row.revision
        previous = row.parent, row.cell
        row.parent, row.cell = parent, None
        try:
            ancestor = parent
            visited = set()
            while ancestor is not None and ancestor not in visited:
                visited.add(ancestor)
                box = self.items[ancestor]
                if "cycle" in self.faults and parent in closure:
                    break
                included = self.closure(ancestor) - {ancestor}
                require(sum(self.items[key].cost for key in included) <= box.capacity, "capacity")
                if "ancestors" in self.faults:
                    break
                ancestor = box.parent
        except Rejected:
            row.parent, row.cell = previous
            raise
        row.revision += 1
        return row.revision

    def delete(self, item, *, source=None):
        require(self.closure(item) == {item}, "not empty")
        require(self.items[item].cell not in self.guarantees, "protected")
        del self.items[item]
        self.tombstones[item] = "item"
        if "cascade" in self.faults and source is not None:
            self.cognition.pop(source, None)

    def instantiate(self, template_key, item):
        if template_key in self.templates:
            return self.templates[template_key]
        require(item not in self.items and item not in self.tombstones, "id unavailable")
        self.items[item] = Item()
        self.templates[template_key] = item
        return item

    def protected(self):
        protected = set(self.guarantees)
        for source, target, emergency in self.transit.values():
            protected.add(target)
            if "source" not in self.faults:
                protected.add(source)
            if emergency and "emergency" not in self.faults:
                protected.add(emergency)
        return protected

    def reserve(self, body, target, emergency=None):
        require(body not in self.transit, "in transit")
        source = self.positions[body]
        require(all((target, source) != move[:2] for move in self.transit.values()), "opposite edge")
        unavailable = self.protected() | set(self.positions.values())
        require(target in self.legal - unavailable, "target")
        if emergency is not None:
            require(emergency in self.legal - unavailable - {target}, "emergency")
        self.transit[body] = (source, target, emergency)

    def disable_cell(self, cell):
        occupied = {cell for body, cell in self.positions.items() if body not in self.transit}
        require(cell not in self.protected() | occupied, "protected")
        self.legal.remove(cell)

    def settle(self, body, arrival, expiry, random_choice=None):
        source, target, emergency = self.transit[body]
        if arrival < expiry:
            landing = target
        else:
            landing = random_choice or emergency
        require(landing in self.legal, "unavailable")
        require(landing == emergency or landing == target and arrival < expiry
                or landing not in self.protected() | set(self.positions.values()), "protected")
        self.positions[body] = landing
        del self.transit[body]
        return landing

    def archive(self, movers, residents, candidates, *, rights, carried, fail=False):
        """SCENE substitute supplies already validated ranks and complete closures."""
        require(set().union(*(carried.get(body, set()) for body in movers)) <= rights, "rights")
        options = [candidates[body] for body in movers]
        unavailable = self.protected() | set(self.positions.values())
        assignments = [
            cells for cells in product(*options)
            if len(set(cells)) == len(cells) and set(cells) <= self.legal - unavailable
        ]
        require(assignments, "matching")
        chosen = min(assignments, key=lambda cells: (
            sum(candidates[body][cell][0] for body, cell in zip(movers, cells)),
            sum(candidates[body][cell][1] for body, cell in zip(movers, cells)), cells,
        ))

        def apply(draft):
            draft.positions.update(zip(movers, chosen))
            for resident in residents:
                draft.positions.pop(resident)
                draft.modes[resident] = "frozen"

        self.atomic(apply, fail=fail)

    def restore(self, body, cell):
        require(self.modes.get(body) == "frozen", "not frozen")
        require(cell in self.legal - self.protected() - set(self.positions.values()), "target")
        self.modes[body] = "active"
        self.positions[body] = cell

    def advance(self, ticks):
        if not self.stopped:
            self.tick += ticks

    def map_content(self, key, source, item, *, authorized):
        require(authorized and source in self.cognition, "source")
        require(len(key) == 6 and all(key), "effect key")
        if key in self.effects:
            require(self.effects[key][0] == source, "effect conflict")
            return self.effects[key][1]
        chosen = self.instantiate(("mapping", key), item)
        self.effects[key] = (source, chosen)
        return chosen
