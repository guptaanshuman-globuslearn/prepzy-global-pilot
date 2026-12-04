"""1 Dec 2026 (owner request): "Request a demo" on the home page (demo_requests.py, migration 0038). Public route with
validation, a honeypot and per-network and per-email limits; the owner is emailed; staff list it in the CMS (support.lookup,
audited); retention and erasure by email and with an erased account."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from cms_helpers import make_staff
from prepzy_check import demo_requests as DR, erasure, retention
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.migrate import apply
from prepzy_check.skill_profile import ProfileStore

OK = {"name": "Asha Rao", "email": "Asha@Example.test", "exam": "gre_quant", "role": "parent",
      "message": "Two children, both GRE.", "consent": True}


class FakeMailer:
    def __init__(self):
        self.sent = []

    def public_url(self):
        return "https://prepzy.test"

    def send(self, to, subject, body, kind="account"):
        self.sent.append({"to": to, "subject": subject, "body": body, "kind": kind})
        return True


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.t


def _demo(env=None):
    store = Store(":memory:")
    apply(store)
    mail, clock = FakeMailer(), Clock()
    env = {"PREPZY_DEMO_REQUEST_EMAIL": "owner@prepzy.test"} if env is None else env
    return DR.DemoRequests(store, mailer=mail, env=env, salt="t", clock=clock), store, mail, clock


def test_a_valid_request_is_stored_and_the_owner_is_emailed():
    d, store, mail, _ = _demo()
    out = d.submit(dict(OK, name="  Asha <b>Rao</b> "), "1.1.1.1")
    assert out["ok"] and out["id"].startswith("dr_")
    row = dict(store.one("SELECT * FROM demo_requests"))
    assert row["email"] == "asha@example.test" and row["name"] == "Asha Rao" and row["status"] == "new"
    assert row["ip_key"] != "1.1.1.1" and "1.1.1.1" not in str(row)                # a keyed hash, never the address
    [m] = mail.sent
    assert m["to"] == "owner@prepzy.test" and m["kind"] == "demo_request" and "GRE Quant" in m["subject"]
    assert "asha@example.test" in m["body"] and "Two children" in m["body"] and "/cms#/demos" in m["body"]


def test_the_owner_address_falls_back_to_the_alert_email_and_storing_never_needs_mail():
    d, _, mail, _ = _demo({"PREPZY_ALERT_EMAIL": "ops@prepzy.test"})
    d.submit(OK, "1.1.1.1")
    assert mail.sent[0]["to"] == "ops@prepzy.test"
    d, store, mail, _ = _demo({})
    assert d.submit(OK, "1.1.1.1")["ok"] and mail.sent == [] and store.one("SELECT COUNT(*) n FROM demo_requests")["n"] == 1


@pytest.mark.parametrize("change, why", [
    ({"name": ""}, "Name is required"), ({"name": "x" * 101}, "at most 100"),
    ({"email": "not-an-email"}, "valid email"), ({"exam": "act"}, "SAT Math"), ({"role": "teacher"}, "student, parent"),
    ({"message": "m" * 501}, "at most 500"), ({"consent": False}, "tick the box"), ({"consent": None}, "tick the box")])
def test_bad_fields_are_refused_and_nothing_is_stored_or_sent(change, why):
    d, store, mail, _ = _demo()
    with pytest.raises(DR.DemoRequestError) as e:
        d.submit({**OK, **change}, "1.1.1.1")
    assert why in str(e.value) and e.value.status == 422
    assert store.one("SELECT COUNT(*) n FROM demo_requests")["n"] == 0 and mail.sent == []


def test_a_500_character_message_and_no_message_are_both_fine():
    d, store, _, _ = _demo()
    d.submit({**OK, "message": "m" * 500}, "1.1.1.1")
    d.submit({**OK, "email": "b@example.test", "message": ""}, "2.2.2.2")
    assert [r["message"] for r in store.all("SELECT message FROM demo_requests ORDER BY email")] == ["m" * 500, None]


def test_the_honeypot_is_thanked_and_ignored():
    d, store, mail, _ = _demo()
    assert d.submit({**OK, "website": "http://spam.example"}, "1.1.1.1")["ok"]
    assert store.one("SELECT COUNT(*) n FROM demo_requests")["n"] == 0 and mail.sent == []


def test_rate_limits_per_network_and_per_email():
    d, store, mail, clock = _demo()
    for i in range(DR.PER_IP_PER_HOUR):
        d.submit({**OK, "email": f"p{i}@example.test"}, "1.1.1.1")
    with pytest.raises(DR.DemoRequestError) as e:
        d.submit({**OK, "email": "late@example.test"}, "1.1.1.1")
    assert e.value.status == 429 and e.value.code == "rate_limited"
    assert d.submit({**OK, "email": "other@example.test"}, "9.9.9.9")["ok"]       # another network is not affected
    clock.t += timedelta(minutes=61)                                               # the hourly window has passed
    assert d.submit({**OK, "email": "late@example.test"}, "1.1.1.1")["ok"]
    # per email, whatever the network
    for ip in ("3.3.3.1", "3.3.3.2"):
        d.submit({**OK, "email": "same@example.test"}, ip)
    with pytest.raises(DR.DemoRequestError) as e:
        d.submit({**OK, "email": "SAME@example.test"}, "3.3.3.3")
    assert e.value.status == 429
    # per network per day
    clock.t += timedelta(days=2)
    for h in range(4):
        for i in range(DR.PER_IP_PER_HOUR):
            if h * DR.PER_IP_PER_HOUR + i < DR.PER_IP_PER_DAY:
                d.submit({**OK, "email": f"d{h}{i}@example.test"}, "4.4.4.4")
        clock.t += timedelta(minutes=61)
    with pytest.raises(DR.DemoRequestError):
        d.submit({**OK, "email": "eleventh@example.test"}, "4.4.4.4")
    assert len(mail.sent) == store.one("SELECT COUNT(*) n FROM demo_requests")["n"]   # one email per stored request


def test_retention_deletes_old_requests_and_erase_email_deletes_by_address():
    d, store, _, _ = _demo()
    d.submit(OK, "1.1.1.1")
    d.submit({**OK, "email": "keep@example.test"}, "2.2.2.2")
    old = (datetime.now(timezone.utc) - timedelta(days=retention.DEMO_REQUEST_DAYS + 1)).strftime("%Y-%m-%d %H:%M:%S")
    with store.tx() as c:
        c.execute("UPDATE demo_requests SET created=? WHERE email='keep@example.test'", (old,))
    out = retention.purge_expired(store)
    assert out["demo_requests"] == 1 and "demo_requests" in retention.POLICY
    assert d.erase_email(" ASHA@example.test ") == 1 and store.one("SELECT COUNT(*) n FROM demo_requests")["n"] == 0
    assert "demo_requests" in erasure.NOT_STUDENT_DATA


def _app(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "q" * 32)
    monkeypatch.setenv("PREPZY_DEMO_REQUEST_EMAIL", "owner@prepzy.test")
    return TestClient(create_app(store=ProfileStore(tmp_path / "p", b"0123456789abcdef-secret"), serve_web=False,
                                 db=Store(":memory:")))


def test_the_route_takes_json_and_a_plain_form_post_and_refuses_bad_input(tmp_path, monkeypatch):
    c = _app(tmp_path, monkeypatch)
    r = c.post("/v1/demo-requests", json=OK)
    assert r.status_code == 200 and r.json() == {"ok": True, "message": DR.THANKS} and "Authorization" not in r.request.headers
    mail = c.app.state.mailer.last(kind="demo_request")
    assert mail and mail["to"] == "owner@prepzy.test"
    bad = c.post("/v1/demo-requests", json={**OK, "exam": "lsat"})
    assert bad.status_code == 422 and bad.json()["code"] == "invalid_input"
    # without JavaScript: a urlencoded post gets a short HTML page back
    form = {"name": "Ravi", "email": "ravi@example.test", "exam": "sat_math", "role": "student", "message": "", "consent": "true",
            "website": ""}
    page = c.post("/v1/demo-requests", data=form)
    assert page.status_code == 200 and "text/html" in page.headers["content-type"] and "Request sent" in page.text
    assert "<script" not in page.text
    hp = c.post("/v1/demo-requests", json={**OK, "email": "bot@example.test", "website": "x"})
    assert hp.status_code == 200 and hp.json()["ok"]
    db = c.app.state.student_db
    assert db.one("SELECT COUNT(*) n FROM demo_requests")["n"] == 2                 # the bot stored nothing
    # the third request in an hour from this client is the limit; the fourth is refused
    c.post("/v1/demo-requests", json={**OK, "email": "third@example.test"})
    limited = c.post("/v1/demo-requests", json={**OK, "email": "fourth@example.test"})
    assert limited.status_code == 429 and limited.json()["code"] == "rate_limited" and limited.headers["Retry-After"]
    nojs = c.post("/v1/demo-requests", data={**form, "email": "fifth@example.test"})
    assert nojs.status_code == 429 and "not sent" in nojs.text


def test_cms_lists_marks_contacted_and_erases_for_owner_and_support_only_and_audits(tmp_path, monkeypatch):
    c = _app(tmp_path, monkeypatch)
    c.post("/v1/demo-requests", json=OK)
    _, owner = make_staff(c, "owner", ["sat_math"])
    _, support = make_staff(c, "support", ["*"])
    _, writer = make_staff(c, "writer", ["sat_math"])
    assert c.get("/v1/cms/demo-requests", headers=writer).status_code == 403
    assert c.get("/v1/cms/demo-requests").status_code == 401
    got = c.get("/v1/cms/demo-requests", headers=support)
    assert got.status_code == 200, got.text
    [row] = got.json()["requests"]
    assert row["email"] == "asha@example.test" and row["status"] == "new" and "ip_key" not in row
    assert c.post(f"/v1/cms/demo-requests/{row['id']}/contacted", headers=writer).status_code == 403
    done = c.post(f"/v1/cms/demo-requests/{row['id']}/contacted", headers=owner)
    assert done.status_code == 200 and done.json()["changed"] is True
    assert c.get("/v1/cms/demo-requests", headers=owner, params={"status": "new"}).json()["requests"] == []
    assert c.post("/v1/cms/demo-requests/dr_nope/contacted", headers=owner).status_code == 404
    gone = c.post("/v1/cms/demo-requests/erase", headers=support, json={"email": "Asha@example.test"})
    assert gone.json() == {"deleted": 1}
    db = c.app.state.student_db
    actions = [r["action"] for r in db.all("SELECT action FROM cms_audit WHERE action LIKE 'demo_request%'")]
    assert actions.count("demo_requests_viewed") == 2 and "demo_request_contacted" in actions and "demo_requests_erased" in actions
    assert "asha@example.test" not in str([dict(r) for r in db.all("SELECT detail FROM cms_audit")])   # masked in the log


def test_erasing_an_account_deletes_demo_requests_made_with_its_email(tmp_path, monkeypatch):
    c = _app(tmp_path, monkeypatch)
    r = c.post("/v1/auth/signup", json={"email": "asha@example.test", "password": "CorrectHorse9!", "birth_year": 1995})
    sid = r.json()["student_id"]
    c.post("/v1/demo-requests", json=OK)
    c.post("/v1/demo-requests", json={**OK, "email": "someone@example.test"})
    db = c.app.state.student_db
    out = erasure.erase_student(db, None, sid, b"k" * 32)
    assert out["rows_deleted"]["demo_requests"] == 1
    assert [x["email"] for x in db.all("SELECT email FROM demo_requests")] == ["someone@example.test"]


@pytest.mark.parametrize("change,field", [({"name": ""}, "name"), ({"email": "not-an-email"}, "email"), ({"exam": "lsat"}, "exam"),
                                          ({"role": "x"}, "role"), ({"consent": False}, "consent")])
def test_a_refusal_names_the_field_so_the_form_can_mark_it(tmp_path, monkeypatch, change, field):
    """UX audit E9: the home form marks and focuses the field the server could not accept."""
    c = _app(tmp_path, monkeypatch)
    r = c.post("/v1/demo-requests", json={**OK, **change})
    assert r.status_code == 422 and r.json()["field"] == field


def test_marking_contacted_can_be_undone_and_both_are_audited(tmp_path, monkeypatch):
    """UX audit E11: a slip of the hand on "Mark contacted" is put right."""
    c = _app(tmp_path, monkeypatch)
    c.post("/v1/demo-requests", json=OK)
    _, support = make_staff(c, "support", ["*"])
    _, writer = make_staff(c, "writer", ["sat_math"])
    [row] = c.get("/v1/cms/demo-requests", headers=support).json()["requests"]
    c.post(f"/v1/cms/demo-requests/{row['id']}/contacted", headers=support)
    assert c.post(f"/v1/cms/demo-requests/{row['id']}/not-contacted", headers=writer).status_code == 403
    undo = c.post(f"/v1/cms/demo-requests/{row['id']}/not-contacted", headers=support)
    assert undo.status_code == 200 and undo.json()["changed"] is True
    [again] = c.get("/v1/cms/demo-requests", headers=support, params={"status": "new"}).json()["requests"]
    assert again["contacted_at"] is None and again["contacted_by"] is None
    assert c.post("/v1/cms/demo-requests/dr_nope/not-contacted", headers=support).status_code == 404
    details = [r["detail"] for r in c.app.state.student_db.all("SELECT detail FROM cms_audit WHERE action='demo_request_contacted'")]
    assert details == ["marked contacted", "undone: not contacted"]
