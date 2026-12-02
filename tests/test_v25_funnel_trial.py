"""Round 5 (A5, A6): funnel events and ledger-derived outcomes, the demo hand-off, the upgrade decision and prompts, and
the one-time tutor trial. No model is paid for: the tutor is a scripted stand-in."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from doubt_solver_app.exam_tutor import ExamTutor
from prepzy_check import cms_settings, erasure, funnel_events, retention
from prepzy_check.api import create_app
from prepzy_check.billing import FREE_LIMITS
from prepzy_check.db import Store
from prepzy_check.plugins import ModelResponse, ModelUsage
from tests.test_exam_tutor import _activate_paid, _wrong_attempt

REPLY = {"message": "Let's inspect the relationship in the question. What should the first operation be?",
         "final_answer": None}


class Recorder:
    """A scripted tutor model that records max_tokens and can fail."""
    name = "scripted"
    model = "gpt-4.1-mini-2025-04-14"

    def __init__(self):
        self.calls, self.fail = [], False

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
        self.calls.append({"prompt": prompt, "max_tokens": max_tokens})
        if self.fail:
            raise RuntimeError("provider down")
        return ModelResponse(payload=dict(REPLY), usage=ModelUsage(provider="scripted", model=self.model,
                                                                  input_tokens=480, output_tokens=60))


@pytest.fixture()
def world(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "f" * 32)
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_not_used")
    db = Store(":memory:")
    model = Recorder()
    client = TestClient(create_app(serve_web=False, db=db, tutor_service=ExamTutor(model)), raise_server_exceptions=False)
    return client, db, model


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
    assert "never renews by itself" in json.dumps(d["plans"]) and "trial" not in d       # the trial is off by default
    us = _acct(client, "us@example.test", country="US")[1]
    assert client.get("/v1/upgrade/decision", headers=us).json()["currency"] == "USD"


def test_a_configured_tutor_is_listed_as_paid_and_an_unconfigured_one_as_not_yet(world):
    client, db, _ = world
    sid, h = _acct(client)
    d = client.get("/v1/upgrade/decision", headers=h).json()
    assert any(x["key"] == "tutor" for x in d["paid"]) and not any(x["key"] == "tutor" for x in d["not_yet"])
    off = TestClient(create_app(serve_web=False, db=Store(":memory:")), raise_server_exceptions=False)
    sid2, h2 = _acct(off, "n@example.test")
    d2 = off.get("/v1/upgrade/decision", headers=h2).json()
    assert any(x["key"] == "tutor" for x in d2["not_yet"]) and not any(x["key"] == "tutor" for x in d2["paid"])


def test_the_plans_route_never_lists_photo_checks_or_full_timed_sections(world):
    client, db, _ = world
    plans = client.get("/v1/plans").json()
    text = " ".join(f for p in plans for f in p["features"]).lower()
    assert "photo" not in text and "full timed" not in text and "more timed sections each day" in text
    assert "tutor" in text                                           # configured in this world
    off = TestClient(create_app(serve_web=False, db=Store(":memory:")))
    assert "tutor" not in " ".join(f for p in off.get("/v1/plans").json() for f in p["features"]).lower()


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


# ------------------------------------------------------------------------------------------------ the tutor trial
def _trial_ready(client, db, model, email="t@example.test"):
    sid, h = _acct(client, email)
    attempt = _wrong_attempt(client, h, db)
    _ledger(db, sid, "attempt:remediation:twin")
    return sid, h, attempt


def _post(client, h, attempt, key="trial-key-0001"):
    return client.post("/v1/tutor-trial", headers=h, json={"attempt_id": attempt, "idempotency_key": key})


def test_the_trial_setting_is_registered_and_off_by_default(world):
    client, db, model = world
    s = cms_settings.REGISTRY["tutor_trial.enabled"]
    assert s.kind == "bool" and s.default is False and s.permission == "limits.manage"
    assert cms_settings.REGISTRY["tutor_trial.max_output_tokens"].default <= 700
    assert cms_settings.REGISTRY["tutor_trial.daily_spend_cap_usd"].default > 0
    sid, h, attempt = _trial_ready(client, db, model)
    r = _post(client, h, attempt)
    assert r.status_code == 501 and r.json()["code"] == "feature_off" and model.calls == []
    assert client.get("/v1/tutor-trial/status", headers=h).json() == {"eligible": False, "reason": "off", "show": False}
    with pytest.raises(cms_settings.SettingsError):
        s.check("yes")                                                   # strict: a bool is a bool


def test_the_free_daily_tutor_allowance_is_unchanged(world):
    client, db, model = world
    assert FREE_LIMITS["tutor"] == 0
    sid, h, attempt = _trial_ready(client, db, model)
    _settings(client, **{"tutor_trial.enabled": True})
    assert client.post("/v1/tutor/start", headers=h, json={"attempt_id": attempt}).status_code == 402
    assert client.get("/v1/billing/entitlement", headers=h).json()["limits"]["tutor"] == 0


def test_one_reply_after_the_first_loop_then_never_again(world):
    client, db, model = world
    _settings(client, **{"tutor_trial.enabled": True})
    sid, h = _acct(client, "t@example.test")
    attempt = _wrong_attempt(client, h, db)
    r = _post(client, h, attempt)                                        # the first loop is not complete yet
    assert r.status_code == 409 and model.calls == [] and not db.one("SELECT 1 FROM usage WHERE kind='tutor_trial'")
    _ledger(db, sid, "attempt:remediation:twin")
    assert client.get("/v1/tutor-trial/status", headers=h).json()["eligible"] is True
    r = _post(client, h, attempt)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["thread_id"].startswith("tt_trial_") and body["replayed"] is False
    assert body["messages"][0]["role"] == "assistant" and "relationship" in body["messages"][0]["content"]
    assert len(model.calls) == 1 and model.calls[0]["max_tokens"] == 350           # the per-interaction limit
    ledger = db.one("SELECT * FROM usage WHERE student=? AND kind='tutor_trial'", (sid,))
    assert ledger["day"] == "lifetime" and ledger["n"] == 1                          # the ledger row, existing table
    use = db.one("SELECT feature, status, input_tokens, output_tokens FROM llm_usage WHERE student=?", (sid,))
    assert use["feature"] == "tutor_trial" and use["status"] == "metered" and use["output_tokens"] == 60
    assert db.one("SELECT COALESCE(SUM(calls),0) n FROM ai_spend WHERE feature='tutor_trial'")["n"] == 1
    # replay with the same key: the stored reply, no model call, nothing else consumed
    again = _post(client, h, attempt).json()
    assert again["replayed"] is True and again["thread_id"] == body["thread_id"] and len(model.calls) == 1
    # another key, or another attempt: the trial is used
    second = _post(client, h, attempt, key="another-key-0002")
    assert second.status_code == 402 and second.json()["code"] == "paid_feature" and len(model.calls) == 1
    assert client.get("/v1/tutor-trial/status", headers=h).json()["reason"] == "used"
    # the free account cannot continue the conversation: the paid tutor stays a paid feature
    follow = client.post(f"/v1/tutor/{body['thread_id']}/message", headers=h, json={"message": "why?"})
    assert follow.status_code == 402 and len(model.calls) == 1
    assert db.one("SELECT COUNT(*) n FROM tutor_threads WHERE student=?", (sid,))["n"] == 1


def test_concurrent_claims_cannot_both_win_and_a_bad_key_is_refused(world):
    client, db, model = world
    sid, h, attempt = _trial_ready(client, db, model)
    from prepzy_check.tutor_trial import TutorTrial
    trial = TutorTrial(db, client.app.state.cms_settings, client.app.state.funnel, tutor_ready=lambda: True)
    assert trial.claim(sid) is True and trial.claim(sid) is False            # the primary key makes it atomic
    trial.release(sid)
    assert trial.claim(sid) is True
    _settings(client, **{"tutor_trial.enabled": True})
    assert _post(client, h, attempt, key="short").status_code == 422


def test_no_reply_means_the_try_is_kept(world):
    client, db, model = world
    _settings(client, **{"tutor_trial.enabled": True})
    sid, h, attempt = _trial_ready(client, db, model)
    model.fail = True
    r = _post(client, h, attempt)
    assert r.status_code == 503 and r.json()["code"] == "model_unavailable"
    assert not db.one("SELECT 1 FROM usage WHERE kind='tutor_trial'")
    model.fail = False
    assert _post(client, h, attempt, key="trial-key-0002").status_code == 200


def test_spend_cap_trial_cap_and_global_pause_stop_the_trial(world):
    client, db, model = world
    _settings(client, **{"tutor_trial.enabled": True, "tutor_trial.daily_spend_cap_usd": 0.5})
    sid, h, attempt = _trial_ready(client, db, model)
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with db.tx() as c:
        c.execute("INSERT INTO ai_spend(day, feature, provider, model, calls, cost_micro_usd) VALUES (?,?,?,?,?,?)",
                  (day, "tutor_trial", "scripted", "m", 300, 500_000))
    r = _post(client, h, attempt)
    assert r.status_code == 503 and client.get("/v1/tutor-trial/status", headers=h).json()["reason"] == "daily_spend"
    assert model.calls == [] and not db.one("SELECT 1 FROM usage WHERE kind='tutor_trial'")
    _settings(client, **{"tutor_trial.enabled": True, "tutor_trial.daily_spend_cap_usd": 5.0,
                         "tutor_trial.daily_trials": 0})
    assert client.get("/v1/tutor-trial/status", headers=h).json()["reason"] == "daily_limit"
    # the global AI cap still applies on top: a paused day refuses the model call and keeps the student's try
    _settings(client, **{"tutor_trial.enabled": True})
    with db.tx() as c:
        c.execute("DELETE FROM ai_spend")
        c.execute("INSERT INTO ai_spend(day, feature, provider, model, calls, cost_micro_usd) VALUES (?,?,?,?,?,?)",
                  (day, "assistant", "scripted", "m", 1, 10_000_000_000))
    r = _post(client, h, attempt)
    assert r.status_code == 503 and model.calls == [] and not db.one("SELECT 1 FROM usage WHERE kind='tutor_trial'")


def test_paid_unconsented_and_unknown_age_accounts_cannot_use_the_trial(world):
    client, db, model = world
    _settings(client, **{"tutor_trial.enabled": True})
    sid, h, attempt = _trial_ready(client, db, model)
    _activate_paid(db, sid)
    assert _post(client, h, attempt).status_code == 409 and client.get("/v1/tutor-trial/status", headers=h).json()["reason"] == "paid"
    for email, kw in (("m@example.test", {"birth_year": 2010, "guardian_email": "g@example.test"}),
                      ("u@example.test", {"birth_year": None})):
        s2, h2 = _acct(client, email, **kw)
        _ledger(db, s2, "attempt:remediation:twin")
        r = _post(client, h2, 1)
        assert r.status_code == 403 and r.json()["code"] == "consent_required"
        assert client.get("/v1/tutor-trial/status", headers=h2).json()["reason"] == "age_or_consent"
    assert model.calls == [] and db.one("SELECT COUNT(*) n FROM usage WHERE kind='tutor_trial'")["n"] == 0


def test_a_guardian_approved_minor_can_use_it(world):
    client, db, model = world
    _settings(client, **{"tutor_trial.enabled": True})
    sid, h = _acct(client, "m@example.test", birth_year=2010, guardian_email="g@example.test")
    with db.tx() as c:
        c.execute("UPDATE accounts SET guardian_consent_at='2026-01-01T00:00:00Z' WHERE id=?", (sid,))
    attempt = _wrong_attempt(client, h, db)
    _ledger(db, sid, "attempt:remediation:twin")
    assert _post(client, h, attempt).status_code == 200 and len(model.calls) == 1


def test_the_trial_is_mentioned_on_the_decision_screen_only_when_on_and_eligible(world):
    client, db, model = world
    sid, h, attempt = _trial_ready(client, db, model)
    assert "trial" not in client.get("/v1/upgrade/decision", headers=h).json()
    _settings(client, **{"tutor_trial.enabled": True})
    d = client.get("/v1/upgrade/decision", headers=h).json()
    assert d["trial"]["available"] is True and "one free tutor reply" in d["trial"]["text"]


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
    assert {"tutor_trial.enabled", "upgrade.prompt_min_days"} <= keys and all(s["two_person"] for s in view["settings"])
    assert any(st["event"] == "signup" for st in view["funnel"]["steps"])
    # a direct change is refused for these keys, even for the owner
    r = client.put("/v1/cms/settings", headers=hb, json={"tutor_trial.enabled": True})
    assert r.status_code == 422 and "two-person" in r.text
    # a request is validated, then needs a different human
    bad = client.post("/v1/cms/commercial/changes", headers=ha, json={"settings": {"tutor_trial.enabled": "yes"}, "reason": "x"})
    assert bad.status_code == 422
    assert client.post("/v1/cms/commercial/changes", headers=ha,
                       json={"settings": {"marketing_chat.enabled": True}, "reason": "x"}).status_code == 422
    rid = client.post("/v1/cms/commercial/changes", headers=ha,
                      json={"settings": {"tutor_trial.enabled": True}, "reason": "evaluation passed"}).json()["id"]
    assert client.app.state.cms_settings.get("tutor_trial.enabled") is False
    assert client.post(f"/v1/cms/changes/{rid}/decide", headers=ha, json={"decision": "approve"}).status_code == 403
    d = client.post(f"/v1/cms/changes/{rid}/decide", headers=hb, json={"decision": "approve"})
    assert d.status_code == 200 and d.json()["status"] == "applied", d.text
    client.app.state.cms_settings._stored(force=True)
    assert client.app.state.cms_settings.get("tutor_trial.enabled") is True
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
