"""Release checklist B4: the daily "reviews due" email (review_reminders.py, migration 0036)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from prepzy_check import erasure, retention
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.learning import Learning
from prepzy_check.notifications import Mailer, Notifications
from prepzy_check.review_reminders import KIND, ReviewReminders, adult
from prepzy_check.skill_profile import ProfileStore

NOW = datetime(2026, 12, 1, 2, 30, tzinfo=timezone.utc)
URL = "https://app.example"
SECRET = b"s" * 32


@pytest.fixture()
def W():
    store = Store(":memory:")
    Learning(store, {})                       # the ledger tables
    notes = Notifications(store)
    rr = ReviewReminders(store, SECRET)
    mailer = Mailer(env={})                   # dev outbox, no SMTP
    return store, notes, rr, mailer


def _account(store, sid, birth_year=1990, verified=True, name="Asha Rao"):
    with store.tx() as c:
        c.execute("INSERT INTO accounts(id, email, pw_hash, name, birth_year, email_verified_at) VALUES (?,?,?,?,?,?)",
                  (sid, f"{sid}@x.co", "h", name, birth_year, "2026-11-01" if verified else None))


def _mistake(store, sid, mid, state, review_due=None, evidence="confirmed", mastered_at=None):
    with store.tx() as c:
        c.execute("INSERT INTO mistakes(id, student, cartridge, skill, misconception, evidence, state, review_due, "
                  "first_seen, last_seen, mastered_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (mid, sid, "sat_math", "sk", mid, evidence, state, review_due, "2026-11-20", "2026-11-20",
                   mastered_at))


def _run(W, now=NOW):
    store, notes, rr, mailer = W
    return rr.send_due(mailer, notes, URL, now)


def test_due_review_sends_one_short_email_with_link_and_stop(W):
    store, notes, rr, mailer = W
    _account(store, "s1")
    _mistake(store, "s1", "m1", "review_due", (NOW - timedelta(hours=1)).isoformat())
    _mistake(store, "s1", "m2", "provisionally_mastered")                       # transfer check: due now
    _mistake(store, "s1", "m3", "review_due", (NOW + timedelta(days=2)).isoformat())   # not yet
    _mistake(store, "s1", "m4", "practising")                                   # not a review
    _mistake(store, "s1", "m5", "review_due", (NOW - timedelta(days=1)).isoformat(), evidence="unclassified")
    assert rr.due("s1", NOW)["total"] == 2
    assert _run(W) == {"sent": 1, "skipped": 0}
    m = mailer.last(kind=KIND)
    assert m["to"] == "s1@x.co" and m["subject"] == "You have 2 reviews due (about 4 minutes)"
    assert f"{URL}/#home" in m["body"] and "Hi Asha," in m["body"]
    tok = re.search(r"/v1/reminders/review/unsubscribe\?token=(\S+)", m["body"]).group(1)
    assert rr.unsubscribe(tok) and rr.pref("s1")["review_reminder_email"] is False
    assert "Settings" in m["body"]
    low = m["body"].lower() + m["subject"].lower()
    for promise in ("score", "points", "guarantee", "improve", "boost"):
        assert promise not in low, promise


def test_nothing_due_sends_nothing(W):
    store, *_ = W
    _account(store, "s1")
    _mistake(store, "s1", "m1", "review_due", (NOW + timedelta(hours=3)).isoformat())
    _mistake(store, "s1", "m2", "mastered", mastered_at=(NOW - timedelta(days=2)).isoformat())   # retention at 7 days
    assert _run(W) == {"sent": 0, "skipped": 1}
    assert W[3].last(kind=KIND) is None


def test_retention_check_counts_when_its_day_has_passed(W):
    store, *_ = W
    _account(store, "s1")
    _mistake(store, "s1", "m1", "mastered", mastered_at=(NOW - timedelta(days=8)).isoformat())
    assert _run(W)["sent"] == 1
    assert W[3].last(kind=KIND)["subject"] == "You have 1 review due (about 2 minutes)"


def test_one_per_day_and_idempotent_rerun_then_again_tomorrow(W):
    store, notes, rr, mailer = W
    _account(store, "s1")
    _mistake(store, "s1", "m1", "review_due", (NOW - timedelta(days=1)).isoformat())
    assert _run(W)["sent"] == 1
    assert _run(W)["sent"] == 0                                     # same job run twice
    assert _run(W, NOW + timedelta(hours=20))["sent"] == 0          # later the same UTC day
    assert len([m for m in mailer.outbox if m["kind"] == KIND]) == 1
    assert rr.pref("s1")["last_sent_day"] == "2026-12-01"
    assert _run(W, NOW + timedelta(days=1))["sent"] == 1            # next day, still due


def test_failed_send_gives_the_day_back(W):
    store, notes, rr, _ = W
    _account(store, "s1")
    _mistake(store, "s1", "m1", "review_due", (NOW - timedelta(days=1)).isoformat())

    class Down:
        def send(self, *a, **k):
            return False
    assert rr.send_due(Down(), notes, URL, NOW) == {"sent": 0, "skipped": 1}
    assert rr.pref("s1")["last_sent_day"] is None
    assert _run(W)["sent"] == 1


def test_opt_out_unverified_reminders_off_and_snooze_are_respected(W):
    store, notes, rr, mailer = W
    past = (NOW - timedelta(days=1)).isoformat()
    for sid in ("out", "unverified", "notesoff", "snoozed"):
        _account(store, sid, verified=sid != "unverified")
        _mistake(store, sid, "m-" + sid, "review_due", past)
    rr.set_pref("out", False)
    notes.set_prefs("notesoff", reminders=False)
    notes.set_prefs("snoozed", snooze_until=(NOW + timedelta(days=2)).isoformat())
    assert _run(W) == {"sent": 0, "skipped": 3}                    # the unverified account is never a candidate
    rr.set_pref("out", True)
    assert _run(W)["sent"] == 1 and mailer.last(kind=KIND)["to"] == "out@x.co"


def test_minor_and_unknown_age_default_off_until_they_choose(W):
    store, notes, rr, mailer = W
    past = (NOW - timedelta(days=1)).isoformat()
    _account(store, "minor", birth_year=2010)
    _account(store, "edge", birth_year=2008)        # 17 or 18: the wider AI/marketing band treats as a minor
    _account(store, "unknown", birth_year=None)
    for sid in ("minor", "edge", "unknown"):
        _mistake(store, sid, "m-" + sid, "review_due", past)
        assert rr.pref(sid)["review_reminder_email"] is False and rr.pref(sid)["default"] is False
    assert not adult(2007, 2026) and adult(2006, 2026) and not adult(None)
    assert _run(W) == {"sent": 0, "skipped": 3}
    rr.set_pref("minor", True)                       # the student's own choice
    assert _run(W)["sent"] == 1 and mailer.last(kind=KIND)["to"] == "minor@x.co"


def test_erased_account_is_never_emailed_and_erasure_removes_the_row(W, tmp_path):
    store, notes, rr, mailer = W
    _account(store, "s1")
    _mistake(store, "s1", "m1", "review_due", (NOW - timedelta(days=1)).isoformat())
    rr.set_pref("s1", True)
    erasure.erase_student(store, ProfileStore(tmp_path, b"0123456789abcdef-secret"), "s1", SECRET)
    assert store.one("SELECT COUNT(*) n FROM review_reminders")["n"] == 0
    assert _run(W) == {"sent": 0, "skipped": 0}
    assert erasure.COVERAGE["review_reminders"] == erasure.DELETE and "review_reminders" in retention.POLICY


def test_tokens_are_signed():
    rr = ReviewReminders(Store(":memory:"), SECRET)
    tok = rr.unsubscribe_token("s1")
    assert not rr.unsubscribe(tok[:-1] + ("0" if tok[-1] != "0" else "1"))
    assert not rr.unsubscribe("rr1.s2." + tok.split(".")[2])
    assert not ReviewReminders(Store(":memory:"), b"").unsubscribe(tok)


def test_api_preference_unsubscribe_page_and_erasure(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    db = Store(":memory:")
    client = TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"), serve_web=False, db=db))
    r = client.post("/v1/auth/signup", json={"email": "a@example.test", "password": "longpass1",
                                             "country": "US", "exam": "sat_math"}).json()
    sid, h = r["student_id"], {"Authorization": "Bearer " + r["token"]}
    got = client.get("/v1/me/review-reminders", headers=h).json()
    assert got["review_reminder_email"] is False and got["default"] is False        # no birth year: off
    with db.tx() as c:
        c.execute("UPDATE accounts SET birth_year=1990 WHERE id=?", (sid,))
    assert client.get("/v1/me/review-reminders", headers=h).json()["review_reminder_email"] is True
    assert client.put("/v1/me/review-reminders", json={"review_reminder_email": False},
                      headers=h).json()["review_reminder_email"] is False
    assert client.put("/v1/me/review-reminders", json={"review_reminder_email": True},
                      headers=h).json()["review_reminder_email"] is True
    assert client.get("/v1/me/review-reminders").status_code == 401
    tok = ReviewReminders(db, b"x" * 32).unsubscribe_token(sid)          # the app's secret, so the app's token
    page = client.get("/v1/reminders/review/unsubscribe", params={"token": tok})
    assert page.status_code == 200 and "<form method=post>" in page.text   # a GET never changes anything
    assert client.get("/v1/me/review-reminders", headers=h).json()["review_reminder_email"] is True
    done = client.post("/v1/reminders/review/unsubscribe", data={"token": tok})
    assert done.status_code == 200 and "are off" in done.text
    assert client.get("/v1/me/review-reminders", headers=h).json()["review_reminder_email"] is False
    assert client.post("/v1/reminders/review/unsubscribe", json={"token": tok[:-2] + "zz"}).status_code == 410
    assert client.post("/v1/me/erase", headers=h, json={"password": "longpass1",
                                                        "confirm": "ERASE MY DATA"}).status_code == 200
    assert db.one("SELECT COUNT(*) n FROM review_reminders")["n"] == 0
