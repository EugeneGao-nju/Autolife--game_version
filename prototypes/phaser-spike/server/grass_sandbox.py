"""Opt-in synthetic grass sandbox with a dedicated SQLite format."""
import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .main import ROOT, transaction
from .preview_maps import DIRECTIONS

SIZE = 128
CHUNK = 16
WORK = ROOT / ".work/grass-sandbox"
APPLICATION_ID = 0x414C4753


class Edit(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    revision: Annotated[int, Field(ge=0, lt=2**53 - 1)]
    tool: Literal["move", "small", "large", "remove"]
    x: int
    y: int


def create_app(directory: Path, static: Path):
    database = directory.resolve() / "grass-sandbox.sqlite3"
    uri = database.as_uri() + "?mode=rw"

    @asynccontextmanager
    async def lifespan(app):
        database.parent.mkdir(parents=True, exist_ok=True)
        with transaction(database, full_sync=True) as db:
            identity = db.execute("PRAGMA application_id").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if (identity, version) == (0, 0) and not db.execute(
                    "SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                db.execute(f"PRAGMA application_id={APPLICATION_ID}")
                db.execute("PRAGMA user_version=1")
                db.execute(f"""CREATE TABLE player (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    x INTEGER NOT NULL CHECK(x BETWEEN 0 AND {SIZE - 1}),
                    y INTEGER NOT NULL CHECK(y BETWEEN 0 AND {SIZE - 1}),
                    revision INTEGER NOT NULL CHECK(revision >= 0)
                ) STRICT""")
                db.execute(f"""CREATE TABLE trees (
                    x INTEGER NOT NULL CHECK(x BETWEEN 0 AND {SIZE - 1}),
                    y INTEGER NOT NULL CHECK(y BETWEEN 0 AND {SIZE - 1}),
                    kind TEXT NOT NULL CHECK(kind IN ('small', 'large')),
                    PRIMARY KEY(x, y)
                ) STRICT""")
                db.execute("INSERT INTO player VALUES (1, 0, 0, 0)")
            elif (identity, version) != (APPLICATION_ID, 1):
                raise RuntimeError("Incompatible synthetic grass sandbox save")
        yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    def snapshot(db):
        x, y, revision = db.execute("SELECT x, y, revision FROM player WHERE id=1").fetchone()
        trees = db.execute("SELECT x, y, kind FROM trees ORDER BY x, y")
        return dict(width=SIZE, height=SIZE, chunk=CHUNK, x=x, y=y, revision=revision,
                    trees=[dict(x=x, y=y, kind=kind) for x, y, kind in trees])

    @app.get("/sandbox-state")
    def read_state():
        with transaction(uri, uri=True) as db:
            return snapshot(db)

    @app.post("/sandbox-edit")
    def apply(edit: Edit):
        with transaction(uri, uri=True, full_sync=True) as db:
            x, y, revision = db.execute("SELECT x, y, revision FROM player WHERE id=1").fetchone()
            if edit.revision != revision:
                raise HTTPException(409, "存档已有变动，请重试")
            target = edit.x, edit.y
            if not all(0 <= axis < SIZE for axis in target):
                raise HTTPException(422, "已到草地边界")
            tree = db.execute("SELECT 1 FROM trees WHERE x=? AND y=?", target).fetchone()
            if edit.tool == "move":
                if (edit.x - x, edit.y - y) not in DIRECTIONS:
                    raise HTTPException(422, "只允许四向单格移动")
                if tree:
                    raise HTTPException(409, "树干阻挡")
                x, y = target
            elif edit.tool == "remove":
                if not tree:
                    raise HTTPException(409, "此格没有树")
                db.execute("DELETE FROM trees WHERE x=? AND y=?", target)
            else:
                if target == (x, y):
                    raise HTTPException(409, "不能在玩家脚下种树")
                if tree:
                    raise HTTPException(409, "此格已有树")
                db.execute("INSERT INTO trees VALUES (?, ?, ?)", (*target, edit.tool))
            db.execute("UPDATE player SET x=?, y=?, revision=? WHERE id=1", (x, y, revision + 1))
            return snapshot(db)

    app.mount("/", StaticFiles(directory=static, html=True, check_dir=False), name="grass-sandbox")
    return app


app = create_app(Path(os.environ.get("AUTOLIFE_GRASS_SAVE_DIR", WORK / "save")), WORK / "dist")
