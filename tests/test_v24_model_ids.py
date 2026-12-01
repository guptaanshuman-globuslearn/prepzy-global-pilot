"""Round 4 brief section 0 (Models): where only an undated alias exists, the model id each response names is
recorded in the cost ledger, and the release check fails when one alias resolved to more than one id."""
from __future__ import annotations

import json
import os

import httpx

from engine.providers.base import ModelResponse, ModelUsage
from engine.providers.http import AnthropicProvider, OpenAIProvider
from prepzy_check import ai_cost as AC
from prepzy_check import release_audit
from prepzy_check.db import Store

ENV = {"PREPZY_LLM": "openai", "PREPZY_LLM_MODEL": "gpt-6-luna"}


def _openai(model_in_reply):
    def handler(request):
        body = {"model": model_in_reply, "choices": [{"message": {"content": "{\"ok\": true}"}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
        if model_in_reply is None:
            body.pop("model")
        return httpx.Response(200, json=body)
    return OpenAIProvider("gpt-6-luna", "k", transport=httpx.MockTransport(handler), retries=0)


def test_http_providers_record_the_model_the_response_names():
    r = _openai("gpt-6-luna-2026-10-01").complete_json(system="s", prompt="p")
    assert r.usage.model == "gpt-6-luna" and r.usage.resolved_model == "gpt-6-luna-2026-10-01"
    assert r.usage.record()["resolved_model"] == "gpt-6-luna-2026-10-01"
    assert _openai(None).complete_text(system="s", prompt="p").usage.resolved_model == ""
    assert "resolved_model" not in _openai(None).complete_text(system="s", prompt="p").usage.record()

    def anth(request):
        return httpx.Response(200, json={"model": "claude-x-20260101", "content": [{"type": "text", "text": "{}"}],
                                         "usage": {"input_tokens": 1, "output_tokens": 1}})
    a = AnthropicProvider("claude-x", "k", transport=httpx.MockTransport(anth), retries=0)
    assert a.complete_json(system="s", prompt="p").usage.resolved_model == "claude-x-20260101"


class _Fake:
    name = "openai"
    model = "gpt-6-luna"

    def __init__(self):
        self.next = "gpt-6-luna-2026-10-01"

    def complete_text(self, *, system, prompt, max_tokens=800):
        return ModelResponse({}, ModelUsage(input_tokens=10, output_tokens=5, provider="openai", model=self.model,
                                            resolved_model=self.next), "hi")


def _ledger(tmp_path, monkeypatch):
    from prepzy_check import consent
    monkeypatch.setattr(consent, "student_status", lambda db, student: consent.ALLOWED)   # an adult account
    store = Store(str(tmp_path / "p.db"))
    return store, AC.AICost(store, env=dict(ENV))


def test_ledger_rows_carry_the_resolved_model(tmp_path, monkeypatch):
    store, ledger = _ledger(tmp_path, monkeypatch)
    fake = _Fake()
    llm = AC.metered(fake, ledger)
    with ledger.attribute("stu_1", "assistant"):
        llm.complete_text(system="s", prompt="p")
    with ledger.attribute(None, "other"):                 # a system call: no llm_usage row, still in ai_spend
        llm.complete_text(system="s", prompt="p")
    row = store.one("SELECT model, resolved_model FROM llm_usage WHERE student='stu_1'")
    assert dict(row) == {"model": "gpt-6-luna", "resolved_model": "gpt-6-luna-2026-10-01"}
    spend = {r["feature"]: r["resolved_models"] for r in store.all("SELECT feature, resolved_models FROM ai_spend")}
    assert spend == {"assistant": "gpt-6-luna-2026-10-01", "other": "gpt-6-luna-2026-10-01"}
    with ledger.attribute("stu_1", "assistant"):            # the same id again is not duplicated
        llm.complete_text(system="s", prompt="p")
    assert store.one("SELECT resolved_models FROM ai_spend WHERE feature='assistant'")["resolved_models"] == \
        "gpt-6-luna-2026-10-01"
    ok, reasons = release_audit.check_model_ids(store, since="2000-01-01")
    assert ok and reasons == []


def test_release_check_fails_when_an_alias_resolves_to_two_ids(tmp_path, monkeypatch):
    store, ledger = _ledger(tmp_path, monkeypatch)
    fake = _Fake()
    llm = AC.metered(fake, ledger)
    with ledger.attribute("stu_1", "assistant"):
        llm.complete_text(system="s", prompt="p")
    fake.next = "gpt-6-luna-2026-11-12"                    # the vendor moved the alias silently
    with ledger.attribute(None, "question_generation"):
        llm.complete_text(system="s", prompt="p")
    assert release_audit.model_id_drift(store, "2000-01-01") == {
        "openai/gpt-6-luna": ["gpt-6-luna-2026-10-01", "gpt-6-luna-2026-11-12"]}
    ok, reasons = release_audit.check_model_ids(store, since="2000-01-01")
    assert not ok and "openai/gpt-6-luna resolved to 2 model ids" in reasons[0]
    # only the ledger since the last release counts
    assert release_audit.check_model_ids(store, since="2999-01-01") == (True, [])


def test_release_check_reads_the_release_record_day(tmp_path, monkeypatch):
    store, ledger = _ledger(tmp_path, monkeypatch)
    rec = tmp_path / "release_record.json"
    rec.write_text(json.dumps({"release": "x", "released_at": "2999-01-01T00:00:00Z"}))
    assert release_audit._since_last_release(rec) == "2999-01-01"
    rec.write_text(json.dumps({"release": "x"}))
    os.utime(rec, (0, 0))
    assert release_audit._since_last_release(rec) == "1970-01-01"
    assert release_audit._since_last_release(tmp_path / "missing.json") == "0000-00-00"
    with ledger.attribute(None, "other"):
        f = _Fake()
        AC.metered(f, ledger).complete_text(system="s", prompt="p")
        f.next = "gpt-6-luna-2027-01-01"
        AC.metered(f, ledger).complete_text(system="s", prompt="p")
    assert release_audit.check_model_ids(store, record_path=rec)[0] is False
    import prepzy_check.db as dbmod
    monkeypatch.setattr(dbmod, "Store", lambda *a, **k: store)    # the CLI on this ledger, not a default path
    assert release_audit.main(["model-ids", "--since", "2000-01-01"]) == 1
    assert release_audit.main(["model-ids", "--since", "2999-01-01"]) == 0
