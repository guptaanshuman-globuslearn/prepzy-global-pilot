"""Brief B6 (replay, not 409, for the same answer), C1 (resume unfinished sets) and C4 (server-side time sanity)."""
import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.practice import MAX_ANSWER_SECONDS, clean_seconds


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "r" * 32)
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "standard")
    return TestClient(create_app(serve_web=False, db=Store(":memory:")))


def _student(c, email):
    tok = c.post("/v1/auth/signup", json={"email": email, "password": "CorrectHorse9!",
                                          "birth_year": 1995}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


def _used(c, h, kind):
    return c.get("/v1/me", headers=h).json()["entitlement"]["used_today"].get(kind, 0)


def _start(c, h, length=3):
    sid = c.post("/v1/practice/sessions", headers=h, json={"cartridge": "sat_math", "mode": "adaptive",
                                                           "length": length}).json()["session_id"]
    item = c.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()["item"]
    return sid, item


def _resp(item):
    return "A" if item.get("choices") else "7"


def test_the_same_answer_twice_replays_the_first_result_and_costs_nothing(client):
    h = _student(client, "replay@example.test")
    sid, item = _start(client, h)
    first = client.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                        json={"item_id": item["id"], "response": _resp(item), "seconds": 40})
    assert first.status_code == 200
    used = _used(client, h, "practice")
    again = client.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                        json={"item_id": item["id"], "response": _resp(item), "seconds": 41})
    assert again.status_code == 200 and again.json()["replayed"] is True
    assert again.json()["correct"] == first.json()["correct"]
    assert again.json()["attempt_id"] == first.json()["attempt_id"]
    assert _used(client, h, "practice") == used                       # no second unit
    other = "B" if item.get("choices") else "8"
    diff = client.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": item["id"], "response": other})
    assert diff.status_code == 409
    assert _used(client, h, "practice") == used                       # a refused answer costs nothing either


def test_unfinished_sets_are_listed_for_resume_and_only_the_owners(client):
    h = _student(client, "resume@example.test")
    other = _student(client, "other@example.test")
    assert client.get("/v1/practice/sessions/active", headers=h).json() == {"sessions": []}
    sid, item = _start(client, h, length=3)
    client.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": item["id"], "response": _resp(item)})
    client.get(f"/v1/practice/sessions/{sid}/next", headers=h)
    rows = client.get("/v1/practice/sessions/active", headers=h).json()["sessions"]
    assert [r["session_id"] for r in rows] == [sid] and rows[0]["answered"] == 1 and rows[0]["length"] == 3
    assert client.get("/v1/practice/sessions/active", headers=other).json() == {"sessions": []}
    client.get(f"/v1/practice/sessions/{sid}/summary", headers=h)       # finishing it removes it
    assert client.get("/v1/practice/sessions/active", headers=h).json() == {"sessions": []}


@pytest.mark.parametrize("raw, want", [(-5, 0.0), ("x", None), (None, None), (float("nan"), None),
                                       (MAX_ANSWER_SECONDS + 1, None), (42.26, 42.3)])
def test_client_time_is_sanitised(raw, want):
    assert clean_seconds(raw) == want
