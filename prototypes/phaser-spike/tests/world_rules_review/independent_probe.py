"""Finite witness examples for the WORLD_RULES P0 design review."""
from pathlib import Path
import json
import subprocess


REVIEW_SHA = "cf47f4c55a19dac273202cb69fd46e74f272abe8"
ROOT = Path(__file__).resolve().parents[4]


def witness(case, actual, expected):
    print(f"{case} {json.dumps(actual, ensure_ascii=False, sort_keys=True)}")
    if actual != expected:
        raise AssertionError(f"{case}: expected {expected!r}, got {actual!r}")


def has_trusted_root(edges, subject):
    visited = set()
    while subject != "creator":
        if subject in visited or subject not in edges:
            return False
        visited.add(subject)
        subject = edges[subject]
    return True


def main():
    subprocess.run(
        ["git", "cat-file", "-e", f"{REVIEW_SHA}^{{commit}}"], cwd=ROOT, check=True
    )
    print(f"review_sha={REVIEW_SHA}")

    parent = {("resident", 1, True), ("resident", 2, True)}
    lower_rules = {
        "shrink": {("resident", 1, True)},
        "allow_forbidden": {("visitor", 1, True)},
        "expand_subjects": parent | {("visitor", 1, True)},
        "raise_cap": parent | {("resident", 3, True)},
        "remove_condition": parent | {("resident", 1, False)},
    }
    witness("P01", {name: rules <= parent for name, rules in lower_rules.items()}, {
        "shrink": True, "allow_forbidden": False, "expand_subjects": False,
        "raise_cap": False, "remove_condition": False,
    })

    cap, key = {"a", "b"}, {"a", "c"}
    witness("P02", {
        "conjunction": sorted(cap & key),
        "disjunction": sorted(cap | key),
        "disjunction_escapes_parent": sorted((cap | key) - (cap & key)),
        "partial_overlap": sorted({"a", "b"} & {"b", "c"}),
        "full_overlap": sorted({"a", "b"} & {"a", "b"}),
        "disjoint_overlap": sorted({"a"} & {"z"}),
    }, {
        "conjunction": ["a"], "disjunction": ["a", "b", "c"],
        "disjunction_escapes_parent": ["b", "c"], "partial_overlap": ["b"],
        "full_overlap": ["a", "b"], "disjoint_overlap": [],
    })

    old_local, new_local = {"x"}, {"y"}
    allowed_before, allowed_after = {"x", "y"} - old_local, {"x", "y"} - new_local
    witness("P03", {
        "old_scope_covered": sorted(old_local & new_local),
        "broadening": sorted(allowed_after - allowed_before),
        "after_removal": sorted({"x", "y"} - set()),
    }, {"old_scope_covered": [], "broadening": ["x"], "after_removal": ["x", "y"]})

    cyclic = {"zero": "delegate", "delegate": "zero"}
    rooted = {"zero": "creator", "delegate": "zero"}
    witness("P04", {
        "cycle_local_refs_present": set(cyclic.values()) <= cyclic.keys(),
        "cycle_rooted": has_trusted_root(cyclic, "zero"),
        "trusted_chain_rooted": has_trusted_root(rooted, "delegate"),
        "revoked_rooted": has_trusted_root({"delegate": "zero"}, "delegate"),
    }, {
        "cycle_local_refs_present": True, "cycle_rooted": False,
        "trusted_chain_rooted": True, "revoked_rooted": False,
    })

    read_revision, revision_at_commit = 7, 8
    old_matches, new_matches = {"allow-1": 3}, {"allow-1": 3, "new-deny": 1}
    witness("P05", {
        "precheck_would_commit": read_revision == 7,
        "commit_fence_would_commit": read_revision == revision_at_commit,
        "old_matches_unchanged": all(new_matches[k] == v for k, v in old_matches.items()),
        "applicable_set_unchanged": old_matches == new_matches,
    }, {
        "precheck_would_commit": True, "commit_fence_would_commit": False,
        "old_matches_unchanged": True, "applicable_set_unchanged": False,
    })

    def settlement(arrival, expiry):
        return "arrived" if arrival < expiry else "ruptured"

    witness("P06", {
        "effective_10_expiry_15_processed_20": settlement(10, 15),
        "wrong_processing_clock_20": settlement(20, 15),
        "same_tick_15": settlement(15, 15),
        "late_16": settlement(16, 15),
        "two_claims_one_cell_feasible": len({"emergency-A", "emergency-A"}) == 2,
    }, {
        "effective_10_expiry_15_processed_20": "arrived",
        "wrong_processing_clock_20": "ruptured", "same_tick_15": "ruptured",
        "late_16": "ruptured", "two_claims_one_cell_feasible": False,
    })

    hidden_denial = {"hidden-DENY"}
    public_visibility = set()
    witness("P07", {
        "trusted_hard_denial": bool(hidden_denial),
        "filtered_first_hard_denial": bool(hidden_denial & public_visibility),
        "public_rule_refs": sorted(hidden_denial & public_visibility),
        "whole_bundle": (3, 3) in {(2, 2), (3, 3)},
        "mixed_bundle": (3, 2) in {(2, 2), (3, 3)},
    }, {
        "trusted_hard_denial": True, "filtered_first_hard_denial": False,
        "public_rule_refs": [], "whole_bundle": True, "mixed_bundle": False,
    })

    old_command, restored_command = ("world", "line", 1, "caller", "c"), (
        "world", "line", 2, "caller", "c"
    )
    witness("P08", {
        "same_view": {"etag": "same"} == {"etag": "same"},
        "reduced_key_alias": old_command[-2:] == restored_command[-2:],
        "scoped_key_alias": old_command == restored_command,
        "available_after_two_holds_on_one_item": 1 - 2,
    }, {
        "same_view": True, "reduced_key_alias": True, "scoped_key_alias": False,
        "available_after_two_holds_on_one_item": -1,
    })


if __name__ == "__main__":
    main()
