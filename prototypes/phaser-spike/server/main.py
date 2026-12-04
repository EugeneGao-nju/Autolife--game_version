import asyncio
import json
import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
MAP = json.loads((ROOT / "assets/world.json").read_text())
DB = Path(os.environ.get("SPIKE_DB", ROOT / ".work/world.sqlite3"))
INTERVAL = float(os.environ.get("SPIKE_TICK_SECONDS", "5"))


@contextmanager
def transaction():
    db = sqlite3.connect(DB)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def load(db):
    return json.loads(db.execute("SELECT body FROM world WHERE id = 1").fetchone()[0])


def save(db, world):
    world["revision"] += 1
    db.execute("UPDATE world SET body = ? WHERE id = 1", (json.dumps(world),))


def initialize():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with transaction() as db:
        db.execute("CREATE TABLE IF NOT EXISTS world (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS cognition (id TEXT PRIMARY KEY, kind TEXT NOT NULL)")
        initial = dict(scene="study", position=MAP["scenes"]["study"]["spawn"],
                       activity="idle", book=None, revision=0, tick=0)
        db.execute("INSERT OR IGNORE INTO world VALUES (1, ?)", (json.dumps(initial),))


class Cognition(BaseModel):
    event_id: str
    kind: Literal["BROWSE", "APPRAISE", "CONSOLIDATE"]


def apply_event(db, world, event):
    existing = db.execute("SELECT kind FROM cognition WHERE id = ?", (event.event_id,)).fetchone()
    if existing:
        if existing[0] != event.kind:
            raise HTTPException(409, "event_id already used with a different kind")
        return False

    kind = event.kind
    if kind == "BROWSE":
        world["book"] = dict(title="Synthetic field notes", source_id="fixture-notes",
                             event_id=event.event_id, assessment="unread")
        world["activity"] = "idle"
    elif kind == "APPRAISE":
        if world["book"] is None:
            raise HTTPException(409, "APPRAISE requires a book")
        world["book"]["assessment"] = "read"
        world["activity"] = "reading"
    else:
        world["activity"] = "sleeping"
    db.execute("INSERT INTO cognition VALUES (?, ?)", (event.event_id, kind))
    return True


async def simulate():
    kinds = ("BROWSE", "APPRAISE", "CONSOLIDATE")
    while True:
        await asyncio.sleep(INTERVAL)
        with transaction() as db:
            world = load(db)
            tick = world["tick"] + 1
            event = Cognition(event_id=f"scheduled:{tick}", kind=kinds[(tick - 1) % len(kinds)])
            apply_event(db, world, event)
            world["tick"] = tick
            save(db, world)


@asynccontextmanager
async def lifespan(_app):
    initialize()
    task = asyncio.create_task(simulate()) if INTERVAL > 0 else None
    try:
        yield
    finally:
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


app = FastAPI(title="Autolife Phaser Spike", lifespan=lifespan)


@app.get("/api/v1/world")
def read_world(response: Response):
    response.headers["Cache-Control"] = "no-store"
    with transaction() as db:
        return load(db)


class Move(BaseModel):
    x: int
    y: int
    scene: Literal["study", "hall"]


@app.post("/api/v1/move")
def move(action: Move):
    with transaction() as db:
        world = load(db)
        if world["scene"] != action.scene:
            raise HTTPException(409, "Scene changed")
        scene = MAP["scenes"][world["scene"]]
        x, y = action.x, action.y
        previous_x, previous_y = world["position"]
        position = [x, y]
        if (not (0 <= x < MAP["width"] and 0 <= y < MAP["height"])
                or position in scene["walls"]
                or abs(previous_x - x) + abs(previous_y - y) != 1):
            raise HTTPException(409, "Blocked or non-adjacent tile")
        if position == scene["portal"]:
            world["scene"] = scene["target"]
            position = MAP["scenes"][world["scene"]]["spawn"]
        world["position"] = position
        save(db, world)
        return world


@app.post("/api/v1/cognition")
def cognition(event: Cognition):
    if not event.event_id or event.event_id.startswith("scheduled:"):
        raise HTTPException(422, "Use a nonempty external event ID")
    with transaction() as db:
        world = load(db)
        applied = apply_event(db, world, event)
        if applied:
            save(db, world)
        return dict(applied=applied, world=world)
