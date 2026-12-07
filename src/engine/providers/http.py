"""Real model providers over plain HTTP (no vendor SDKs): Anthropic and OpenAI.

Until v0.8 the repo shipped only the ModelProvider protocol, so "photograph your working",
LLM question extraction and English scoring could not run at all. Configure one with
environment variables and create_app() wires it in:

    PREPZY_LLM=anthropic            # or openai
    PREPZY_LLM_MODEL=<model id>     # required: pin the exact model you benchmarked
    ANTHROPIC_API_KEY=... / OPENAI_API_KEY=...

Every call: images as base64, JSON-only output parsed with extract_json, retries with backoff
on 429/5xx/timeouts, usage recorded. Student images are sent only to the configured vendor;
use no-retention / zero-data-retention terms for minors (SECURITY.md).
"""

from __future__ import annotations

import base64
import os
import time
from typing import Any

import httpx

from engine.providers.base import ImageInput, ModelResponse, ModelUsage, ProviderError, extract_json

_RETRY = {408, 409, 429, 500, 502, 503, 504, 529}


class _HTTPProvider:
    name = "http"
    url = ""

    def __init__(self, model: str, api_key: str, *, timeout: float = 60.0, retries: int = 2,
                 transport: httpx.BaseTransport | None = None, temperature: float | None = None) -> None:
        if not model:
            raise ValueError("a model id is required (pin the one you benchmarked)")
        if not api_key:
            raise ValueError(f"{self.name}: API key missing")
        self.model = model
        self.temperature = temperature      # sent only when set (v0.19 CMS AI configuration, ai_routing.py)
        self._key = api_key
        self._retries = retries
        self._client = httpx.Client(timeout=timeout, transport=transport)

    def _headers(self) -> dict[str, str]:
        raise NotImplementedError

    def _body(self, system: str, prompt: str, images: list[ImageInput], max_tokens: int,
              want_json: bool = True) -> dict:
        raise NotImplementedError

    def _parse(self, data: dict[str, Any]) -> tuple[str, int, int]:
        raise NotImplementedError

    def _call(self, system: str, prompt: str, images: list[ImageInput] | None,
              max_tokens: int, want_json: bool = True) -> tuple[str, ModelUsage]:
        body = self._body(system, prompt, images or [], max_tokens, want_json)
        if self.temperature is not None:
            body["temperature"] = self.temperature
        started = time.monotonic()
        last: Exception | None = None
        for attempt in range(1, self._retries + 2):
            try:
                r = self._client.post(self.url, headers=self._headers(), json=body)
            except httpx.TransportError as exc:
                last = exc
            else:
                if r.status_code == 200:
                    data = r.json()
                    text, tin, tout = self._parse(data)
                    # both vendors name the model that answered; for an undated alias this is the snapshot
                    resolved = data.get("model") if isinstance(data, dict) else None
                    usage = ModelUsage(input_tokens=tin, output_tokens=tout,
                                       latency_ms=int(1000 * (time.monotonic() - started)),
                                       provider=self.name, model=self.model, attempts=attempt,
                                       resolved_model=str(resolved or "")[:200])
                    return text, usage
                if r.status_code not in _RETRY:
                    raise ProviderError(f"{self.name} HTTP {r.status_code}: {r.text[:200]}")
                last = ProviderError(f"{self.name} HTTP {r.status_code}")
            if attempt <= self._retries:
                time.sleep(min(8.0, 0.5 * 2 ** (attempt - 1)))
        raise ProviderError(f"{self.name} failed after {self._retries + 1} attempts: {last}")

    def complete_json(self, *, system: str, prompt: str, images: list[ImageInput] | None = None,
                      max_tokens: int = 2000) -> ModelResponse:
        text, usage = self._call(system, prompt, images, max_tokens)
        return ModelResponse(extract_json(text), usage, text)

    def complete_text(self, *, system: str, prompt: str, max_tokens: int = 800) -> ModelResponse:
        """Plain-text completion (the study assistant): no JSON is expected or extracted."""
        text, usage = self._call(system, prompt, None, max_tokens, want_json=False)
        return ModelResponse({}, usage, text)


class AnthropicProvider(_HTTPProvider):
    name = "anthropic"
    url = "https://api.anthropic.com/v1/messages"

    def _headers(self) -> dict[str, str]:
        return {"x-api-key": self._key, "anthropic-version": "2023-06-01",
                "content-type": "application/json"}

    def _body(self, system, prompt, images, max_tokens, want_json=True):
        content: list[dict] = [{"type": "image", "source": {
            "type": "base64", "media_type": i.media_type,
            "data": base64.b64encode(i.data).decode()}} for i in images]
        content.append({"type": "text", "text": prompt + ("\n\nReturn one JSON object only." if want_json else "")})
        return {"model": self.model, "max_tokens": max_tokens, "system": system,
                "messages": [{"role": "user", "content": content}]}

    def _parse(self, data):
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        u = data.get("usage") or {}
        return text, int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0))


class OpenAIProvider(_HTTPProvider):
    name = "openai"
    url = "https://api.openai.com/v1/chat/completions"
    EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")

    def __init__(self, model: str, api_key: str, *, reasoning_effort: str | None = None, **kw) -> None:
        super().__init__(model, api_key, **kw)
        effort = (reasoning_effort or "").strip().lower() or None
        if effort is not None and effort not in self.EFFORTS:
            raise ValueError(f"reasoning effort must be one of {', '.join(self.EFFORTS)}")
        self.reasoning_effort = effort       # sent only when set (PREPZY_LLM_REASONING_EFFORT, v0.22)

    def _headers(self) -> dict[str, str]:
        return {"authorization": f"Bearer {self._key}", "content-type": "application/json"}

    def _body(self, system, prompt, images, max_tokens, want_json=True):
        content: list[dict] = [{"type": "text", "text": prompt}]
        content += [{"type": "image_url", "image_url": {
            "url": f"data:{i.media_type};base64,{base64.b64encode(i.data).decode()}"}}
            for i in images]
        body = {"model": self.model, "max_completion_tokens": max_tokens,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": content}]}
        if want_json:                         # plain-text calls (the study assistant) must not force JSON mode
            body["response_format"] = {"type": "json_object"}
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        return body

    def _parse(self, data):
        choices = data.get("choices") or [{}]
        text = (choices[0].get("message") or {}).get("content") or ""
        u = data.get("usage") or {}
        return text, int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0))


def from_env(env: dict[str, str] | None = None) -> _HTTPProvider | None:
    """The provider named by PREPZY_LLM, or None when unset."""
    env = dict(os.environ if env is None else env)
    kind = (env.get("PREPZY_LLM") or "").strip().lower()
    if not kind:
        return None
    model = env.get("PREPZY_LLM_MODEL", "")
    if kind == "anthropic":
        return AnthropicProvider(model, env.get("ANTHROPIC_API_KEY", ""))
    if kind == "openai":
        return OpenAIProvider(model, env.get("OPENAI_API_KEY", ""),
                              reasoning_effort=env.get("PREPZY_LLM_REASONING_EFFORT") or None)
    raise ValueError(f"PREPZY_LLM must be 'anthropic' or 'openai', not {kind!r}")
