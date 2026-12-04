import asyncio
import json
import logging
import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
MAP = json.loads((ROOT / "assets/world.json").read_text())
DB = Path(os.environ.get("SPIKE_DB", ROOT / ".work/world.sqlite3"))
INTERVAL = float(os.environ.get("SPIKE_TICK_SECONDS", "5"))
GENERATION = uuid4().hex
MIN_RETRY = 0.25
MAX_RETRY = 10.0
RECOVERY_PROBE = 30.0
LOGGER = logging.getLogger(__name__)
RETRYABLE_CODES = {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_IOERR}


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
    world = json.loads(db.execute("SELECT body FROM world WHERE id = 1").fetchone()[0])
    return dict(world, generation=GENERATION)


def save(db, world):
    world["revision"] += 1
    persisted = {key: value for key, value in world.items() if key != "generation"}
    db.execute("UPDATE world SET body = ? WHERE id = 1", (json.dumps(persisted),))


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


def advance():
    kinds = ("BROWSE", "APPRAISE", "CONSOLIDATE")
    with transaction() as db:
        world = load(db)
        tick = world["tick"] + 1
        event = Cognition(event_id=f"scheduled:{tick}", kind=kinds[(tick - 1) % len(kinds)])
        if not apply_event(db, world, event):
            raise RuntimeError("Scheduled event and world cursor disagree")
        world["tick"] = tick
        save(db, world)
    return tick


async def simulate(stop, status):
    delay = INTERVAL
    retry = MIN_RETRY
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=delay)
            return
        except TimeoutError:
            pass

        try:
            tick = await asyncio.to_thread(advance)
        except Exception as error:
            code = getattr(error, "sqlite_errorcode", None)
            retryable = isinstance(error, sqlite3.OperationalError) and (
                code is not None and (code & 0xFF) in RETRYABLE_CODES
            )
            delay = min(retry, MAX_RETRY) if retryable else RECOVERY_PROBE
            retry = min(delay * 2, MAX_RETRY) if retryable else MIN_RETRY
            status.update(
                state="retrying" if retryable else "degraded",
                consecutive_failures=status["consecutive_failures"] + 1,
                last_error={
                    "type": type(error).__name__,
                    "sqlite_code": getattr(error, "sqlite_errorname", None),
                    "retryable": retryable,
                    "at": datetime.now(timezone.utc).isoformat(),
                },
                next_attempt_seconds=delay,
            )
            LOGGER.exception("World tick failed (%s), next attempt in %.2fs", status["state"], delay)
        else:
            status.update(state="running", last_successful_tick=tick, consecutive_failures=0,
                          next_attempt_seconds=INTERVAL)
            delay = INTERVAL
            retry = MIN_RETRY


@asynccontextmanager
async def lifespan(app):
    global GENERATION
    initialize()
    GENERATION = uuid4().hex
    stop = asyncio.Event()
    status = dict(state="running" if INTERVAL > 0 else "disabled", last_successful_tick=None,
                  consecutive_failures=0, last_error=None, next_attempt_seconds=None)
    app.state.scheduler = status
    task = asyncio.create_task(simulate(stop, status)) if INTERVAL > 0 else None
    try:
        yield
    finally:
        if task:
            stop.set()
            await task


app = FastAPI(title="Autolife Phaser Spike", lifespan=lifespan)


@app.get("/api/v1/health")
async def health():
    status = app.state.scheduler
    ready = status["state"] in {"running", "disabled"}
    return JSONResponse(dict(status, generation=GENERATION), status_code=200 if ready else 503,
                        headers={"Cache-Control": "no-store"})


@app.get("/api/v1/world")
def read_world(response: Response):
    response.headers["Cache-Control"] = "no-store"
    with transaction() as db:
        return load(db)


class Move(BaseModel):
    x: int
    y: int
    scene: Literal["study", "hall"]
    generation: str


@app.post("/api/v1/move")
def move(action: Move):
    with transaction() as db:
        world = load(db)
        if world["generation"] != action.generation:
            raise HTTPException(409, "World generation changed")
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
