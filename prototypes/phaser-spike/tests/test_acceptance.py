import asyncio
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Event
from uuid import uuid4

import pytest
from fastapi import HTTPException, Response

from server import main
from server.maps import validate_maps


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB", tmp_path / "world.sqlite3")
    main.initialize()
    return main.DB


def world():
    return main.read_world(Response())


def request(x, y, revision=0, **changes):
    return main.Move(**(dict(x=x, y=y, scene="study", generation=main.GENERATION,
                             expected_revision=revision, request_id=uuid4()) | changes))


def test_concurrent_retries_apply_once(database):
    action = request(2, 3)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(main.move, [action] * 8))
    assert all(result == results[0] for result in results)
    assert world()["revision"] == 1
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT COUNT(*) FROM move_requests").fetchone()[0] == 1
    conflicting = action.model_copy(update={"x": 1})
    with pytest.raises(HTTPException, match="different move"):
        main.move(conflicting)


def test_same_revision_concurrent_actions_have_one_winner(database):
    def attempt(action):
        try:
            return main.move(action)["revision"]
        except HTTPException as error:
            assert error.detail == "World revision changed"
            return error.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, [request(2, 3), request(1, 2)]))
    assert sorted(results) == [1, 409]
    assert world()["revision"] == 1


def test_replayed_and_out_of_order_requests_do_not_move(database):
    first = request(2, 3)
    future = request(2, 4, revision=1)
    with pytest.raises(HTTPException, match="World revision changed"):
        main.move(future)
    original = main.move(first)
    with pytest.raises(HTTPException, match="World revision changed"):
        main.move(future)
    main.move(request(2, 4, revision=1))
    assert main.move(first) == original
    with pytest.raises(HTTPException, match="World revision changed"):
        main.move(request(2, 3, revision=1))
    assert world()["position"] == [2, 4]
    assert world()["revision"] == 2


def test_restart_rejects_old_generation_and_preserves_receipt(database, monkeypatch):
    monkeypatch.setattr(main, "INTERVAL", 0)
    action = request(2, 3)
    saved = main.move(action)

    async def restart():
        async with main.lifespan(main.app):
            assert main.GENERATION != action.generation
            with pytest.raises(HTTPException, match="World generation changed"):
                main.move(action)
            with pytest.raises(HTTPException, match="different move"):
                main.move(action.model_copy(update={"generation": main.GENERATION}))
            assert world()["position"] == saved["position"]
            assert world()["revision"] == 1

    asyncio.run(restart())
    with closing(sqlite3.connect(database)) as db:
        result = db.execute("SELECT result FROM move_requests WHERE id = ?", (str(action.request_id),)).fetchone()
        assert json.loads(result[0]) == saved


def test_failed_receipt_write_rolls_back_world(database):
    action = request(2, 3)
    with closing(sqlite3.connect(database)) as db:
        db.execute("""CREATE TRIGGER reject_receipt BEFORE INSERT ON move_requests
                      BEGIN SELECT RAISE(ABORT, 'synthetic receipt error'); END""")
        with pytest.raises(sqlite3.IntegrityError, match="synthetic receipt error"):
            main.move(action)
        assert world()["revision"] == 0
        assert db.execute("SELECT COUNT(*) FROM move_requests").fetchone()[0] == 0
        db.execute("DROP TRIGGER reject_receipt")
    assert main.move(action)["revision"] == 1


@pytest.mark.parametrize(("field", "value"), [
    ("spawn", [99, 99]), ("walls", [[-1, 0]]), ("portal", [True, 2]),
    ("target", "missing"), ("portal", [2, 2]), ("walls", [[2, 2]]),
])
def test_invalid_scene_contract(field, value):
    direct = json.loads((main.ASSETS / "world.json").read_text())
    tiled = json.loads((main.ASSETS / "study.tiled.json").read_text())
    direct["scenes"]["hall"][field] = value
    with pytest.raises(ValueError):
        validate_maps(direct, tiled)


@pytest.mark.parametrize("damage", ["dimensions", "scenes", "tiled"])
def test_invalid_map_prevents_lifespan_start(damage, tmp_path, monkeypatch):
    direct = json.loads((main.ASSETS / "world.json").read_text())
    tiled = json.loads((main.ASSETS / "study.tiled.json").read_text())
    if damage == "dimensions":
        direct["width"] = 0
    elif damage == "scenes":
        del direct["scenes"]["hall"]
    else:
        tiled["layers"][1]["data"].pop()
    (tmp_path / "world.json").write_text(json.dumps(direct))
    (tmp_path / "study.tiled.json").write_text(json.dumps(tiled))
    monkeypatch.setattr(main, "ASSETS", tmp_path)
    monkeypatch.setattr(main, "DB", tmp_path / "unopened.sqlite3")

    async def startup():
        with pytest.raises(ValueError):
            async with main.lifespan(main.app):
                pytest.fail("Invalid map allowed startup")

    asyncio.run(startup())
    assert not main.DB.exists()


def test_reader_does_not_compete_for_reserved_write_lock(database):
    with closing(sqlite3.connect(database)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        assert world()["revision"] == 0


def test_reader_retries_exclusive_lock_until_released(database, monkeypatch):
    backoff = Event()
    unlocked = Event()

    def wait_for_unlock(_delay):
        backoff.set()
        assert unlocked.wait(timeout=2)

    monkeypatch.setattr(main, "sleep", wait_for_unlock)
    with closing(sqlite3.connect(database)) as writer, ThreadPoolExecutor(max_workers=1) as pool:
        writer.execute("BEGIN EXCLUSIVE")
        reader = pool.submit(world)
        try:
            assert backoff.wait(timeout=2)
        finally:
            writer.rollback()
            unlocked.set()
        assert reader.result(timeout=2)["revision"] == 0


def test_reader_reports_retryable_lock_and_nonrecoverable_corruption(database, monkeypatch):
    monkeypatch.setattr(main, "READ_TIMEOUT", 0.01)
    with closing(sqlite3.connect(database)) as writer:
        writer.execute("BEGIN EXCLUSIVE")
        with pytest.raises(HTTPException) as locked:
            world()
        assert locked.value.status_code == 503
        assert locked.value.headers == {"Retry-After": "1"}
    database.write_bytes(b"synthetic invalid SQLite file")
    with pytest.raises(HTTPException) as broken:
        world()
    assert broken.value.status_code == 500
    assert broken.value.detail == "World storage read failed"
