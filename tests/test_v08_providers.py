"""v0.8: real providers, exercised against a mock HTTP transport (no keys, no network)."""

import json

import httpx
import pytest

from engine.providers.base import ImageInput, ProviderError
from engine.providers.http import AnthropicProvider, OpenAIProvider, from_env


def _transport(responses):
    calls = []

    def handler(request):
        calls.append(json.loads(request.content))
        status, body = responses.pop(0)
        return httpx.Response(status, json=body)
    return httpx.MockTransport(handler), calls


def test_anthropic_sends_images_and_parses_json(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    t, calls = _transport([(529, {}), (200, {"content": [{"type": "text",
                           "text": "```json\n{\"lines\": [\"3x = 15\"]}\n```"}],
                           "usage": {"input_tokens": 10, "output_tokens": 5}})])
    p = AnthropicProvider("m", "k", transport=t)
    r = p.complete_json(system="s", prompt="p", images=[ImageInput(b"img", "image/png")])
    assert r.payload == {"lines": ["3x = 15"]} and r.usage.attempts == 2
    assert calls[0]["messages"][0]["content"][0]["source"]["media_type"] == "image/png"


def test_openai_json_mode_and_hard_errors():
    t, calls = _transport([(200, {"choices": [{"message": {"content": "{\"a\": 1}"}}],
                                  "usage": {"prompt_tokens": 3, "completion_tokens": 1}}),
                           (401, {"error": "bad key"})])
    p = OpenAIProvider("m", "k", transport=t)
    assert p.complete_json(system="s", prompt="p").payload == {"a": 1}
    assert calls[0]["response_format"] == {"type": "json_object"}
    with pytest.raises(ProviderError):
        p.complete_json(system="s", prompt="p")


def test_from_env_requires_a_pinned_model():
    assert from_env({}) is None
    with pytest.raises(ValueError):
        from_env({"PREPZY_LLM": "anthropic", "ANTHROPIC_API_KEY": "k"})
    assert from_env({"PREPZY_LLM": "openai", "PREPZY_LLM_MODEL": "m",
                     "OPENAI_API_KEY": "k"}).name == "openai"


def test_openai_reasoning_effort_is_sent_only_when_set():
    """v0.22: gpt-6-luna at low effort (PREPZY_LLM_REASONING_EFFORT)."""
    import json as _json
    import httpx as _httpx
    from engine.providers.http import OpenAIProvider as _P, from_env as _from_env
    seen = []

    def handler(request):
        seen.append(_json.loads(request.content))
        return _httpx.Response(200, json={"choices": [{"message": {"content": "{\"ok\": true}"}}],
                                          "usage": {"prompt_tokens": 1, "completion_tokens": 1}})
    t = _httpx.MockTransport(handler)
    _P("gpt-6-luna", "k", transport=t, reasoning_effort="low").complete_json(system="s", prompt="p")
    _P("gpt-6-luna", "k", transport=t).complete_json(system="s", prompt="p")
    assert seen[0]["reasoning_effort"] == "low" and "reasoning_effort" not in seen[1]
    import pytest as _pytest
    with _pytest.raises(ValueError):
        _P("m", "k", reasoning_effort="turbo")
    p = _from_env({"PREPZY_LLM": "openai", "PREPZY_LLM_MODEL": "gpt-6-luna", "OPENAI_API_KEY": "k",
                   "PREPZY_LLM_REASONING_EFFORT": "low"})
    assert p.reasoning_effort == "low" and p.model == "gpt-6-luna"


def test_plain_text_calls_never_ask_for_json():
    """The study assistant asks for prose: OpenAI refuses JSON mode unless the prompt says "json", and a
    "Return one JSON object" suffix would make Anthropic answer in JSON. Text calls send neither."""
    ok_openai = (200, {"choices": [{"message": {"content": "3 + 4 = 7."}}],
                       "usage": {"prompt_tokens": 3, "completion_tokens": 4}})
    t, calls = _transport([ok_openai])
    r = OpenAIProvider("m", "k", transport=t).complete_text(system="s", prompt="What is 3 + 4?")
    assert r.raw_text == "3 + 4 = 7." and "response_format" not in calls[0]
    t, calls = _transport([(200, {"content": [{"type": "text", "text": "7"}],
                                  "usage": {"input_tokens": 1, "output_tokens": 1}})])
    AnthropicProvider("m", "k", transport=t).complete_text(system="s", prompt="What is 3 + 4?")
    assert "JSON" not in calls[0]["messages"][0]["content"][-1]["text"]
