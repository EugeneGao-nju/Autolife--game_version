import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.responses import Response

from server import main


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB", tmp_path / "test.sqlite3")
    main.initialize()


def state():
    return main.read_world(Response())


def act(x, y, scene="study"):
    return main.move(main.Move(x=x, y=y, scene=scene, generation=main.GENERATION,
                               request_id=uuid4(), expected_revision=state()["revision"]))


def event(event_id, kind):
    return main.cognition(main.Cognition(event_id=event_id, kind=kind))


def test_collision_and_bounds():
    for tile in [(4, 4), (-1, 2), (10, 2)]:
        with pytest.raises(HTTPException, match="Blocked or non-adjacent"):
            act(*tile)
    act(2, 3)
    act(3, 3)
    act(4, 3)
    with pytest.raises(HTTPException, match="Blocked or non-adjacent"):
        act(4, 4)
    assert state()["position"] == [4, 3]
    assert state()["revision"] == 3


def test_portals_and_stale_scene():
    assert act(3, 2)["scene"] == "hall"
    with pytest.raises(HTTPException, match="Scene changed"):
        act(1, 2)
    result = act(1, 2, "hall")
    assert result["scene"] == "study"
    assert result["position"] == [2, 2]


def test_book_lifecycle_and_deduplication():
    with pytest.raises(HTTPException, match="requires a book"):
        event("review", "APPRAISE")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: event("browse", "BROWSE"), range(4)))
    assert sum(result["applied"] for result in results) == 1
    assert state()["revision"] == 1
    assert state()["book"]["assessment"] == "unread"
    assert event("review", "APPRAISE")["world"]["activity"] == "reading"
    with pytest.raises(HTTPException, match="different kind"):
        event("browse", "CONSOLIDATE")
    assert event("sleep", "CONSOLIDATE")["world"]["activity"] == "sleeping"


def test_map_parity():
    root = Path(__file__).resolve().parents[1]
    direct = main.MAP
    tiled = json.loads((root / "assets/study.tiled.json").read_text())
    assert tiled["orientation"] == "isometric"
    assert (tiled["width"], tiled["height"]) == (direct["width"], direct["height"]) == (10, 10)
    assert (tiled["tilewidth"], tiled["tileheight"]) == (direct["tileWidth"], direct["tileHeight"])
    floor, walls = tiled["layers"]
    assert floor["data"] == [1] * 100
    assert {(i % 10, i // 10) for i, gid in enumerate(walls["data"]) if gid} == {
        tuple(tile) for tile in direct["scenes"]["study"]["walls"]
    }
    for room in direct["scenes"].values():
        assert room["spawn"] not in room["walls"] and room["portal"] not in room["walls"]
        assert room["target"] in direct["scenes"]


def test_move_rejects_an_old_generation():
    with pytest.raises(HTTPException, match="World generation changed"):
        main.move(main.Move(x=3, y=2, scene="study", generation="old",
                            request_id=uuid4(), expected_revision=0))
    assert state()["revision"] == 0
