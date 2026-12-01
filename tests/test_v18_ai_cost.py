"""v0.18 AI cost control (ai_cost.py): pinned models, metered usage with code-computed cost, per-student
token budgets claimed before the call, global spend caps that fail closed, de-duplicated alerts, the
admin cost report, and data protection for the new rows."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from doubt_solver_app.exam_tutor import ExamTutor
from engine.providers.base import ModelResponse, ModelUsage
from prepzy_check import ai_cost as AC
from prepzy_check import config, erasure, retention
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

MODEL = "claude-sonnet-4-5-20250929"          # $3 in / $15 out per million tokens in the built-in table
TOKEN = "admin-token-for-ai-cost-0123456789"
ENV_KEYS = ("PREPZY_ENV", "PREPZY_ADMIN_TOKEN", "PREPZY_ALERT_EMAIL", "PREPZY_LLM_PRICES", "PREPZY_AI_ALERT_PCT",
            "PREPZY_AI_DAILY_CAP_USD", "PREPZY_AI_MONTHLY_CAP_USD", *AC.BUDGET_ENV.values())


class PricedLLM:
    """A provider that reports real token usage, like the HTTP providers do."""
    name = "anthropic"
    model = MODEL

    def __init__(self, tin=1000, tout=200, reply="Start from the **base**: the percent is of the original."):
        self.tin, self.tout, self.reply, self.calls = tin, tout, reply, 0

    def complete_text(self, *, system, prompt, max_tokens=800):
        self.calls += 1
        return ModelResponse({}, ModelUsage(input_tokens=self.tin, output_tokens=self.tout, provider="anthropic",
                                            model=MODEL), self.reply)


class SilentLLM(PricedLLM):
    """A provider that reports no usage at all: tokens must be estimated and labelled so."""

    def complete_text(self, *, system, prompt, max_tokens=800):
        self.calls += 1
        return ModelResponse({}, ModelUsage(provider="anthropic"), self.reply)


class TutorLLM:
    name = "anthropic"
    model = MODEL

    def __init__(self):
        self.calls = 0

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
        self.calls += 1
        return ModelResponse({"message": "Look at the first step again. What is subtracted?", "final_answer": None},
                             ModelUsage(input_tokens=900, output_tokens=60, provider="anthropic", model=MODEL))


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in ENV_KEYS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "c" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")


def _app(tmp_path, llm=None, tutor=None):
    store = Store(":memory:")
    app = create_app(serve_web=False, db=store, llm=llm, tutor_service=tutor,
                     store=ProfileStore(tmp_path / "p", b"profile-secret-for-ai-cost-tests"))
    return TestClient(app), store


_n = [0]


def _signup(c, birth_year=1990, **kw):
    _n[0] += 1
    r = c.post("/v1/auth/signup", json={"email": f"ai{_n[0]}@b.co", "password": "longpass1", "country": "US",
                                         "exam": "sat_math", "birth_year": birth_year, **kw}).json()
    return r["student_id"], {"Authorization": "Bearer " + r["token"]}


def _chat(c, h, message="How should I think about percent change?"):
    r = c.post("/v1/assistant/chat", headers=h, json={"message": message})
    assert r.status_code == 200, r.text
    meta, text = {}, ""
    for block in r.text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        data = json.loads(lines["data"])
        meta = data if lines["event"] == "meta" else meta
        text += data.get("text", "")
    return meta, text


def _today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


# ------------------------------------------------------------------ pinned model
@pytest.mark.parametrize("model", ["claude-sonnet-4-5-20250929", "gpt-4o-2024-08-06", "claude-3-5-haiku-20241022",
                                   "gpt-4o-mini-2024-07-18", "claude-sonnet-4-5@20250929"])
def test_dated_snapshot_ids_are_pinned(model):
    assert AC.pinned_problem(model) is None


@pytest.mark.parametrize("model,why", [("claude-sonnet-4-5", "no release-date"), ("gpt-4o", "no release-date"),
                                       ("claude-3-5-sonnet-latest", "floating"), ("chatgpt-4o-latest", "floating"),
                                       ("gpt-4-0613", "no release-date"), ("claude-x-20251399", "impossible"),
                                       ("claude-x-29991231", "not a past"), ("", "no model")])
def test_floating_or_undated_ids_are_refused(model, why):
    assert why in AC.pinned_problem(model)


def _prod_env(**extra):
    from tests.test_config import GOOD
    return {**GOOD, "PREPZY_LLM": "anthropic", "ANTHROPIC_API_KEY": "sk-ant-x", **extra}


def test_production_start_up_rejects_floating_unpriced_or_malformed_settings(monkeypatch):
    ok, _ = config.check(_prod_env(PREPZY_LLM_MODEL=MODEL))
    assert ok == []
    for model in ("claude-sonnet-4-5", "claude-3-5-sonnet-latest"):
        errors, _ = config.check(_prod_env(PREPZY_LLM_MODEL=model))
        assert any(e.startswith("PREPZY_LLM_MODEL") for e in errors), model
        with pytest.raises(config.ConfigError):
            config.enforce_production(_prod_env(PREPZY_LLM_MODEL=model))
    errors, _ = config.check(_prod_env(PREPZY_LLM_MODEL="claude-new-20260101"))
    assert any("no price" in e for e in errors)
    priced = json.dumps({"claude-new-20260101": [2, 10]})
    assert config.check(_prod_env(PREPZY_LLM_MODEL="claude-new-20260101", PREPZY_LLM_PRICES=priced))[0] == []
    for bad in ({"PREPZY_LLM_PRICES": "{nope"}, {"PREPZY_AI_DAILY_CAP_USD": "-1"},
                {"PREPZY_AI_TOKENS_DAILY_FREE": "lots"}, {"PREPZY_AI_ALERT_PCT": "0"}):
        assert config.check(_prod_env(PREPZY_LLM_MODEL=MODEL, **bad))[0], bad
    # the provider factory refuses a floating id in production even without the start-up check
    with pytest.raises(ValueError):
        AC.provider_from_env({"PREPZY_ENV": "production", "PREPZY_LLM": "anthropic",
                              "PREPZY_LLM_MODEL": "claude-sonnet-4-5", "ANTHROPIC_API_KEY": "k"})
    p = AC.provider_from_env({"PREPZY_LLM": "anthropic", "PREPZY_LLM_MODEL": MODEL, "ANTHROPIC_API_KEY": "k"})
    assert isinstance(p, AC.MeteredProvider) and p.model == MODEL and p.name == "anthropic"
    assert AC.provider_from_env({}) is None


# ------------------------------------------------------------------ cost
def test_cost_is_computed_by_code_from_the_price_table_and_rounded_up_per_call():
    prices = AC.parse_prices(None)
    assert AC.cost_micro_usd(prices[MODEL], 1000, 200) == 6000                 # 1000*3 + 200*15
    assert AC.cost_micro_usd(prices["gpt-4o-mini-2024-07-18"], 10, 1) == 3    # 1.5 + 0.6 = 2.1 -> 3
    assert AC.cost_micro_usd(prices[MODEL], 0, 0) == 0
    over = AC.parse_prices(json.dumps({MODEL: {"input": 1, "output": 2}, "x-20250101": [0.5, "1.25"]}))
    assert over[MODEL] == (Decimal(1), Decimal(2)) and over["x-20250101"] == (Decimal("0.5"), Decimal("1.25"))
    for bad in ('[1, 2]', json.dumps({MODEL: [1]}), json.dumps({MODEL: {"input": 1}}), json.dumps({MODEL: [-1, 2]})):
        with pytest.raises(ValueError):
            AC.parse_prices(bad)


def test_every_assistant_call_records_provider_model_tokens_and_cost(tmp_path):
    llm = PricedLLM()
    c, store = _app(tmp_path, llm)
    sid, h = _signup(c)
    meta, _ = _chat(c, h)
    assert meta["source"] == "ai" and llm.calls == 1
    row = store.one("SELECT * FROM llm_usage WHERE student=?", (sid,))
    assert (row["feature"], row["provider"], row["model"]) == ("assistant", "anthropic", MODEL)
    assert (row["input_tokens"], row["output_tokens"], row["total_tokens"]) == (1000, 200, 1200)
    assert row["cost_micro_usd"] == 6000 and row["estimated"] == 0 and row["status"] == "metered"
    agg = store.one("SELECT * FROM ai_spend WHERE day=? AND feature='assistant'", (_today(),))
    assert (agg["calls"], agg["cost_micro_usd"], agg["estimated_calls"], agg["unpriced_calls"]) == (1, 6000, 0, 0)


def test_a_provider_without_usage_is_recorded_as_a_labelled_estimate(tmp_path):
    llm = SilentLLM()
    c, store = _app(tmp_path, llm)
    sid, h = _signup(c)
    _chat(c, h)
    row = store.one("SELECT * FROM llm_usage WHERE student=?", (sid,))
    assert row["status"] == "estimated" and row["estimated"] == 1 and row["input_tokens"] > 0
    assert row["cost_micro_usd"] == AC.cost_micro_usd(AC.parse_prices(None)[MODEL], row["input_tokens"],
                                                      row["output_tokens"])
    assert store.one("SELECT estimated_calls FROM ai_spend")["estimated_calls"] == 1


def test_an_unpriced_model_is_refused_in_production_and_marked_unpriced_elsewhere(tmp_path, monkeypatch):
    llm = PricedLLM()
    llm.model = "claude-unknown-20250101"
    c, store = _app(tmp_path, llm)
    sid, h = _signup(c)
    _chat(c, h)                                                    # development: allowed, cost unknown (NULL)
    assert store.one("SELECT cost_micro_usd FROM llm_usage")["cost_micro_usd"] is None
    assert store.one("SELECT unpriced_calls FROM ai_spend")["unpriced_calls"] == 1
    monkeypatch.setenv("PREPZY_ENV", "production")
    ledger = c.app.state.ai_cost
    with ledger.attribute(sid, "assistant", "free"), pytest.raises(AC.AIRefused) as exc:
        AC.metered(llm, ledger).complete_text(system="s", prompt="p", max_tokens=10)
    assert exc.value.reason == "unpriced_model" and llm.calls == 1          # the model was never reached


def test_the_wrapper_re_checks_consent_for_the_attributed_student(tmp_path):
    llm = PricedLLM()
    c, store = _app(tmp_path, llm)
    kid, _ = _signup(c, birth_year=2012, guardian_email="g@b.co")
    with c.app.state.ai_cost.attribute(kid, "assistant", "free"), pytest.raises(AC.AIRefused) as exc:
        c.app.state.ai_cost.run(AC.metered(llm, c.app.state.ai_cost), "complete_text",
                                {"system": "s", "prompt": "p"})
    assert exc.value.reason == "consent" and llm.calls == 0
    assert store.one("SELECT COUNT(*) n FROM llm_usage")["n"] == 0


# ------------------------------------------------------------------ per-student budget
def test_over_budget_student_gets_the_code_built_answer_not_an_error(tmp_path, monkeypatch):
    llm = PricedLLM(tin=1500, tout=300)
    c, store = _app(tmp_path, llm)
    sid, h = _signup(c)
    status = c.get("/v1/assistant/status", headers=h).json()["budget"]
    assert status["plan"] == "free" and status["daily_remaining"] == status["daily_tokens"] == 40000
    monkeypatch.setenv("PREPZY_AI_TOKENS_DAILY_FREE", "2500")
    meta, _ = _chat(c, h)
    assert meta["source"] == "ai"
    status = c.get("/v1/assistant/status", headers=h).json()["budget"]
    assert status["daily_used"] == 1800 and status["daily_remaining"] == 700 and status["paused"] is False
    meta, text = _chat(c, h, "Tell me something about ratios")          # prompt estimate + 700 reserved > 700 left
    assert meta["source"] == "guide" and "allowance" in text and llm.calls == 1
    assert store.one("SELECT COUNT(*) n FROM llm_usage WHERE status='reserved'")["n"] == 0
    # the refused call did not use the message allowance either
    assert c.get("/v1/assistant/status", headers=h).json()["used_today"] == 1
    monkeypatch.setenv("PREPZY_AI_TOKENS_DAILY_FREE", "40000")
    monkeypatch.setenv("PREPZY_AI_TOKENS_MONTHLY_FREE", "2000")
    assert _chat(c, h)[0]["source"] == "guide" and llm.calls == 1      # the monthly budget binds as well


def test_reservations_in_flight_count_against_the_budget(tmp_path, monkeypatch):
    """The check and the claim are one transaction: a call still in flight holds its tokens."""
    llm = PricedLLM()
    c, store = _app(tmp_path, llm)
    sid, _ = _signup(c)
    monkeypatch.setenv("PREPZY_AI_TOKENS_DAILY_FREE", "2000")
    ledger = c.app.state.ai_cost
    seen = []

    class Reentrant(PricedLLM):
        def complete_text(self, **kw):
            seen.append(store.one("SELECT status, reserved_tokens FROM llm_usage")["status"])
            with pytest.raises(AC.AIRefused):                          # a second, concurrent call is refused
                ledger.run(wrapped, "complete_text", {"system": "s", "prompt": "p" * 400, "max_tokens": 900})
            return super().complete_text(**kw)

    wrapped = AC.metered(Reentrant(tin=100, tout=50), ledger)
    with ledger.attribute(sid, "assistant", "free"):
        wrapped.complete_text(system="s", prompt="p" * 400, max_tokens=900)
    assert seen == ["reserved"]
    assert [r["status"] for r in store.all("SELECT status FROM llm_usage")] == ["metered"]


def test_a_failed_call_releases_its_reservation(tmp_path):
    c, store = _app(tmp_path, PricedLLM())
    sid, _ = _signup(c)

    class Broken(PricedLLM):
        def complete_text(self, **kw):
            raise RuntimeError("provider down")

    ledger = c.app.state.ai_cost
    with ledger.attribute(sid, "assistant", "free"), pytest.raises(RuntimeError):
        AC.metered(Broken(), ledger).complete_text(system="s", prompt="p")
    assert store.one("SELECT COUNT(*) n FROM llm_usage")["n"] == 0
    assert ledger.budget_status(sid, "free")["daily_used"] == 0


def test_tutor_over_budget_gives_the_verified_fallback_and_returns_the_paid_unit(tmp_path, monkeypatch):
    from tests.test_exam_tutor import _activate_paid, _wrong_attempt
    model = TutorLLM()
    c, store = _app(tmp_path, tutor=ExamTutor(model))
    sid, h = _signup(c)
    _activate_paid(store, sid)
    attempt = _wrong_attempt(c, h, store)
    started = c.post("/v1/tutor/start", headers=h, json={"attempt_id": attempt}).json()
    assert model.calls == 1 and not started["guarded"]
    row = store.one("SELECT feature, thread_id, cost_micro_usd, status FROM llm_usage WHERE student=?", (sid,))
    assert (row["feature"], row["thread_id"], row["status"]) == ("talk_it_through", started["thread_id"], "metered")
    assert row["cost_micro_usd"] == 900 * 3 + 60 * 15
    used = store.one("SELECT COALESCE(SUM(n),0) n FROM usage WHERE student=? AND kind='tutor'", (sid,))["n"]
    monkeypatch.setenv("PREPZY_AI_TOKENS_DAILY_PAID", "1500")
    r = c.post(f"/v1/tutor/{started['thread_id']}/message", headers=h, json={"message": "why?"})
    assert r.status_code == 200 and model.calls == 1
    assert r.json()["guarded"] and r.json()["guard_reason"] == "ai_paused:budget_daily"
    assert r.json()["messages"][-1]["content"]                          # the verified fallback text
    assert store.one("SELECT COALESCE(SUM(n),0) n FROM usage WHERE student=? AND kind='tutor'", (sid,))["n"] == used


# ------------------------------------------------------------------ global cap and alerts
def _seed_spend(store, micro, day=None, feature="assistant"):
    with store.tx() as c:
        c.execute("INSERT INTO ai_spend(day, feature, provider, model, calls, cost_micro_usd) VALUES (?,?,?,?,1,?)",
                  (day or _today(), feature, "anthropic", MODEL, micro))


def test_global_cap_falls_back_for_everyone_and_alerts_once(tmp_path, monkeypatch):
    llm = PricedLLM()
    c, store = _app(tmp_path, llm)
    monkeypatch.setenv("PREPZY_ALERT_EMAIL", "ops@b.co")
    monkeypatch.setenv("PREPZY_AI_DAILY_CAP_USD", "1")
    _seed_spend(store, 995_000)                                         # 99.5% of the day's cap
    a, ha = _signup(c)
    b, hb = _signup(c)
    outbox = c.app.state.mailer.outbox
    assert len([m for m in outbox if m["kind"] == "ops_alert"]) == 0
    meta, text = _chat(c, ha)
    assert meta["source"] == "guide" and "paused" in text and llm.calls == 0
    assert _chat(c, hb)[0]["source"] == "guide" and llm.calls == 0
    assert c.get("/v1/assistant/status", headers=ha).json()["budget"]["paused"] is False   # 99.5%, not reached
    alerts = [m for m in outbox if m["kind"] == "ops_alert"]
    assert len(alerts) == 1 and alerts[0]["to"] == "ops@b.co" and "cap reached" in alerts[0]["subject"]
    assert a not in alerts[0]["body"] and "@" not in alerts[0]["body"]
    _seed_spend(store, 10_000, feature="check")                          # now over 100%
    assert c.get("/v1/assistant/status", headers=ha).json()["budget"]["paused"] is True
    assert _chat(c, ha)[0]["source"] == "guide"
    assert len([m for m in outbox if m["kind"] == "ops_alert"]) == 1     # de-duplicated
    monkeypatch.setenv("PREPZY_AI_DAILY_CAP_USD", "100")
    assert _chat(c, ha)[0]["source"] == "ai" and llm.calls == 1          # raising the cap resumes AI


def test_monthly_cap_binds_across_days(tmp_path, monkeypatch):
    llm = PricedLLM()
    c, store = _app(tmp_path, llm)
    monkeypatch.setenv("PREPZY_AI_MONTHLY_CAP_USD", "2")
    now = datetime.now(timezone.utc)
    if now.day > 1:
        _seed_spend(store, 2_000_000, day=now.strftime("%Y-%m-01"))
    else:
        _seed_spend(store, 2_000_000)
    _, h = _signup(c)
    assert _chat(c, h)[0]["source"] == "guide" and llm.calls == 0


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def test_alerts_are_sent_once_per_period_and_level(monkeypatch):
    class Outbox:
        def __init__(self):
            self.sent = []

        def send(self, to, subject, body, kind="account"):
            self.sent.append((to, subject))
            return True

    store, box = Store(":memory:"), Outbox()
    clock = Clock(datetime(2026, 11, 10, 9, tzinfo=timezone.utc))
    env = {"PREPZY_AI_DAILY_CAP_USD": "10", "PREPZY_AI_MONTHLY_CAP_USD": "1000", "PREPZY_AI_ALERT_PCT": "80",
           "PREPZY_ALERT_EMAIL": "ops@b.co"}
    ledger = AC.AICost(store, env=env, mailer=box, clock=clock)
    _seed_spend(store, 7_000_000, day="2026-11-10")
    assert ledger.check_alerts() == [] and box.sent == []                # 70%: nothing
    _seed_spend(store, 1_500_000, day="2026-11-10", feature="check")     # 85%
    assert ledger.check_alerts() == [("day:2026-11-10", "alert")]
    assert ledger.check_alerts() == [] and len(box.sent) == 1            # de-duplicated
    assert "85%" in box.sent[0][1]
    _seed_spend(store, 2_000_000, day="2026-11-10", feature="english_score")   # 105%
    assert ledger.check_alerts() == [("day:2026-11-10", "cap")] and len(box.sent) == 2
    assert ledger.check_alerts() == []
    assert ledger.cap_status()["daily"]["state"] == "reached" and ledger.cap_status()["paused"]
    clock.t += timedelta(days=1)                                         # a new day starts clean
    assert ledger.check_alerts() == [] and not ledger.cap_status()["paused"]
    _seed_spend(store, 9_000_000, day="2026-11-11")
    assert ledger.check_alerts() == [("day:2026-11-11", "alert")]
    rows = store.all("SELECT period, level FROM ai_cost_alerts ORDER BY period, level")
    assert [(r["period"], r["level"]) for r in rows] == [("day:2026-11-10", "alert"), ("day:2026-11-10", "cap"),
                                                         ("day:2026-11-11", "alert")]


def test_alerts_without_an_address_are_logged_only(caplog):
    store = Store(":memory:")
    ledger = AC.AICost(store, env={"PREPZY_AI_DAILY_CAP_USD": "1"}, mailer=None)
    _seed_spend(store, 900_000)
    with caplog.at_level("WARNING", logger="prepzy.ai_cost"):
        assert ledger.check_alerts() == [(f"day:{_today()}", "alert")]
    assert any("AI spend alert" in r.getMessage() for r in caplog.records)


# ------------------------------------------------------------------ admin report
def test_admin_ai_cost_needs_the_token(tmp_path, monkeypatch):
    c, _ = _app(tmp_path, PricedLLM())
    _, h = _signup(c)
    assert c.get("/v1/admin/ai-cost").status_code == 404
    assert c.get("/v1/admin/ai-cost", headers={"X-Admin-Token": TOKEN}).status_code == 404
    monkeypatch.setenv("PREPZY_ADMIN_TOKEN", TOKEN)
    assert c.get("/v1/admin/ai-cost").status_code == 401
    assert c.get("/v1/admin/ai-cost", headers={"X-Admin-Token": "wrong"}).status_code == 401
    assert c.get("/v1/admin/ai-cost", headers=h).status_code == 401      # a student token is not admin
    assert c.get("/v1/admin/ai-cost", headers={"X-Admin-Token": TOKEN}).status_code == 200


def test_admin_report_shape_per_feature_and_model_without_student_ids(tmp_path, monkeypatch):
    llm = PricedLLM()
    c, store = _app(tmp_path, llm)
    monkeypatch.setenv("PREPZY_ADMIN_TOKEN", TOKEN)
    monkeypatch.setenv("PREPZY_LLM", "anthropic")
    monkeypatch.setenv("PREPZY_LLM_MODEL", MODEL)
    ledger = c.app.state.ai_cost
    sid, h = _signup(c)
    _chat(c, h)                                                         # 6000 micro-USD, feature assistant
    ids = [f"stu_hidden_{i}" for i in range(4)]
    for i, s in enumerate(ids):                                         # 4 more students via other features
        with ledger.attribute(s, "talk_it_through", "paid") as attr:
            ledger.record(attr, "anthropic", MODEL, 1000 * (i + 1), 0, estimated=False)
    _seed_spend(store, 50_000, day=(datetime.now(timezone.utc) - timedelta(days=40)).strftime("%Y-%m-%d"))
    rep = c.get("/v1/admin/ai-cost", headers={"X-Admin-Token": TOKEN}).json()
    assert set(rep["periods"]) == {"today", "this_month", "last_30_days"}
    today = rep["periods"]["today"]
    assert today["calls"] == 5 and today["cost_micro_usd"] == 6000 + 3000 * (1 + 2 + 3 + 4)
    feats = {f["feature"]: f for f in today["by_feature"]}
    assert feats["assistant"]["calls"] == 1 and feats["assistant"]["cost_usd"] == 0.006
    assert feats["talk_it_through"]["input_tokens"] == 10_000
    assert today["by_model"][0]["model"] == MODEL and today["by_model"][0]["calls"] == 5
    assert rep["periods"]["last_30_days"]["cost_micro_usd"] == today["cost_micro_usd"]   # 40 days ago excluded
    assert set(rep["caps"]) >= {"daily", "monthly", "alert_pct", "paused"}
    assert rep["caps"]["daily"]["state"] == "ok" and rep["caps"]["daily"]["cap_usd"] == 25.0
    assert rep["model"] == {"provider": "anthropic", "model": MODEL, "pinned": True, "priced": True}
    pcs = rep["per_student_cost"]
    assert pcs["active_students"] == 5 and pcs["students_with_ai_calls"] == 5
    assert (pcs["p50_usd"], pcs["p90_usd"], pcs["p99_usd"]) == (0.006, 0.012, 0.012)  # 3,6,6,9,12 thousandths
    body = json.dumps(rep)
    assert sid not in body and not any(s in body for s in ids) and "@" not in body


def test_percentiles_are_suppressed_for_small_cohorts(tmp_path, monkeypatch):
    c, _ = _app(tmp_path, PricedLLM())
    monkeypatch.setenv("PREPZY_ADMIN_TOKEN", TOKEN)
    _, h = _signup(c)
    _chat(c, h)
    pcs = c.get("/v1/admin/ai-cost", headers={"X-Admin-Token": TOKEN}).json()["per_student_cost"]
    assert pcs["active_students"] == 1 and pcs["p50_usd"] is None and "fewer than" in pcs["suppressed"]


# ------------------------------------------------------------------ data protection
def test_erasure_removes_the_students_usage_but_keeps_the_spend_totals(tmp_path):
    c, store = _app(tmp_path, PricedLLM())
    sid, h = _signup(c)
    _chat(c, h)
    export = c.get("/v1/me/export", headers=h).json()
    assert export["tables"]["llm_usage"][0]["cost_micro_usd"] == 6000
    r = c.post("/v1/me/erase", headers=h, json={"password": "longpass1", "confirm": "ERASE MY DATA"})
    assert r.status_code == 200 and r.json()["rows_deleted"]["llm_usage"] == 1
    assert store.one("SELECT COUNT(*) n FROM llm_usage WHERE student=?", (sid,))["n"] == 0
    assert store.one("SELECT SUM(cost_micro_usd) n FROM ai_spend")["n"] == 6000   # the month's spend stays
    assert {"ai_spend", "ai_cost_alerts"} <= erasure.NOT_STUDENT_DATA and erasure.COVERAGE["llm_usage"] == erasure.DELETE


def test_retention_purges_old_usage_rows_only():
    store = Store(":memory:")
    AC.AICost(store)
    old = (datetime.now(timezone.utc) - timedelta(days=retention.LLM_USAGE_DAYS + 1)).strftime("%Y-%m-%d %H:%M:%S")
    with store.tx() as c:
        c.execute("INSERT INTO llm_usage(student, feature, status, created) VALUES ('s', 'assistant', 'metered', ?)", (old,))
        c.execute("INSERT INTO llm_usage(student, feature, status) VALUES ('s', 'assistant', 'metered')")
    _seed_spend(store, 10, day=old[:10])
    assert retention.purge_expired(store)["llm_usage"] == 1
    assert store.one("SELECT COUNT(*) n FROM llm_usage")["n"] == 1 and store.one("SELECT COUNT(*) n FROM ai_spend")["n"] == 1
    assert "llm_usage" in retention.POLICY


def test_migration_0007_owns_the_schema():
    store = Store(":memory:")
    cols = {r["name"] for r in store.all("PRAGMA table_info(llm_usage)")}
    assert {"status", "estimated", "cost_micro_usd", "reserved_tokens", "reserved_micro_usd"} <= cols
    tables = {r["name"] for r in store.all("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"ai_spend", "ai_cost_alerts"} <= tables
    assert store.one("SELECT version FROM schema_migrations WHERE version='0007'") is not None


# ---------------------------------------------------------------- v0.19.1: calls with no student reserve too
def test_system_calls_reserve_against_the_global_cap_while_in_flight(monkeypatch):
    """Two system calls (no student) in flight together cannot both pass a cap that fits only one."""
    from prepzy_check import ai_cost
    from prepzy_check.db import Store
    store = Store(":memory:")
    ledger = ai_cost.AICost(store)
    seen = {}

    class Slow(PricedLLM):
        def complete_text(self, **kw):
            # while this call is in flight, a second system call is refused by the cap
            other = ai_cost.metered(PricedLLM(), ledger)
            with ledger.attribute(None, "question_generation"):
                try:
                    other.complete_text(system="s", prompt="p" * 400, max_tokens=4000)
                    seen["second"] = "ran"
                except ai_cost.AIRefused as exc:
                    seen["second"] = str(exc)
            seen["holds_during"] = store.one("SELECT COUNT(*) AS n FROM ai_holds")["n"]
            return super().complete_text(**kw)
    first = ai_cost.metered(Slow(), ledger)
    one_call = ai_cost.cost_micro_usd(ledger.settings().prices[Slow.model], 110, 4000)
    monkeypatch.setenv("PREPZY_AI_DAILY_CAP_USD", str(one_call * 1.5 / 1_000_000))
    with ledger.attribute(None, "question_generation"):
        first.complete_text(system="s", prompt="p" * 400, max_tokens=4000)
    assert "spend_cap" in seen["second"] and seen["holds_during"] == 1
    assert store.one("SELECT COUNT(*) AS n FROM ai_holds")["n"] == 0            # released after the call
    assert store.one("SELECT SUM(calls) AS n FROM ai_spend")["n"] == 1


def test_a_failed_system_call_releases_its_hold_and_stale_holds_expire():
    import time as _t
    from prepzy_check import ai_cost
    from prepzy_check.db import Store
    store = Store(":memory:")
    ledger = ai_cost.AICost(store)

    class Boom(PricedLLM):
        def complete_text(self, **kw):
            raise RuntimeError("provider down")
    with ledger.attribute(None, "question_generation"), pytest.raises(RuntimeError):
        ai_cost.metered(Boom(), ledger).complete_text(system="s", prompt="p", max_tokens=100)
    assert store.one("SELECT COUNT(*) AS n FROM ai_holds")["n"] == 0
    with store.tx() as c:                               # a process that died mid-call left a hold behind
        c.execute("INSERT INTO ai_holds(feature, micro_usd, created, expires) VALUES ('x', 999999999, "
                  "datetime('now'), ?)", (_t.time() - 1,))
    assert ledger.cap_status()["paused"] is False       # expired holds do not count


class UnparseableLLM(PricedLLM):
    """The vendor answered (and billed) but the reply is not JSON: pilot smoke test finding 11."""

    def complete_text(self, *, system, prompt, max_tokens=800):
        from engine.providers.base import ProviderError
        self.calls += 1
        raise ProviderError("invalid JSON from model: Expecting value")


def test_a_billed_but_unparseable_reply_is_still_recorded(tmp_path):
    llm = UnparseableLLM()
    c, store = _app(tmp_path, llm)
    sid, h = _signup(c)
    _chat(c, h)
    row = store.one("SELECT * FROM llm_usage WHERE student=?", (sid,))
    assert llm.calls >= 1 and row is not None and row["estimated"] == 1 and (row["cost_micro_usd"] or 0) > 0
