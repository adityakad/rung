"""Every visitor gets a world of their own, so nobody else can press "next week" on them."""
from __future__ import annotations

import re
import secrets
import shutil
import threading
import time
from pathlib import Path
from typing import Any

from . import game, people, rules
from .db import connect

FIRST, LAST = people.WARM_UP * 7, people.DAYS
KEEP = 60


class Worlds:
    def __init__(self, base: Path, folder: Path):
        self.crowd, self.start, self.folder = (base / "crowd.db").resolve(), base / "start.db", folder
        self.seen: dict[str, float] = {}
        self.lock = threading.Lock()
        folder.mkdir(parents=True, exist_ok=True)

    def new(self) -> str:
        key = secrets.token_hex(12)
        shutil.copy(self.start, self.folder / f"{key}.db")
        with self.lock:
            self.seen[key] = time.time()
            tidy = sorted(self.seen, key=self.seen.get)[:-KEEP]
            for old in tidy:
                del self.seen[old]
        for old in tidy:
            try:
                (self.folder / f"{old}.db").unlink(missing_ok=True)
            except PermissionError:  # Windows, while someone is still using it
                pass
        return key

    def open(self, key: str):
        if not re.fullmatch(r"[0-9a-f]{24}", key) or key not in self.seen:
            raise KeyError(key)
        self.seen[key] = time.time()
        return connect(self.folder / f"{key}.db", self.crowd)


def squares(rows) -> list[int]:
    """Where everyone stands. The position in the list is the player."""
    out = [0] * len(rows)
    for r in rows:
        out[r["player"]] = rules.square(r["league"], r["rank"], r["size"])
    return out


def view(db) -> dict[str, Any]:
    day = game.today(db)
    week, over = day // 7, day >= LAST
    rows = game.ranked(db, week)
    me = next(r for r in rows if r["player"] == game.YOU)
    first, length = game.streak(db, game.YOU, day)
    opened = {r[0] for r in db.execute("SELECT ref FROM ledger WHERE player=? AND kind=?", (game.YOU, game.GIFT))}
    waiting = [d for d in range(first, first + length) if d not in opened]
    ahead = (waiting[0] if waiting else first + max(0, length - 1)) - first  # show the seven days around the next gift
    cycle = first + ahead - ahead % 7
    masks = game.week_of(db, game.YOU, week)
    cells = rules.card(game.YOU, week)
    done = rules.done(cells, masks)
    points = game.total(db, game.YOU)
    return {
        "day": day, "week": min(week - people.WARM_UP + 1, rules.SEASON), "weeks": rules.SEASON, "weekday": day % 7, "over": over,
        "you": {"league": me["league"], "rank": me["rank"], "size": me["size"], "points": me["points"], "total": points, **rules.level(points),
                "streak": length, "masks": masks, "card": cells, "done": done, "lines": rules.lines(done),
                "gifts": [{"day": d, "n": d - first + 1, "points": rules.gift(d - first + 1),
                           "is": "open" if d in opened else "ready" if d < first + length else "ahead"} for d in range(cycle, cycle + 7)]},
        "group": [{"name": people.name(r["player"]) if r["player"] else "You", "points": r["points"], "rank": r["rank"], "you": r["player"] == game.YOU}
                  for r in sorted((r for r in rows if r["team"] == me["team"]), key=lambda r: r["rank"])],
        "past": [dict(r) for r in db.execute("""SELECT s.week - ? + 1 AS week, s.league, s.rank, s.moved, COALESCE(c.points, 0) AS points FROM seats s
                 LEFT JOIN scores c USING (week, player) WHERE player = ? AND moved IS NOT NULL ORDER BY s.week""", (people.WARM_UP, game.YOU))],
        "squares": squares(rows),
    }


def ended(final) -> dict[str, Any] | None:
    if not final:
        return None
    me = next(r for r in final if r["player"] == game.YOU)
    went = [0] * len(final)
    for r in final:
        went[r["player"]] = rules.move(r["rank"], r["size"], r["league"], r["points"])
    return {"squares": squares(final), "went": went, "rank": me["rank"], "size": me["size"], "points": me["points"], "league": me["league"], "moved": went[game.YOU]}


def rest_of_week(db, day: int, keep: bool) -> tuple[list[list[int]], dict[str, Any]]:
    """Let the days run to Sunday night, either keeping every habit or skipping them all."""
    frames = []
    while True:
        if keep:
            for habit in range(rules.HABITS):
                try:
                    game.stamp(db, game.YOU, habit)
                except game.No:
                    pass
            first, length = game.streak(db, game.YOU, day)
            for gift in range(first, first + length):
                try:
                    game.claim(db, game.YOU, gift)
                except game.No:
                    pass
        night = game.next_day(db, day)
        if night["final"]:
            return frames, ended(night["final"])
        day = night["day"]
        frames.append(squares(game.ranked(db, day // 7)))
