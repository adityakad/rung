import itertools

import pytest

from rung import people, rules


def test_a_seven_day_streak_pays_245_then_starts_round_again():
    assert sum(rules.gift(d) for d in range(1, 8)) == 245
    assert rules.gift(8) == rules.gift(1) and rules.gift(14) == rules.gift(7)


@pytest.mark.parametrize("points, level, into, needs", [(0, 1, 0, 100), (99, 1, 99, 100), (100, 2, 0, 200), (299, 2, 199, 200), (300, 3, 0, 300), (650, 4, 50, 400)])
def test_levels(points, level, into, needs):
    assert rules.level(points) == {"level": level, "into": into, "needs": needs}


def test_bingo_finds_every_line_and_nothing_else():
    for cells in itertools.product([False, True], repeat=9):
        grid = [cells[i:i + 3] for i in (0, 3, 6)]
        want = [all(r) for r in grid] + [all(c) for c in zip(*grid)] + [grid[0][0] and grid[1][1] and grid[2][2], grid[0][2] and grid[1][1] and grid[2][0]]
        assert rules.lines(list(cells)) == [i for i, w in enumerate(want) if w]


def test_a_challenge_once_done_stays_done():
    """Lines are paid the moment they're made, so another stamp must never undo one."""
    import random
    rng = random.Random(1)
    for _ in range(3000):
        week = [rng.randrange(8) for _ in range(7)]
        more = [m | rng.randrange(8) for m in week]
        for name, check in rules.CHALLENGES.items():
            assert not check(week) or check(more), name


def test_a_perfect_week_can_finish_any_card():
    assert all(check([7] * 7) for check in rules.CHALLENGES.values())
    assert not any(check([0] * 7) for check in rules.CHALLENGES.values())


@pytest.mark.parametrize("size", [1, 5, 10, 29, 30, 31])
@pytest.mark.parametrize("league", range(5))
def test_everyone_stands_on_a_square_of_their_own_league(size, league):
    where = [rules.square(league, r, size) for r in range(1, size + 1)]
    assert all(s // 30 == league for s in where) and where == sorted(where, reverse=True)
    if size == 30:
        assert len(set(where)) == 30


def test_ladders_and_snakes():
    assert [rules.move(r, 30, 2, 100) for r in (1, 5, 6, 25, 26, 30)] == [1, 1, 0, 0, -1, -1]
    assert rules.move(1, 30, 4, 100) == 0 and rules.move(30, 30, 0, 100) == 0, "nowhere above the top or below the bottom"
    assert rules.move(1, 30, 2, 0) == 0, "no points, no climbing"


def test_the_crowd_is_the_same_every_time():
    assert people.habits(7) == people.habits(7) and people.name(7) == people.name(7)
    assert people.habits(7) != people.habits(8)
