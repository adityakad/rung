"""Playing the game: stamping a habit, opening a gift, and letting a night or a week go by."""
from __future__ import annotations

import random
import sqlite3
from typing import Any

from . import rules
from .db import write

STAMP, FULL, GIFT, LINE, CARD, CROWD = 1, 2, 3, 4, 5, 6
YOU = 0


class No(Exception):
    """A polite refusal, worded for the person who asked."""


def today(db) -> int:
    return db.execute("SELECT day FROM clock").fetchone()[0]


def _pay(db, player: int, kind: int, ref: int, day: int, points: int) -> int:
    """Pay for a reason once. Asking again pays nothing, however many ask at the same moment."""
    return points * db.execute(
        "INSERT INTO ledger VALUES (?,?,?,?,?,?) ON CONFLICT DO NOTHING", (player, kind, ref, day // 7, day, points)
    ).rowcount


def stamped(db, player: int, first: int, last: int) -> dict[int, int]:
    """Day -> which habits were stamped, as bits. The ledger is the only record of it."""
    out: dict[int, int] = {}
    for (ref,) in db.execute("SELECT ref FROM ledger WHERE player=? AND kind=? AND ref BETWEEN ? AND ?", (player, STAMP, first * 10, last * 10 + 9)):
        out[ref // 10] = out.get(ref // 10, 0) | 1 << ref % 10
    return out


def streak(db, player: int, day: int) -> tuple[int, int]:
    """First day and length of the current streak. Today isn't missed until it's over."""
    days = stamped(db, player, 0, day)
    last = day if day in days else day - 1
    first = last
    while first in days:
        first -= 1
    return first + 1, last - first


def week_of(db, player: int, week: int) -> list[int]:
    days = stamped(db, player, week * 7, week * 7 + 6)
    return [days.get(week * 7 + i, 0) for i in range(7)]


def stamp(db: sqlite3.Connection, player: int, habit: int) -> list[dict[str, Any]]:
    """Stamp one habit for today. There's no date to send, so there's no date to lie about."""
    if habit not in range(rules.HABITS):
        raise No("There's no such habit.")
    with write(db):
        day = today(db)
        won = [("stamp", _pay(db, player, STAMP, day * 10 + habit, day, rules.STAMP), habit)]
        if not won[0][1]:
            raise No("That one's already stamped today.")
        week = week_of(db, player, day // 7)
        if week[day % 7] == 2 ** rules.HABITS - 1:
            won.append(("full", _pay(db, player, FULL, day, day, rules.FULL_DAY), None))
        cells = rules.done(rules.card(player, day // 7), week)
        for line in rules.lines(cells):
            won.append(("line", _pay(db, player, LINE, day // 7 * 10 + line, day, rules.LINE), line))
        if all(cells):
            won.append(("card", _pay(db, player, CARD, day // 7, day, rules.CARD), None))
    return [{"kind": k, "points": p, "which": w} for k, p, w in won if p]


def claim(db: sqlite3.Connection, player: int, day: int) -> int:
    """Open the gift that belongs to one day of your streak. A day has one gift, so the day itself is the receipt."""
    with write(db):
        now = today(db)
        first, length = streak(db, player, now)
        if not first <= day < first + length:
            raise No("That gift isn't yours yet.")
        paid = _pay(db, player, GIFT, day, now, rules.gift(day - first + 1))
        if not paid:
            raise No("You've already opened that one.")
    return paid


RANKED = """
SELECT s.player, s.league, s.team, s.seat, COALESCE(c.points, 0) AS points,
       ROW_NUMBER() OVER (PARTITION BY s.team ORDER BY COALESCE(c.points, 0) DESC, s.seat) AS rank,
       COUNT(*) OVER (PARTITION BY s.team) AS size
FROM seats s LEFT JOIN scores c ON c.week = s.week AND c.player = s.player
WHERE s.week = ?
"""


def ranked(db, week: int) -> list[sqlite3.Row]:
    return db.execute(RANKED, (week,)).fetchall()


def next_day(db: sqlite3.Connection, day: int) -> dict[str, Any]:
    """Let the night pass. `day` is the day the caller thinks it is, so a double click can't skip two.

    On Sunday night the week closes too. Ranks are read once, everyone is moved from that one reading,
    and it all lands together or not at all.
    """
    with write(db):
        now = today(db)
        if day != now:
            raise No("That night has already passed.")
        week = now // 7
        db.execute("INSERT INTO ledger SELECT player, ?, day, ?, day, points FROM crowd.days WHERE day = ?", (CROWD, week, now))
        final = None
        if now % 7 == 6:
            final = ranked(db, week)
            moves = {r["player"]: rules.move(r["rank"], r["size"], r["league"], r["points"]) for r in final}
            db.executemany("UPDATE seats SET rank=?, moved=? WHERE week=? AND player=?", [(r["rank"], moves[r["player"]], week, r["player"]) for r in final])
            db.execute("UPDATE clock SET day = day + 1")
            seat(db, week + 1, {r["player"]: r["league"] + moves[r["player"]] for r in final})
        else:
            db.execute("UPDATE clock SET day = day + 1")
    return {"day": now + 1, "closed": week if final else None, "final": final}


def seat(db, week: int, leagues: dict[int, int]) -> None:
    """Shuffle each league into groups of about 30."""
    rng, team = random.Random(f"seats {week}"), 0
    for league in range(len(rules.LEAGUES)):
        people = sorted(p for p, l in leagues.items() if l == league)
        rng.shuffle(people)
        teams = -(-len(people) // rules.GROUP)
        db.executemany("INSERT INTO seats (week, player, league, team, seat) VALUES (?,?,?,?,?)",
                       [(week, p, league, team + i % teams, i // teams) for i, p in enumerate(people)])
        team += teams


def total(db, player: int) -> int:
    return db.execute("SELECT COALESCE(SUM(points), 0) FROM scores WHERE player=?", (player,)).fetchone()[0]


def audit(db) -> dict[str, Any]:
    """Add the whole ledger up again and compare it with the totals on screen."""
    entries, points = db.execute("SELECT COUNT(*), COALESCE(SUM(points), 0) FROM ledger").fetchone()
    wrong = db.execute("""SELECT COUNT(*) FROM (SELECT week, player, SUM(points) p FROM ledger GROUP BY week, player) l
                          LEFT JOIN scores s USING (week, player) WHERE s.points IS NOT l.p""").fetchone()[0]
    shown = db.execute("SELECT COALESCE(SUM(points), 0) FROM scores").fetchone()[0]
    return {"entries": entries, "points": points, "ok": wrong == 0 and shown == points}
