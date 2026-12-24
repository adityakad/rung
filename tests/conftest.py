import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from rung import people  # noqa: E402
from rung.db import connect  # noqa: E402

WORLD = Path(__file__).parent.parent / "world"


@pytest.fixture(scope="session")
def base():
    if not (WORLD / "start.db").exists() or not (WORLD / "crowd.db").exists():
        people.build(WORLD)
    return WORLD


@pytest.fixture
def world(base, tmp_path):
    """A fresh world, and a way to open more connections to it."""
    path = shutil.copy(base / "start.db", tmp_path / "w.db")
    made = []

    def open_():
        made.append(connect(path, (base / "crowd.db").resolve()))
        return made[-1]
    yield open_
    for c in made:
        c.close()
