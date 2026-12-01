"""Crash-proofing: every route survives hostile input, and the student journey hands off.

Part A walks the app's own OpenAPI route table (so a new route is covered the day it is added)
and sends no auth, malformed JSON, wrong types, oversized bodies and unknown ids. The contract:
never a 500 (501/503 "not configured" answers are allowed), and every error body is JSON with a human-readable string `detail`.
Part B drives one student through every feature and asserts each handoff.
"""
import re

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store

SECRET = "x" * 32
PASSWORD = "CorrectHorse9!"


@pytest.fixture(scope="module")
def client():
    import os
    old = os.environ.get("PREPZY_AUTH_SECRET")
    os.environ["PREPZY_AUTH_SECRET"] = SECRET
    try:
        yield TestClient(create_app(serve_web=False, db=Store(":memory:")),
                         raise_server_exceptions=False)
    finally:
        if old is None:
            os.environ.pop("PREPZY_AUTH_SECRET", None)
        else:
            os.environ["PREPZY_AUTH_SECRET"] = old


def _signup(c, email):
    r = c.post("/v1/auth/signup", json={"email": email, "password": PASSWORD, "birth_year": 1990})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _routes(c):
    spec = c.get("/openapi.json").json()
    return [(m.upper(), p) for p, ms in spec["paths"].items() for m in ms]


JSON = {"content-type": "application/json"}
BODIES = {
    "none": {},
    "malformed": {"content": b"{not json", "headers": JSON},
    "list": {"json": [1, 2, 3]},
    "null": {"json": None},
    "empty": {"json": {}},
    "wrong_types": {"json": {"cartridge": 5, "question_id": [], "working": {}, "response": None,
                             "item_id": 1, "email": 3, "password": None, "birth_year": "x",
                             "skill": 7, "exam": 9, "section": {}, "n": "a", "count": -1}},
    "oversized": {"content": b'{"working":"' + b"a" * 3_000_000 + b'"}', "headers": JSON},
}
QUERIES = [{}, {"cartridge": "sat_math", "skill": "x", "exam": "SAT"},
           {"cartridge": "nope", "skill": "\x00", "exam": "x" * 500, "limit": "-1", "n": "abc"}]
IDS = ["nope", "0", "-1", "%00", "9" * 40, "x" * 3000]


def _assert_clean(r, label):
    # 501/503 are deliberate "this feature is not configured here" answers, not crashes
    assert r.status_code < 500 or r.status_code in (501, 503), \
        f"{label}: {r.status_code} {r.text[:200]}"
    if r.status_code >= 400:
        body = r.json()
        assert isinstance(body, dict) and isinstance(body.get("detail"), str) and body["detail"].strip(), \
            f"{label}: error body is not a readable message: {r.text[:200]}"
        assert len(r.text) < 5000, f"{label}: error body echoes the request ({len(r.text)} bytes)"


def _fire(c, method, path, ident, kw, headers, params=None):
    url = re.sub(r"\{[^}]+\}", ident, path)
    kw = dict(kw)
    merged = dict(kw.pop("headers", {}))
    merged.update(headers)
    return c.request(method, url, headers=merged, params=params, **kw)


def test_route_table_is_not_empty(client):
    assert len(_routes(client)) >= 50


@pytest.mark.parametrize("signed_in", [False, True], ids=["no_auth", "signed_in"])
def test_no_route_returns_500_on_hostile_input(client, signed_in):
    token = None
    for method, path in _routes(client):
        for ident in IDS:
            for name, kw in BODIES.items():
                if method == "GET" and name != "none":
                    continue
                if len(ident) > 100 and name != "none":
                    continue
                headers = {}
                if signed_in:
                    # logout-all ends the session: sign in again when it is dead
                    if token is None:
                        token = _signup(client, "fuzz@example.com")
                    elif client.get("/v1/me", headers={"Authorization": f"Bearer {token}"}
                                    ).status_code != 200:
                        r = client.post("/v1/auth/signin",
                                        json={"email": "fuzz@example.com", "password": PASSWORD})
                        assert r.status_code == 200, r.text
                        token = r.json()["token"]
                    headers = {"Authorization": f"Bearer {token}"}
                for params in QUERIES:
                    if params and (len(ident) > 100 or name not in ("none", "empty", "wrong_types")):
                        continue
                    r = _fire(client, method, path, ident, kw, headers, params)
                    _assert_clean(r, f"{method} {path} id={ident[:12]!r} body={name} "
                                     f"query={sorted(params)} auth={signed_in}")


def test_unknown_paths_and_methods_answer_in_json(client):
    for r in (client.get("/v1/nothing-here"), client.put("/health"), client.delete("/v1/check")):
        assert r.status_code in (404, 405)
        _assert_clean(r, "unknown")


def test_validation_errors_are_sentences_and_do_not_echo_input(client):
    r = client.post("/v1/check", json={"cartridge": 5, "working": "SECRET-WORKING"})
    assert r.status_code == 422
    assert "SECRET-WORKING" not in r.text
    assert "cartridge" in r.json()["detail"]
    assert client.post("/v1/check", content=b"{x", headers=JSON).json()["detail"].startswith(
        "That request could not be read")


def test_unknown_ids_are_404_or_4xx_never_500(client):
    h = {"Authorization": f"Bearer {_signup(client, 'ids@example.com')}"}
    for path in ("/v1/practice/sessions/nope/next", "/v1/mocks/nope", "/v1/mocks/nope/results",
                 "/v1/tutor/nope", "/v1/learning/mistakes/nope", "/v1/concepts/nope",
                 "/v1/misconceptions/nope", "/v1/cartridges/nope/questions",
                 "/v1/check/photo/preview/nope"):
        r = client.get(path, headers=h)
        assert 400 <= r.status_code < 500 or r.status_code in (501, 503), (path, r.status_code, r.text[:120])
        _assert_clean(r, path)


# ------------------------------------------------------------------ B. the student journey

CONFIRM = "ERASE MY DATA"


def _right(q):
    return sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value


def test_student_journey_across_features(client):
    c = client
    carts = c.app.state.cartridges
    # 1. sign up, and the session works
    tok = _signup(c, "journey@example.com")
    h = {"Authorization": f"Bearer {tok}"}
    assert c.get("/v1/me", headers=h).json()["email"] == "journey@example.com"

    # 2. practice: start, serve a question (key stays server-side), answer wrong, summary
    s = c.post("/v1/practice/sessions", headers=h, json={"cartridge": "sat_math", "length": 15})
    assert s.status_code == 200, s.text
    sid = s.json()["session_id"]
    # Answer correctly until a question with a named trap is served, then fall into the trap
    # (which item comes first depends on the bank and adaptive weighting, so do not pin it).
    for _ in range(15):
        nxt = c.get(f"/v1/practice/sessions/{sid}/next", headers=h)
        assert nxt.status_code == 200 and nxt.json()["item"], nxt.text
        item = nxt.json()["item"]
        assert "answer" not in item and "traps" not in item
        q = carts["sat_math"].questions[item["id"]]
        wrong = next((t.answer for t in q.traps if t.misconception), None)
        if wrong:
            break
        right = c.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                       json={"item_id": item["id"], "response": str(q.answer.get("value", "")), "seconds": 30})
        assert right.status_code == 200, right.text
    assert wrong, "no question with a known trap was served in 15 items"
    ans = c.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                 json={"item_id": item["id"], "response": str(wrong), "seconds": 30})
    assert ans.status_code == 200, ans.text
    assert ans.json()["correct"] is False and ans.json()["misconception"]
    assert c.get(f"/v1/practice/sessions/{sid}/summary", headers=h).status_code == 200

    # 3. the wrong practice answer is already in the notebook (learning engine handoff)
    nb = c.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h)
    assert nb.status_code == 200 and nb.json()["mistakes"]

    # 4. checker, typed working with the classic wrong-base error -> diagnosis + notebook entry
    chk = c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": "sat-psd-001",
                                                "working": "20% of 40 = 8\n40 + 8 = 48\nAnswer: B"})
    assert chk.status_code == 200 and chk.json()["misconception"] == "pct.wrong_base"
    mistakes = c.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h).json()
    mine = next(m for m in mistakes["mistakes"] if m["misconception"] == "pct.wrong_base")

    # 5. learning loop: next -> hint -> answer, then the detail timeline
    mid = mine["id"]
    nx = c.post(f"/v1/learning/mistakes/{mid}/next", headers=h)
    assert nx.status_code == 200 and nx.json()["item"]
    litem = nx.json()["item"]
    assert "answer" not in litem and "traps" not in litem
    hint = c.post(f"/v1/learning/mistakes/{mid}/hint", headers=h, json={"item_id": litem["id"]})
    assert hint.status_code == 200 and hint.json()["level"] == 1
    lq = carts["sat_math"].questions.get(litem["id"])
    if lq is None:
        from prepzy_check.twins import resolve
        lq = resolve(carts["sat_math"], litem["id"])
    la = c.post(f"/v1/learning/mistakes/{mid}/answer", headers=h,
                json={"item_id": litem["id"], "response": str(_right(lq))})   # grid-in twins have no letter key
    assert la.status_code == 200 and la.json()["counted"] is False
    assert c.get(f"/v1/learning/mistakes/{mid}", headers=h).json()["timeline"]

    # 6. mock: start, answer, submit every section, results
    m = c.post("/v1/mocks", params={"cartridge": "sat_math"}, headers=h)
    assert m.status_code == 200, m.text
    mock = m.json()
    first = mock["section"]["items"][0]["id"]
    assert c.post(f"/v1/mocks/{mock['id']}/answer", headers=h,
                  json={"item_id": first, "response": str(_right(carts["sat_math"].questions[first]))}
                  ).status_code == 200
    assert c.get(f"/v1/mocks/{mock['id']}/results", headers=h).status_code == 409   # not finished
    for _ in range(6):
        v = c.get(f"/v1/mocks/{mock['id']}", headers=h)
        assert v.status_code == 200                                     # opens the section
        if v.json().get("on_break"):
            assert c.post(f"/v1/mocks/{mock['id']}/start-next", headers=h).status_code == 200
        out = c.post(f"/v1/mocks/{mock['id']}/submit-section", headers=h)
        assert out.status_code == 200, out.text
        if out.json()["finished"]:
            break
    else:
        pytest.fail("the mock never finished")
    res = c.get(f"/v1/mocks/{mock['id']}/results", headers=h)
    assert res.status_code == 200 and res.json()["review"]
    assert any(x["id"] == mock["id"] for x in c.get("/v1/history", headers=h).json())

    # 7. everything the home screen reads
    for path, params in (("/v1/dashboard", {"cartridge": "sat_math"}),
                         ("/v1/mastery", {"cartridge": "sat_math"}), ("/v1/notifications", {}),
                         ("/v1/billing/entitlement", {}), ("/v1/plans", {}),
                         ("/v1/learning/mistakes", {"cartridge": "sat_math"})):
        assert c.get(path, params=params, headers=h).status_code == 200, path

    # 8. export has this student's data and no secrets; erase removes the account
    exp = c.get("/v1/me/export", headers=h)
    assert exp.status_code == 200 and "journey@example.com" in exp.text
    assert PASSWORD not in exp.text and "password_hash" not in exp.text
    er = c.post("/v1/me/erase", headers=h, json={"password": PASSWORD, "confirm": CONFIRM})
    assert er.status_code == 200 and er.json()["erased"] is True
    assert c.get("/v1/me", headers=h).status_code == 401
    assert c.post("/v1/auth/signin", json={"email": "journey@example.com",
                                           "password": PASSWORD}).status_code in (400, 401, 403, 404)


def test_photo_routes_survive_garbage_uploads(client):
    h = {"Authorization": f"Bearer {_signup(client, 'photo@example.com')}"}
    junk = b"\x89PNG not really an image"
    cases = {
        "garbage": [("photos", ("a.png", junk, "image/png"))],
        "empty_file": [("photos", ("a.png", b"", "image/png"))],
        "wrong_type": [("photos", ("a.txt", b"hello", "text/plain"))],
        "too_many": [("photos", (f"{i}.png", junk, "image/png")) for i in range(40)],
        "too_big": [("photos", ("big.png", b"0" * 12_000_000, "image/png"))],
        "bad_question_photo": [("photos", ("a.png", junk, "image/png")),
                               ("question_photo", ("q.png", junk, "image/png"))],
    }
    for path in ("/v1/check/photo", "/v1/check/photo/preview"):
        for name, files in cases.items():
            for cart in ("sat_math", "nope"):
                r = client.post(path, headers=h, files=files,
                                data={"cartridge": cart, "question_id": "sat-psd-001"})
                _assert_clean(r, f"{path} {name} {cart}")
        r = client.post(path, headers=h, data={"cartridge": "sat_math"})      # no file at all
        _assert_clean(r, f"{path} no file")
    r = client.post("/v1/check/photo/confirm", headers=h,
                    json={"preview_id": "nope", "lines": ["x = 1"]})
    _assert_clean(r, "confirm unknown preview")


HOSTILE_STEMS = [
    "", " ", "?", "x" * 1999, "\x00\x01\x02", "What is the sum of the solutions to x^2 = 0?",
    "What is the sum of the solutions to 0x^2 + 0x + 0 = 0? (A) 0 (B) 1 (C) 2 (D) 3",
    "What is the sum of the solutions to x^2 + 10**9999x + 1 = 0? (A) 1 (B) 2 (C) 3 (D) 4",
    "What is the sum of the solutions to x^2 - 1e400 = 0? (A) 1 (B) 2 (C) 3 (D) 4",
    "Solve 1/0 = x (A) 1 (B) 2 (C) 3 (D) 4", "If x/0 then what?",
    "What is 99999999999999999999 ** 99999999 ? (A) 1 (B) 2 (C) 3 (D) 4",
    "A, B, C, D, E all of the above?",
    "If A then B. A. Therefore which must be true? (A) B (B) not B (C) A (D) not A (E) none",
    "The positive solution to x^2 - 2x - 3 = 0 is: (A) 1 (B) 3 (C) 3 (D) 3",
    "What is the sum of the solutions to x^2 - 5x + 6 = 0? (A) 5 (B) 6 (C) -5 (D) 1 (E) 0",
    "What is the product of the roots of 2x^2 - 8x + 6 = 0? (A) 3 (B) 4 (C) 6 (D) -3",
    "\u202e\u0645\u0631\u062d\u0628\u0627 \u4e2d\u6587 \U0001f600" * 40,
]


@pytest.mark.parametrize("cartridge", ["sat_math", "gre_quant", "lsat", "gmat_quant", "sat_rw"])
def test_check_survives_hostile_off_bank_questions(client, cartridge):
    h = {"Authorization": f"Bearer {_signup(client, f'stem-{cartridge}@example.com')}"}
    statuses = set()
    for stem in HOSTILE_STEMS:
        for working in ("x = 3\nAnswer: B", "", "Answer: " + "9" * 400, "1/0\nAnswer: A"):
            with client.app.state.student_db.tx() as conn:       # free plan: 3 checks a day
                conn.execute("DELETE FROM usage")
            r = client.post("/v1/check", headers=h, json={
                "cartridge": cartridge, "question_text": stem, "working": working})
            statuses.add(r.status_code)
            _assert_clean(r, f"{cartridge} stem={stem[:30]!r} working={working[:20]!r}")
    assert 200 in statuses, f"no hostile stem was actually checked ({statuses})"
