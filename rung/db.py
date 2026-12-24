"""The database guards the points itself, so a bug in the code above it still can't pay anyone twice."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE clock (one INTEGER PRIMARY KEY CHECK (one = 1), day INTEGER NOT NULL) WITHOUT ROWID;

-- Every point anyone ever earned, and why. (player, kind, ref) is the reason, and a reason can only be used once.
CREATE TABLE ledger (
    player INTEGER NOT NULL,
    kind   INTEGER NOT NULL,   -- see game.py: a stamp, a full day, a gift, a bingo line, a full card, a simulated day
    ref    INTEGER NOT NULL,   -- which one: the day, the habit, the line
    week   INTEGER NOT NULL,
    day    INTEGER NOT NULL,
    points INTEGER NOT NULL CHECK (points > 0),
    PRIMARY KEY (player, kind, ref)
) WITHOUT ROWID;

-- Running totals. Only the trigger below writes here, so they can't drift away from the ledger.
CREATE TABLE scores (
    week INTEGER NOT NULL, player INTEGER NOT NULL, points INTEGER NOT NULL,
    PRIMARY KEY (week, player)
) WITHOUT ROWID;

-- Who sits where each week, and how it ended.
CREATE TABLE seats (
    week INTEGER NOT NULL, player INTEGER NOT NULL,
    league INTEGER NOT NULL, team INTEGER NOT NULL, seat INTEGER NOT NULL,
    rank INTEGER, moved INTEGER,
    PRIMARY KEY (week, player)
) WITHOUT ROWID;

CREATE TRIGGER count_it AFTER INSERT ON ledger BEGIN
    INSERT INTO scores VALUES (new.week, new.player, new.points)
    ON CONFLICT DO UPDATE SET points = points + excluded.points;
END;
CREATE TRIGGER only_now BEFORE INSERT ON ledger
WHEN new.day <> (SELECT day FROM clock) OR new.week <> new.day / 7 BEGIN
    SELECT RAISE(ABORT, 'points can only be earned today');
END;
CREATE TRIGGER no_edits BEFORE UPDATE ON ledger BEGIN SELECT RAISE(ABORT, 'the ledger only grows'); END;
CREATE TRIGGER no_erasing BEFORE DELETE ON ledger BEGIN SELECT RAISE(ABORT, 'the ledger only grows'); END;
CREATE TRIGGER no_rewind BEFORE UPDATE ON clock WHEN new.day <> old.day + 1 BEGIN
    SELECT RAISE(ABORT, 'the clock moves one day at a time');
END;
"""


def connect(path: str | Path, crowd: str | Path | None = None) -> sqlite3.Connection:
    db = sqlite3.connect(str(path), timeout=20, isolation_level=None, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA synchronous = OFF")  # practice worlds are thrown away, so surviving a power cut isn't needed
    if crowd:
        db.execute("ATTACH ? AS crowd", (str(crowd),))
    return db


@contextmanager
def write(db: sqlite3.Connection):
    """All or nothing, one writer at a time. IMMEDIATE takes the lock before reading, so nothing read here can go stale."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")
