from __future__ import annotations

import json
from typing import Any

from engine.providers.base import ModelProvider, ProviderError
from .models import EnglishTask
from .rubrics import RUBRICS, SCORE_BOUNDS


class LLMEnglishScorer:
    """Strict analytic scorer. It never converts its own output into an official score."""

    def __init__(self, llm: ModelProvider) -> None:
        self.llm = llm

    def score(self, task: EnglishTask, response: str) -> dict[str, Any]:
        criteria = RUBRICS[task]
        lo, hi = SCORE_BOUNDS[task]
        prompt = {
            "task": task.value,
            "response": response,
            "criteria": list(criteria),
            "score_range": [lo, hi],
            "instructions": [
                "Score only the supplied response; never infer missing content.",
                "Return exactly one criterion object for every requested criterion.",
                "Each criterion object must contain score, evidence, confidence.",
                "Evidence must be short excerpts copied exactly from the response whenever possible.",
                "Return overall only after independently scoring every criterion.",
                "Never claim this is an official IELTS or TOEFL result."
            ]
        }
        result = self.llm.complete_json(
            system="You are a calibrated English assessment model. Follow the rubric exactly. Return JSON only.",
            prompt=json.dumps(prompt, ensure_ascii=False), max_tokens=2200).payload
        if not isinstance(result.get("overall"), (int, float)):
            raise ProviderError("English scorer omitted numeric overall score")
        raw = result.get("criteria")
        if not isinstance(raw, dict) or set(raw) != set(criteria):
            raise ProviderError("English scorer criteria do not exactly match the task rubric")
        for name in criteria:
            item = raw[name]
            if not isinstance(item, dict) or not isinstance(item.get("score"), (int, float)):
                raise ProviderError(f"criterion {name!r} is malformed")
            if not isinstance(item.get("evidence"), list) or not item["evidence"]:
                raise ProviderError(f"criterion {name!r} has no evidence")
        return result
