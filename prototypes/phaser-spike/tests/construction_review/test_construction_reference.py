"""CA identifiers map each witness to Proposed decisions in CONSTRUCTION_TRACEABILITY."""
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier, Thread
import unittest

import construction_reference as ref


class DesignWitnesses(unittest.TestCase):
    def test_ca01_blueprint(self):
        registry = {("chair", 1)}
        part = dict(id="chair_a", definition="chair", version=1, position=[0, 0, 0])
        base = dict(version=1, parts=[part])
        self.assertEqual(ref.blueprint(json.dumps(base), registry), base)
        invalid = [dict(base, shell="echo synthetic"), dict(base, parts=[part, part])]
        for field in ("unknown", "sql", "python", "javascript", "path", "function"):
            invalid.append(dict(base, parts=[dict(part, **{field: "synthetic"})]))
        for definition in ("unregistered", "../synthetic", "chair()"):
            invalid.append(dict(base, parts=[dict(part, definition=definition)]))
        for payload in invalid:
            with self.subTest(payload=payload), self.assertRaises(ref.Rejected):
                ref.blueprint(json.dumps(payload), registry)
        with self.assertRaises(ref.Rejected):
            ref.blueprint(json.dumps(base), registry, limit=0)
        with self.assertRaises(ref.Rejected):
            ref.blueprint('{"version":1,"version":2,"parts":[]}', registry)

    def test_ca02_coordinates_and_expansion(self):
        def read_cell(x, y="0", z="0"):
            return ref.cell(ref.exact_json(f"[{x},{y},{z}]"))

        self.assertEqual(read_cell("-2147483648", "2147483647.0", "-0.0"),
                         (-2147483648, 2147483647))
        for value in ("true", "2147483647.0000000001", "2147483648",
                      "-2147483649", "NaN", "Infinity", '"1"', "1e-300"):
            with self.subTest(value=value), self.assertRaises(ref.Rejected):
                read_cell(value)
        with self.assertRaises(ref.Rejected):
            read_cell("0", z="1")
        old = ref.Plot((0, 0), (2, 2), frozenset({(0, 0), (1, 1)}))
        new = ref.expand(old, (-2, -1), (4, 3), {(-1, 0)})
        self.assertEqual(new.ground, {(0, 0), (1, 1), (-1, 0)})
        self.assertNotIn((-2, -1), new.ground)
        for origin, size, fill in [
            ((0, 0), (1, 2), set()), ((1, 0), (2**31-1, 2), set()),
            ((-9, -9), (11, 11), set()), ((0, 0), (2, 2), {(0, 0)}),
            ((-2, -1), (4, 3), {(-3, 0)}),
        ]:
            with self.subTest(origin=origin, size=size, fill=fill):
                with self.assertRaises(ref.Rejected):
                    ref.expand(old, origin, size, fill)
        self.assertEqual(old.origin, (0, 0))

    def test_ca03_space_and_occupation(self):
        state = dict(ground={(0, 0), (1, 0)}, footprint=[(0, 0)], interaction=(1, 0),
                     edge=((1, 0), (1, 1)), blocked=set(), occupied=set(), reserved=set())
        ref.validate_space(**state)
        for field, value in [
            ("ground", {(1, 0)}), ("blocked", {(0, 0)}),
            ("interaction", (2, 0)), ("interaction", (0, 0)),
            ("edge", ((0, 0), (1, 1))), ("edge", ((9, 9), (9, 10))),
            ("occupied", {(0, 0)}), ("reserved", {(0, 0)}),
        ]:
            with self.subTest(field=field, value=value), self.assertRaises(ref.Rejected):
                ref.validate_space(**dict(state, **{field: value}))

    def test_ca04_joint_exit_and_emergency(self):
        ref.emergency({"safe"}, "source", "target", "safe", set())
        for fallback, protected in [("source", set()), ("target", set()),
                                    ("safe", {"safe"}), ("realm", set())]:
            with self.subTest(fallback=fallback), self.assertRaises(ref.Rejected):
                ref.emergency({"safe", "source", "target"}, "source", "target",
                              fallback, protected)
        first = [("a", "window-1"), ("b", "window-2")]
        second = [("a", "window-1")]
        self.assertTrue(ref.jointly_payable([first, second]))
        for incompatible in [[("b", "single-use"), ("a", "single-use")],
                             [("a", "window-2")], []]:
            self.assertFalse(ref.jointly_payable([[("a", "single-use")], incompatible]))

    def test_ca05_parent_spawn_and_portal(self):
        state = dict(parent="L", parents={"L": "location", "R": "region"},
                     source=(0, 0), spawn=(1, 0), ground={(0, 0), (1, 0)},
                     kind="door", mode="ordinary")
        ref.check_connection(**state)
        ref.check_connection(**dict(state, kind="teleport", mode="magic"))
        for changes in (dict(parent="missing"), dict(parent="R"), dict(spawn=(0, 0)),
                        dict(spawn=(2, 0)), dict(kind="teleport"), dict(mode="magic")):
            with self.subTest(changes=changes), self.assertRaises(ref.Rejected):
                ref.check_connection(**dict(state, **changes))

    def test_ca06_identity_rights_and_revocation(self):
        ref.authorize("0", "0", {"alter"}, "alter")
        for rights in ("own", "access", "use", "manage", "dispose"):
            with self.subTest(rights=rights), self.assertRaises(ref.Rejected):
                ref.authorize("0", "0", {rights}, "alter")
        with self.assertRaises(ref.Rejected):
            ref.authorize("explorer", "admin", {"alter"}, "alter")
        with self.assertRaises(ref.Rejected):
            ref.authorize("0", "0", set(), "alter")

    def test_ca10_authorized_projection(self):
        public = {"version": 1, "objects": ["public chair"]}
        self.assertEqual(ref.project(True, public, private={"hidden": "a"}),
                         ref.project(True, public, private={"hidden": ["b", "c"]}))
        absent = ref.project(False, None, private={})
        self.assertEqual(absent, ref.project(False, public, private={"text": "synthetic"}))
        self.assertEqual(absent, {"error": "unavailable"})


class TransactionWitnesses(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "synthetic.sqlite"
        self.db = self.connect()
        ref.fixture(self.db)
        self.scope = ("line-a", "g1")
        self.stage = dict(project="project-a", stage="first", cost=1, last=True)

    def connect(self, path=None):
        db = sqlite3.connect(path or self.path)
        self.addCleanup(db.close)
        return db

    def queue(self, *rows):
        with self.db:
            self.db.executemany("INSERT INTO pending VALUES (?, ?, ?, ?)",
                                [(*row, "project-a") for row in rows])

    def settle(self, *, seq=1, now=10, command="cmd", content=None, **options):
        return ref.settle(self.db, self.scope, "builder", command,
                          self.stage if content is None else content, seq, now, **options)

    def test_ca07_competing_projects_and_release(self):
        start = Barrier(2)
        results = []

        def compete(project):
            with sqlite3.connect(self.path) as other:
                start.wait(timeout=5)
                try:
                    ref.reserve(other, project, 3)
                except ref.Rejected:
                    results.append((project, "rejected"))
                else:
                    results.append((project, "accepted"))
            other.close()

        workers = [Thread(target=compete, args=(project,)) for project in ("a", "b")]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=10)
        self.assertCountEqual([status for _, status in results], ["accepted", "rejected"])
        winner = next(project for project, status in results if status == "accepted")
        ref.cancel(self.db, winner)
        ref.reserve(self.db, "third", 3)
        self.assertEqual(ref.snapshot(self.db)["leases"], [("third", 3)])

    def test_ca07_rollback_and_replay(self):
        ref.reserve(self.db, "project-a", 2)
        self.queue((1, 10, 2), (2, 11, 2))
        before = ref.snapshot(self.db)
        self.assertEqual(before["projects"], [("project-a", 0, "accepted")])
        self.assertEqual(before["entities"], [])
        for point in ("world", "state", "watermark", "receipt", "outbox"):
            with self.subTest(point=point), self.assertRaisesRegex(RuntimeError, point):
                self.settle(fail_after=point)
            self.assertEqual(ref.snapshot(self.db), before)
            with self.assertRaisesRegex(ref.Rejected, "effective order"):
                self.settle(seq=2, now=20, command="later")
        self.assertEqual(self.settle(now=20), "first")
        after = ref.snapshot(self.db)
        self.assertEqual(after["stock"], [(2,)])
        self.assertEqual(after["projects"], [("project-a", 1, "completed")])
        self.assertEqual(after["protections"], [("exit", "first")])
        self.assertEqual(after["meta"], [("line-a", "g1", 1)])
        self.assertEqual(after["history"], [("first",)])
        self.assertEqual(len(after["receipts"]), 1)
        self.assertEqual({row[3] for row in after["outbox"]}, {"reader-a", "reader-b"})
        self.db.close()
        self.db = self.connect()
        self.assertEqual(self.settle(content=dict(reversed(list(self.stage.items())))), "first")
        with self.assertRaisesRegex(ref.Rejected, "command reused"):
            self.settle(content=dict(self.stage, cost=2))
        with self.assertRaisesRegex(ref.Rejected, "unauthorized"):
            self.settle(allowed=False)
        self.assertEqual(ref.snapshot(self.db), after)

    def test_ca10_authoritative_dependencies(self):
        ref.reserve(self.db, "project-a", 1)
        self.queue((1, 10, 2))
        before = ref.snapshot(self.db)
        required = {("scene", "visible"): 2, ("portal", "synthetic-hidden"): 1}
        for expected in ({("scene", "visible"): 2}, dict(required, unrelated=1)):
            with self.assertRaisesRegex(ref.Rejected, "dependencies"):
                self.settle(expected=expected, dependencies=required)
            self.assertEqual(ref.snapshot(self.db), before)
        self.assertEqual(self.settle(expected=required, dependencies=required), "first")

    def test_ca08_effective_time_and_offline(self):
        ref.reserve(self.db, "project-a", 2)
        self.queue((2, 10, 2), (1, 10, 0))
        before = ref.snapshot(self.db)
        for seq, now, online in [(1, 9, True), (2, 10, True), (1, 10, False)]:
            with self.assertRaisesRegex(ref.Rejected, "effective order"):
                self.settle(seq=seq, now=now, worker_online=online)
        tick = ref.elapsed(9, 1000, False)
        self.assertEqual(tick, 9)
        self.assertEqual(ref.snapshot(self.db), before)
        self.assertEqual(self.settle(now=ref.elapsed(tick, 1, True)), "first")

    def test_ca08_cancel_keeps_committed_stage(self):
        ref.reserve(self.db, "project-a", 2)
        self.queue((1, 10, 2), (2, 10, 2))
        self.settle(content=dict(self.stage, last=False))
        with self.assertRaises(RuntimeError):
            self.settle(content=dict(self.stage, stage="second"), seq=2,
                        command="next", fail_after="outbox")
        ref.cancel(self.db, "project-a")
        after = ref.snapshot(self.db)
        self.assertEqual(after["projects"], [("project-a", 1, "cancelled")])
        self.assertEqual(after["history"], [("first",)])
        self.assertEqual(after["stock"], [(2,)])
        self.assertEqual(after["leases"], [])
        self.assertEqual(after["map_state"], [("first", 1)])
        self.assertEqual(after["pending"], [])

    def test_ca09_real_source_and_mapping_dedup(self):
        event = dict(id="synthetic-source", kind="collected", actual=True)
        for candidate in (dict(event, actual=False), dict(event, kind="unknown")):
            with self.assertRaises(ref.Rejected):
                ref.mapping_source(candidate, {"collected"})
        source = ref.mapping_source(event, {"collected"})
        ref.reserve(self.db, "project-a", 2)
        self.queue((1, 10, 2), (2, 10, 2))
        before = ref.snapshot(self.db)
        with self.assertRaises(RuntimeError):
            self.settle(content=dict(self.stage, source=source), fail_after="outbox")
        self.assertEqual(ref.snapshot(self.db), before)
        self.settle(content=dict(self.stage, source=source, last=False))
        after = ref.snapshot(self.db)
        with self.assertRaises(sqlite3.IntegrityError):
            self.settle(content=dict(self.stage, source=source, stage="duplicate"),
                        seq=2, command="different")
        self.assertEqual(ref.snapshot(self.db), after)
        self.assertEqual(after["mapped"], [("line-a", source, "book")])

    def test_ca11_checkpoint_and_scope(self):
        ref.reserve(self.db, "project-a", 2)
        self.queue((1, 10, 2), (2, 11, 2))
        self.settle(content=dict(self.stage, last=False))
        restored = self.connect(self.path.with_name("copy.sqlite"))
        self.db.backup(restored)
        checkpoint = ref.snapshot(self.db)
        self.assertEqual(ref.snapshot(restored), checkpoint)
        self.assertEqual(checkpoint["leases"], [("project-a", 1)])
        with restored:
            restored.execute("UPDATE meta SET line='line-b', generation='g2'")
        for scope in (self.scope, ("line-b", "g1")):
            with self.assertRaisesRegex(ref.Rejected, "scope"):
                ref.settle(restored, scope, "builder", "cmd", self.stage, 1, 10)
        ref.settle(restored, ("line-b", "g2"), "builder", "cmd",
                   dict(self.stage, stage="second"), 2, 11)
        self.assertEqual(ref.snapshot(self.db), checkpoint)
        self.assertEqual(ref.snapshot(restored)["stock"], [(1,)])
        self.assertEqual(len(ref.snapshot(restored)["receipts"]), 2)


if __name__ == "__main__":
    unittest.main()
