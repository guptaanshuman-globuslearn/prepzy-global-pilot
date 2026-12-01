"""Model provider interface.

The engine never depends on a specific AI vendor. Each provider turns a prompt plus optional
images into a JSON object. Swap providers through configuration; the benchmark decides which
model is used for which role.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class ImageInput:
    data: bytes
    media_type: str = "image/jpeg"


@dataclass
class ModelUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    # 1.0.23: who actually answered this call (not only who was configured): the provider and
    # model of the call, the role it served, and whether a fallback vendor answered
    provider: str = ""
    model: str = ""
    role: str = ""
    fallback: bool = False
    # 1.0.24: where in the script this call worked (None when not tied to one page/line/question)
    # and how many attempts the retry layer needed. Every field is set on the usage object that
    # the call itself returned, never read back from a provider or reader instance.
    page: int | None = None
    line: int | None = None
    question: int | None = None
    attempts: int = 1
    # 1.0.27: True when this record stands for a page reading reused from the reading cache
    # (no provider call was made for it)
    cache_hit: bool = False
    # Round 4 (Models): the model id the provider's response itself named ("" when it named none). For an
    # undated alias (gpt-6-luna) this is the snapshot that actually answered; ai_cost.py records it per call.
    resolved_model: str = ""

    def record(self) -> dict[str, object]:
        extra: dict[str, object] = {"cache_hit": True} if self.cache_hit else {}
        if self.resolved_model:
            extra["resolved_model"] = self.resolved_model
        return {**extra, "role": self.role or None, "provider": self.provider or None,
                "model": self.model or None, "fallback": self.fallback,
                "page": self.page, "line": self.line, "question": self.question,
                "attempts": self.attempts,
                "latency_ms": self.latency_ms, "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens}


@dataclass
class UsageLog:
    """Every AI call that contributed to one step of a check, one record per call (1.0.24).

    Readers and the pipeline return one of these from the call itself, so parallel page reads,
    secondary readers and adjudicators each keep their own record."""

    calls: list[ModelUsage] = field(default_factory=list)

    @property
    def input_tokens(self) -> int:
        return sum(c.input_tokens for c in self.calls)

    @property
    def output_tokens(self) -> int:
        return sum(c.output_tokens for c in self.calls)

    @property
    def latency_ms(self) -> int:
        return sum(c.latency_ms for c in self.calls)

    def extend(self, other: UsageLog | ModelUsage | None) -> UsageLog:
        self.calls.extend(as_calls(other))
        return self


def as_calls(usage: UsageLog | ModelUsage | None) -> list[ModelUsage]:
    """The call records in what a reader returned: a UsageLog, or (older readers, test doubles)
    a single ModelUsage for a single call."""
    if usage is None:
        return []
    if isinstance(usage, UsageLog):
        return list(usage.calls)
    return [usage]


@dataclass
class ModelResponse:
    payload: dict[str, Any]
    usage: ModelUsage = field(default_factory=ModelUsage)
    raw_text: str = ""


class ProviderError(RuntimeError):
    """The provider failed or returned something that is not the requested JSON."""


class UnreadableInputError(ProviderError):
    """The reader completed, but could not find usable student working in the supplied image."""


class ModelProvider(Protocol):
    name: str

    def complete_json(
        self,
        *,
        system: str,
        prompt: str,
        images: list[ImageInput] | None = None,
        max_tokens: int = 2000,
    ) -> ModelResponse: ...


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def extract_json(text: str) -> dict[str, Any]:
    """Parse a JSON object from model output, tolerating code fences and leading prose."""
    cleaned = _FENCE.sub("", text.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ProviderError("no JSON object in model output")
    try:
        value = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ProviderError(f"invalid JSON from model: {exc}") from exc
    if not isinstance(value, dict):
        raise ProviderError("model output is not a JSON object")
    return value
