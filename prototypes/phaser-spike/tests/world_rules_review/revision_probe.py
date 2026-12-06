"""Offline finite WORLD_RULES contract examples, with no production adapters."""

from dataclasses import dataclass, replace
from itertools import combinations, permutations, product


def expect(label, actual, expected):
    if actual != expected:
        raise AssertionError(f"{label}: expected {expected!r}, got {actual!r}")
    print(f"PASS {label}: {actual!r}")


def subsets(values):
    return [set(items) for size in range(len(values) + 1)
            for items in combinations(values, size)]


def hard(actions, permitted, registered=True, known=True, denied=False, conflict=False):
    return (registered and known and permitted and not denied
            and not conflict and all(actions))


def conflicts(scopes, constraints, domain):
    result = set()
    for context in domain:
        applicable = [values for scope, values in zip(scopes, constraints) if context in scope]
        if len(applicable) > 1 and not set.intersection(*applicable):
            result.add(context)
    return result


def algebra():
    domain = ("a", "b", "c")
    upper = {"a", "b"}
    key = {"a", "c"}
    expect("B01 P02 conjunction and rejected disjunction",
           (upper & key, (upper | key) - (upper & key)), ({"a"}, {"b", "c"}))
    cases = 0
    for first, second, child in product(subsets(domain), repeat=3):
        legal = not (child - (first & second))
        if legal != all(value in first and value in second for value in child):
            raise AssertionError((first, second, child))
        for value in domain:
            if hard((value in first, value in second), True) != (value in first & second):
                raise AssertionError(value)
        cases += 1
    expect("B01 finite joint composition and subset partitions", cases, 512)
    universe = list(product(("resident", "visitor"), range(1, 4), (True, False)))
    parent = {point for point in universe if point[0] == "resident" and point[1] <= 2 and point[2]}
    variants = [
        {point for point in parent if point[1] == 1},
        parent | {("visitor", 1, True)}, parent | {("resident", 3, True)},
        parent | {("resident", 1, False)},
    ]
    expect("B01 P01 tighten, enlarge subject, raise ceiling, remove condition",
           tuple(candidate <= parent for candidate in variants), (True, False, False, False))
    expect("B01 partial/full/disjoint/compatible/three-way conflict", tuple(
        tuple(sorted(conflicts(scopes, values, domain))) for scopes, values in (
            (({"a", "b"}, {"b", "c"}), ({"x"}, {"y"})),
            (({"a", "b"}, {"a", "b"}), ({"x"}, set())),
            (({"a"}, {"c"}), ({"x"}, {"y"})),
            (({"a", "b"}, {"b", "c"}), ({"x"}, {"x", "y"})),
            (({"a"},) * 3, ({"x", "y"}, {"y", "z"}, {"x", "z"})),
        )), (("b",), ("a", "b"), (), (), ("a",)))
    expect("B01 hard deny, unknown, closed, missing grant, independent base operation",
           (hard((True,), True, denied=True), hard((), True, known=False),
            hard((), True, registered=False), hard((), False), hard((), True)),
           (False, False, False, False, True))


def change(old_scope, new_scope, effective_delta, dependents, verified,
           permissions, required, versions, obligations=True):
    impact = old_scope | new_scope | effective_delta | dependents
    return (impact <= verified and required <= permissions
            and len(versions) <= len(set(rule for rule, _ in versions)) and obligations)


def lifecycle():
    scope = {"X", "Y", "child", "tenant", "transit"}
    args = ({"X"}, {"Y"}, {"child"}, {"tenant", "transit"})
    required = {("remove", "X"), ("publish", "Y")}
    expect("B02 P03 move checks both domains and downstream closure", (
        change(*args, scope, {("publish", "Y")}, required, [("rule", 2)]),
        change(*args, scope, required, required, [("rule", 2)]),
        change(*args, scope - {"child"}, required, required, [("rule", 2)]),
        change(*args, scope, required, required, [("rule", 1), ("rule", 2)]),
        change(*args, scope, required, required, [], obligations=False),
    ), (False, True, False, False, False))
    effective = {"active": {"X"}, "suspended": {"X"}, "expired": set()}
    expect("B02 suspended protection remains",
           tuple("X" not in effective[state] for state in ("active", "suspended", "expired")),
           (False, False, True))
    expect("B02 restore/replacement require current authority",
           tuple(change(*args, scope, required, required | {(op, "X")}, [("rule", 2)])
                 for op in ("restore", "replace")), (False, False))
    expect("B02 reparent/membership/expiry require old and newly effective closure",
           tuple(change({"X"}, {"Y"}, {delta}, set(), {"X", "Y"}, required, required, [])
                 for delta in ("parent", "organization", "scheduled-scope")), (False,) * 3)


@dataclass(frozen=True)
class Grant:
    parent: str | None
    scope: frozenset
    operations: frozenset
    start: int
    end: int
    active: bool = True
    may_delegate: bool = False


def rooted(graph, name, tick, seen=frozenset()):
    grant = graph.get(name)
    if name in seen or not grant or not grant.active or not grant.start <= tick < grant.end:
        return False
    if name == "creator":
        return grant.parent is None
    parent = graph.get(grant.parent)
    return bool(parent and parent.may_delegate and grant.scope <= parent.scope
                and grant.operations <= parent.operations and parent.start <= grant.start
                and grant.end <= parent.end
                and rooted(graph, grant.parent, tick, seen | {name}))


def approve(committed, tick, candidate, evidence, changes_trust=False):
    approver, binding = evidence
    return (not changes_trust and candidate == binding and rooted(committed, approver, tick)
            and "approve" in committed[approver].operations)


def authority():
    root = Grant(None, frozenset({"X", "Y"}), frozenset({"approve", "publish"}), 0, 20,
                 may_delegate=True)
    zero = Grant("creator", frozenset({"X"}), frozenset({"publish"}), 1, 15)
    auditor = replace(zero, operations=frozenset({"approve"}))
    committed = {"creator": root, "zero": zero, "auditor": auditor}
    binding = ("L0 diff", "world", "line", 1, "rules-v7", "grant-v2", "impact", "plan",
               "validator-v1", "trust-v1")
    evidence = ("auditor", binding)
    cyclic = {"zero": replace(root, parent="auditor"), "auditor": replace(root, parent="zero")}
    expect("B03 P04 independent L0 approval, self-add, cycle, revoked ancestor", (
        approve(committed, 4, binding, evidence),
        approve({"creator": root}, 4, binding, ("zero", binding)),
        all(rooted(cyclic, name, 4) for name in cyclic),
        approve(committed | {"creator": replace(root, active=False)}, 4, binding, evidence),
    ), (True, False, False, False))
    expect("B03 candidate cannot add a needed approval edge in the same batch", (
        approve(committed, 4, binding, ("new-auditor", binding)),
        approve(committed | {"new-auditor": auditor}, 4, binding, ("new-auditor", binding)),
    ), (False, True))
    expect("B03 approval binds every field, actual trust and time",
           (tuple(approve(committed, 4, binding[:i] + ("other",) + binding[i+1:], evidence)
                  for i in range(len(binding))),
            approve(committed, 4, binding, evidence, changes_trust=True),
            approve(committed, 15, binding, evidence)), ((False,) * 10, False, False))
    expect("B03 delegated scope, operation and deadline",
           tuple(rooted(committed | {"zero": grant}, "zero", 4) for grant in (
               zero, replace(zero, scope=frozenset({"outside"})),
               replace(zero, operations=frozenset({"grant"})), replace(zero, end=21),
           )), (True, False, False, False))


@dataclass(frozen=True)
class Intent:
    context: tuple = ("world", "line", 1, "zero")
    operation: str = "publish"
    target: str = "letter"
    scope: str = "X"


@dataclass(frozen=True)
class Policy:
    granted: bool = True
    tick: int = 7
    parent: str = "quiet"
    member: bool = False
    rules: tuple = ()
    complete: bool = True


def evaluate(intent, state):
    scope = {intent.scope, state.parent}
    if state.member:
        scope.add("community")
    matches = tuple(name for name, location, start, end in state.rules
                    if location in scope and start <= state.tick < end)
    decision = hard((), state.granted, known=state.complete, denied=bool(matches))
    return decision, matches


def commit(intent, receipt_intent, state):
    return intent == receipt_intent and evaluate(intent, state)[0]


def commit_order():
    intent = Intent()
    old = Policy()
    restricted = replace(old, rules=(("hidden", "X", 0, 99),))
    prior_refs = {"existing-limitation": 3}
    after_refs = prior_refs | {"hidden": 1}
    expect("B04 original hit versions unchanged but additional applicable deny blocks",
           (all(after_refs[key] == version for key, version in prior_refs.items()),
            commit(intent, intent, restricted)), (True, False))
    for order in permutations(("action", "revoke")):
        state, history = old, []
        for operation in order:
            if operation == "revoke":
                state = replace(state, granted=False, tick=8)
            elif commit(intent, intent, state):
                history.append(intent.target)
        expect(f"B04 P05 commit order {order}", history, ["letter"] if order[0] == "action" else [])
    timed = replace(old, rules=(("timed", "X", 8, 9),))
    crossed = replace(old, rules=(("parent", "other", 0, 99), ("member", "community", 0, 99)))
    expect("B04 new matching rule, empty domain, start and expiry, reparent, member, intent binding, unrelated",
           (commit(intent, intent, restricted), evaluate(intent, old)[1],
            *(commit(intent, intent, replace(timed, tick=tick)) for tick in (7, 8, 9)),
            commit(intent, intent, replace(crossed, parent="other")),
            commit(intent, intent, replace(crossed, member=True)),
            commit(replace(intent, target="other"), intent, old),
            commit(replace(intent, scope="Z"), replace(intent, scope="Z"), restricted)),
           (False, (), True, False, True, False, False, False, True))


def transit(mode, arrival, expiry, random_cells, emergency):
    if arrival < expiry:
        return ("arrived", "target")
    if mode == "ordinary":
        return ("interrupted", "source")
    return ("ruptured", next(iter(sorted(random_cells)), emergency))


def feasible(choices, legal_cells, capacity, queue):
    for assignments in product(*(choices[actor] for actor in queue)):
        cells, resources, ticks = zip(*assignments)
        exclusive = [resource for resource in resources if resource is not None]
        if (len(set(cells)) == len(cells) and set(cells) <= legal_cells
                and len(set(exclusive)) == len(exclusive) and list(ticks) == sorted(ticks)
                and all(ticks.count(tick) <= capacity.get(tick, 0) for tick in set(ticks))):
            return True
    return False


def scene_guarantees():
    events = [(15, 2, "external-write"), (15, 0, "expiry"), (10, 1, "arrival")]
    processing_tick = 20
    due = sorted(event for event in events if event[0] <= processing_tick)
    arrivals = [transit("magic", effective_tick, 15, set(), "safe")
                for effective_tick, _, name in due if name == "arrival"]
    expect("B05 delayed processing uses previously effective arrival, not worker time",
           (arrivals, transit("magic", processing_tick, 15, set(), "safe")),
           ([("arrived", "target")], ("ruptured", "safe")))
    expect("B05 D13 delayed queue sorts by effective tick and same-tick priority",
           [name for _, _, name in sorted(events)], ["arrival", "expiry", "external-write"])
    expect("B05 P06 arrival 10 processed 20; same tick and late rupture; ordinary interruption", (
        transit("magic", 10, 15, {"random"}, "safe"),
        transit("magic", 15, 15, {"random"}, "safe"),
        transit("magic", 16, 15, set(), "safe"),
        transit("ordinary", 15, 15, set(), None),
    ), (("arrived", "target"), ("ruptured", "random"), ("ruptured", "safe"),
        ("interrupted", "source")))
    cells, slots, queue = {"E1", "E2"}, {1: 1, 2: 1}, ("a", "b")
    shared = {"a": [("E1", "same-item", 1)], "b": [("E2", "same-item", 2)]}
    renewable = {"a": [("E1", None, 1)], "b": [("E2", None, 2)]}
    moved = renewable | {"a": [("E3", None, 1)]}
    emergency_choices = {"transit": [("safe", None, 1)]}
    expect("B05 source and target both illegal; removing the sole emergency lease is rejected", (
        feasible(emergency_choices, {"safe"}, slots, ("transit",)),
        feasible(emergency_choices, set(), slots, ("transit",)),
        transit("magic", 16, 15, {"source", "target"} & {"safe"}, "safe"),
    ), (True, False, ("ruptured", "safe")))
    expect("B05 joint leases: one resource, service windows, reverse readiness, denial and migration", (
        feasible(shared, cells, slots, queue),
        feasible(renewable, cells, slots, queue),
        feasible(renewable, cells, slots, queue[::-1]),
        feasible(renewable, cells - {"E1"}, slots, queue),
        feasible(moved, {"E2", "E3"}, slots, queue),
        feasible(renewable, cells, {1: 1}, queue),
    ), (False, True, False, False, True, False))


ROUTES = ("query", "error", "etag", "cursor", "cache", "conditional", "prefetch",
          "resource", "redirect", "old-url", "old-token", "receipt")


@dataclass(frozen=True)
class View:
    discovered: tuple
    result: str
    hidden_scene_version: int
    hidden_rule: str


def project(route, allowed, current, gate, view, conditional_match=False):
    if not (allowed and current and gate):
        return ("unavailable", ())
    visible = view.discovered
    version = ("projected", visible)
    if route == "conditional" and conditional_match:
        return ("unchanged", version)
    fields = {
        "query": visible,
        "error": "public-denial" if view.result == "denied" else None,
        "etag": version,
        "cursor": len(visible),
        "cache": (version, visible),
        "conditional": version,
        "prefetch": tuple(f"/view/{entry}" for entry in visible),
        "resource": visible[:1],
        "redirect": visible[:1],
        "old-url": visible[:1],
        "old-token": version,
        "receipt": (view.result, ()),
    }
    return ("ok", fields[route])


def visibility():
    actor = Intent()
    worlds = [Policy(rules=((name, "X", 0, 20),)) for name in ("hidden-v1", "hidden-v2")]
    first, second = [evaluate(actor, world) for world in worlds]
    expect("B06 P07 hidden denies, trusted diagnosis, missing fact and no view credential",
           (first, second, evaluate(actor, replace(worlds[0], complete=False))[0],
            commit(actor, ("visible",), worlds[0])),
           ((False, ("hidden-v1",)), (False, ("hidden-v2",)), False, False))
    public1 = View(("lobby",), "denied" if not first[0] else "allowed", 1, first[1][0])
    public2 = replace(public1, result="denied" if not second[0] else "allowed",
                      hidden_rule=second[1][0])
    public3 = replace(public1, hidden_scene_version=2)
    for route in ROUTES:
        baseline = project(route, True, True, True, public1, conditional_match=True)
        expect(f"M04 {route}: paired, revoked, stale generation, gate closed",
               (baseline == project(route, True, True, True, public2, conditional_match=True),
                baseline == project(route, True, True, True, public3, conditional_match=True),
                *(project(route, grant, current, gate, public1, conditional_match=True)[0]
                  for grant, current, gate in ((False, True, True), (True, False, True),
                                               (True, True, False)))),
               (True, True, "unavailable", "unavailable", "unavailable"))


@dataclass(frozen=True)
class Bundle:
    versions: tuple
    migrated: int
    cost: int
    events: tuple
    watermark: int
    receipt: str | None


BEFORE = Bundle((2,) * 6, 0, 0, (), 9, None)
AFTER = Bundle((3,) * 6, 1, 1, ("transition",), 10, "applied")
FAULTS = ("prepare", "migration", "fee", "receipt", "event", "watermark", "switch",
          "unknown_before", "unknown_after", "ack", "delivery")


def publish(bundle, journal, request, fault=None, earlier_pending=False):
    if request[0] in journal:
        return bundle, journal, "applied" if journal[request[0]] == request else "id-conflict"
    if earlier_pending:
        return bundle, journal, "pending"
    steps = (
        ("prepare", {"versions": (3, 2, 3, 3, 2, 3)}),
        ("migration", {"versions": (3,) * 6, "migrated": bundle.migrated + 1}),
        ("fee", {"cost": bundle.cost + 1}),
        ("receipt", {"receipt": "applied"}),
        ("event", {"events": bundle.events + ("transition",)}),
        ("watermark", {"watermark": bundle.watermark + 1}),
        ("switch", {}),
    )
    staged = bundle
    for name, changes in steps:
        staged = replace(staged, **changes)
        if fault == name:
            return bundle, journal, "pending"
    if fault == "unknown_before":
        return bundle, journal, "closed"
    # This assignment is the reference model's single durable publication boundary.
    snapshot, committed = staged, journal | {request[0]: request}
    return snapshot, committed, "closed" if fault == "unknown_after" else fault or "applied"


def recover(bundle, journal):
    valid = (bundle == BEFORE and not journal) or (bundle == AFTER and len(journal) == 1)
    return bundle if valid else None


def activation():
    request = ("change-1", "canonical diff")
    for fault in FAULTS:
        snapshot, journal, status = publish(BEFORE, {}, request, fault)
        before_commit = fault in FAULTS[:8]
        recovered = recover(snapshot, journal)
        expect(f"B07 {fault}: complete persisted state, restart and retry", (
            recovered == (BEFORE if before_commit else AFTER),
            status == ("pending" if fault in FAULTS[:7] else
                       "closed" if fault.startswith("unknown") else fault),
            publish(recovered, journal, request)[0] == AFTER,
        ), (True, True, True))
    snapshot, journal, _ = publish(BEFORE, {}, request)
    expect("B07 mixed bundles rejected, idempotency, watermark cannot cross pending event", (
        recover(replace(AFTER, versions=(3, 2, 3, 3, 3, 3)), journal),
        recover(replace(BEFORE, versions=(2, 3, 2, 2, 2, 2)), {}),
        publish(snapshot, journal, request)[2],
        publish(snapshot, journal, ("change-1", "other diff"))[2],
        publish(BEFORE, {}, request, earlier_pending=True)[0].watermark,
    ), (None, None, "applied", "id-conflict", 9))


def normative(hard_allowed, compliant, conflict, bypass):
    if not hard_allowed:
        return "hard-deny"
    if conflict:
        return "normative-conflict"
    if compliant:
        return "compliant"
    return "allowed-violation" if bypass else "path-closed"


def society():
    expect("M01 F1–F3 explicit exception, compatible compliance, D03, hard veto", (
        normative(True, False, False, False), normative(True, False, False, True),
        normative(True, True, False, False), normative(True, False, True, True),
        normative(False, False, False, True),
    ), ("path-closed", "allowed-violation", "compliant", "normative-conflict", "hard-deny"))
    committed = {("world", "line", "v1", "society", "consequence", "discipline")}
    deliveries = ["proposal", "rejected", "failed", "v1", "v1"]
    effects = {key for event in deliveries for key in committed if event == key[2]}
    expect("M01 F4 only authoritative fact once", len(effects), 1)


@dataclass
class Resource:
    state: str = "free"
    holder: str | None = None
    fact: bool = False
    irreversible: bool = False

    def estimate(self):
        return int(self.state == "free")

    def hold(self, request, proofs):
        if all(proofs) and self.state == "free":
            self.state, self.holder = "reserved", request
        return self.state == "reserved" and self.holder == request

    def settle(self, request, current, outcome, irreversible_authorized=False):
        if self.holder != request or not current:
            return False
        if self.state == "consumed":
            return self.fact or (self.irreversible and outcome == "irreversible")
        if self.state != "reserved":
            return False
        if outcome == "irreversible" and irreversible_authorized:
            self.state, self.irreversible = "consumed", True
            return True
        if outcome == "published":
            self.state, self.fact = "consumed", True
            return True
        return False

    def release(self, request):
        if self.holder == request and self.state == "reserved":
            self.state, self.holder = "free", None


def ability_costs():
    for ability, proofs in {
        "materialize-acquired-source": ("acquired", "source-right", "slot"),
        "map-private-cognition": ("source-right", "audience", "maintenance"),
        "shape-blueprint": ("blueprint", "site", "material"),
        "create-space": ("parent", "capacity", "spawn", "connection"),
        "make-law": ("current-grant", "old-new-scope", "approval", "readiness"),
    }.items():
        resource = Resource()
        valid = [True for _ in proofs]
        missing = tuple(resource.hold("A", [proof != field for proof in proofs])
                        for field in proofs)
        est = resource.estimate(), resource.estimate(), resource.state
        first, second = resource.hold("A", valid), resource.hold("B", valid)
        revoked = resource.settle("A", False, "published")
        resource.release("A")
        resource.release("A")
        released = resource.state
        resource.hold("B", valid)
        failure = resource.settle("B", True, "failed")
        success = resource.settle("B", True, "published")
        restored = replace(resource)
        repeated = restored.settle("B", True, "published")
        restored.release("B")
        expect(f"M02 {ability}: prerequisites, estimate, exclusive hold, revoke, replay", (
            missing, est, first, second, revoked, released, failure, success,
            repeated, restored.state, restored.fact,
        ), ((False,) * len(proofs), (1, 1, "free"), True, False, False, "free",
            False, True, True, "consumed", True))
    material = Resource()
    material.hold("C", [True])
    denied = material.settle("C", True, "irreversible")
    applied = material.settle("C", True, "irreversible", True)
    failed = material.settle("C", True, "failed")
    material.release("C")
    expect("M02 approved actual irreversible material survives failed build without success fact",
           (denied, applied, failed, material.state, material.fact),
           (False, True, False, "consumed", False))


def receipt(current_context, submitted_context, content, store, readable):
    if current_context != submitted_context:
        return "context-rejected"
    prior = store.get((current_context, "request-1"))
    if prior and prior[0] != content:
        return "id-conflict"
    return prior[1] if prior and readable else "unavailable"


def replay():
    context = Intent().context
    store = {(context, "request-1"): ("canonical", "success")}
    variants = (("other", "line", 1, "zero"), ("world", "other", 1, "zero"),
                ("world", "line", 2, "zero"), ("world", "line", 1, "other"))
    class TrapLookup(dict):
        def get(self, *_):
            raise AssertionError("lookup occurred before context verification")

    expect("M03 P08 identical view different world/line/generation/subject before lookup",
           tuple(receipt(candidate, context, "canonical", TrapLookup(store), True)
                 for candidate in variants),
           ("context-rejected",) * 4)
    expect("M03 current readable replay, revoked read, altered content",
           tuple(receipt(context, context, content, store, read) for content, read in (
               ("canonical", True), ("canonical", False), ("other", True),
           )), ("success", "unavailable", "id-conflict"))


def route_action(entry, identity, grant, opened, state, candidate):
    supported = {"role", "model", "web", "manage", "bulk", "admin", "auto", "timer",
                 "forced", "alias", "restore", "resource"}
    if not (entry in supported and identity and grant and opened):
        return False
    if entry == "resource":
        return project("resource", identity, grant, opened, View(("lobby",), "allowed", 0, ""))[0] == "ok"
    return commit(candidate, candidate, state)


def entries():
    route_names = ("role", "model", "web", "manage", "bulk", "admin", "auto", "timer",
                   "forced", "alias", "restore", "resource")
    for route in route_names:
        expect(f"M05 {route}: trusted permitted, spoofed, ungranted, disabled",
               tuple(route_action(route, identity, grant, enabled, Policy(), Intent())
                     for identity, grant, enabled in ((True, True, True), (False, True, True),
                                                      (True, False, True), (True, True, False))),
               (True, False, False, False))
    scope = {"X"}
    expect("M05 L1 regional delegation, out-of-scope, L0 denial",
           ({"X"} <= scope, {"Y"} <= scope, hard((), True, denied=True)), (True, False, False))


def append_interpretation(committed, interpretation):
    return (*committed, interpretation)


def clock_and_daily_life():
    clock = {"real": 10, "world": 10, "cognition": 4}
    clock["real"] += 12  # host stopped
    end_of_admin_grant, published_end = 12, 30
    expect("M06 stopped world and cognition, expired admin, published rule and retained obligation", (
        clock["world"], clock["cognition"], clock["real"] < end_of_admin_grant,
        clock["world"] < published_end,
        feasible({"a": [("E1", None, 11)]}, {"E1"}, {11: 1}, ("a",)),
    ), (10, 4, False, True, True))
    expect("Q01 historical fact, appraisal and evidence survive append-only interpretation",
           append_interpretation(("fact", "appraisal", "evidence"), "new interpretation"),
           ("fact", "appraisal", "evidence", "new interpretation"))
    clock["world"] += 5  # actual resumed world ticks
    expect("M06 resumed effective boundary", transit("magic", clock["world"], 15, set(), "E1"),
           ("ruptured", "E1"))

    def run_day(provisioned, life_can_replace):
        cognition = ("ORIENT", "PLAN", "BROWSE", "APPRAISE", "CONSOLIDATE", "WRITE")
        care = ("replenish",) if provisioned else ("seek", "search", "ration")
        return len(care) <= 1 and not life_can_replace, cognition if not life_can_replace else care

    lightweight, cognition = run_day(True, False)
    expect("N01 WR-T31/32 provisioned needs and cognitive schedule", (
        lightweight, cognition,
        run_day(False, False)[0], run_day(True, True)[0],
    ), (True, ("ORIENT", "PLAN", "BROWSE", "APPRAISE", "CONSOLIDATE", "WRITE"), False, False))


def main():
    for check in (algebra, lifecycle, authority, commit_order, scene_guarantees, visibility,
                  activation, society, ability_costs, replay, entries, clock_and_daily_life):
        check()
    print("PASS revision reference assertions (finite synthetic semantics)")


if __name__ == "__main__":
    main()
