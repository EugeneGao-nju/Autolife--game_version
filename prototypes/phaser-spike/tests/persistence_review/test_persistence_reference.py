"""PS-T01–PS-T16, executable from repository root with unittest discovery."""

import copy
import json
import shutil
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

from persistence_reference import (
    KEY, Interrupted, Rejected, atomic_pointer, check_path, create_cognition,
    create_world, database, deliver, digest, install_candidate, local_recover,
    manage_backup_catalog, publish_persona, publish_snapshot, read_persona, resume_fixture,
    rollback_before_open,
    settle, stage_persona, validate_cut, validate_files, validate_projection,
    validate_scene,
)


class PersistenceProbes(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="ps-fixture-")))
        self.world_path = self.root / "world.db"
        self.cognition_path = self.root / "cognition.db"
        self.world = stack.enter_context(database(self.world_path))
        self.cognition = stack.enter_context(database(self.cognition_path))
        create_world(self.world)
        create_cognition(self.cognition)
        self.gate = threading.Lock()
        self.key = ("w", "t", "e1", "A", "cognition", "memory")

    def state(self):
        return list(self.world.iterdump())

    def stage_files(self):
        base = self.root / "personality"
        base.mkdir()
        old = {"identity.md": "sample identity", "outlook.md": "sample outlook"}
        new = {name: value + " v2" for name, value in old.items()}
        stage_persona(self.cognition, base, old, 1)
        publish_persona(self.cognition, base, 1)
        stage_persona(self.cognition, base, new, 2)
        return base, old, new

    def test_t01_outbox_sql_error_rolls_back_world(self):
        before = self.state()
        with self.assertRaises(sqlite3.IntegrityError):
            settle(self.world, fail="outbox constraint")
        self.assertEqual(self.state(), before)
        self.assertEqual(settle(self.world), "applied")
        self.assertEqual(self.world.execute("SELECT COUNT(*) FROM outbox").fetchone()[0], 4)
        self.assertEqual(self.world.execute("SELECT position,phase,quota,revision,water FROM state")
                         .fetchone(), ("emergency", "ruptured", 0, 1, 1))

    def test_t02_replay_survives_receipt_cleanup(self):
        settle(self.world)
        before = self.state()
        self.assertEqual(settle(self.world), "applied")
        self.assertIsNone(settle(self.world, disclose=False))
        self.assertEqual(self.state(), before)
        with self.world:
            self.world.execute("DELETE FROM receipt")
        before = self.state()
        self.assertIsNone(settle(self.world))
        with self.assertRaisesRegex(Rejected, "command reuse"):
            settle(self.world, body="different")
        self.assertEqual(self.state(), before)

    def test_t03_independent_recipient_and_domain_effects_after_lost_ack(self):
        settle(self.world)
        keys = self.world.execute(f"SELECT {KEY} FROM outbox").fetchall()
        self.assertEqual({(k[3], k[5]) for k in keys},
                         {("A", "index"), ("A", "memory"), ("B", "index"), ("B", "memory")})
        with self.assertRaisesRegex(Interrupted, "before ack"):
            deliver(self.world, self.cognition, self.key, self.gate, fail="before ack")
        for key in keys:
            self.assertEqual(deliver(self.world, self.cognition, key, self.gate), "acked")
        self.assertEqual(set(self.cognition.execute(f"SELECT {KEY} FROM effects")), set(keys))
        self.assertEqual(self.cognition.execute("SELECT COUNT(*) FROM effects").fetchone()[0], 4)

    def test_t04_revoke_before_and_after_first_delivery(self):
        settle(self.world)
        with self.assertRaises(Interrupted):
            deliver(self.world, self.cognition, self.key, self.gate, fail="before ack")
        key_a_index = (*self.key[:5], "index")
        key_b_memory = (*self.key[:3], "B", *self.key[4:])
        waiting = threading.Event()

        def deliver_while_revoking():
            with database(self.world_path) as world, database(self.cognition_path) as cognition:
                waiting.set()
                return deliver(world, cognition, key_a_index, self.gate)

        with ThreadPoolExecutor(max_workers=1) as executor:
            with self.gate:
                attempt = executor.submit(deliver_while_revoking)
                self.assertTrue(waiting.wait(timeout=5))
                with self.world:
                    self.world.execute("UPDATE grant_for SET allowed=0 WHERE recipient='A'")
            self.assertEqual(attempt.result(timeout=5), "denied")
        self.assertEqual(deliver(self.world, self.cognition, key_b_memory, self.gate), "acked")
        self.assertEqual(deliver(self.world, self.cognition, self.key, self.gate), "acked")
        self.assertEqual(set(self.cognition.execute(f"SELECT {KEY} FROM effects")), {self.key, key_b_memory})

    def test_t05_backup_api_contains_wal_state(self):
        wal_path = self.root / "live.db"
        with database(wal_path) as live:
            self.assertEqual(live.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
            self.assertEqual(live.execute("PRAGMA synchronous").fetchone(), (2,))
            with live:
                live.execute("CREATE TABLE sample(id INTEGER PRIMARY KEY, ref INTEGER REFERENCES sample)")
            live.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            with live:
                live.execute("INSERT INTO sample VALUES(42,NULL)")
            with self.assertRaises(sqlite3.IntegrityError), live:
                live.execute("INSERT INTO sample VALUES(43,999)")
            self.assertGreater((self.root / "live.db-wal").stat().st_size, 0)
            raw = self.root / "raw.db"
            shutil.copyfile(wal_path, raw)
            with database(raw) as raw_connection:
                self.assertEqual(raw_connection.execute("SELECT * FROM sample").fetchall(), [])
            with database(self.root / "backup.db") as backup:
                live.backup(backup)
                self.assertEqual(backup.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
                self.assertEqual(backup.execute("SELECT * FROM sample").fetchall(), [(42, None)])

    def test_t06_individually_valid_databases_can_fail_joint_cut(self):
        settle(self.world)
        validate_cut(self.world, self.cognition)
        with self.assertRaises(Interrupted):
            deliver(self.world, self.cognition, self.key, self.gate, fail="before ack")
        validate_cut(self.world, self.cognition)
        with self.world:
            self.world.execute("UPDATE outbox SET stage='acked' WHERE recipient='B'")
        with self.assertRaisesRegex(Rejected, "acknowledgment"):
            validate_cut(self.world, self.cognition)
        with self.world:
            self.world.execute("UPDATE outbox SET stage='pending'")
            self.world.execute("DELETE FROM outbox WHERE recipient='A'")
        for connection in (self.world, self.cognition):
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        with self.assertRaisesRegex(Rejected, "orphan"):
            validate_cut(self.world, self.cognition)

    def test_t07_read_barrier_during_partial_personality_publish(self):
        base, old, new = self.stage_files()
        with self.assertRaises(Rejected):
            publish_persona(self.cognition, base, 3)
        with self.assertRaises(Interrupted):
            publish_persona(self.cognition, base, 2, fail="partial files")
        self.assertEqual((base / "current").read_text(), "1")
        self.assertFalse((base / "v2" / "outlook.md").exists())
        with self.assertRaisesRegex(Rejected, "read barrier"):
            read_persona(self.cognition, base)
        with self.assertRaisesRegex(Rejected, "unsettled personality"):
            validate_cut(self.world, self.cognition)
        with self.assertRaises(Interrupted):
            publish_persona(self.cognition, base, 2, fail="persona pointer")
        with database(self.cognition_path) as opened:
            with self.assertRaisesRegex(Rejected, "read barrier"):
                read_persona(opened, base)
            publish_persona(opened, base, 2)
            self.assertEqual(read_persona(opened, base), new)
            self.assertEqual(opened.execute("SELECT version FROM persona_history ORDER BY version")
                             .fetchall(), [(1,), (2,)])
        self.assertEqual((base / "v1" / "identity.md").read_text(), old["identity.md"])

    def test_t08_reject_missing_guarantees_portal_and_watermark(self):
        portals = {"p": {"target": "s2", "spawn": "entrance"}}
        projection = {"p": ("s2", "entrance")}
        validate_projection(portals, projection, 4, 4)
        with self.assertRaises(Rejected):
            validate_projection(portals, projection, 4, 3)
        with self.assertRaises(Rejected):
            validate_projection(portals, {"p": ("s2", "wrong")}, 4, 4)
        claims = {"source": "a", "target": "b", "emergency": "c", "exit": "d"}
        validate_scene("teleport", "magic", True, True, claims, ["e1", "e2"], ["e1"], 1)
        for missing in ("emergency", "exit"):
            incomplete = {key: value for key, value in claims.items() if key != missing}
            with self.subTest(missing=missing), self.assertRaises(Rejected):
                validate_scene("teleport", "magic", True, True, incomplete, [], [], 0)
        with self.assertRaisesRegex(Rejected, "D14"):
            validate_scene("teleport", "ordinary", False, False, {}, [], [], 0)
        with self.assertRaisesRegex(Rejected, "watermark"):
            validate_scene("door", "ordinary", False, False, {}, ["e1", "e2"], ["e2"], 2)

    def test_t09_manifest_validation_and_atomic_publication(self):
        stage = self.root / "stage"
        published = self.root / "published"
        stage.mkdir()
        settle(self.world)
        for live, name in ((self.world, "world.db"), (self.cognition, "cognition.db")):
            with database(stage / name) as captured:
                live.backup(captured)
        files = []
        for role, name in (("world_db", "world.db"), ("cognition_db", "cognition.db"),
                           ("personality_file", "persona.md"), ("validation_report", "report.json")):
            path = stage / name
            if not path.exists():
                path.write_bytes(role.encode())
            content = path.read_bytes()
            files.append({"path": name, "role": role, "bytes": len(content), "sha256": digest(content)})
        manifest = {
            "manifest_version": 1, "snapshot_id": "snap", "world_id": "w", "timeline_id": "t",
            "world_generation": "g1", "registry_revision": 0, "created_at": "2026-12-05T00:00:00Z",
            "code_commit": "a" * 40, "parent_snapshot_id": None,
            "domain_versions": [{"domain": "world", "schema_version": "1", "contract_version": "1"}],
            "cursors": [{"domain": "world", "kind": "watermark", "file": "world.db", "locator": "0"}],
            "files": files, "resources": [], "validation_report": "report.json",
        }
        schema_path = Path(__file__).resolve().parents[4] / "contracts" / "snapshot_manifest.schema.json"
        schema = json.loads(schema_path.read_bytes())
        self.assertEqual(set(manifest), set(schema["required"]))
        invalid = copy.deepcopy(manifest)
        invalid["validation_report"] = "persona.md"
        with self.assertRaisesRegex(Rejected, "report reference"):
            publish_snapshot(stage, published, invalid, lambda: None)
        invalid = copy.deepcopy(manifest)
        invalid["registry_revision"] = 2**53
        with self.assertRaisesRegex(Rejected, "version"):
            publish_snapshot(stage, published, invalid, lambda: None)
        (stage / "persona.md").write_bytes(b"X" * files[2]["bytes"])
        with self.assertRaisesRegex(Rejected, "file hash"):
            publish_snapshot(stage, published, manifest, lambda: None)
        self.assertFalse(published.exists())
        (stage / "persona.md").write_bytes(b"personality_file")

        def check_staged_cut():
            with database(stage / "world.db") as world_copy, database(stage / "cognition.db") as cog_copy:
                validate_cut(world_copy, cog_copy)

        with self.assertRaises(Interrupted):
            publish_snapshot(stage, published, manifest, check_staged_cut, fail="before publish")
        self.assertFalse(published.exists())
        publish_snapshot(stage, published, manifest, check_staged_cut)
        self.assertEqual(json.loads((published / "manifest.json").read_bytes()), manifest)
        self.assertFalse(stage.exists())

    def test_t10_full_restore_rejects_old_generation_before_receipt(self):
        settle(self.world)
        with database(self.root / "restored.db") as restored:
            self.world.backup(restored)
            with restored:
                restored.execute("UPDATE state SET generation='g2'")
            before = list(restored.iterdump())
            with self.assertRaisesRegex(Rejected, "generation"):
                settle(restored, generation="g1")
            self.assertEqual(list(restored.iterdump()), before)
            self.assertEqual(restored.execute("SELECT result FROM receipt").fetchone(), ("applied",))

    def test_t11_local_restore_rejects_identity_cell_and_stale_preview(self):
        self.world.execute("CREATE TABLE local_events(entity TEXT, cell TEXT)")
        before = self.state()
        for entity, cell, revision in (("a", "free", 0), ("b", "emergency", 0), ("b", "free", 1)):
            with self.subTest(entity=entity, cell=cell, revision=revision), self.assertRaises(Rejected):
                local_recover(self.world, entity, cell, revision)
            self.assertEqual(self.state(), before)
        local_recover(self.world, "b", "free", 0)
        self.assertEqual(self.world.execute("SELECT generation,revision FROM state").fetchone(), ("g1", 1))
        self.assertEqual(self.world.execute("SELECT * FROM local_events").fetchall(), [("b", "free")])

    def test_t12_branch_isolates_commands_and_memories(self):
        with database(self.root / "branch-world.db") as child, database(
            self.root / "branch-cognition.db"
        ) as child_memory:
            self.world.backup(child)
            self.cognition.backup(child_memory)
            with child:
                child.execute("UPDATE state SET generation='child-generation', timeline='child'")
            settle(self.world)
            settle(child, generation="child-generation", command="child-c1")
            child_key = ("w", "child", *self.key[2:])
            with self.assertRaisesRegex(Rejected, "missing obligation"):
                deliver(child, child_memory, self.key, self.gate)
            deliver(child, child_memory, child_key, self.gate)
            self.assertEqual(self.cognition.execute("SELECT COUNT(*) FROM effects").fetchone(), (0,))
            self.assertEqual(child_memory.execute("SELECT timeline FROM effects").fetchall(), [("child",)])
            self.assertEqual(self.world.execute("SELECT cmd FROM replay").fetchall(), [("c1",)])
            self.assertEqual(child.execute("SELECT cmd FROM replay").fetchall(), [("child-c1",)])

    def test_t13_migrate_copy_old_set_can_only_return_before_open(self):
        atomic_pointer(self.root, "active", "old")
        source = self.root / "source.json"
        source.write_text(json.dumps({"type": "teleport", "mode": "ordinary"}))
        bad = self.root / "bad.json"
        shutil.copyfile(source, bad)
        good = self.root / "good.json"
        good.write_text(json.dumps({"type": "passage", "mode": "ordinary"}))

        def validate(candidate):
            portal = json.loads((self.root / candidate).read_text())
            validate_scene(portal["type"], portal["mode"], False, False, {}, [], [], 0)

        with self.assertRaisesRegex(Rejected, "D14"):
            install_candidate(self.root, "bad.json", validate)
        self.assertEqual((self.root / "active").read_text(), "old")
        self.assertEqual(bad.read_bytes(), source.read_bytes())
        with self.assertRaises(Interrupted):
            install_candidate(self.root, "good.json", validate, fail="switched")
        rollback_before_open(self.root)
        self.assertEqual((self.root / "active").read_text(), "old")
        install_candidate(self.root, "good.json", validate)
        with database(self.root / "new-write.db") as new_set:
            new_set.execute("CREATE TABLE committed_after_open(id INTEGER)")
            with new_set:
                new_set.execute("INSERT INTO committed_after_open VALUES(1)")
            with self.assertRaisesRegex(Rejected, "write enabled"):
                rollback_before_open(self.root)
            self.assertEqual((self.root / "active").read_text(), "good.json")
            self.assertEqual(new_set.execute("SELECT * FROM committed_after_open").fetchall(), [(1,)])

    def test_t14_retention_and_backup_privacy(self):
        with self.world:
            self.world.execute("CREATE TABLE archives(id TEXT, age INTEGER, tier_rank INTEGER, "
                               "tier_keep INTEGER, milestone INTEGER, dependency INTEGER)")
            self.world.executemany("INSERT INTO archives VALUES(?,?,?,?,?,?)", [
                ("daily-last", 13, 14, 14, 0, 0), ("daily-expired", 15, 15, 14, 0, 0),
                ("weekly-last", 55, 8, 8, 0, 0), ("weekly-expired", 62, 9, 8, 0, 0),
                ("monthly-last", 179, 6, 6, 0, 0), ("monthly-expired", 220, 7, 6, 0, 0),
                ("milestone", 300, 30, 14, 1, 0), ("referenced", 301, 31, 14, 0, 1),
            ])
            self.world.execute("CREATE TABLE admins(principal TEXT PRIMARY KEY)")
            self.world.execute("INSERT INTO admins VALUES('admin')")
        before = self.state()
        with self.assertRaisesRegex(Rejected, "backup management denied"):
            manage_backup_catalog(self.world, "agent_0")
        self.assertEqual(self.state(), before)
        manage_backup_catalog(self.world, "admin")
        self.assertEqual({row[0] for row in self.world.execute("SELECT id FROM archives")},
                         {"daily-last", "weekly-last", "monthly-last", "milestone", "referenced"})
        for invalid in ("../escape", "/absolute", "C:/file", "x\\escape", "x/../escape", "NUL.txt"):
            with self.subTest(path=invalid), self.assertRaisesRegex(Rejected, "unsafe path"):
                check_path(invalid)
        stage = self.root / "safe"
        stage.mkdir()
        marker = b"SYNTHETIC_SECRET_MARKER"
        entry = {"path": "source.txt", "bytes": len(marker), "sha256": digest(marker)}
        (stage / entry["path"]).write_bytes(marker)
        with self.assertRaisesRegex(Rejected, "secret marker"):
            validate_files(stage, [entry])
        (stage / entry["path"]).unlink()
        (stage / entry["path"]).symlink_to(self.world_path)
        with self.assertRaisesRegex(Rejected, "symlink"):
            validate_files(stage, [entry])
        (stage / entry["path"]).unlink()
        clean = {"path": "source.txt", "bytes": 2, "sha256": digest(b"ok")}
        (stage / entry["path"]).write_bytes(b"ok")
        with self.assertRaisesRegex(Rejected, "duplicate path"):
            validate_files(stage, [clean, clean])
        with self.assertRaisesRegex(Rejected, "file size"):
            validate_files(stage, [clean], limit=1)
        (stage / "unlisted.txt").write_text("extra synthetic artifact")
        with self.assertRaisesRegex(Rejected, "unexpected file"):
            validate_files(stage, [clean])

    def test_t15_offline_clock_and_real_fees_survive_game_restore(self):
        world_snapshot = self.root / "before.db"
        with self.world:
            self.world.execute("CREATE TABLE clocks(world_tick INTEGER, age INTEGER, created_experience INTEGER)")
            self.world.execute("INSERT INTO clocks VALUES(100, 25, 0)")
            self.world.execute("CREATE TABLE catchup(action TEXT)")
        with database(world_snapshot) as saved, database(self.root / "audit.db") as ledger:
            self.world.backup(saved)
            with ledger:
                ledger.execute("CREATE TABLE attempts(id TEXT PRIMARY KEY, cost INTEGER, phase TEXT)")
                ledger.execute("CREATE TABLE downtime(start INTEGER, end INTEGER)")
                ledger.execute("INSERT INTO attempts VALUES('settled',7,'confirmed')")
                ledger.execute("INSERT INTO attempts VALUES('unknown',3,'possibly sent')")
            settle(self.world)
            saved.backup(self.world)
            self.assertEqual(resume_fixture(self.world, ledger, 1000, 87400), (100, 25, 0))
            self.assertEqual(ledger.execute("SELECT end-start FROM downtime").fetchall(), [(86400,)])
            self.assertEqual(self.world.execute("SELECT COUNT(*) FROM catchup").fetchone(), (0,))
            with self.assertRaises(sqlite3.IntegrityError), ledger:
                ledger.execute("INSERT INTO attempts VALUES('unknown',3,'retry')")
            self.assertEqual(ledger.execute("SELECT SUM(cost) FROM attempts").fetchone(), (10,))
            self.assertEqual(ledger.execute("SELECT phase FROM attempts WHERE id='unknown'").fetchone(),
                             ("possibly sent",))

    def test_t16_crash_after_each_write_boundary(self):
        before = self.state()
        for phase in ("position", "leases", "water", "receipt", "outbox"):
            with self.subTest(phase=phase), database(self.world_path) as reopened:
                with self.assertRaisesRegex(Interrupted, phase):
                    settle(reopened, fail=phase)
            with database(self.world_path) as reopened:
                self.assertEqual(list(reopened.iterdump()), before)
                with self.assertRaisesRegex(Rejected, "prior settlement"):
                    settle(reopened, seq=2, command="later")
        with self.assertRaisesRegex(Interrupted, "after commit"):
            settle(self.world, fail="after commit")
        with database(self.world_path) as reopened:
            committed = list(reopened.iterdump())
            self.assertEqual(settle(reopened), "applied")
            self.assertEqual(list(reopened.iterdump()), committed)
        for phase in ("inbox", "effect"):
            with self.subTest(phase=phase), self.assertRaises(Interrupted):
                deliver(self.world, self.cognition, self.key, self.gate, fail=phase)
            with database(self.cognition_path) as reopened:
                self.assertEqual(reopened.execute("SELECT COUNT(*) FROM inbox").fetchone(), (0,))
                self.assertEqual(reopened.execute("SELECT COUNT(*) FROM effects").fetchone(), (0,))
        base = self.root / "switch"
        base.mkdir()
        for phase in ("prepared", "pointer", "switched", "opened"):
            with self.subTest(phase=phase):
                atomic_pointer(base, "active", "old")
                atomic_pointer(base, "phase", "initial")
                with self.assertRaisesRegex(Interrupted, phase):
                    install_candidate(base, "new", lambda _: None, fail=phase)
                if phase == "opened":
                    with self.assertRaises(Rejected):
                        rollback_before_open(base)
                    self.assertEqual((base / "active").read_text(), "new")
                else:
                    rollback_before_open(base)
                    self.assertEqual((base / "active").read_text(), "old")
