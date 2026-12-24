"""The 2,999 people you compete with.

They're made up, but they play by your rules: each one has real stamps for every day, and their points come from the
same functions as yours. Their season is worked out once, when the app is built, so a free server never has to.
"""
from __future__ import annotations

import random
import sqlite3
from pathlib import Path

from . import db as store, game, rules

PEOPLE = 2999
WARM_UP = 3  # weeks played before you arrive, so the leagues mean something
DAYS = (WARM_UP + rules.SEASON) * 7

NAMES = ("Aarav Aditi Aisha Ajay Akira Alba Amara Amir Ananya Anders Anil Anjali Arjun Asha Ayo Bela Bhavna Carlos Chen Chidi "
         "Clara Dara Deepa Dev Diego Divya Elena Emeka Esha Farah Fatima Felix Gauri Gita Goran Hana Harish Hiro Ines Irfan Isha "
         "Ivan Jaya Jin Joao Kabir Kamala Karan Kavya Kenji Kiran Kofi Lakshmi Lars Leela Lena Lina Lucas Madhav Mahi Mai Manoj Maria "
         "Mateo Maya Meera Mei Mira Mohan Nadia Naina Nasir Neha Nikhil Nina Noor Ola Omar Pallavi Paolo Pooja Pranav Priya Rahul Rani "
         "Rashid Ravi Rekha Rhea Rohan Rosa Ruth Sachin Sana Sanjay Sara Seema Shreya Simran Sofia Sunil Suresh Tanvi Tara Tariq Tomas "
         "Uma Usha Varun Vera Vikram Vivek Wei Yara Yash Yusuf Zara Zoya").split()


def name(player: int) -> str:
    rng = random.Random(f"name {player}")
    return f"{rng.choice(NAMES)} {rng.choice('ABCDGHJKLMNPRSTV')}."


def habits(player: int) -> list[int]:
    """What this person stamps each day, all season. Some are steady, some are keen for a week, some mostly forget."""
    rng = random.Random(f"person {player}")
    steady = rng.betavariate(2.0, 1.5)
    out = []
    for _ in range(DAYS // 7):
        form = min(0.92, max(0.03, rng.gauss(steady, 0.12)))
        for d in range(7):
            up = rng.random() < form ** 0.5  # is today a day they turn up at all?
            each = form ** 0.5 * (0.9 if d > 4 else 1)
            out.append(sum(1 << h for h in range(rules.HABITS) if rng.random() < each) if up else 0)
    return out


def points(player: int, masks: list[int]) -> list[int]:
    """What the game would pay for those stamps, day by day, with every gift opened on its day."""
    out, run = [], 0
    for day, mask in enumerate(masks):
        run = run + 1 if mask else 0
        got = bin(mask).count("1") * rules.STAMP
        if mask:
            got += rules.gift(run) + (rules.FULL_DAY if mask == 7 else 0)
            start, cells = day - day % 7, rules.card(player, day // 7)
            week = masks[start:day] + [0] * (7 - day % 7)
            before = rules.done(cells, week)
            week[day % 7] = mask
            after = rules.done(cells, week)
            got += rules.LINE * (len(rules.lines(after)) - len(rules.lines(before)))
            got += rules.CARD * (all(after) and not all(before))
        out.append(got)
    return out


def build(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    crowd, start = folder / "crowd.db", folder / "start.db"
    for f in (crowd, start):
        f.unlink(missing_ok=True)

    c = sqlite3.connect(crowd)
    c.execute("CREATE TABLE days (day INTEGER, player INTEGER, points INTEGER, PRIMARY KEY (day, player)) WITHOUT ROWID")
    keen, rows = {}, []
    for p in range(1, PEOPLE + 1):
        mine = points(p, habits(p))
        keen[p] = sum(mine[:21]) * random.Random(f"luck {p}").uniform(0.4, 1.6)
        rows += [(d, p, n) for d, n in enumerate(mine) if n]
    c.executemany("INSERT INTO days VALUES (?,?,?)", sorted(rows))
    c.commit()
    c.close()

    db = store.connect(start, crowd)
    db.executescript(store.SCHEMA)
    db.execute("INSERT INTO clock VALUES (1, 0)")
    # 600 to a league, with a gap on the Verandah for you
    order, leagues = sorted(keen, key=keen.get), {}
    for i, p in enumerate(order):
        leagues[p] = min(4, (i + (i >= 600)) // 600)
    with store.write(db):
        game.seat(db, 0, leagues)
    for day in range(WARM_UP * 7):
        game.next_day(db, day)
    with store.write(db):
        team = db.execute("SELECT team FROM seats WHERE week=? AND league=1 GROUP BY team ORDER BY COUNT(*) LIMIT 1", (WARM_UP,)).fetchone()[0]
        db.execute("INSERT INTO seats (week, player, league, team, seat) VALUES (?,?,1,?,?)", (WARM_UP, game.YOU, team, rules.GROUP))
    db.execute("DETACH crowd")
    db.execute("VACUUM")
    db.close()


if __name__ == "__main__":
    build(Path(__file__).parent.parent / "world")
