import collections
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from rung import server


@pytest.fixture
def client(base):
    server.hits.clear()
    with TestClient(server.app) as c:
        yield c


def start(client):
    made = client.post("/api/worlds").json()
    return f"/api/worlds/{made['id']}", made["state"]


def test_a_season_from_start_to_finish(client):
    url, s = start(client)
    assert s["week"] == 1 and s["weekday"] == 0 and s["you"]["league"] == 1 and len(s["squares"]) == 3000
    for week in range(8):
        r = client.post(url + "/week", json={"day": s["day"], "keep": week != 2}).json()
        s = r["state"]
        assert len(r["frames"]) == 6 and r["ended"]["moved"] == (-1 if week == 2 else min(1, 4 - r["ended"]["league"]) if r["ended"]["rank"] <= 5 else 0)
    assert s["over"] and len(s["past"]) == 8 and client.get(url + "/audit").json()["ok"]
    assert client.post(url + "/stamp", json={"habit": 0}).status_code == 409


def test_gifts_on_show_match_what_can_be_opened(client):
    url, s = start(client)
    for _ in range(9):
        s = client.post(url + "/stamp", json={"habit": 1}).json()["state"]
        s = client.post(url + "/night", json={"day": s["day"]}).json()["state"]
    assert s["you"]["streak"] == 9 and [g["is"] for g in s["you"]["gifts"]] == ["ready"] * 7
    for g in s["you"]["gifts"]:
        r = client.post(url + "/gift", json={"day": g["day"]}).json()
        assert r["won"][0]["points"] == g["points"]
    assert [g["is"] for g in r["state"]["you"]["gifts"]] == ["ready"] * 2 + ["ahead"] * 5


def test_a_double_click_on_next_day_skips_one_night(client):
    url, s = start(client)
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: client.post(url + "/night", json={"day": s["day"]}).status_code, range(8)))
    assert collections.Counter(codes) == {200: 1, 409: 7}


def test_worlds_are_separate_and_strangers_are_turned_away(client):
    (a, s), (b, _) = start(client), start(client)
    client.post(a + "/night", json={"day": s["day"]})
    assert client.get(b).json()["state"]["day"] == s["day"]
    for bad in ("nope", "0" * 24, "..%2f..%2fstart"):
        assert client.get(f"/api/worlds/{bad}").status_code == 404


@pytest.mark.parametrize("which", ["storm", "loop", "twice"])
def test_cheats_beat_the_old_way_and_not_this_one(client, which):
    url, before = start(client)
    r = client.post(f"{url}/cheat/{which}").json()
    assert r["new"]["audit"]["ok"]
    if which == "twice":
        assert r["old"]["dropped"] > 1000 and r["new"]["dropped"] == 0 and r["new"]["closed"] == 1
    else:
        assert r["new"]["paid"] == r["should"] < r["old"]["paid"]
    assert client.get(url).json()["state"] == before, "the real game is untouched"


def test_old_worlds_are_tidied(client, monkeypatch):
    monkeypatch.setattr("rung.worlds.KEEP", 2)
    a, _ = start(client)
    start(client), start(client)
    assert client.get(a).status_code == 404


def test_too_much_is_too_much(client, monkeypatch):
    monkeypatch.setitem(server.PER_MINUTE, "new", 2)
    assert [client.post("/api/worlds").status_code for _ in range(3)] == [200, 200, 429]
