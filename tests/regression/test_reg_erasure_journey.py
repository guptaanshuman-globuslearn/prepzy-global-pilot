"""Regression: after a full student journey driven only through the API (and a CMS pull of an item the
student reported), erasure leaves no row keyed on the student in any table, no trace of the student id or
e-mail anywhere in the database, and the paid checkout kept only under a pseudonym (docs/44, erasure.py).

tests/test_erasure.py proves the same contract with rows inserted by hand. This scenario catches the
other failure mode: a feature that writes personal data through a path (analytics, AI cost metering,
CMS report handling, mock review, memory) under a key or a column the erasure code does not expect.
"""

import json

import pytest
from cms_helpers import make_staff
from reg_helpers import CONFIRM, PASSWORD, all_rows_text, buy_pass, finish_mock, make_client, student

from prepzy_check import erasure

pytestmark = pytest.mark.regression

CART = "sat_math"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.delenv("PREPZY_REPORT_PULL_THRESHOLD", raising=False)
    return make_client(tmp_path)


def _ok(r, *codes):
    assert r.status_code in (codes or (200,)), (r.request.url, r.status_code, r.text[:300])
    return r


def journey(client, h) -> dict:
    """Every student feature that stores something. Returns a few ids the caller checks."""
    carts = client.app.state.cartridges
    _ok(client.put("/v1/me/consents", headers=h, json={"marketing_email": True}))
    _ok(client.put("/v1/goals", headers=h, json={"exam": "sat", "target": 1400, "hours_per_week": 6}))
    _ok(client.put("/v1/notifications/preferences", headers=h, json={"daily_cap": 3}))
    _ok(client.put("/v1/memory/weekly/email", headers=h, json={"weekly_email": True}))
    _ok(client.post("/v1/events", headers=h, json={"event": "onboarding_step", "props": {"step": 1, "action": "view"}}), 200, 202)
    ref = buy_pass(client, h)

    # practice with wrong answers (attempts, ability, mistakes, learning events)
    sid = _ok(client.post("/v1/practice/sessions", headers=h, json={"cartridge": CART, "length": 5})).json()["session_id"]
    first = None
    for _ in range(4):
        item = client.get(f"/v1/practice/sessions/{sid}/next", headers=h).json().get("item")
        if not item:
            break
        first = first or item["id"]
        q = carts[CART].questions[item["id"]]
        wrong = next((t.answer for t in q.traps if t.misconception), None) or "A"
        _ok(client.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                        json={"item_id": item["id"], "response": str(wrong), "seconds": 15}))
    _ok(client.get(f"/v1/practice/sessions/{sid}/summary", headers=h))

    # typed step check -> tutor thread (AI cost metering) -> learning remediation
    chk = _ok(client.post("/v1/check", headers=h, json={"cartridge": CART, "question_id": "sat-psd-001",
                                                        "working": "20% of 40 = 8\n40 + 8 = 48\nAnswer: B"})).json()
    if chk.get("attempt_id"):
        _ok(client.post("/v1/tutor/start", headers=h, json={"attempt_id": chk["attempt_id"]}), 200, 404, 409, 503)
    mistakes = client.get("/v1/learning/mistakes", params={"cartridge": CART}, headers=h).json().get("mistakes", [])
    if mistakes:
        _ok(client.post(f"/v1/learning/mistakes/{mistakes[0]['id']}/next", headers=h))

    # a mock, finished (mock review feeds learning and notifications)
    mid = _ok(client.post("/v1/mocks", params={"cartridge": CART}, headers=h)).json()["id"]
    finish_mock(client, h, mid)
    _ok(client.get("/v1/notifications", params={"cartridge": CART}, headers=h))

    # writing, assistant, ask-a-question, memory, reports
    prompt = client.get("/v1/writing/prompts", headers=h).json()
    pid = (prompt[0] if isinstance(prompt, list) else next(iter(prompt.values()))[0])["id"]
    _ok(client.post("/v1/writing/essays", params={"prompt_id": pid}, headers=h))
    _ok(client.post("/v1/assistant/chat", headers=h, json={"message": "How do I start?"}), 200, 409, 429, 503)
    _ok(client.post("/v1/assistant/ask-question", headers=h,
                    json={"cartridge": CART, "item_id": first or "sat-alg-001", "message": "Why is it B?"}),
        200, 404, 409, 429, 503)
    _ok(client.get("/v1/memory", headers=h))
    _ok(client.get("/v1/memory/weekly", headers=h))
    _ok(client.get("/v1/dashboard", params={"cartridge": CART}, headers=h))
    # report a question that is served today (a fixed id such as sat-alg-002 was later withheld by the serve gate,
    # so the report answered 404 and this test never reached the erasure step)
    report_item = first or sorted(carts[CART].questions)[0]
    _ok(client.post("/v1/items/report", headers=h, json={"cartridge": CART, "item_id": report_item,
                                                         "reason": "wrong_answer", "note": "I think the key is off"}))
    return {"ref": ref, "mock": mid, "report_item": report_item}


def test_erasure_after_a_full_api_journey_and_cms_handling_leaves_no_trace(client, tmp_path):
    db = client.app.state.student_db
    email = "journey-erase@example.test"
    sid, h = student(client, email=email)
    other, h2 = student(client)
    ids = journey(client, h)
    journey(client, h2)

    # the CMS works the student's report: pull the item, then read the report queue as staff
    _, lead = make_staff(client, "approver", [CART])
    _ok(client.post("/v1/cms/serving/pull", headers=lead,
                    json={"cartridge": CART, "item_id": ids["report_item"], "reason": "student report"}))
    queue = _ok(client.get("/v1/cms/reports", headers=lead, params={"cartridge": CART}))
    assert sid not in queue.text and email not in queue.text           # staff never see who reported

    # precondition: the journey reached most student tables through real code paths
    tables = erasure.student_tables(db)
    touched = {t for t, key in tables.items()
               if db.one(f"SELECT COUNT(*) AS n FROM {t} WHERE {key}=?", (sid,))["n"] > 0}
    must = {"accounts", "attempts", "sessions", "usage", "checkouts", "subscriptions", "mocks", "goals",
            "consent_log", "report_prefs", "item_reports", "essays", "auth_sessions"}
    assert must <= touched, sorted(must - touched)
    assert len(touched) >= 15, sorted(touched)
    for name in ("analytics_events",):
        assert db.one(f"SELECT COUNT(*) AS n FROM {name}")["n"] > 0
    other_before = {t: db.one(f"SELECT COUNT(*) AS n FROM {t} WHERE {k}=?", (other,))["n"] for t, k in tables.items()}

    # export has every touched table and no secret
    exp = _ok(client.get("/v1/me/export", headers=h))
    dumped = exp.text
    assert "pw_hash" not in dumped and PASSWORD not in dumped
    exported = json.loads(dumped)
    blob = json.dumps(exported)
    for t in touched:
        assert t in blob, f"export misses {t}"

    # erase
    r = _ok(client.post("/v1/me/erase", headers=h, json={"password": PASSWORD, "confirm": CONFIRM}))
    assert r.json()["erased"] is True
    for t, key in tables.items():
        assert db.one(f"SELECT COUNT(*) AS n FROM {t} WHERE {key}=?", (sid,))["n"] == 0, t
    for t, text in all_rows_text(db).items():
        assert email not in text, f"e-mail left in {t}"
        assert sid not in text, f"student id left in {t}"
    kept = db.all("SELECT student, status FROM checkouts WHERE ref=?", (ids["ref"],))
    assert len(kept) == 1 and kept[0]["status"] == "paid" and kept[0]["student"].startswith("erased_")
    # the other student is untouched and still signed in
    for t, k in tables.items():
        assert db.one(f"SELECT COUNT(*) AS n FROM {t} WHERE {k}=?", (other,))["n"] == other_before[t], t
    assert client.get("/v1/me", headers=h2).status_code == 200
    assert client.get("/v1/me", headers=h).status_code == 401
    assert client.post("/v1/auth/signin", json={"email": email, "password": PASSWORD}).status_code == 401
