"""v0.19 AI configuration from the CMS (docs/48 section 9; ai_routing.py, cms_ai_routes.py): validation of each
choice, history and audit, environment fallback, per-call routing without a restart, off/disabled fallbacks,
cost under the model actually called, question generation into draft revisions with caps and route
specificity, permissions and the staff gate. No network: every provider is a fake."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from cms_helpers import make_staff
from fastapi.testclient import TestClient

from engine.providers.base import ModelResponse, ModelUsage
from prepzy_check import ai_routing as AR
from prepzy_check import config, erasure
from prepzy_check.ai_cost import BUDGET_ENV
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.plugins import VisionLLMReader
from prepzy_check.skill_profile import ProfileStore

MODEL = "claude-sonnet-4-5-20250929"             # the start-up (environment) model: $3 / $15
MINI = "gpt-4o-mini-2024-07-18"                   # $0.15 / $0.60 per million tokens
HAIKU = "claude-haiku-4-5-20251001"
SECRET_KEY = "sk-test-never-shown-0123456789"
ENV_KEYS = ("PREPZY_ENV", "PREPZY_LLM", "PREPZY_LLM_MODEL", "PREPZY_LLM_PRICES", "PREPZY_AI_CATALOG",
            "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "PREPZY_AI_DAILY_CAP_USD", "PREPZY_AI_MONTHLY_CAP_USD",
            "PREPZY_AI_ALERT_PCT", "PREPZY_ALERT_EMAIL", *BUDGET_ENV.values())


def _gen_item(n: int = 4, c: int = 7, valid: bool = True) -> dict:
    total = n * 9 + c
    item = {"content_area": "Algebra", "skill": "linear_equations_one_variable", "answer_format": "multiple_choice",
            "question": f"A plumber charges a flat fee of {c} dollars plus {n} dollars per metre of pipe. A job cost "
                        f"{total} dollars. If {n}m + {c} = {total}, how many metres m of pipe were used?",
            "choices": {"A": "8", "B": "9", "C": str((total + c) / n), "D": str(total - c)},
            "answer": {"choice": "B" if valid else "E"}, "key_values": {"m": 9}, "givens": [f"{n}*m + {c} = {total}"],
            "solution": [f"{n}m + {c} = {total}", f"{n}m = {total - c} (subtract {c} from both sides)", "m = 9",
                         "Answer: B"],
            "faster_method": f"Try the choices: {n}(9) + {c} = {total}, so B.",
            "traps": [{"answer": "C", "error_type": "slip", "why": f"{c} was added to {total} instead of subtracted "
                       "when it moved across the = sign.", "corrected_step": f"{n}m = {total} - {c} = {total - c}",
                       "trap_values": [(total + c) / n], "misconception": "lin.move_term_keeps_sign"},
                      {"answer": "D", "error_type": "strategy", "why": f"The working stopped at {n}m = {total - c}; "
                       f"the question asks for m, so divide by {n}.", "corrected_step": f"m = {total - c}/{n} = 9",
                       "misconception": "lin.stopped_early"}],
            "difficulty": "easy"}
    return item


class Fake:
    """A provider that reports real token usage. Text replies for chat, `payload` for JSON calls."""

    def __init__(self, name="anthropic", model=MODEL, temperature=None, payload=None, tin=1000, tout=200):
        self.name, self.model, self.temperature = name, model, temperature
        self.payload, self.tin, self.tout = payload or {"message": "ok"}, tin, tout
        self.calls: list[tuple[str, str, int | None]] = []

    def _usage(self):
        return ModelUsage(input_tokens=self.tin, output_tokens=self.tout, provider=self.name, model=self.model)

    def complete_text(self, *, system, prompt, max_tokens=800):
        self.calls.append(("text", self.model, max_tokens))
        return ModelResponse({}, self._usage(), f"Reply from {self.model}: start from the **base**.")

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
        self.calls.append(("json", self.model, max_tokens))
        self.last_prompt = prompt
        return ModelResponse(self.payload, self._usage(), json.dumps(self.payload))


class Factory:
    """Stands in for ai_routing.default_factory: builds fakes and remembers them."""

    def __init__(self, payload=None):
        self.made: list[Fake] = []
        self.payload = payload

    def __call__(self, provider, model, *, temperature=None, env=None):
        if provider == "openai" and not (env or {}).get("OPENAI_API_KEY"):
            raise ValueError("openai: API key missing")
        f = Fake(provider, model, temperature, payload=self.payload)
        self.made.append(f)
        return f

    def calls_for(self, model):
        return [c for f in self.made if f.model == model for c in f.calls]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in ENV_KEYS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "a" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET_KEY)
    monkeypatch.setenv("OPENAI_API_KEY", SECRET_KEY + "-openai")


def _app(tmp_path, llm=None, factory=None, reader=None):
    store = Store(":memory:")
    app = create_app(serve_web=False, db=store, llm=llm, reader=reader,
                     store=ProfileStore(tmp_path / "p", b"profile-secret-for-ai-config-tests"))
    if factory is not None:
        app.state.ai_routing.factory = factory
    return TestClient(app), store


@pytest.fixture()
def world(tmp_path):
    base, factory = Fake(), Factory()
    client, store = _app(tmp_path, base, factory)
    client.base, client.factory, client.store = base, factory, store
    client.admin = make_staff(client, "admin", ("*",))
    client.approver = make_staff(client, "approver", ("sat_math",))
    client.writer = make_staff(client, "writer", ("sat_math",))
    client.reviewer = make_staff(client, "reviewer", ("sat_math",))
    return client


_n = [0]


def _signup(c, birth_year=1990):
    _n[0] += 1
    r = c.post("/v1/auth/signup", json={"email": f"aicfg{_n[0]}@b.co", "password": "longpass1", "country": "US",
                                         "exam": "sat_math", "birth_year": birth_year}).json()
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


def _put(c, feature, body, who=None):
    return c.put(f"/v1/cms/ai/features/{feature}", headers=(who or c.admin)[1], json=body)


def _today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


# ------------------------------------------------------------------ gate and permissions
def test_every_ai_route_needs_a_staff_session_even_with_an_empty_or_broken_body(world):
    found = []

    def walk(routes):                    # include_router may wrap sub-routers (see test_guardian_gates.api_routes)
        for r in routes:
            if hasattr(r, "path"):
                found.append(r)
            elif hasattr(r, "original_router"):
                walk(r.original_router.routes)
    walk(world.app.routes)
    routes = [(m, r.path) for r in found if r.path.startswith("/v1/cms/ai/") for m in getattr(r, "methods", ())]
    assert len(routes) >= 8
    _, student = _signup(world)
    for method, path in routes:
        url = path.replace("{feature}", "assistant_chat")
        for kw in ({}, {"content": b""}, {"content": b"{not json"}, {"headers": student}):
            r = world.request(method, url, **kw)
            assert r.status_code == 401, (method, path, kw, r.status_code)


def test_view_configure_and_generate_permissions(world):
    for who in (world.writer, world.reviewer):
        assert world.get("/v1/cms/ai/features", headers=who[1]).status_code == 403
        assert world.get("/v1/cms/ai/catalog", headers=who[1]).status_code == 403
        assert world.post("/v1/cms/ai/generate", headers=who[1],
                          json={"cartridge": "sat_math", "content_area": "Algebra", "count": 1}).status_code == 403
    assert world.get("/v1/cms/ai/features", headers=world.approver[1]).status_code == 200
    assert world.get("/v1/cms/ai/jobs", headers=world.approver[1]).status_code == 200
    # approvers view and generate but do not configure
    assert _put(world, "assistant_chat", {"provider": "off", "enabled": False}, world.approver).status_code == 403
    assert world.put("/v1/cms/ai/generation-routes", headers=world.approver[1], json={"routes": []}).status_code == 403
    assert _put(world, "assistant_chat", {"provider": "off", "enabled": False}).status_code == 200
    # generation outside the approver's exam scope is a 404 (scope does not leak)
    r = world.post("/v1/cms/ai/generate", headers=world.approver[1],
                   json={"cartridge": "gre_quant", "content_area": "Arithmetic", "count": 1})
    assert r.status_code == 404


def test_catalog_shows_whether_keys_are_set_never_the_keys(world, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY")
    r = world.get("/v1/cms/ai/catalog", headers=world.approver[1])
    assert r.status_code == 200 and SECRET_KEY not in r.text
    cat = r.json()
    prov = {p["id"]: p for p in cat["providers"]}
    assert prov["anthropic"]["key_configured"] is True and prov["openai"]["key_configured"] is False
    assert set(prov["browser"]["capabilities"]) == {"tts", "stt"} and prov["off"]["capabilities"] == []
    assert "vision" in prov["anthropic"]["capabilities"]
    models = {m["model"]: m for m in cat["models"]}
    assert models[MINI] == {"provider": "openai", "model": MINI, "capabilities": ["chat", "vision"],
                            "price_in": 0.15, "price_out": 0.6, "pinned": True}
    assert models["gpt-4o-mini-tts-2025-03-20"]["capabilities"] == ["tts"]
    assert cat["server_speech_enabled"] is False


# ------------------------------------------------------------------ validation (422) and history
@pytest.mark.parametrize("feature,body,needle", [
    ("assistant_chat", {"provider": "anthropic", "model": "claude-sonnet-4-5", "enabled": True}, "pinned"),
    ("assistant_chat", {"provider": "anthropic", "model": "claude-3-5-sonnet-latest", "enabled": True}, "pinned"),
    ("assistant_chat", {"provider": "openai", "model": MODEL, "enabled": True}, "anthropic model"),
    ("photo_reading", {"provider": "anthropic", "model": "claude-3-5-haiku-20241022", "enabled": True}, "vision"),
    ("assistant_chat", {"provider": "anthropic", "model": "claude-sonnet-9-20250101", "enabled": True}, "catalog"),
    ("assistant_chat", {"provider": "browser", "enabled": True}, "only for tts and stt"),
    ("tts", {"provider": "openai", "model": "gpt-4o-mini-tts-2025-03-20", "enabled": True}, "server speech"),
    ("stt", {"provider": "openai", "model": "gpt-4o-mini-transcribe-2025-03-20", "enabled": True}, "server speech"),
    ("assistant_chat", {"provider": "mistral", "model": MODEL, "enabled": True}, "provider"),
    ("assistant_chat", {"provider": "anthropic", "model": MODEL, "params": {"temperature": 3}}, "temperature"),
    ("assistant_chat", {"provider": "anthropic", "model": MODEL, "params": {"api_key": "x"}}, "unknown parameter"),
    ("assistant_chat", {"provider": "anthropic", "model": MODEL, "params": {"voice": "alloy"}}, "not used"),
    ("assistant_chat", {"provider": "anthropic", "model": MODEL, "api_key": "x"}, "unknown field"),
    ("assistant_chat", {"provider": "anthropic", "model": MODEL, "enabled": "yes"}, "enabled"),
])
def test_bad_choices_are_refused_with_422(world, feature, body, needle):
    r = _put(world, feature, body)
    assert r.status_code == 422, r.text
    assert needle in r.json()["detail"]
    assert world.store.one("SELECT COUNT(*) AS n FROM ai_feature_config")["n"] == 0


def test_missing_key_and_missing_price_are_refused(world, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY")
    r = _put(world, "assistant_chat", {"provider": "openai", "model": MINI, "enabled": True})
    assert r.status_code == 422 and "OPENAI_API_KEY is not set" in r.json()["detail"]
    # a catalogued, pinned model with no price
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    monkeypatch.setenv("PREPZY_AI_CATALOG", json.dumps({"gpt-4.1-nano-2025-04-14": {"provider": "openai",
                                                                                    "capabilities": ["chat"]}}))
    r = _put(world, "assistant_chat", {"provider": "openai", "model": "gpt-4.1-nano-2025-04-14", "enabled": True})
    assert r.status_code == 422 and "no price" in r.json()["detail"]
    monkeypatch.setenv("PREPZY_LLM_PRICES", json.dumps({"gpt-4.1-nano-2025-04-14": [0.1, 0.4]}))
    r = _put(world, "assistant_chat", {"provider": "openai", "model": "gpt-4.1-nano-2025-04-14", "enabled": True})
    assert r.status_code == 200, r.text


def test_unknown_feature_is_404(world):
    assert _put(world, "nope", {"provider": "off"}).status_code == 404
    assert world.get("/v1/cms/ai/features/nope/history", headers=world.admin[1]).status_code == 404


def test_saved_rows_are_versioned_audited_and_hold_no_key(world):
    r = _put(world, "assistant_chat", {"provider": "openai", "model": MINI, "params": {"temperature": 0.2,
                                                                                         "max_tokens": 500}})
    assert r.status_code == 200, r.text
    row = r.json()
    assert {k: row[k] for k in ("feature", "kind", "provider", "model", "params", "enabled", "source", "version",
                                "updated_by")} == {
        "feature": "assistant_chat", "kind": "llm", "provider": "openai", "model": MINI,
        "params": {"temperature": 0.2, "max_tokens": 500}, "enabled": True, "source": "cms", "version": 1,
        "updated_by": world.admin[0].id}
    assert _put(world, "assistant_chat", {"provider": "off", "enabled": False}).json()["version"] == 2
    hist = world.get("/v1/cms/ai/features/assistant_chat/history", headers=world.approver[1]).json()["history"]
    assert [(h["version"], h["provider"], h["enabled"], h["by"]) for h in hist] == [
        (2, "off", False, world.admin[0].id), (1, "openai", True, world.admin[0].id)]
    audit = world.store.all("SELECT action, detail FROM cms_audit WHERE action='ai.feature.update' ORDER BY id")
    assert len(audit) == 2 and MINI in audit[0]["detail"]
    dump = json.dumps([dict(r) for t in ("ai_feature_config", "ai_feature_history", "cms_audit")
                       for r in world.store.all(f"SELECT * FROM {t}")])
    assert SECRET_KEY not in dump


def test_without_rows_the_environment_decides(world, monkeypatch):
    feats = {f["feature"]: f for f in world.get("/v1/cms/ai/features", headers=world.approver[1]).json()["features"]}
    assert set(feats) == set(AR.FEATURES)
    assert (feats["assistant_chat"]["provider"], feats["assistant_chat"]["model"],
            feats["assistant_chat"]["source"]) == ("anthropic", MODEL, "env")
    assert (feats["tts"]["provider"], feats["stt"]["provider"]) == ("browser", "browser")
    assert feats["photo_reading"]["kind"] == "vision" and feats["question_generation"]["kind"] == "generation"
    monkeypatch.setenv("PREPZY_LLM", "openai")
    monkeypatch.setenv("PREPZY_LLM_MODEL", MINI)
    res = world.app.state.ai_routing.resolve("ask_question")
    assert tuple(res) == ("openai", MINI, {}, True) and res.source == "env"


def test_speech_stays_on_the_device(world):
    assert _put(world, "tts", {"provider": "browser", "params": {"voice": "f", "language": "en-GB"}}).status_code == 200
    assert _put(world, "stt", {"provider": "off", "enabled": False}).status_code == 200
    routing = world.app.state.ai_routing
    assert tuple(routing.resolve("tts")) == ("browser", "", {"voice": "f", "language": "en-GB"}, True)
    assert routing.target(routing.resolve("tts")) is None


# ------------------------------------------------------------------ runtime routing
def test_a_cms_change_switches_one_feature_at_the_next_call_without_restart(world):
    sid, h = _signup(world)
    meta, _ = _chat(world, h)
    assert meta["source"] == "ai" and len(world.base.calls) == 1
    assert _put(world, "assistant_chat", {"provider": "openai", "model": MINI,
                                          "params": {"max_tokens": 300}}).status_code == 200
    meta, text = _chat(world, h)
    assert meta["source"] == "ai" and MINI in text
    assert world.factory.calls_for(MINI) == [("text", MINI, 300)]         # the configured model, capped tokens
    assert len(world.base.calls) == 1
    rows = world.store.all("SELECT provider, model, cost_micro_usd FROM llm_usage WHERE student=? ORDER BY id", (sid,))
    assert [(r["provider"], r["model"]) for r in rows] == [("anthropic", MODEL), ("openai", MINI)]
    assert rows[1]["cost_micro_usd"] == 270          # 1000 * 0.15 + 200 * 0.60 micro-USD
    agg = world.store.one("SELECT calls, cost_micro_usd FROM ai_spend WHERE day=? AND feature='assistant' "
                          "AND model=?", (_today(), MINI))
    assert (agg["calls"], agg["cost_micro_usd"]) == (1, 270)
    # ask-about-a-question is its own feature: still the start-up model
    routing = world.app.state.ai_routing
    assert routing.resolve("ask_question").source == "env"
    assert world.app.state.checker.llm.feature == "typed_extraction"


def test_another_process_sees_the_change_within_the_refresh_window():
    store = Store(":memory:")
    a = AR.AIRouting(store, env={"ANTHROPIC_API_KEY": "k"})
    b = AR.AIRouting(store, env={"ANTHROPIC_API_KEY": "k"}, refresh_seconds=3600)
    a.set_feature("ask_question", {"provider": "anthropic", "model": HAIKU}, "s1")
    assert a.resolve("ask_question").model == HAIKU
    assert b.resolve("ask_question").source == "env"            # inside its 1 h window: cached
    b.refresh_seconds = 0
    assert b.resolve("ask_question").model == HAIKU


def test_off_or_disabled_gives_the_code_built_answer(world):
    sid, h = _signup(world)
    assert _put(world, "assistant_chat", {"provider": "off", "enabled": True}).status_code == 200
    meta, _ = _chat(world, h)
    assert meta["source"] == "guide" and world.base.calls == []
    assert _put(world, "assistant_chat", {"provider": "openai", "model": MINI, "enabled": False}).status_code == 200
    meta, _ = _chat(world, h)
    assert meta["source"] == "guide" and world.factory.made == [] and world.base.calls == []
    assert world.store.one("SELECT COUNT(*) AS n FROM llm_usage WHERE student=?", (sid,))["n"] == 0


def test_routed_provider_unit_off_marks_the_scope_refused():
    from prepzy_check.ai_cost import AICost, AIRefused
    store = Store(":memory:")
    ledger = AICost(store, env={})
    base = Fake()
    routing = AR.AIRouting(store, env={"ANTHROPIC_API_KEY": "k"}, ledger=ledger, base=base)
    tutor = routing.routed("talk_it_through", base)
    assert (tutor.name, tutor.model) == ("anthropic", MODEL)
    routing.set_feature("talk_it_through", {"provider": "off"}, "s1")
    with ledger.attribute(None, "talk_it_through") as attr:
        with pytest.raises(AIRefused):
            tutor.complete_json(system="s", prompt="p")
    assert attr.refused == "feature_off" and base.calls == []


def test_photo_reading_and_typed_checking_are_separate_routed_features(tmp_path):
    base = Fake()
    reader = VisionLLMReader(base)
    client, _ = _app(tmp_path, base, Factory(), reader=reader)
    checker = client.app.state.checker
    assert checker.reader._reader._provider.feature == "photo_reading"
    assert checker.vision_llm.feature == "photo_reading" and checker.llm.feature == "typed_extraction"
    assert client.app.state.tutor.provider.feature == "talk_it_through"


def test_keyless_app_keeps_working_and_stores_rows(tmp_path):
    client, _ = _app(tmp_path)
    assert client.app.state.checker.llm is None
    admin = make_staff(client, "admin", ("*",))
    r = client.put("/v1/cms/ai/features/assistant_chat", headers=admin[1],
                   json={"provider": "anthropic", "model": MODEL})
    assert r.status_code == 200
    feats = {f["feature"]: f for f in client.get("/v1/cms/ai/features", headers=admin[1]).json()["features"]}
    assert feats["typed_extraction"]["provider"] == "off" and feats["assistant_chat"]["source"] == "cms"


# ------------------------------------------------------------------ generation routes
def test_routes_validate_and_the_most_specific_wins(world):
    body = {"routes": [
        {"cartridge": "*", "provider": "anthropic", "model": MODEL, "enabled": True},
        {"cartridge": "sat_math", "content_area": "*", "skill": "*", "provider": "openai", "model": MINI},
        {"cartridge": "sat_math", "content_area": "Algebra", "provider": "anthropic", "model": HAIKU,
         "max_items_per_run": 3, "daily_item_cap": 9},
        {"cartridge": "sat_math", "content_area": "Algebra", "skill": "linear_systems", "provider": "off",
         "enabled": False},
    ]}
    r = world.put("/v1/cms/ai/generation-routes", headers=world.admin[1], json=body)
    assert r.status_code == 200, r.text
    assert len(r.json()["routes"]) == 4
    routing = world.app.state.ai_routing
    assert routing.resolve("question_generation", "gre_quant", "Arithmetic").model == MODEL
    assert routing.resolve("question_generation", "sat_math", "Geometry and Trigonometry").model == MINI
    res = routing.resolve("question_generation", "sat_math", "Algebra", "linear_equations_one_variable")
    assert (res.model, res.max_items_per_run, res.daily_item_cap, res.source) == (HAIKU, 3, 9, "route")
    assert routing.resolve("question_generation", "sat_math", "Algebra", "linear_systems").enabled is False
    # replace-all and validation
    bad = {"routes": [{"cartridge": "sat_math", "skill": "nope", "provider": "anthropic", "model": MODEL},
                      {"cartridge": "sat_math", "content_area": "Geometry and Trigonometry",
                       "skill": "linear_systems", "provider": "anthropic", "model": MODEL},
                      {"cartridge": "nope", "provider": "anthropic", "model": MODEL},
                      {"cartridge": "sat_math", "provider": "anthropic", "model": "claude-sonnet-4-5"},
                      {"cartridge": "sat_math", "provider": "anthropic", "model": MODEL, "max_items_per_run": 0}]}
    r = world.put("/v1/cms/ai/generation-routes", headers=world.admin[1], json=bad)
    fields = {e["field"] for e in r.json()["errors"]}
    assert r.status_code == 422 and {"routes[0].skill", "routes[1].skill", "routes[2].cartridge", "routes[3].model",
                                     "routes[4].max_items_per_run"} <= fields
    assert len(world.get("/v1/cms/ai/generation-routes", headers=world.approver[1]).json()["routes"]) == 4
    dup = {"routes": [{"cartridge": "sat_math", "provider": "off"}, {"cartridge": "sat_math", "provider": "off"}]}
    assert world.put("/v1/cms/ai/generation-routes", headers=world.admin[1], json=dup).status_code == 422


# ------------------------------------------------------------------ question generation
def _generate(c, who=None, **body):
    payload = {"cartridge": "sat_math", "content_area": "Algebra", "skill": "linear_equations_one_variable",
               "count": 2, **body}
    return c.post("/v1/cms/ai/generate", headers=(who or c.approver)[1], json=payload)


def _route(c, **kw):
    route = {"cartridge": "sat_math", "provider": "openai", "model": MINI, **kw}
    r = c.put("/v1/cms/ai/generation-routes", headers=c.admin[1], json={"routes": [route]})
    assert r.status_code == 200, r.text


def test_generation_creates_drafts_for_valid_items_and_rejects_invalid_ones(world):
    world.factory.payload = {"items": [_gen_item(), _gen_item(5, 3, valid=False), "junk"]}
    _route(world)
    r = _generate(world, count=3, instructions="Use a real-world context.")
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "done" and len(out["created"]) == 1 and out["model"] == MINI
    reasons = [x["reason"] for x in out["rejected"]]
    assert any("failed validation" in x and "schema_invalid" in x for x in reasons)
    assert any("not a JSON object" in x for x in reasons)
    prompt = world.factory.made[0].last_prompt
    spec = json.loads(prompt.split("\n<staff_instructions>")[0])
    assert 3 <= len(spec["examples"]) <= 5 and all("id" not in e for e in spec["examples"])
    assert "original" in prompt.lower() and "Use a real-world context." in prompt
    rev = world.get(f"/v1/cms/revisions/{out['created'][0]}", headers=world.writer[1]).json()
    revision = rev["revision"]
    assert revision["state"] == "draft" and revision["author"] == world.approver[0].id
    prov = rev["item"]["provenance"]
    assert {k: prov[k] for k in ("author_kind", "model", "job_id", "source")} == {
        "author_kind": "helper", "model": MINI, "job_id": out["job_id"], "source": "original_author"}
    assert rev["validation"]["ok"] is True
    # the author cannot approve their own generated draft: the normal two-person rule
    rid = out["created"][0]
    assert world.post(f"/v1/cms/revisions/{rid}/submit", headers=world.approver[1]).status_code == 200
    assert world.post(f"/v1/cms/revisions/{rid}/review", headers=world.approver[1],
                      json={"decision": "pass"}).status_code == 403
    # job row: counts and cost, recorded under question_generation with no student
    jobs = world.get("/v1/cms/ai/jobs", headers=world.approver[1]).json()["jobs"]
    assert jobs[0]["id"] == out["job_id"] and (jobs[0]["requested"], jobs[0]["created"], jobs[0]["rejected"]) == (3, 1, 2)
    assert jobs[0]["cost_usd"] == pytest.approx(0.00027) and jobs[0]["model"] == MINI
    agg = world.store.one("SELECT calls, cost_micro_usd FROM ai_spend WHERE feature='question_generation' AND model=?",
                          (MINI,))
    assert (agg["calls"], agg["cost_micro_usd"]) == (1, 270)
    assert world.store.one("SELECT COUNT(*) AS n FROM llm_usage")["n"] == 0
    assert world.store.one("SELECT COUNT(*) AS n FROM cms_audit WHERE action='ai.generate'")["n"] == 1


def test_generated_copies_of_examples_or_wrong_skills_are_rejected(world):
    live = world.app.state.cms.extras["content"].item_dict("sat_math", "sat-alg-001")
    copy_ = {k: v for k, v in live.items() if k not in ("id", "provenance")}
    other = dict(_gen_item(6, 5), skill="linear_systems")
    world.factory.payload = {"items": [copy_, other]}
    _route(world)
    out = _generate(world).json()
    assert out["created"] == []
    reasons = " | ".join(x["reason"] for x in out["rejected"])
    assert ("too close" in reasons or "already live" in reasons) and "not the requested skill" in reasons


def test_generation_caps_per_run_per_day_and_global(world, monkeypatch):
    world.factory.payload = {"items": [_gen_item(4, 7), _gen_item(6, 5)]}
    _route(world, max_items_per_run=2, daily_item_cap=3)
    assert _generate(world, count=3).status_code == 422                  # over max_items_per_run
    assert _generate(world, count=2).json()["created"].__len__() == 2
    r = _generate(world, count=2)
    assert r.status_code == 429 and "daily item cap" in r.json()["detail"]
    world.factory.payload = {"items": [_gen_item(7, 2)]}
    assert len(_generate(world, count=1).json()["created"]) == 1          # exactly up to the cap
    assert _generate(world, count=1).status_code == 429
    # the global spend cap (ai_cost) fails closed: the job is recorded as refused, nothing created
    _route(world, max_items_per_run=2, daily_item_cap=50, content_area="Algebra")
    monkeypatch.setenv("PREPZY_AI_DAILY_CAP_USD", "0")
    r = _generate(world, count=1)
    assert r.status_code == 503 and "spend_cap_daily" in r.json()["detail"]
    job = world.store.one("SELECT status, created FROM ai_generation_jobs WHERE id=?", (r.json()["job_id"],))
    assert (job["status"], job["created"]) == ("refused", 0)


def test_generation_off_bad_input_and_env_fallback(world):
    world.factory.payload = {"items": [_gen_item()]}
    _route(world, provider="off", enabled=False)
    assert _generate(world, count=1).status_code == 409
    assert _generate(world, count=1, content_area="Nope").status_code == 422
    assert _generate(world, count=1, skill="quadratics").status_code == 422      # skill not in Algebra
    assert _generate(world, count="2").status_code == 422
    assert _generate(world, bogus=1).status_code == 422
    # no route and no question_generation row: the start-up model (environment) is used
    world.put("/v1/cms/ai/generation-routes", headers=world.admin[1], json={"routes": []})
    world.base.payload = {"items": [_gen_item()]}
    out = _generate(world, count=1).json()
    assert out["model"] == MODEL and len(out["created"]) == 1 and world.base.calls[-1][0] == "json"


# ------------------------------------------------------------------ data protection and start-up check
def test_new_tables_hold_no_student_data_and_are_classified(world):
    for t in ("ai_feature_config", "ai_feature_history", "ai_generation_routes", "ai_generation_jobs"):
        assert t in erasure.NOT_STUDENT_DATA
        cols = {r["name"] for r in world.store.all(f"PRAGMA table_info({t})")}
        assert cols and "student" not in cols


def test_production_check_still_validates_the_env_model_and_the_catalog():
    env = {"PREPZY_ENV": "production", "PREPZY_LLM": "anthropic", "PREPZY_LLM_MODEL": "claude-sonnet-4-5",
           "ANTHROPIC_API_KEY": "k", "PREPZY_AI_CATALOG": "{bad"}
    errors, _ = config.check(env)
    assert any("PREPZY_LLM_MODEL" in e and "release-date" in e for e in errors)
    assert any("PREPZY_AI_CATALOG" in e for e in errors)
    assert AR.parse_catalog(json.dumps({"x-2025-01-01": {"provider": "openai", "capabilities": ["chat"]}}))[
        "x-2025-01-01"] == ("openai", ("chat",))
    with pytest.raises(ValueError):
        AR.parse_catalog(json.dumps({"x": {"provider": "openai", "capabilities": ["telepathy"]}}))
