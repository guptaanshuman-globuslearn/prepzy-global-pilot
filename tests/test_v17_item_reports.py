"""Report a problem on a question: reports, auto-pull, triage, audit, erasure, retention, admin gate."""

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from prepzy_check import reports as R
from prepzy_check import retention
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

CART = "sat_math"
CONFIRM = "ERASE MY DATA"
TOKEN = "admin-token-for-tests-0123456789"


@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.delenv("PREPZY_ADMIN_TOKEN", raising=False)
    monkeypatch.delenv("PREPZY_REPORT_PULL_THRESHOLD", raising=False)
    db = Store(":memory:")
    profiles = ProfileStore(tmp_path, b"0123456789abcdef-secret")
    client = TestClient(create_app(store=profiles, serve_web=False, db=db))
    return client, db


_n = [0]


def student(client, email=None):
    _n[0] += 1
    email = email or f"r{_n[0]}@b.co"
    r = client.post("/v1/auth/signup", json={"email": email, "password": "longpass1",
                                             "country": "US", "exam": CART}).json()
    return r["student_id"], {"Authorization": "Bearer " + r["token"]}


def item_id(client, i=0):
    return sorted(client.app.state.cartridges[CART].questions)[i]


def report(client, h, iid, reason="wrong_answer", note=None, cartridge=CART):
    return client.post("/v1/items/report", headers=h,
                       json={"cartridge": cartridge, "item_id": iid, "reason": reason, "note": note})


def reports_of(client):
    return client.app.state.student_db


def admin(monkeypatch, client=None):
    monkeypatch.setenv("PREPZY_ADMIN_TOKEN", TOKEN)
    return {"X-Admin-Token": TOKEN}


def test_report_happy_path_and_reasons_list(world):
    client, db = world
    sid, h = student(client)
    reasons = client.get("/v1/items/report/reasons").json()["reasons"]
    assert [r["id"] for r in reasons] == list(R.REASONS)
    iid = item_id(client)
    r = report(client, h, iid, "wrong_answer", "I think B is right")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and body["status"] == "received" and "review" in body["message"]
    row = db.one("SELECT * FROM item_reports WHERE student=?", (sid,))
    assert row["item_id"] == iid and row["status"] == "open" and row["note"] == "I think B is right"
    assert client.post("/v1/items/report", json={"cartridge": CART, "item_id": iid,
                                                  "reason": "other"}).status_code == 401


def test_unknown_item_reason_cartridge_and_long_note_refused(world):
    client, db = world
    _, h = student(client)
    iid = item_id(client)
    assert report(client, h, "no-such-item").status_code == 404
    assert report(client, h, iid, cartridge="no_such_exam").status_code == 404
    assert report(client, h, iid, reason="rude").status_code == 422
    assert report(client, h, iid, note="x" * 501).status_code == 422
    assert db.one("SELECT COUNT(*) n FROM item_reports")["n"] == 0


def test_repeat_by_same_student_updates_and_never_counts_twice(world):
    client, db = world
    sid, h = student(client)
    iid = item_id(client)
    for _ in range(5):
        assert report(client, h, iid, "wrong_answer").status_code == 200
    assert report(client, h, iid, "unclear_question", "changed my mind").status_code == 200
    rows = db.all("SELECT * FROM item_reports WHERE student=?", (sid,))
    assert len(rows) == 1 and rows[0]["reason"] == "unclear_question" and rows[0]["note"] == "changed my mind"
    assert R.pulled_set(db, CART) == set()


def test_three_distinct_students_auto_pull_and_practice_stops_serving_it(world):
    client, db = world
    cart = client.app.state.cartridges[CART]
    iid = item_id(client)
    for _ in range(2):
        report(client, student(client)[1], iid, "more_than_one_answer")
    assert R.pulled_set(db, CART) == set()
    report(client, student(client)[1], iid, "explanation_wrong")
    assert R.pulled_set(db, CART) == {iid}
    audit = db.all("SELECT * FROM item_audit WHERE item_id=?", (iid,))
    assert [(a["action"], a["actor"]) for a in audit] == [("auto_pulled", "system")]
    assert "3" in audit[0]["detail"]
    # practice: every adaptive pick, with the pool narrowed to the item's own skill, avoids it
    sid, h = student(client)
    skill = cart.questions[iid].skill
    for _ in range(40):
        s = client.post("/v1/practice/sessions", headers=h,
                        json={"cartridge": CART, "mode": "skill", "skill": skill, "length": 5}).json()
        got = client.get(f"/v1/practice/sessions/{s['session_id']}/next", headers=h).json()["item"]
        assert got["id"] != iid
    # the shared predicate is also honoured by the section planner and the mock pool
    from prepzy_check.practice import Practice
    from prepzy_check.mocks import Mocks
    p = Practice(db, client.app.state.cartridges)
    assert iid not in p._section_items(cart, sid, 30, __import__("random").Random(1))
    m = Mocks(db, client.app.state.cartridges, p)
    assert iid not in {q.id for q in m._pool(cart, sid)}


def test_pulled_item_not_served_when_it_is_the_only_one_left_in_adaptive_pool(world):
    client, db = world
    cart = client.app.state.cartridges[CART]
    iid = item_id(client)
    with db.tx() as c:
        c.execute("INSERT INTO item_status(cartridge,item_id,state,reason) VALUES (?,?, 'pulled','t')", (CART, iid))
    from prepzy_check.practice import Practice
    import random
    p = Practice(db, client.app.state.cartridges)
    for seed in range(60):
        q = p._adaptive_pick(cart, "s_x", "sess", None, random.Random(seed))
        assert q.id != iid


def test_non_accuracy_reasons_do_not_auto_pull(world):
    client, db = world
    iid = item_id(client, 1)
    for reason in ("typo_or_display", "other", "typo_or_display", "other", "typo_or_display"):
        assert report(client, student(client)[1], iid, reason, "see above").status_code == 200
    assert R.pulled_set(db, CART) == set()
    # two accuracy + many non-accuracy still below the threshold
    for _ in range(2):
        report(client, student(client)[1], iid, "wrong_answer")
    assert R.pulled_set(db, CART) == set()


def test_threshold_env_override(world, monkeypatch):
    client, db = world
    monkeypatch.setenv("PREPZY_REPORT_PULL_THRESHOLD", "1")
    iid = item_id(client, 2)
    report(client, student(client)[1], iid, "wrong_answer")
    assert R.pulled_set(db, CART) == {iid}


def _pull(client, iid):
    for _ in range(3):
        report(client, student(client)[1], iid, "wrong_answer", "secret-note-text")


def test_resolve_fixed_rejected_confirmed(world, monkeypatch):
    client, db = world
    ah = admin(monkeypatch)
    a, b = item_id(client, 3), item_id(client, 4)
    _pull(client, a)
    _pull(client, b)
    q = client.get("/v1/admin/reports", headers=ah).json()["items"]
    assert {i["item_id"] for i in q} >= {a, b}
    entry = next(i for i in q if i["item_id"] == a)
    assert entry["distinct_reporters"] == 3 and entry["reasons"] == {"wrong_answer": 3}
    assert entry["state"] == "pulled" and entry["first_reported"] and entry["last_reported"]
    assert [n["note"] for n in entry["notes"]] == ["secret-note-text"] * 3
    assert "student" not in json.dumps(q) and "s_" not in json.dumps(q)

    def resolve(iid, decision, **kw):
        return client.post("/v1/admin/reports/resolve", headers=ah, json={
            "cartridge": CART, "item_id": iid, "decision": decision, "actor": "maya", "detail": "checked key", **kw})

    r = resolve(a, "confirmed_error")
    assert r.status_code == 200 and r.json()["state"] == "pulled" and r.json()["reports_closed"] == 0
    assert R.pulled_set(db, CART) == {a, b}
    r = resolve(a, "fixed")
    assert r.json()["state"] == "fixed" and r.json()["reports_closed"] == 3
    r = resolve(b, "rejected")
    assert r.json()["state"] == "rejected" and R.pulled_set(db, CART) == set()
    assert db.one("SELECT COUNT(*) n FROM item_reports WHERE status='open'")["n"] == 0
    assert {x["resolution"] for x in db.all("SELECT resolution FROM item_reports")} == {"fixed", "rejected"}
    assert client.get("/v1/admin/reports", headers=ah).json()["items"] == []
    closed = client.get("/v1/admin/reports", params={"status": "closed"}, headers=ah).json()["items"]
    assert {i["item_id"] for i in closed} == {a, b}
    trail = client.get("/v1/admin/reports/audit", params={"cartridge": CART, "item_id": a}, headers=ah).json()["audit"]
    assert [t["action"] for t in trail] == ["auto_pulled", "confirmed_error", "fixed"]
    assert resolve(a, "bogus").status_code == 422
    assert resolve("nope", "fixed").status_code == 404
    assert client.post("/v1/admin/reports/resolve", headers=ah, json={
        "cartridge": CART, "item_id": a, "decision": "fixed", "actor": "s_0123456789abcdef"}).status_code == 422


def test_audit_trail_has_no_student_ids_or_note_text(world, monkeypatch):
    client, db = world
    ah = admin(monkeypatch)
    iid = item_id(client, 5)
    sids = []
    for _ in range(3):
        sid, h = student(client)
        sids.append(sid)
        report(client, h, iid, "wrong_answer", "secret-note-text")
    client.post("/v1/admin/reports/resolve", headers=ah, json={
        "cartridge": CART, "item_id": iid, "decision": "fixed", "actor": "maya", "detail": "key corrected"})
    cols = {r["name"] for r in db.all("PRAGMA table_info(item_audit)")} | \
           {r["name"] for r in db.all("PRAGMA table_info(item_status)")}
    assert "student" not in cols
    dump = json.dumps([dict(r) for r in db.all("SELECT * FROM item_audit")] +
                      [dict(r) for r in db.all("SELECT * FROM item_status")])
    for sid in sids:
        assert sid not in dump
    assert "secret-note-text" not in dump
    assert {r["actor"] for r in db.all("SELECT actor FROM item_audit")} == {"system", "maya"}


def test_erasure_removes_reports_but_keeps_status_and_audit_and_export_includes_reports(world):
    client, db = world
    iid = item_id(client, 6)
    sid, h = student(client)
    report(client, h, iid, "wrong_answer", "my note")
    for _ in range(2):
        report(client, student(client)[1], iid, "wrong_answer")
    exp = client.get("/v1/me/export", headers=h).json()
    assert exp["tables"]["item_reports"][0]["note"] == "my note"
    assert exp["tables"]["item_reports"][0]["item_id"] == iid
    r = client.post("/v1/me/erase", json={"password": "longpass1", "confirm": CONFIRM}, headers=h)
    assert r.status_code == 200 and r.json()["rows_deleted"]["item_reports"] == 1
    assert db.one("SELECT COUNT(*) n FROM item_reports WHERE student=?", (sid,))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM item_reports WHERE item_id=?", (iid,))["n"] == 2
    assert R.pulled_set(db, CART) == {iid}
    assert db.one("SELECT COUNT(*) n FROM item_audit WHERE item_id=?", (iid,))["n"] == 1


def test_reporting_is_refused_while_a_timed_section_runs_but_allowed_afterwards(world):
    client, db = world
    sid, h = student(client)
    iid = item_id(client)
    assert client.post("/v1/mocks", params={"cartridge": CART}, headers=h).status_code == 200
    r = report(client, h, iid)
    assert r.status_code == 409 and "timed section" in r.json()["detail"]
    assert db.one("SELECT COUNT(*) n FROM item_reports")["n"] == 0
    # once the section clock has run out the student may report (mock review)
    row = db.one("SELECT id, state FROM mocks WHERE student=?", (sid,))
    st = json.loads(row["state"])
    st["sections"][st["current"]]["started"] = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
    with db.tx() as c:
        c.execute("UPDATE mocks SET state=? WHERE id=?", (json.dumps(st), row["id"]))
    assert report(client, h, iid).status_code == 200


def test_reporting_is_allowed_during_practice(world):
    client, _ = world
    _, h = student(client)
    s = client.post("/v1/practice/sessions", json={"cartridge": CART, "length": 5}, headers=h).json()
    item = client.get(f"/v1/practice/sessions/{s['session_id']}/next", headers=h).json()["item"]
    assert report(client, h, item["id"], "unclear_question").status_code == 200


def test_admin_routes_404_without_env_and_401_with_wrong_token(world, monkeypatch):
    client, _ = world
    calls = lambda hd: [  # noqa: E731
        client.get("/v1/admin/reports", headers=hd),
        client.post("/v1/admin/reports/resolve", headers=hd, json={
            "cartridge": CART, "item_id": "x", "decision": "fixed"}),
        client.get("/v1/admin/reports/audit", params={"cartridge": CART, "item_id": "x"}, headers=hd)]
    assert [r.status_code for r in calls({"X-Admin-Token": TOKEN})] == [404, 404, 404]
    monkeypatch.setenv("PREPZY_ADMIN_TOKEN", TOKEN)
    assert [r.status_code for r in calls({})] == [401, 401, 401]
    assert [r.status_code for r in calls({"X-Admin-Token": "wrong"})] == [401, 401, 401]
    assert [r.status_code for r in calls({"X-Admin-Token": TOKEN})] == [200, 404, 200]
    # a student bearer token is not an admin credential
    _, h = student(client)
    assert client.get("/v1/admin/reports", headers=h).status_code == 401


def test_rate_limit_twenty_new_reports_a_day(world):
    client, db = world
    sid, h = student(client)
    ids = sorted(client.app.state.cartridges[CART].questions)[:21]
    for iid in ids[:20]:
        assert report(client, h, iid, "typo_or_display").status_code == 200
    r = report(client, h, ids[20], "typo_or_display")
    assert r.status_code == 429 and "20" in r.json()["detail"]
    assert report(client, h, ids[0], "other").status_code == 200       # updating an existing one is fine
    assert db.one("SELECT COUNT(*) n FROM item_reports WHERE student=?", (sid,))["n"] == 20


def test_retention_deletes_closed_reports_180_days_after_resolution_and_keeps_open(world):
    client, db = world
    old = (datetime.now(timezone.utc) - timedelta(days=200)).strftime("%Y-%m-%d %H:%M:%S")
    recent = (datetime.now(timezone.utc) - timedelta(days=10)).strftime("%Y-%m-%d %H:%M:%S")
    with db.tx() as c:
        for i, (status, resolved) in enumerate([("closed", old), ("closed", recent), ("open", None)]):
            c.execute("INSERT INTO item_reports(student, cartridge, item_id, reason, status, created, resolved_at) "
                      "VALUES (?,?,?,?,?,?,?)", (f"s_{i}", CART, f"i{i}", "other", status, old, resolved))
    out = retention.purge_expired(db)
    assert out["item_reports"] == 1
    assert {r["student"] for r in db.all("SELECT student FROM item_reports")} == {"s_1", "s_2"}
    assert "item_reports" in retention.POLICY


def test_mistake_twins_and_learning_skip_pulled_items(world):
    client, db = world
    from prepzy_check.practice import Practice
    cart = client.app.state.cartridges[CART]
    p = Practice(db, client.app.state.cartridges)
    sid, h = student(client)
    # a wrong answer in practice creates a mistake whose twin we then pull
    s = client.post("/v1/practice/sessions", json={"cartridge": CART, "length": 5}, headers=h).json()
    item = client.get(f"/v1/practice/sessions/{s['session_id']}/next", headers=h).json()["item"]
    client.post(f"/v1/practice/sessions/{s['session_id']}/answer", headers=h,
                json={"item_id": item["id"], "response": "zzz", "seconds": 3})
    twins = p._mistake_twins(cart, sid, 5)
    if twins:
        with db.tx() as c:
            c.execute("INSERT INTO item_status(cartridge,item_id,state,reason) VALUES (?,?, 'pulled','t')",
                      (CART, twins[0]))
        assert twins[0] not in p._mistake_twins(cart, sid, 5)
        with pytest.raises(ValueError):
            p.start(sid, CART, "targeted", item_id=twins[0])
