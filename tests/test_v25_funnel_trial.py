"""Round 5 (A5, A6): funnel events and ledger-derived outcomes, the demo hand-off, the upgrade decision and prompts."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from prepzy_check import erasure, funnel_events, retention
from prepzy_check.api import create_app
from prepzy_check.billing import FREE_LIMITS
from prepzy_check.db import Store


def _activate_paid(db: Store, student: str):
    until = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    with db.tx() as c:
        c.execute("INSERT INTO subscriptions(student, plan, status, current_period_end) "
                  "VALUES (?,?,?,?)", (student, "pass_month", "active", until))


@pytest.fixture()
def world(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "f" * 32)
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_not_used")
    db = Store(":memory:")
    client = TestClient(create_app(serve_web=False, db=db), raise_server_exceptions=False)
    return client, db, None


def _acct(client, email="a@example.test", **kw):
    kw = {"birth_year": 1990, **kw}
    r = client.post("/v1/auth/signup", json={"email": email, "password": "longpass123", **kw})
    assert r.status_code == 200, r.text
    return r.json()["student_id"], {"Authorization": "Bearer " + r.json()["token"]}


def _ledger(db, sid, kind, correct=1, independent=1, cart="sat_math", at=None, n=[0]):  # noqa: B006 (the shared list is a call counter on purpose)
    n[0] += 1
    with db.tx() as c:
        c.execute("INSERT INTO learning_events(id, student, cartridge, kind, correct, independent, at) VALUES (?,?,?,?,?,?,?)",
                  (f"ev_t{n[0]:04d}", sid, cart, kind, correct, independent,
                   at or datetime.now(timezone.utc).isoformat()))


def _settings(client, **values):
    st = client.app.state.cms_settings
    with client.app.state.student_db.tx() as c:
        c.execute("INSERT INTO cms_meta(key, value) VALUES ('cms_settings', ?) ON CONFLICT(key) DO UPDATE SET "
                  "value=excluded.value", (json.dumps({"values": values}),))
    st._stored(force=True)


# ------------------------------------------------------------------------------------------------ the allow-list
def test_the_ten_events_are_allow_listed_with_no_free_text():
    assert set(funnel_events.EVENTS) == {"demo_start", "demo_complete", "signup", "baseline_done", "first_check",
                                         "first_repair_success", "transfer_success", "day7_return", "upgrade_view",
                                         "paid"}
    for name, spec in funnel_events.EVENTS.items():
        for allowed in spec["props"].values():
            assert isinstance(allowed, tuple) and all(isinstance(v, (str, int)) for v in allowed), name
    v = funnel_events.validate
    with pytest.raises(funnel_events.FunnelError):
        v("page_view", {})
    with pytest.raises(funnel_events.FunnelError):
        v("signup", {"email": "a@b.co"})                          # a property that is not on the list
    with pytest.raises(funnel_events.FunnelError):
        v("demo_complete", {"outcome": "I think it was wrong"})   # free text is refused, not stored
    with pytest.raises(funnel_events.FunnelError):
        v("paid", {}, client=True)                                # server-only event from the client
    with pytest.raises(funnel_events.FunnelError):
        v("demo_start", {}, exam="act_math")                      # an exam that is not open
    with pytest.raises(funnel_events.FunnelError):
        v("demo_start", {}, anon_id="not-hex!")
    assert v("demo_start", {}, exam="sat_math", anon_id="a" * 16, client=True)[1] == "sat_math"


def test_outcomes_are_never_recorded_as_events_and_clients_cannot_send_them(world):
    client, db, _ = world
    sid, h = _acct(client)
    f = client.app.state.funnel
    with pytest.raises(funnel_events.FunnelError):
        f.record(sid, "first_repair_success", {"route": "twin"})
    for ev in ("first_repair_success", "transfer_success", "paid", "signup", "baseline_done"):
        r = client.post("/v1/funnel/event", headers=h, json={"event": ev, "props": {}})
        assert r.status_code == 422, ev
    r = client.post("/v1/funnel/event", headers=h, json={"event": "upgrade_view",
                                                         "props": {"surface": "pricing", "trigger": "manual"}})
    assert r.status_code == 202 and r.json()["recorded"] is True
    again = client.post("/v1/funnel/event", headers=h, json={"event": "upgrade_view",
                                                             "props": {"surface": "pricing", "trigger": "manual"}})
    assert again.json()["recorded"] is False                      # once per day and props: no flood


# ------------------------------------------------------------------------------------------------ consent and privacy
def test_adults_only_and_the_raw_student_id_is_never_stored(world):
    client, db, _ = world
    adult, ha = _acct(client, "adult@example.test")
    minor, hm = _acct(client, "minor@example.test", birth_year=2010, guardian_email="g@example.test")
    unknown, hu = _acct(client, "unknown@example.test", birth_year=None)
    f = client.app.state.funnel
    assert f.record(adult, "baseline_done", {"questions": 5}) is True
    assert f.record(minor, "baseline_done", {"questions": 5}) is False
    assert f.record(unknown, "baseline_done", {"questions": 5}) is False
    # a guardian-approved minor is still not counted (analytics.RECORD_CONSENTED_MINORS is False)
    with db.tx() as c:
        c.execute("UPDATE accounts SET guardian_consent_at='2026-01-01T00:00:00Z' WHERE id=?", (minor,))
    assert f.record(minor, "baseline_done", {"questions": 5}) is False
    rows = db.all("SELECT * FROM funnel_events")
    assert {r["subject"] for r in rows} == {f.key(adult)} and all(adult not in json.dumps(dict(r)) for r in rows)
    assert f.record(adult, "baseline_done", {"questions": 12}) is False        # once per subject
    cols = {r["name"] for r in db.all("PRAGMA table_info(funnel_events)")}
    assert cols == {"id", "subject", "anon_id", "event", "exam", "props", "at"}   # no ip, url, user agent, text


def test_signup_and_paid_hooks_write_funnel_events(world, monkeypatch):
    client, db, _ = world
    sid, h = _acct(client)
    f = client.app.state.funnel
    assert db.one("SELECT 1 FROM funnel_events WHERE subject=? AND event='signup'", (f.key(sid),))
    _activate_paid(db, sid)
    client.app.state.billing.on_paid(sid, "1-month prep pass", "2099-01-01")
    assert db.one("SELECT props FROM funnel_events WHERE subject=? AND event='paid'", (f.key(sid),))["props"] \
        == '{"plan":"pass_month"}'


# ------------------------------------------------------------------------------------------------ the ledger outcomes
def test_outcomes_are_derived_from_the_ledger_not_from_clicks(world):
    client, db, _ = world
    sid, h = _acct(client)
    f = client.app.state.funnel
    assert f.sync(sid) == [] and not f.first_loop_done_ledger(sid)
    _ledger(db, sid, "attempt:remediation:twin", correct=1, independent=0)          # a hinted success is not a repair
    _ledger(db, sid, "attempt:remediation:transfer", correct=1, independent=0)      # an unverified transfer never counts
    _ledger(db, sid, "attempt:remediation:twin", correct=0, independent=1)
    assert f.sync(sid) == [] and f.outcome(sid, "first_repair_success") is None
    _ledger(db, sid, "attempt:remediation:twin", correct=1, independent=1)
    assert "first_repair_success" in f.sync(sid) and f.first_loop_done_ledger(sid)
    row = db.one("SELECT * FROM funnel_outcomes WHERE outcome='first_repair_success'")
    assert row["subject"] == f.key(sid) and row["ledger_event"].startswith("ev_t") and row["exam"] == "sat_math"
    assert f.sync(sid) == []                                                        # idempotent
    _ledger(db, sid, "attempt:remediation:transfer", correct=1, independent=1)
    assert "transfer_success" in f.sync(sid)
    _ledger(db, sid, "attempt:check", correct=0, independent=0)
    assert "first_check" in f.sync(sid)
    # outcomes live in their own table and not among the engagement events
    assert not db.one("SELECT 1 FROM funnel_events WHERE event IN ('first_repair_success','transfer_success')")
    assert db.one("SELECT COUNT(*) n FROM funnel_outcomes")["n"] == 2


def test_a_repaired_line_counts_as_the_first_repair_and_day7_return_comes_from_the_ledger(world):
    client, db, _ = world
    sid, h = _acct(client)
    f = client.app.state.funnel
    _ledger(db, sid, "repair", correct=1, independent=0)
    f.sync(sid)
    assert json.loads(db.one("SELECT props FROM funnel_outcomes")["props"]) == {"route": "repair"}
    created = datetime.now(timezone.utc) - timedelta(days=9)
    with db.tx() as c:
        c.execute("UPDATE accounts SET created=? WHERE id=?", (created.strftime("%Y-%m-%d %H:%M:%S"), sid))
    _ledger(db, sid, "attempt:practice", correct=1, independent=1, at=(created + timedelta(days=8)).isoformat())
    assert "day7_return" in f.sync(sid)


def test_the_admin_funnel_report_suppresses_small_cells_and_needs_the_token(world, monkeypatch):
    client, db, _ = world
    assert client.get("/v1/admin/funnel").status_code == 404
    monkeypatch.setenv("PREPZY_ADMIN_TOKEN", "t" * 24)
    assert client.get("/v1/admin/funnel", headers={"X-Admin-Token": "x"}).status_code == 401
    sid, _h = _acct(client)
    rep = client.get("/v1/admin/funnel", headers={"X-Admin-Token": "t" * 24}).json()
    by = {s["event"]: s for s in rep["steps"]}
    assert by["signup"]["students"] == {"suppressed": True, "n": "<5"}              # one student: suppressed
    assert by["first_repair_success"]["source"].startswith("funnel_outcomes")
    assert "Adult accounts only" in rep["definitions"]["population"]


# ------------------------------------------------------------------------------------------------ the demo hand-off
DEMO = {"sample_id": "sat-001", "exam": "sat_math", "ran_at": "2026-11-17T10:00:00Z", "outcome": "found_error",
        "first_wrong_line": 2, "misconception_id": "alg.sign_error"}


def test_demo_attempt_is_idempotent_flagged_demo_and_never_evidence(world):
    client, db, _ = world
    sid, h = _acct(client)
    r = client.post("/v1/onboarding/demo-attempt", headers=h, json=DEMO)
    assert r.status_code == 200 and r.json() == {
        "recorded": True, "duplicate": False, "source": "demo", "counts_as_evidence": False,
        "note": r.json()["note"]}
    again = client.post("/v1/onboarding/demo-attempt", headers=h, json=DEMO).json()
    assert again["recorded"] is False and again["duplicate"] is True
    row = db.all("SELECT * FROM demo_attempts WHERE student=?", (sid,))
    assert len(row) == 1 and row[0]["source"] == "demo" and row[0]["sample_id"] == "sat-001"
    for table in ("attempts", "learning_events", "mistakes", "sessions"):           # never mastery evidence
        assert db.one(f"SELECT COUNT(*) n FROM {table} WHERE student=?", (sid,))["n"] == 0, table
    f = client.app.state.funnel
    events = {r["event"]: r for r in db.all("SELECT * FROM funnel_events WHERE subject=?", (f.key(sid),))}
    assert {"demo_start", "demo_complete"} <= set(events)
    assert json.loads(events["demo_complete"]["props"]) == {"outcome": "found_error"}
    other_sid, ho = _acct(client, "other@example.test")                             # idempotent per account, not global
    assert client.post("/v1/onboarding/demo-attempt", headers=ho, json=DEMO).json()["recorded"] is True


@pytest.mark.parametrize("patch", [
    {"sample_id": "Bad Id!"}, {"exam": "act_math"}, {"outcome": "wrong"}, {"first_wrong_line": 0},
    {"first_wrong_line": None},                                    # found_error needs a line
    {"outcome": "all_correct"},                                    # a line is given only when an error was found
    {"misconception_id": "free text with spaces and a question?"}, {"ran_at": "tomorrow"},
    {"ran_at": "2099-01-01T00:00:00Z"}])
def test_demo_attempt_refuses_anything_off_the_allow_list(world, patch):
    client, db, _ = world
    sid, h = _acct(client)
    r = client.post("/v1/onboarding/demo-attempt", headers=h, json={**DEMO, **patch})
    assert r.status_code == 422, r.text
    assert db.one("SELECT COUNT(*) n FROM demo_attempts")["n"] == 0


def test_demo_attempt_waits_for_consent_and_does_not_count_minors(world):
    client, db, _ = world
    minor, hm = _acct(client, "minor@example.test", birth_year=2010, guardian_email="g@example.test")
    unknown, hu = _acct(client, "unknown@example.test", birth_year=None)
    for h in (hm, hu):
        r = client.post("/v1/onboarding/demo-attempt", headers=h, json=DEMO)
        assert r.status_code == 403 and r.json()["code"] == "consent_required"
    assert db.one("SELECT COUNT(*) n FROM demo_attempts")["n"] == 0
    with db.tx() as c:
        c.execute("UPDATE accounts SET guardian_consent_at='2026-01-01T00:00:00Z' WHERE id=?", (minor,))
    assert client.post("/v1/onboarding/demo-attempt", headers=hm, json=DEMO).status_code == 200
    assert db.one("SELECT COUNT(*) n FROM funnel_events")["n"] == 0                 # a minor is never counted


def test_demo_attempt_checks_the_built_pack_when_there_is_one(world, tmp_path):
    from prepzy_check import demo_attempt
    p = tmp_path / "pack.json"
    p.write_text(json.dumps({"samples": [{"sample_id": "sat-001"}]}))
    assert demo_attempt.pack_ids(p) == {"sat-001"}
    demo_attempt.validate(DEMO, pack={"sat-001"})
    with pytest.raises(demo_attempt.DemoAttemptError):
        demo_attempt.validate({**DEMO, "sample_id": "sat-999"}, pack={"sat-001"})
    assert demo_attempt.pack_ids(tmp_path / "missing.json") is None


# ------------------------------------------------------------------------------------------------ upgrade decision
def test_the_decision_screen_is_informed_and_never_advertises_flagged_features(world, monkeypatch):
    client, db, _ = world
    monkeypatch.delenv("PREPZY_COMING_SOON", raising=False)         # production default: full mocks are not open
    sid, h = _acct(client, country="IN")
    d = client.get("/v1/upgrade/decision", headers=h).json()
    assert d["pay_once"] is True and d["auto_renew"] is False and d["currency"] == "INR"
    assert [p["price"] for p in d["plans"]] == [69900, 179900]
    advertised = " ".join(x["text"] for x in d["free"] + d["paid"]).lower()
    for banned in ("checker v2", "transcription", "handwrit", "photo", "full-length", "full mock", "mock exam"):
        assert banned not in advertised, banned
    not_yet = {x["key"] for x in d["not_yet"]}
    assert {"handwriting", "checker_v2", "full_mocks"} <= not_yet                   # named plainly as not available yet
    assert f"{FREE_LIMITS['practice']} practice questions a day" in advertised
    assert "never renews by itself" in json.dumps(d["plans"]) and "trial" not in d
    assert not any(x["key"] == "tutor" for x in d["paid"] + d["not_yet"])             # no tutor in the product
    us = _acct(client, "us@example.test", country="US")[1]
    assert client.get("/v1/upgrade/decision", headers=us).json()["currency"] == "USD"


def test_the_plans_route_never_lists_photo_checks_or_full_timed_sections(world):
    client, db, _ = world
    plans = client.get("/v1/plans").json()
    text = " ".join(f for p in plans for f in p["features"]).lower()
    assert "photo" not in text and "full timed" not in text and "more timed sections each day" in text
    assert "tutor" not in text


def test_payment_not_open_for_a_region_is_said_plainly(world, monkeypatch):
    client, db, _ = world
    sid, h = _acct(client, country="IN")                    # Razorpay keys are not set in this world
    d = client.get("/v1/upgrade/decision", headers=h).json()
    assert d["payments_ready"] is False and "not open for your region" in d["note"]
    assert client.post("/v1/upgrade/prompt", headers=h).json() == {"show": False, "reason": "first_loop_not_done"}
    _ledger(db, sid, "attempt:remediation:twin")
    _confirmed_pattern(db, sid)
    assert client.post("/v1/upgrade/prompt", headers=h).json()["reason"] == "region_not_open"


# ------------------------------------------------------------------------------------------------ upgrade prompts
def _confirmed_pattern(db, sid, mid="mk_1", state="practising", due=None, evidence="confirmed"):
    with db.tx() as c:
        c.execute("INSERT INTO mistakes(id, student, cartridge, skill, misconception, evidence, state, review_due, "
                  "first_seen, last_seen) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (mid, sid, "sat_math", "sk", "m." + mid, evidence, state, due, "2026-11-01", "2026-11-02"))


def test_no_prompt_before_the_first_loop_and_only_at_value_moments(world):
    client, db, _ = world
    sid, h = _acct(client)
    _confirmed_pattern(db, sid)
    assert client.post("/v1/upgrade/prompt", headers=h).json()["reason"] == "first_loop_not_done"   # no hard paywall
    _ledger(db, sid, "attempt:remediation:twin")
    got = client.post("/v1/upgrade/prompt", headers=h).json()
    assert got["show"] is True and got["trigger"] == "pattern" and got["dismissible"] is True
    assert "one payment" in got["note"].lower() and "auto" in got["note"].lower()
    assert db.one("SELECT COUNT(*) n FROM funnel_events WHERE event='upgrade_view'")["n"] == 1
    assert client.post("/v1/upgrade/prompt", headers=h).json()["reason"] == "cooldown"            # no nagging


def test_prompt_frequency_limits_are_server_side_and_cms_settings(world):
    client, db, _ = world
    sid, h = _acct(client)
    _ledger(db, sid, "attempt:remediation:twin")
    _confirmed_pattern(db, sid, "mk_1")
    assert client.post("/v1/upgrade/prompt", headers=h).json()["show"] is True
    # the same moment is never shown twice, even after the wait
    _settings(client, **{"upgrade.prompt_min_days": 1})
    with db.tx() as c:
        c.execute("UPDATE upgrade_prompts SET shown_at='2026-01-01 00:00:00'")
    assert client.post("/v1/upgrade/prompt", headers=h).json()["reason"] == "no_value_moment"
    _confirmed_pattern(db, sid, "mk_2", state="review_due", due="2020-01-01T00:00:00+00:00", evidence="suspected")
    got = client.post("/v1/upgrade/prompt", headers=h).json()
    assert got["show"] is True and got["trigger"] == "due_review"
    assert client.post("/v1/upgrade/prompt/dismiss", headers=h).json() == {"dismissed": True}
    with db.tx() as c:                                         # after a dismissal the wait doubles (2 days > 1 day ago)
        c.execute("UPDATE upgrade_prompts SET shown_at=?", ((datetime.now(timezone.utc) - timedelta(days=1, hours=1))
                                                          .strftime("%Y-%m-%d %H:%M:%S"),))
    _confirmed_pattern(db, sid, "mk_3")
    assert client.post("/v1/upgrade/prompt", headers=h).json()["reason"] == "cooldown"
    _settings(client, **{"upgrade.prompt_max_total": 0})
    with db.tx() as c:
        c.execute("UPDATE upgrade_prompts SET shown_at='2026-01-01 00:00:00'")
    assert client.post("/v1/upgrade/prompt", headers=h).json()["reason"] == "lifetime_cap"
    _settings(client, **{"upgrade.prompts_enabled": False})
    assert client.post("/v1/upgrade/prompt", headers=h).json()["reason"] == "prompts_off"


def test_paid_students_and_unconsented_minors_are_never_prompted(world):
    client, db, _ = world
    sid, h = _acct(client)
    _ledger(db, sid, "attempt:remediation:twin")
    _confirmed_pattern(db, sid)
    _activate_paid(db, sid)
    assert client.post("/v1/upgrade/prompt", headers=h).json()["reason"] == "already_paid"
    minor, hm = _acct(client, "m@example.test", birth_year=2010, guardian_email="g@example.test")
    _ledger(db, minor, "attempt:remediation:twin")
    _confirmed_pattern(db, minor, "mk_m")
    assert client.post("/v1/upgrade/prompt", headers=hm).json()["reason"] == "age_or_consent"


# ------------------------------------------------------------------------------------------------ data rights
def test_new_tables_are_covered_by_erasure_export_retention_and_the_migration(world):
    client, db, model = world
    assert erasure.COVERAGE["demo_attempts"] == erasure.DELETE and erasure.COVERAGE["upgrade_prompts"] == erasure.DELETE
    assert {"funnel_events", "funnel_outcomes"} <= set(erasure.PSEUDONYMOUS)
    assert "demo_attempts" in erasure.student_tables(db) and "upgrade_prompts" in erasure.student_tables(db)
    assert {"funnel_events / funnel_outcomes", "upgrade_prompts", "demo_attempts"} <= set(retention.POLICY)
    sid, h = _acct(client)
    other, ho = _acct(client, "other@example.test")
    _ledger(db, sid, "attempt:remediation:twin")
    client.post("/v1/onboarding/demo-attempt", headers=h, json=DEMO)
    _confirmed_pattern(db, sid)
    client.post("/v1/upgrade/prompt", headers=h)
    f = client.app.state.funnel
    f.sync(sid)
    exp = client.get("/v1/me/export", headers=h).json()
    assert exp["tables"]["funnel_events"] and exp["tables"]["funnel_outcomes"] and exp["tables"]["demo_attempts"]
    assert exp["tables"]["upgrade_prompts"] and all("id" not in r for r in exp["tables"]["funnel_events"])
    n_other = db.one("SELECT COUNT(*) n FROM funnel_events WHERE subject=?", (f.key(other),))["n"]
    r = client.post("/v1/me/erase", headers=h, json={"password": "longpass123", "confirm": "ERASE MY DATA"})
    assert r.status_code == 200, r.text
    assert db.one("SELECT COUNT(*) n FROM funnel_events WHERE subject=?", (f.key(sid),))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM funnel_outcomes WHERE subject=?", (f.key(sid),))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM demo_attempts")["n"] == 0 and db.one("SELECT COUNT(*) n FROM upgrade_prompts")["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM funnel_events WHERE subject=?", (f.key(other),))["n"] == n_other


def test_retention_deletes_old_funnel_rows(world):
    client, db, model = world
    old = (datetime.now(timezone.utc) - timedelta(days=retention.FUNNEL_DAYS + 5)).strftime("%Y-%m-%d %H:%M:%S")
    with db.tx() as c:
        c.execute("INSERT INTO funnel_events(subject, event, props, at) VALUES ('a_x','signup','{}',?)", (old,))
        c.execute("INSERT INTO funnel_outcomes(subject, outcome, ledger_event, at) VALUES ('a_x','first_repair_success','e',?)", (old,))
        c.execute("INSERT INTO upgrade_prompts(student, trigger, ref, shown_at) VALUES ('s','pattern','r',?)", (old,))
        c.execute("INSERT INTO demo_attempts(student, sample_id, exam, outcome, created) VALUES ('s','sat-001','sat_math','all_correct',?)", (old,))
    out = retention.purge_expired(db)
    assert out["funnel_events"] == 1 and out["funnel_outcomes"] == 1 and out["upgrade_prompts"] == 1 and out["demo_attempts"] == 1


# ------------------------------------------------------------------------------------------------ CMS: two-person controls
def test_commercial_settings_change_only_through_the_two_person_queue(world):
    from cms_helpers import make_staff
    client, db, _ = world
    _, ha = make_staff(client, "content_lead", ["sat_math"])
    _, hb = make_staff(client, "owner", ["*"])
    view = client.get("/v1/cms/commercial", headers=hb).json()
    keys = {s["key"] for s in view["settings"]}
    assert {"upgrade.prompts_enabled", "upgrade.prompt_min_days"} <= keys and all(s["two_person"] for s in view["settings"])
    assert any(st["event"] == "signup" for st in view["funnel"]["steps"])
    # a direct change is refused for these keys, even for the owner
    r = client.put("/v1/cms/settings", headers=hb, json={"upgrade.prompts_enabled": False})
    assert r.status_code == 422 and "two-person" in r.text
    # a request is validated, then needs a different human
    bad = client.post("/v1/cms/commercial/changes", headers=ha, json={"settings": {"upgrade.prompts_enabled": "yes"}, "reason": "x"})
    assert bad.status_code == 422
    rid = client.post("/v1/cms/commercial/changes", headers=ha,
                      json={"settings": {"upgrade.prompts_enabled": False}, "reason": "evaluation passed"}).json()["id"]
    assert client.app.state.cms_settings.get("upgrade.prompts_enabled") is True
    assert client.post(f"/v1/cms/changes/{rid}/decide", headers=ha, json={"decision": "approve"}).status_code == 403
    d = client.post(f"/v1/cms/changes/{rid}/decide", headers=hb, json={"decision": "approve"})
    assert d.status_code == 200 and d.json()["status"] == "applied", d.text
    client.app.state.cms_settings._stored(force=True)
    assert client.app.state.cms_settings.get("upgrade.prompts_enabled") is False
    actions = [x["action"] for x in db.all("SELECT action FROM cms_audit ORDER BY id")]
    assert "change.commercial_setting.request" in actions and "change.commercial_setting.applied" in actions


def _funnel_rows(db, event):
    return db.all("SELECT event, exam, props FROM funnel_events WHERE event=?", (event,))


def _run_baseline(client, h, answers):
    sid = client.post("/v1/practice/sessions", json={"cartridge": "sat_math", "mode": "diagnostic"}, headers=h).json()["session_id"]
    for _ in range(answers):
        nx = client.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()
        if nx.get("item") is None:
            break
        r = client.post(f"/v1/practice/sessions/{sid}/answer", json={"item_id": nx["item"]["id"], "response": "zzz", "seconds": 5}, headers=h)
        assert r.status_code == 200, r.text
    return sid


def test_baseline_done_is_written_when_the_baseline_completes_once_and_only_for_counted_adults(world):
    from prepzy_check.practice import DIAGNOSTIC_LENGTH
    client, db, _ = world
    _, h = _acct(client)
    _run_baseline(client, h, DIAGNOSTIC_LENGTH - 1)
    assert _funnel_rows(db, "baseline_done") == [], "not done until the last answer"
    # the session continues below
    sid = db.one("SELECT id FROM sessions WHERE mode='diagnostic'")["id"]
    nx = client.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()
    client.post(f"/v1/practice/sessions/{sid}/answer", json={"item_id": nx["item"]["id"], "response": "zzz", "seconds": 5}, headers=h)
    rows = _funnel_rows(db, "baseline_done")
    assert len(rows) == 1 and json.loads(rows[0]["props"]) == {"questions": DIAGNOSTIC_LENGTH} and rows[0]["exam"] == "sat_math"
    assert client.get(f"/v1/practice/sessions/{sid}/summary", headers=h).status_code == 200
    assert len(_funnel_rows(db, "baseline_done")) == 1, "once per student"
    # a possible minor is never counted (consent rules unchanged)
    _, hm = _acct(client, "kid@example.test", birth_year=2010, guardian_email="g@example.test")
    _run_baseline(client, hm, DIAGNOSTIC_LENGTH)
    assert len(_funnel_rows(db, "baseline_done")) == 1


def test_baseline_done_is_written_when_the_student_stops_early_and_reads_what_was_found(world):
    client, db, _ = world
    _, h = _acct(client, "early@example.test")
    sid = _run_baseline(client, h, 5)
    assert _funnel_rows(db, "baseline_done") == []
    assert client.get(f"/v1/practice/sessions/{sid}/summary", headers=h).status_code == 200
    rows = _funnel_rows(db, "baseline_done")
    assert len(rows) == 1 and json.loads(rows[0]["props"]) == {"questions": 5}
