"""The website and its API."""
from __future__ import annotations

import os
import tempfile
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import cheats, game, people
from .worlds import LAST, Worlds, ended, rest_of_week, view

ROOT = Path(__file__).parent.parent
BASE = Path(os.environ.get("RUNG_WORLD", ROOT / "world"))
PER_MINUTE = {"new": 12, "cheat": 12, "play": 240}

hits: dict[tuple[str, str], deque] = defaultdict(deque)
counting = threading.Lock()
one_cheat = threading.Semaphore(2)
worlds: Worlds


@asynccontextmanager
async def lifespan(_: FastAPI):
    global worlds
    if not (BASE / "start.db").exists() or not (BASE / "crowd.db").exists():
        people.build(BASE)
    with tempfile.TemporaryDirectory(prefix="rung-", ignore_cleanup_errors=True) as folder:
        worlds = Worlds(BASE, Path(folder))
        yield


app = FastAPI(title="Rung", lifespan=lifespan, docs_url="/api/docs", redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=800)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith("/api/docs"):
        response.headers["Content-Security-Policy"] = ("default-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
                                                       "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(game.No)
async def refused(_: Request, no: game.No):
    return JSONResponse({"detail": str(no)}, 409)


def limit(request: Request, what: str) -> None:
    key, now = (request.client.host if request.client else "?", what), time.time()
    with counting:
        recent = hits[key]
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= PER_MINUTE[what]:
            raise HTTPException(429, "That's a lot at once. Give it a minute.")
        recent.append(now)
        if len(hits) > 5000:
            for k in [k for k, v in hits.items() if not v or now - v[-1] > 60]:
                del hits[k]


class opened:
    """One database connection per request, so requests really do run side by side."""

    def __init__(self, world: str):
        try:
            self.db = worlds.open(world)
        except KeyError:
            raise HTTPException(404, "That world has been tidied away.") from None

    def __enter__(self):
        return self.db

    def __exit__(self, *_):
        self.db.close()


def playing(db) -> None:
    if game.today(db) >= LAST:
        raise game.No("The season's over. Start a new one to keep playing.")


class Stamp(BaseModel):
    habit: int = Field(ge=0, le=2)


class Day(BaseModel):
    day: int = Field(ge=0, le=10_000)


class Rest(Day):
    keep: bool


# These are plain functions on purpose: the server runs each request in its own thread.

@app.post("/api/worlds")
def new_world(request: Request):
    limit(request, "new")
    key = worlds.new()
    with opened(key) as db:
        return {"id": key, "state": view(db)}


@app.get("/api/worlds/{world}")
def look(world: str, request: Request):
    limit(request, "play")
    with opened(world) as db:
        return {"state": view(db)}


@app.post("/api/worlds/{world}/stamp")
def stamp(world: str, body: Stamp, request: Request):
    limit(request, "play")
    with opened(world) as db:
        playing(db)
        won = game.stamp(db, game.YOU, body.habit)
        return {"won": won, "state": view(db)}


@app.post("/api/worlds/{world}/gift")
def gift(world: str, body: Day, request: Request):
    limit(request, "play")
    with opened(world) as db:
        playing(db)
        paid = game.claim(db, game.YOU, body.day)
        return {"won": [{"kind": "gift", "points": paid, "which": body.day}], "state": view(db)}


@app.post("/api/worlds/{world}/night")
def night(world: str, body: Day, request: Request):
    limit(request, "play")
    with opened(world) as db:
        playing(db)
        done = game.next_day(db, body.day)
        return {"frames": [], "ended": ended(done["final"]), "state": view(db)}


@app.post("/api/worlds/{world}/week")
def week(world: str, body: Rest, request: Request):
    limit(request, "play")
    with opened(world) as db:
        playing(db)
        if game.today(db) != body.day:
            raise game.No("That night has already passed.")
        frames, end = rest_of_week(db, body.day, body.keep)
        return {"frames": frames, "ended": end, "state": view(db)}


@app.get("/api/worlds/{world}/audit")
def audit(world: str, request: Request):
    limit(request, "play")
    with opened(world) as db:
        return game.audit(db)


@app.post("/api/worlds/{world}/cheat/{which}")
def cheat(world: str, which: str, request: Request):
    limit(request, "cheat")
    if which not in cheats.CHEATS:
        raise HTTPException(404, "There's no cheat by that name.")
    with opened(world) as db:
        playing(db)
        if LAST - game.today(db) < 10 and which != "twice":
            raise game.No("The season's nearly over, so there's no room to cheat. Start a new one to try this.")
        with one_cheat:
            return cheats.CHEATS[which](db, worlds.crowd)


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/")
def home():
    return FileResponse(ROOT / "web" / "index.html")


app.mount("/", StaticFiles(directory=ROOT / "web"), name="web")
