"""Three ways to cheat, tried for real on two versions of the game.

`Old` follows the logic of the first version step by step: read the player, decide, then write back what was worked out.
Both versions get the same pause for every trip to the database, as if it were on another machine.
"""
from __future__ import annotations

import json
import sqlite3
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import game, rules
from .db import connect

TRIP = 0.002  # seconds
CLICKS, AT_ONCE = 200, 20


class Old:
    """The first version's streak rewards and weekly reset."""

    def __init__(self, path: Path, streak: int):
        self.path, self.local = path, threading.local()
        self.db.execute("CREATE TABLE players (id INTEGER PRIMARY KEY, points INTEGER, streak INTEGER, claimed TEXT)")
        self.db.execute("INSERT INTO players VALUES (0, 0, ?, '[]')", (streak,))

    @property
    def db(self) -> sqlite3.Connection:
        if not hasattr(self.local, "db"):
            self.local.db = sqlite3.connect(self.path, timeout=20, isolation_level=None)
            self.local.db.execute("PRAGMA synchronous = OFF")
        return self.local.db

    def _read(self):
        time.sleep(TRIP)
        points, streak, claimed = self.db.execute("SELECT points, streak, claimed FROM players WHERE id = 0").fetchone()
        return points, streak, json.loads(claimed)

    def _set(self, what: str, value) -> None:
        time.sleep(TRIP)
        self.db.execute(f"UPDATE players SET {what} = ? WHERE id = 0", (value,))

    def claim(self, day: int | None = None) -> int:
        _, streak, claimed = self._read()
        if day is None:
            day = next((d for d in range(1, 8) if d not in claimed and streak >= d), None)
        if day is None or day in claimed or streak < day:
            return 0
        points, _, _ = self._read()
        self._set("points", points + rules.GIFTS[day - 1])
        # Day 7 wipes the list "for the next cycle", so the whole week can be claimed again.
        self._set("claimed", json.dumps([] if day == 7 else sorted({*self._read()[2], day})))
        return rules.GIFTS[day - 1]


def _storm(work, times: int) -> list[int]:
    with ThreadPoolExecutor(AT_ONCE) as pool:
        return list(pool.map(lambda _: work(), range(times)))


class New:
    """Your own game, copied, so the cheating can't touch the real one."""

    def __init__(self, path: Path, crowd: Path):
        self.path, self.crowd, self.local = path, crowd, threading.local()

    @property
    def db(self) -> sqlite3.Connection:
        if not hasattr(self.local, "db"):
            self.local.db = connect(self.path, self.crowd)
        return self.local.db

    def claim(self, day: int) -> int:
        time.sleep(TRIP)
        try:
            return game.claim(self.db, game.YOU, day)
        except game.No:
            return 0


def _ready(source: sqlite3.Connection, crowd: Path, folder: Path, days: int) -> tuple[New, int]:
    """A copy of this world in which you've just kept up a streak of `days` days and opened nothing."""
    path = folder / "copy.db"
    with sqlite3.connect(path) as copy:
        source.backup(copy)
    copy.close()
    new = New(path, crowd)
    game.next_day(new.db, game.today(new.db))
    game.next_day(new.db, game.today(new.db))  # any streak you had is over
    for i in range(days):
        day = game.today(new.db)
        game.stamp(new.db, game.YOU, 0)
        if i < days - 1:
            game.next_day(new.db, day)
    return new, day - days + 1


def storm(source, crowd: Path) -> dict:
    """Click one gift 200 times, 20 at a time."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        new, day = _ready(source, crowd, Path(tmp), 1)
        old = Old(Path(tmp) / "old.db", 1)
        paid_old = _storm(lambda: old.claim(1), CLICKS)
        paid_new = _storm(lambda: new.claim(day), CLICKS)
        return {"cheat": "storm", "tries": CLICKS, "should": rules.GIFTS[0],
                "old": {"paid": sum(paid_old), "times": sum(p > 0 for p in paid_old)},
                "new": {"paid": sum(paid_new), "times": sum(p > 0 for p in paid_new), "audit": game.audit(new.db)}}


def loop(source, crowd: Path) -> dict:
    """Keep opening the gifts of one seven-day streak, 70 times over."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        new, first = _ready(source, crowd, Path(tmp), 7)
        old = Old(Path(tmp) / "old.db", 7)
        paid_old = [old.claim() for _ in range(70)]
        paid_new = [new.claim(first + i % 7) for i in range(70)]
        return {"cheat": "loop", "tries": 70, "should": sum(rules.GIFTS),
                "old": {"paid": sum(paid_old), "times": sum(p > 0 for p in paid_old)},
                "new": {"paid": sum(paid_new), "times": sum(p > 0 for p in paid_new), "audit": game.audit(new.db)}}


def old_reset(people: list[dict]) -> int:
    """The first version's weekly reset: top tenth up, bottom tenth down, under 50 points down, then everyone back to 0."""
    dropped, seen = 0, set()
    for league in range(len(rules.LEAGUES)):
        group = sorted((p for p in people if p["league"] == league and p["player"] not in seen), key=lambda p: -p["points"])
        up, down = max(1, int(len(group) * 0.1)), int(len(group) * 0.9)
        for rank, p in enumerate(group, 1):
            seen.add(p["player"])
            if p["points"] < 50 or (rank > down and rank > up):
                if league > 0:
                    p["league"] -= 1
                    dropped += 1
            elif rank <= up and league < 4:
                p["league"] += 1
            p["points"] = 0
    return dropped


def twice(source, crowd: Path) -> dict:
    """End the week twice, as a nervous scheduler might."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        path = Path(tmp) / "copy.db"
        with sqlite3.connect(path) as copy:
            source.backup(copy)
        copy.close()
        new = New(path, crowd)
        while (day := game.today(new.db)) % 7 != 6:
            game.next_day(new.db, day)

        def close():
            try:
                return len(game.next_day(new.db, day)["final"])
            except game.No:
                return 0
        with ThreadPoolExecutor(2) as pool:
            moved = list(pool.map(lambda _: close(), range(2)))
        # Is anyone somewhere other than exactly one fair move from where they finished?
        final = new.db.execute("""SELECT a.moved, b.league - a.league AS went FROM seats a LEFT JOIN seats b
                                  ON b.player = a.player AND b.week = a.week + 1 WHERE a.week = ?""", (day // 7,)).fetchall()
        people = [dict(r) for r in game.ranked(new.db, day // 7)]
        first, second = old_reset(people), old_reset(people)
        return {"cheat": "twice", "tries": 2, "should": 0,
                "old": {"dropped": second, "first": first},
                "new": {"dropped": sum(r["went"] != r["moved"] for r in final), "closed": sum(m > 0 for m in moved), "first": sum(r["moved"] < 0 for r in final), "audit": game.audit(new.db)}}


CHEATS = {"storm": storm, "loop": loop, "twice": twice}
