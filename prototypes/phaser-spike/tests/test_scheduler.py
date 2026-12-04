import asyncio
import json
import sqlite3

import pytest

from server import main


async def wait_for(check):
    async with asyncio.timeout(3):
        while not check():
            await asyncio.sleep(0.005)


def operational_error(code, name):
    error = sqlite3.OperationalError("synthetic write failure")
    error.sqlite_errorcode = code
    error.sqlite_errorname = name
    return error


@pytest.fixture
def scheduler_db(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB", tmp_path / "scheduler.sqlite3")
    monkeypatch.setattr(main, "INTERVAL", 0.02)
    monkeypatch.setattr(main, "MIN_RETRY", 0.06)
    monkeypatch.setattr(main, "MAX_RETRY", 0.12)
    monkeypatch.setattr(main, "RECOVERY_PROBE", 0.06)
    return main.DB


def test_scheduler_automatically_retries_without_duplicating_events(scheduler_db, monkeypatch, caplog):
    original_save = main.save
    failed = False

    def fail_once(db, world):
        nonlocal failed
        if not failed:
            failed = True
            raise operational_error(sqlite3.SQLITE_IOERR_WRITE, "SQLITE_IOERR_WRITE")
        original_save(db, world)

    monkeypatch.setattr(main, "save", fail_once)

    async def verify():
        async with main.lifespan(main.app):
            status = main.app.state.scheduler
            await wait_for(lambda: status["state"] == "retrying")
            health = await main.health()
            assert health.status_code == 503
            assert json.loads(health.body)["last_error"]["retryable"]
            with sqlite3.connect(scheduler_db) as db:
                assert db.execute("SELECT COUNT(*) FROM cognition").fetchone()[0] == 0
            await wait_for(lambda: (status["last_successful_tick"] or 0) >= 3)
            assert (await main.health()).status_code == 200
            assert status["consecutive_failures"] == 0
            assert status["last_error"]["sqlite_code"] == "SQLITE_IOERR_WRITE"

    asyncio.run(verify())
    with sqlite3.connect(scheduler_db) as db:
        state = main.load(db)
        ids = {row[0] for row in db.execute("SELECT id FROM cognition")}
        assert ids == {f"scheduled:{tick}" for tick in range(1, state["tick"] + 1)}
        assert state["revision"] == state["tick"]
    assert "World tick failed (retrying)" in caplog.text


@pytest.mark.parametrize(
    ("code", "name", "state"),
    [(sqlite3.SQLITE_BUSY, "SQLITE_BUSY", "retrying"),
     (sqlite3.SQLITE_CORRUPT, "SQLITE_CORRUPT", "degraded")],
)
def test_persistent_fault_stays_unhealthy_until_repaired(scheduler_db, monkeypatch, code, name, state):
    original_save = main.save

    def fail(db, world):
        raise operational_error(code, name)

    monkeypatch.setattr(main, "save", fail)

    async def verify():
        async with main.lifespan(main.app):
            status = main.app.state.scheduler
            await wait_for(lambda: status["consecutive_failures"] >= 2)
            result = await main.health()
            assert result.status_code == 503
            details = json.loads(result.body)
            assert details["state"] == state
            assert details["last_error"]["retryable"] == (state == "retrying")
            assert details["next_attempt_seconds"] == (
                main.MAX_RETRY if state == "retrying" else main.RECOVERY_PROBE
            )
            with sqlite3.connect(scheduler_db) as db:
                assert main.load(db)["tick"] == 0
                assert db.execute("SELECT COUNT(*) FROM cognition").fetchone()[0] == 0
            monkeypatch.setattr(main, "save", original_save)
            await wait_for(lambda: status["state"] == "running")
            assert status["last_successful_tick"] >= 1
            assert (await main.health()).status_code == 200

    asyncio.run(verify())
