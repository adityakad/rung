"""The rules of the game, with no database in sight. Everything here is a plain function of what you did."""
from __future__ import annotations

import random

LEAGUES = ("Street", "Verandah", "Rooftop", "Treetop", "Kite")
GROUP = 30  # you compete with 29 others
CLIMB = FALL = 5  # how many leave a group by ladder and by snake each week
HABITS = 3
SEASON = 8  # weeks

STAMP, FULL_DAY = 10, 10
GIFTS = (15, 20, 25, 30, 35, 40, 80)  # day 1 to day 7 of a streak, then round again
LINE, CARD = 25, 50

LINES = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))


def gift(streak_day: int) -> int:
    return GIFTS[(streak_day - 1) % 7]


def level(points: int) -> dict[str, int]:
    """Level 2 costs 100 points, level 3 another 200, level 4 another 300, and so on."""
    n = 1
    while points >= n * 100:
        points -= n * 100
        n += 1
    return {"level": n, "into": points, "needs": n * 100}


# ---- bingo: nine small challenges a week, checked against your stamps so nobody has to be believed ----
# A week is seven numbers, one per day. Bit 0, 1 or 2 is set when that habit was stamped.

def _run(days: list[bool]) -> int:
    best = now = 0
    for d in days:
        now = now + 1 if d else 0
        best = max(best, now)
    return best


def _times(week, h): return sum(m >> h & 1 for m in week)
def _stamps(week): return sum(bin(m).count("1") for m in week)
def _full(week): return [m == 7 for m in week]


CHALLENGES = {
    "full1": lambda w: any(_full(w)),
    "full2": lambda w: sum(_full(w)) >= 2,
    "full_run": lambda w: _run(_full(w)) >= 2,
    "a3": lambda w: _times(w, 0) >= 3,
    "b3": lambda w: _times(w, 1) >= 3,
    "c3": lambda w: _times(w, 2) >= 3,
    "a5": lambda w: _times(w, 0) >= 5,
    "b5": lambda w: _times(w, 1) >= 5,
    "c5": lambda w: _times(w, 2) >= 5,
    "monday": lambda w: w[0] > 0,
    "wednesday": lambda w: w[2] == 7,
    "weekend": lambda w: w[5] > 0 and w[6] > 0,
    "run4": lambda w: _run([m > 0 for m in w]) >= 4,
    "ten": lambda w: _stamps(w) >= 10,
    "fifteen": lambda w: _stamps(w) >= 15,
}


def card(player: int, week: int) -> list[str]:
    return random.Random(f"card {player} {week}").sample(list(CHALLENGES), 9)


def done(cells: list[str], week: list[int]) -> list[bool]:
    return [CHALLENGES[c](week) for c in cells]


def lines(cells_done: list[bool]) -> list[int]:
    return [i for i, line in enumerate(LINES) if all(cells_done[c] for c in line)]


# ---- leagues ----

def move(rank: int, size: int, league: int, points: int) -> int:
    """+1 takes the ladder, -1 meets the snake, 0 stays. No points, no climbing."""
    if rank <= CLIMB and points > 0:
        return 1 if league < len(LEAGUES) - 1 else 0
    if rank > size - FALL:
        return -1 if league > 0 else 0
    return 0


def square(league: int, rank: int, size: int) -> int:
    """Each league is 30 squares of the board, and your rank is your square. First place stands on the last one."""
    return league * GROUP + max(0, min(GROUP - 1, GROUP - 1 - round((rank - 1) * (GROUP - 1) / max(1, size - 1))))
