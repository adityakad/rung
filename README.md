# Rung

A habit game on a snakes and ladders board. Keep your habits for a week and you climb the ladder to the next league. Skip them and a snake eats you. You share the board with 2,999 simulated players who follow the same rules as you.

![Sunday night: hundreds of players climb the ladders while the snakes swallow the bottom five of every group](docs/rung.webp)

Then you can try to cheat.

**[Play it](https://rung-xvi0.onrender.com)** (free hosting, so the first load can take up to a minute)

## Why I rebuilt it

This began as a game I worked on with a team. Going back to it, I found three bugs you'd never notice by playing it normally, so I rewrote it from scratch in a way that rules them out.

| What you do | Team version | Rung |
|---|---|---|
| Keep claiming the gifts from one 7-day streak, 70 times | pays 2,450 points | pays 245 |
| Click a 15-point gift 200 times, 20 at once | pays 13 to 20 times | pays once |
| End the week twice | wrongly drops 2,400 of 3,000 players | the second try is refused |

The buttons at the bottom of the page run these on the server, against the old logic and a copy of your own game. The old logic is a small rewrite of the original's steps (`rung/cheats.py`). In the first two, every trip to the database has a 2 ms pause in both versions, as if it were on another machine, so the exact number of double payments varies with how busy the server is.

## How it stays fair

**Points are never edited, only earned.** There's no "points = points + 15" anywhere in the game. Each payment is a line in a ledger, and its key is *who, for what, which one*: "player 0, streak gift, day 23". A second line with the same key can't exist, so 200 clicks and one click end up the same.

**The database keeps the rules, not just the code.** Triggers refuse to change or delete a ledger line, to pay for any day but today, or to move the calendar by anything except one day forward. A mistake in the Python still can't break those.

**A week ends all at once, or not at all.** Ranking 3,000 players, moving them and seating them in new groups is one transaction. If the power goes halfway, nothing happened, and it's safe to run again.

**It can check its own books.** The audit adds up the whole ledger from scratch and compares it with the totals on screen.

## Run it

Python 3.10 or newer.

```
pip install -r requirements.txt
python -m rung.people
uvicorn rung.server:app
```

The second line makes the simulated players, which takes about ten seconds. Then open http://localhost:8000.

## Tests

```
pip install pytest httpx
pytest
```

They fire hundreds of claims at once, crash the game halfway through closing a week, try to write to the database behind the game's back, and replay simulated players through the real game to check they earned exactly what you would have.

## Files

- `rung/rules.py`: streak gifts, levels, bingo, who climbs and who falls
- `rung/db.py`: the ledger and the triggers that protect it
- `rung/game.py`: stamping, claiming, ending the day and the week
- `rung/people.py`: the simulated players
- `rung/cheats.py`: the three cheats, tried on both versions
- `rung/worlds.py`, `rung/server.py`: a private world for each visitor, and the API
- `web/`: the website, with no framework. The board is drawn on a canvas and only redraws when something moves.
