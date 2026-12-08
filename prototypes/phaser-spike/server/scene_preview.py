"""Isolated authority for the synthetic S001/S002 playtest."""
import fcntl
import json
import logging
import os
import sqlite3
from contextlib import asynccontextmanager, closing
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from .main import ROOT, transaction

WORK = ROOT / ".work/scene-preview"
APPLICATION_ID = 0x41554C50
VERSION = 1
DIRECTIONS = {(1, 0): "+X", (-1, 0): "-X", (0, 1): "+Y", (0, -1): "-Y"}
LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Room:
    width: int
    height: int
    blocked: frozenset
    threshold: tuple[int, int]
    outward: tuple[int, int]
    target: str
    arrival: tuple[int, int]
    spawn: tuple[int, int]
    facing: str

    def walkable(self, x, y):
        return 0 <= x < self.width and 0 <= y < self.height and (x, y) not in self.blocked


def xy(point):
    x, y, z = point
    if z != 0 or type(x) is not int or type(y) is not int:
        raise ValueError("Expected an integer floor coordinate")
    return x, y


def load_rooms():
    fixture = json.loads((ROOT / "assets/scene-preview/scenes.json").read_text())
    rooms = {}
    for scene in fixture["scenes"]:
        w, h = scene["width"], scene["height"]
        x, y = xy(scene["threshold"])
        boundary = {
            (1, 0): [(x + 1, y), (x + 1, y + 1)],
            (-1, 0): [(x, y), (x, y + 1)],
            (0, 1): [(x, y + 1), (x + 1, y + 1)],
            (0, -1): [(x, y), (x + 1, y)],
        }
        door = sorted(map(tuple, scene["door"]))
        outward, = (delta for delta, edge in boundary.items() if door == edge)
        blocked = set()
        for item in scene["furniture"]:
            if item["rotation"] != 0:
                raise ValueError("Unsupported playtest furniture rotation")
            ax, ay = item["anchor"]
            blocked.update((ax + dx, ay + dy) for dx, dy in fixture["objects"][item["object"]]["blocked"])
        arrival = scene["futureArrival"]
        room = Room(w, h, frozenset(blocked), (x, y), outward, arrival["scene"],
                    xy(arrival["position"]), xy(scene["spawn"]), scene["facing"])
        dx, dy = outward
        if not room.walkable(x, y) or (0 <= x + dx < w and 0 <= y + dy < h):
            raise ValueError("Invalid playtest door")
        rooms[scene["id"]] = room
    if set(rooms) != {"S001", "S002"}:
        raise ValueError("Expected the two playtest rooms")
    for scene, room in rooms.items():
        target = rooms[room.target]
        if (room.target == scene or target.target != scene
                or not target.walkable(*room.arrival) or room.arrival == target.threshold
                or not room.walkable(*room.spawn) or room.spawn == room.threshold
                or room.facing not in DIRECTIONS.values()):
            raise ValueError("Invalid playtest portal or spawn")
    return rooms


class Move(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    generation: str
    revision: int
    dx: int
    dy: int


def open_read(path):
    return closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.25))


def create_app(database: Path, static: Path | None = None):
    database = database.resolve()
    rooms = load_rooms()
    initial = ("S001", *rooms["S001"].spawn, rooms["S001"].facing, 0)

    def read(db):
        row = db.execute("SELECT scene, x, y, facing, revision FROM preview_player WHERE id=1").fetchone()
        if row is not None:
            scene, x, y, facing, revision = row
            if (scene in rooms and type(x) is int and type(y) is int and rooms[scene].walkable(x, y)
                    and facing in DIRECTIONS.values() and type(revision) is int and 0 <= revision < 2**53 - 1):
                return row
        raise ValueError("Invalid saved player state")

    def validate_existing():
        with open_read(database) as db:
            if (db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
                    or db.execute("PRAGMA user_version").fetchone()[0] != VERSION
                    or db.execute("PRAGMA quick_check").fetchall() != [("ok",)]):
                raise ValueError("Incompatible playtest save")
            read(db)

    @asynccontextmanager
    async def lifespan(app):
        database.parent.mkdir(parents=True, exist_ok=True)
        with database.with_suffix(database.suffix + ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            app.state.generation = uuid4().hex
            app.state.writable = True
            if database.exists():
                try:
                    validate_existing()
                except (sqlite3.Error, ValueError):
                    LOGGER.warning("Incompatible or invalid playtest save. Starting read-only fallback.")
                    app.state.writable = False
            else:
                with transaction(database, timeout=0.25, full_sync=True) as db:
                    db.execute(f"PRAGMA application_id={APPLICATION_ID}")
                    db.execute(f"PRAGMA user_version={VERSION}")
                    db.execute("""CREATE TABLE preview_player (
                        id INTEGER PRIMARY KEY CHECK (id=1),
                        scene TEXT NOT NULL, x INTEGER NOT NULL, y INTEGER NOT NULL,
                        facing TEXT NOT NULL, revision INTEGER NOT NULL
                    ) STRICT""")
                    db.execute("INSERT INTO preview_player VALUES (1, ?, ?, ?, ?, ?)", initial)
            yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    def projection(row):
        scene, x, y, facing, revision = row
        return dict(scene=scene, position=[x, y, 0], facing=facing, revision=revision,
                    generation=app.state.generation, writable=app.state.writable)

    @app.get("/play/state")
    def state(response: Response):
        response.headers["Cache-Control"] = "no-store"
        if not app.state.writable:
            return projection(initial)
        try:
            with open_read(database) as db:
                return projection(read(db))
        except (sqlite3.Error, ValueError) as error:
            raise HTTPException(503, "无法读取试玩存档") from error

    @app.post("/play/move")
    def move(action: Move):
        if not app.state.writable:
            raise HTTPException(503, "试玩存档不可写")
        delta = action.dx, action.dy
        if delta not in DIRECTIONS:
            raise HTTPException(422, "只允许四向整数单步")
        try:
            with transaction(database.as_uri() + "?mode=rw", timeout=0.25, uri=True, full_sync=True) as db:
                scene, x, y, facing, revision = read(db)
                if action.generation != app.state.generation or action.revision != revision:
                    raise HTTPException(409, "存档位置已变化")
                room = rooms[scene]
                nx, ny = x + action.dx, y + action.dy
                facing = DIRECTIONS[delta]
                if (x, y) == room.threshold and delta == room.outward:
                    scene, (nx, ny) = room.target, room.arrival
                    facing = rooms[scene].facing
                elif not (0 <= nx < room.width and 0 <= ny < room.height):
                    raise HTTPException(409, "场景边界")
                elif not room.walkable(nx, ny):
                    raise HTTPException(409, "家具阻挡")
                confirmed = scene, nx, ny, facing, revision + 1
                db.execute("UPDATE preview_player SET scene=?, x=?, y=?, facing=?, revision=? WHERE id=1",
                           confirmed)
        except (sqlite3.Error, ValueError) as error:
            LOGGER.warning("Playtest move could not be committed", exc_info=True)
            raise HTTPException(503, "保存失败") from error
        return projection(confirmed)

    if static is not None:
        app.mount("/", StaticFiles(directory=static, html=True, check_dir=False), name="scene-preview")
    return app


app = create_app(Path(os.environ.get("AUTOLIFE_PLAY_DB", WORK / "play.sqlite3")), WORK / "dist")
