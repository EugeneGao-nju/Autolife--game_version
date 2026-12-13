"""Isolated authority for the synthetic initial-world playtest."""
import fcntl
import logging
import os
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from .main import ROOT, transaction
from .preview_maps import DIRECTIONS, load_maps

WORK = ROOT / ".work/scene-preview"
APPLICATION_ID = 0x41554C50
VERSION = 1
LOGGER = logging.getLogger(__name__)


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
    rooms, maps = load_maps(ROOT / "assets/scene-preview")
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

    def current_row():
        if not app.state.writable:
            return initial
        try:
            with open_read(database) as db:
                return read(db)
        except (sqlite3.Error, ValueError) as error:
            raise HTTPException(503, "无法读取试玩存档") from error

    # Keep the unrestricted registry in-process. The browser can render the
    # current scene and see nearby thresholds, never another scene's geometry
    # or a portal's destination/landing before the server confirms entry.
    map_by_id = {config["id"]: config for config in maps}
    visible_fields = (
        "id", "title", "width", "height", "floor", "spawn", "facing",
        "door", "threshold", "obstacles", "decor", "furniture",
        "wallLamps", "reliefs", "rug", "reserved",
    )

    @app.get("/play/maps")
    def current_map(response: Response):
        response.headers["Cache-Control"] = "no-store"
        config = map_by_id[current_row()[0]]
        visible = {key: config[key] for key in visible_fields if key in config}
        visible["portals"] = [
            {"threshold": portal["threshold"], "outward": portal["outward"]}
            for portal in config.get("portals", ())
        ]
        return {"scenes": [visible]}

    @app.get("/play/panels")
    def panel_status(response: Response):
        response.headers["Cache-Control"] = "no-store"
        return {
            "world": {"status": "unavailable", "detail": "世界地图未开放：缺少探索状态及授权地理数据。"},
            "archive": {"status": "unavailable", "detail": "档案未开放：当前没有授权知识条目。"},
            "records": {"status": "unavailable", "detail": "记录未开放：当前没有玩家可读的已结算事件。"},
            "audio": {"status": "unavailable", "detail": "音频未接入；未使用未经核验的素材。"},
        }

    @app.get("/play/state")
    def state(response: Response):
        response.headers["Cache-Control"] = "no-store"
        return projection(current_row())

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
                exit_to = room.exits.get(((x, y), delta))
                if exit_to:
                    scene, (nx, ny), facing = exit_to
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
