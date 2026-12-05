"""Independent finite witnesses for the fixed WORLD_RULES v0.2.0 candidate."""
from pathlib import Path
import sqlite3
import tempfile


HEAD = "6d6f3f0f01945df8bce48280de8ea999b879ca2b"
WORK = Path(__file__).resolve().parents[2] / ".work"


def check(name, actual, expected):
    if actual != expected:
        raise AssertionError(f"{name}: {actual!r} != {expected!r}")
    print(f"{name} {actual!r}")


def publication_witness(directory: Path):
    # Two synthetic stores, with immutable versions and a separate publication marker.
    rule_path = directory / "rules.sqlite"
    entity_path = directory / "entities.sqlite"
    for path in (rule_path, entity_path):
        with sqlite3.connect(path) as database:
            database.execute("CREATE TABLE state (version INTEGER PRIMARY KEY)")
            database.execute("INSERT INTO state VALUES (2)")
    with sqlite3.connect(rule_path) as database:
        database.execute("CREATE TABLE published (version INTEGER)")
        database.execute("INSERT INTO published VALUES (2)")
        database.execute("INSERT INTO state VALUES (3)")

    def read(reopen_entity: Path):
        with sqlite3.connect(rule_path) as rules:
            version, = rules.execute("SELECT version FROM published").fetchone()
            with sqlite3.connect(reopen_entity) as entities:
                newest, = entities.execute("SELECT max(version) FROM state").fetchone()
                ready = all(database.execute(
                    "SELECT 1 FROM state WHERE version = ?", (version,)
                ).fetchone() for database in (rules, entities))
            return (version, version) if ready else "closed", newest

    with sqlite3.connect(rule_path) as rules:
        newest_rule, = rules.execute("SELECT max(version) FROM state").fetchone()
    old_view, newest_entity = read(entity_path)
    check("I05 staged mixed raw rows / reopened published view",
          ((newest_rule, newest_entity), old_view), ((3, 2), (2, 2)))
    with sqlite3.connect(entity_path) as entities:
        entities.execute("INSERT INTO state VALUES (3)")
    check("I05 ready, still not published", read(entity_path)[0], (2, 2))
    with sqlite3.connect(rule_path) as rules:
        rules.execute("UPDATE published SET version = 3")
    check("I05 reopen after marker, lost ACK", read(entity_path)[0], (3, 3))
    with sqlite3.connect(entity_path) as entities:
        entities.execute("DELETE FROM state WHERE version = 3")
    check("I05 missing published participant fails closed", read(entity_path)[0], "closed")


def main():
    print(f"candidate={HEAD}")

    feasible_facts = {("resident", "bronze"), ("visitor", "silver")}
    subject_ok = {("resident", "bronze")}
    object_ok = {("visitor", "silver")}
    check("I01 independent matches / legal joint support",
          (bool(feasible_facts & subject_ok), bool(feasible_facts & object_ok),
           sorted(feasible_facts & subject_ok & object_ok)), (True, True, []))

    def full_snapshot(member, ancestor, scoped_rules):
        return tuple(sorted(rule for region, group, rule in scoped_rules
                            if region == ancestor and group == member))

    rules = [("north", "guild", "hidden-ban"), ("south", "guild", "other-ban")]
    check("I02 empty match becomes hidden denial after reparent and membership change",
          (full_snapshot("none", "south", rules),
           full_snapshot("guild", "south", rules),
           full_snapshot("guild", "north", rules)), ((), ("other-ban",), ("hidden-ban",)))

    # At tick 15, lower accepted sequence is earlier within the same priority class.
    events = [(15, 2, 1, "external"), (15, 1, 0, "arrival"),
              (15, 0, 3, "enable"), (15, 0, 2, "expiry"), (10, 1, 9, "earlier")]
    settled = sorted(events)
    check("I03 effective tick / class / ordinal; an earlier insert is sealed out",
          ([event[-1] for event in settled], (15, 0, 1, "late-insert") > settled[2]),
          (["earlier", "expiry", "enable", "arrival", "external"], False))

    # Unpublished future enable is not an already-effective permission.
    # The existing route needs the enable at tick 20, so revoking its independent
    # approval at that tick exposes an uncovered branch of the guarantee proof.
    def terminal_options(alternate_cell, already_published_window, live_approval):
        future_cell = already_published_window or live_approval
        return tuple(cell for cell, legal in (("future", future_cell), ("independent", alternate_cell))
                     if legal)

    check("I04 pending publication loses approval; alternate and committed window controls",
          (terminal_options(False, False, True), terminal_options(False, False, False),
           terminal_options(True, False, False), terminal_options(False, True, False)),
          (("future",), (), ("independent",), ("future",)))
    # An already sealed earlier hard-boundary event cannot be inserted again.
    check("I04 conditional enable and arrival share tick with earlier grant expiry",
          [event[-1] for event in sorted([(20, 1, 1, "arrival"), (20, 0, 9, "enable"),
                                          (20, 0, 8, "grant-expiry")])],
          ["grant-expiry", "enable", "arrival"])

    WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="wr-rereview-", dir=WORK) as location:
        publication_witness(Path(location))


if __name__ == "__main__":
    main()
