import random
import sqlite3
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import pytest

from rung import game, people, rules
from rung.db import write

FIRST = people.WARM_UP * 7


def play(db, day, mask=7, gift=True):
    for h in range(3):
        if mask >> h & 1:
            game.stamp(db, 0, h)
    if gift and mask:
        game.claim(db, 0, day)


def test_a_perfect_week_climbs(world):
    db = world()
    for day in range(FIRST, FIRST + 7):
        play(db, day)
        end = game.next_day(db, day)
    me = next(r for r in end["final"] if r["player"] == 0)
    assert me["points"] == 7 * 30 + 7 * 10 + 245 + 8 * 25 + 50 == 775
    assert me["rank"] <= 5 and game.ranked(db, 4)[0] is not None
    assert next(r for r in game.ranked(db, 4) if r["player"] == 0)["league"] == 2


def test_an_empty_week_meets_the_snake(world):
    db = world()
    for day in range(FIRST, FIRST + 7):
        end = game.next_day(db, day)
    assert next(r for r in game.ranked(db, 4) if r["player"] == 0)["league"] == 0


def test_the_crowd_plays_by_your_rules(world):
    """Take real people from the crowd and play their stamps through the game itself, one at a time."""
    rng = random.Random(5)
    for person in rng.sample(range(1, people.PEOPLE + 1), 6):
        db = world() if person else None
        masks = people.habits(person)
        # Same rules, same card: play as them from the start of a fresh ledger.
        with write(db):
            db.execute("DROP TRIGGER IF EXISTS no_rewind"), db.execute("DROP TRIGGER IF EXISTS no_erasing")
            db.execute("DELETE FROM ledger"), db.execute("DELETE FROM scores"), db.execute("UPDATE clock SET day = 0")
        for day in range(21):
            for h in range(3):
                if masks[day] >> h & 1:
                    game.stamp(db, person, h)
            if masks[day]:
                game.claim(db, person, day)
            with write(db):
                db.execute("UPDATE clock SET day = day + 1")
        paid = {d: p for d, p in db.execute("SELECT day, SUM(points) FROM ledger WHERE player = ? GROUP BY day", (person,))}
        assert [paid.get(d, 0) for d in range(21)] == people.points(person, masks)[:21]


def test_everyone_moves_once_and_nobody_is_lost(world):
    db = world()
    for week in range(3, 6):
        before = {r["player"]: r["league"] for r in game.ranked(db, week)}
        for day in range(week * 7, week * 7 + 7):
            end = game.next_day(db, day)
        after = {r["player"]: r["league"] for r in game.ranked(db, week + 1)}
        assert before.keys() == after.keys() and len(after) == people.PEOPLE + 1
        for r in end["final"]:
            assert after[r["player"]] - before[r["player"]] == rules.move(r["rank"], r["size"], r["league"], r["points"])
        assert set(Counter(r["team"] for r in game.ranked(db, week + 1)).values()) == {30}


def test_a_crash_while_the_week_closes_changes_nothing(world, monkeypatch):
    db = world()
    for day in range(FIRST, FIRST + 6):
        game.next_day(db, day)
    before = "\n".join(world().iterdump())

    def crash(*_):
        raise RuntimeError("power cut")
    monkeypatch.setattr(game, "seat", crash)
    with pytest.raises(RuntimeError):
        game.next_day(db, FIRST + 6)
    assert "\n".join(world().iterdump()) == before
    monkeypatch.undo()
    assert game.next_day(db, FIRST + 6)["final"], "and it can simply be tried again"


# ---- cheating ----

def many(times, work):
    with ThreadPoolExecutor(24) as pool:
        return list(pool.map(work, range(times)))


def attempt(open_, act):
    def run(i):
        db = open_()
        try:
            act(db, i)
            return True
        except game.No:
            return False
    return run


def test_a_gift_opened_300_times_at_once_pays_once(world):
    db = world()
    game.stamp(db, 0, 0)
    before = game.total(db, 0)
    assert sum(many(300, attempt(world, lambda c, i: game.claim(c, 0, FIRST)))) == 1
    assert game.total(db, 0) == before + 15 and game.audit(db)["ok"]


def test_stamps_from_everywhere_at_once_all_count_once(world):
    db = world()
    assert sum(many(300, attempt(world, lambda c, i: game.stamp(c, 0, i % 3)))) == 3
    assert game.week_of(db, 0, 3)[0] == 7 and game.audit(db)["ok"]


def test_a_week_ended_by_many_at_once_ends_once(world):
    db = world()
    for day in range(FIRST, FIRST + 6):
        game.next_day(db, day)
    assert sum(many(40, attempt(world, lambda c, i: game.next_day(c, FIRST + 6)))) == 1
    assert game.today(db) == FIRST + 7


def test_breaking_a_streak_never_pays_a_day_twice(world):
    db, rng = world(), random.Random(3)
    for day in range(FIRST, FIRST + 28):
        if rng.random() < 0.7:
            play(db, day, rng.randrange(1, 8), gift=rng.random() < 0.6)
        first, length = game.streak(db, 0, day)
        for d in range(FIRST - 2, day + 3):
            try:
                game.claim(db, 0, d)
                assert first <= d < first + length
            except game.No:
                pass
        game.next_day(db, day)
    gifts = [r[0] for r in db.execute("SELECT ref FROM ledger WHERE player = 0 AND kind = ?", (game.GIFT,))]
    assert len(gifts) == len(set(gifts)) and game.audit(db)["ok"]


@pytest.mark.parametrize("sql, why", [
    ("INSERT INTO ledger VALUES (0, 3, 1, 2, 20, 80)", "earned today"),
    ("INSERT INTO ledger VALUES (0, 3, 1, 9, 63, 80)", "earned today"),
    ("INSERT INTO ledger VALUES (0, 3, 1, 9, 21, 80)", "earned today"),
    ("UPDATE ledger SET points = points * 10", "only grows"),
    ("DELETE FROM ledger WHERE player = 5", "only grows"),
    ("UPDATE clock SET day = 0", "one day at a time"),
    ("INSERT INTO ledger VALUES (0, 3, 1, 3, 21, -5)", "CHECK"),
])
def test_the_database_refuses_even_without_the_game(world, sql, why):
    with pytest.raises(sqlite3.IntegrityError, match=why):
        world().execute(sql)


def test_the_audit_notices_a_tampered_total(world):
    db = world()
    assert game.audit(db)["ok"]
    db.execute("UPDATE scores SET points = points + 1 WHERE player = 9 AND week = 1")
    assert not game.audit(db)["ok"]
