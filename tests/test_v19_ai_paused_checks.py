"""v0.19: what a student gets from Check my working when the AI budget (or a spend cap) refuses the model.

Typed working never needs the model: the check runs on the code-only path (proofs and, for a bank question,
the answer key) and the result is labelled `ai_paused`. A photo cannot be read without the model, so that
still fails closed with 503, but as `ai_paused` (with the reason and reset time), and the check unit is
returned."""
from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient

from engine.providers.base import ModelResponse, ModelUsage
from prepzy_check import ai_cost as AC
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.plugins import VisionLLMReader
from prepzy_check.skill_profile import ProfileStore

MODEL = "claude-sonnet-4-5-20250929"
WORDY = ("A farmer has chickens and cows with 30 heads and 74 legs in a barn near the old river. "
         "How many cows are in the barn?")


class LLM:
    name = "anthropic"
    model = MODEL

    def __init__(self):
        self.calls = 0

    def complete_text(self, **kw):
        self.calls += 1
        return ModelResponse({}, ModelUsage(input_tokens=10, output_tokens=10, provider="anthropic", model=MODEL), "ok")

    def complete_json(self, **kw):
        self.calls += 1
        return ModelResponse({"steps": []}, ModelUsage(input_tokens=10, output_tokens=10, provider="anthropic",
                                                       model=MODEL))


@pytest.fixture()
def app(tmp_path, monkeypatch):
    for k in ("PREPZY_ENV", "PREPZY_AI_DAILY_CAP_USD", "PREPZY_AI_MONTHLY_CAP_USD", *AC.BUDGET_ENV.values()):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "p" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")
    raw = LLM()
    llm = AC.MeteredProvider(raw)                         # as api._app_from_env: the reader shares the wrapper
    c = TestClient(create_app(serve_web=False, db=Store(":memory:"), llm=llm, reader=VisionLLMReader(llm),
                              store=ProfileStore(tmp_path / "p", b"profile-secret-for-paused-tests")))
    r = c.post("/v1/auth/signup", json={"email": "paused@b.co", "password": "longpass1", "country": "US",
                                        "birth_year": 1990}).json()
    return c, {"Authorization": "Bearer " + r["token"]}, raw


def _png() -> bytes:
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (200, 200), "white").save(b, "PNG")
    return b.getvalue()


def _used(c, h) -> int:
    return c.get("/v1/me", headers=h).json()["entitlement"]["used_today"]["check"]


def test_typed_check_on_a_bank_question_uses_the_code_only_path_when_the_budget_is_used(app, monkeypatch):
    c, h, raw = app
    monkeypatch.setenv("PREPZY_AI_TOKENS_DAILY_FREE", "10")
    r = c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": "sat-alg-001",
                                             "working": "3x = 15\nx = 6\nAnswer: 6"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["verdict"] == "incorrect" and body["answer_status"] == "incorrect"      # the key still decides
    assert raw.calls == 0                                                                # fail closed: no model call


def test_typed_check_off_the_bank_is_labelled_ai_paused_not_an_error(app, monkeypatch):
    c, h, raw = app
    monkeypatch.setenv("PREPZY_AI_TOKENS_DAILY_FREE", "10")
    r = c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_text": WORDY,
                                             "working": "c + k = 30\n2c + 4k = 74\nk = 7"})
    assert r.status_code == 200, r.text
    assert r.json()["ai_paused"] == "budget_daily" and raw.calls == 0
    monkeypatch.setenv("PREPZY_AI_TOKENS_DAILY_FREE", "40000")
    monkeypatch.setenv("PREPZY_AI_DAILY_CAP_USD", "0")
    r = c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_text": WORDY,
                                             "working": "c + k = 30\n2c + 4k = 74\nk = 7"})
    assert r.status_code == 200 and r.json()["ai_paused"] == "paused" and raw.calls == 0


@pytest.mark.parametrize("path", ["/v1/check/photo/preview", "/v1/check/photo"])
def test_photo_check_fails_closed_as_ai_paused_and_returns_the_unit(app, monkeypatch, path):
    c, h, raw = app
    monkeypatch.setenv("PREPZY_AI_TOKENS_DAILY_FREE", "10")
    before = _used(c, h)
    r = c.post(path, headers=h, data={"cartridge": "sat_math", "question_id": "sat-alg-001"},
               files={"photos": ("a.png", _png(), "image/png")})
    assert r.status_code == 503, r.text
    body = r.json()
    assert body["code"] == "ai_paused" and body["reason"] == "budget_daily" and body["check_refunded"] is True
    assert body["resets_at"].endswith("T00:00:00Z") and "Type your working" in body["detail"]
    assert _used(c, h) == before and raw.calls == 0


def test_a_real_outage_is_still_model_unavailable(app):
    c, h, raw = app
    r = c.post("/v1/check/photo/preview", headers=h, data={"cartridge": "sat_math"},
               files={"photos": ("a.png", _png(), "image/png")})          # the reader finds no working: not a pause
    assert r.status_code == 503 and r.json()["code"] == "model_unavailable"


def test_without_a_refusal_the_result_is_not_labelled(app):
    c, h, _ = app
    r = c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": "sat-alg-001",
                                             "working": "3x = 15\nx = 5\nAnswer: 5"})
    assert r.status_code == 200 and r.json()["ai_paused"] is None
