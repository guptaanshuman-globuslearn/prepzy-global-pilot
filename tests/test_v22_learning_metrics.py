"""Round 2: the admin view of the mistake-fixing loop. Denominators, Wilson intervals, small-cell suppression,
adults only, and no student text in the output."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning, _template
from prepzy_check.learning_metrics import learning_loop
from prepzy_check.skill_profile import ProfileStore
from test_learning_loop import M, Tick, key_of


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges", include_unserved=True)


@pytest.fixture()
def L(carts):
    tick = Tick()
    eng = Learning(Store(":memory:"), carts, Clock(tick))
    eng.tick = tick
    return eng


def _student(L, sid, birth_year):
    with L.db.tx() as c:
        c.execute("INSERT INTO accounts(id, email, pw_hash, birth_year) VALUES (?,?,?,?)",
                  (sid, sid + "@example.test", "x", birth_year))


def _open(L, carts, sid):
    fam = {}
    for q in carts["sat_math"].questions.values():
        if any(t.misconception == M for t in q.traps):
            fam.setdefault(_template(q), []).append(q)
    a, b = [v[0] for v in list(fam.values())[:2]]
    L.observe(sid, "sat_math", a, correct=False, response="SECRET-RESPONSE", misconception=M)
    return L.observe(sid, "sat_math", b, correct=False, response="SECRET-RESPONSE", misconception=M)["mistake"]["id"]


def _answer(L, sid, mid, n):
    for _ in range(n):
        q = L.next_item(sid, mid)
        if q is None:
            return
        L.attempt(sid, mid, q.id, key_of(q))


def _loop(L, **kw):
    return learning_loop(L.db, now=L.tick.t + timedelta(minutes=1), **kw)


def test_fewer_than_five_students_shows_nothing(L, carts):
    for i in range(4):
        _student(L, f"a{i}", 1990)
        _answer(L, f"a{i}", _open(L, carts, f"a{i}"), 2)
    d = _loop(L)
    assert d["episodes"] is None and d["students"] is None
    assert all(c == {"suppressed": True, "students": "<5"} for c in d["funnel"].values())


def test_the_funnel_has_denominators_intervals_and_no_student_text(L, carts):
    mids = {}
    for i in range(6):
        _student(L, f"a{i}", 1990)
        mids[f"a{i}"] = _open(L, carts, f"a{i}")
    _student(L, "kid", L.tick.t.year - 14)                       # a possible minor is never counted
    _answer(L, "kid", _open(L, carts, "kid"), 2)
    for sid, mid in mids.items():
        _answer(L, sid, mid, 2)                                  # everyone practises; review is not due yet
    L.tick.t += timedelta(days=3, minutes=1)
    for sid in ("a0", "a1", "a2", "a3", "a4"):
        _answer(L, sid, mids[sid], 1)                            # five reach the delayed review
    d = _loop(L)
    assert d["episodes"] == 6 and d["students"] == 6
    pr = d["funnel"]["practised"]
    assert (pr["k"], pr["n"]) == (6, 6) and pr["interval"][0] < 1.0 <= pr["interval"][1] + 1e-9
    rv = d["funnel"]["reached_review"]
    assert (rv["k"], rv["n"], rv["students"]) == (5, 6, 6) and rv["interval"][0] < rv["rate"] < rv["interval"][1]
    assert d["funnel"]["reached_transfer"]["n"] == 5
    assert set(d["definitions"]) >= {"practised", "reached_review", "mastered", "hinted_answers"}
    assert "SECRET-RESPONSE" not in repr(d) and "a0" not in repr(d) and "kid" not in repr(d)
    assert _loop(L, cartridge="gre_quant")["episodes"] is None


def test_the_route_is_admin_only(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.delenv("PREPZY_ADMIN_TOKEN", raising=False)
    client = TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"), serve_web=False,
                                   db=Store(":memory:")))
    assert client.get("/v1/admin/learning-loop").status_code == 404
    monkeypatch.setenv("PREPZY_ADMIN_TOKEN", "t" * 24)
    assert client.get("/v1/admin/learning-loop").status_code == 401
    r = client.get("/v1/admin/learning-loop", headers={"X-Admin-Token": "t" * 24})
    assert r.status_code == 200 and r.json()["window"]["weeks"] == 12 and r.json()["episodes"] is None
