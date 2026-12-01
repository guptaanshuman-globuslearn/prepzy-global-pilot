"""Model judge: decides which lines are wrong and explains why, in student language."""

from __future__ import annotations

from engine.domain.models import JudgeResult, JudgeStepVerdict, ParsedWorking
from engine.domain.taxonomy import parse_error_type
from engine.prompts import load_prompt
from engine.providers.base import ModelProvider, ModelUsage, ProviderError


def _fill(template: str, **values: str) -> str:
    # str.format would clash with the JSON braces in the prompt, so replace named slots only.
    for key, value in values.items():
        template = template.replace("{" + key + "}", value)
    return template


def render_working(working: ParsedWorking) -> str:
    return "\n".join(f"line {s.index}: {s.latex}" for s in sorted(working.steps,
                                                                    key=lambda s: s.index))


class StepJudge:
    def __init__(self, provider: ModelProvider) -> None:
        self._provider = provider
        self._template = load_prompt("judge_steps")
        self.name = getattr(provider, "name", "judge")

    def judge(self, working: ParsedWorking, *, subject: str, board: str = "CBSE"
              ) -> tuple[JudgeResult, ModelUsage]:
        prompt = _fill(self._template, board=board, subject=subject,
                       question=working.question_text or "(not provided)",
                       working=render_working(working))
        response = self._provider.complete_json(system="Return only JSON.", prompt=prompt)
        payload = response.payload
        if not isinstance(payload, dict):
            raise ProviderError("judge returned a JSON value that is not an object")
        raw_steps = payload.get("steps", [])
        if not isinstance(raw_steps, list):
            raise ProviderError("judge returned steps in the wrong shape")

        expected = sorted(s.index for s in working.steps)
        expected_set = set(expected)
        valid: dict[int, JudgeStepVerdict] = {}
        invalid: set[int] = set()
        complete = True
        for item in raw_steps:
            if not isinstance(item, dict):
                complete = False
                continue
            index = item.get("index")
            if type(index) is not int or index not in expected_set:
                complete = False
                continue
            if index in valid or index in invalid:
                valid.pop(index, None)
                invalid.add(index)
                complete = False
                continue
            correct = item.get("correct")
            uncertain = item.get("uncertain", False)
            reason, hint = item.get("reason", ""), item.get("hint", "")
            if (type(correct) is not bool or type(uncertain) is not bool
                    or not isinstance(reason, str) or not isinstance(hint, str)):
                invalid.add(index)
                complete = False
                continue
            if uncertain:
                # Do not turn uncertain model output into a definite correct/incorrect verdict.
                valid[index] = JudgeStepVerdict(index=index, correct=True, uncertain=True,
                                                error_type=None,
                                                reason=reason[:300] or "The judge is uncertain.",
                                                hint=hint[:300])
            else:
                valid[index] = JudgeStepVerdict(
                    index=index, correct=correct,
                    error_type=None if correct else parse_error_type(item.get("error_type")),
                    reason=reason[:300], hint=hint[:300])

        verdicts: list[JudgeStepVerdict] = []
        for index in expected:
            if index not in valid or index in invalid:
                complete = False
                verdicts.append(JudgeStepVerdict(
                    index=index, correct=True, uncertain=True, error_type=None,
                    reason="No single valid verdict was returned for this line; review required."))
            else:
                verdicts.append(valid[index])
        raw_tags = payload.get("concept_tags", [])
        if not isinstance(raw_tags, list):
            raw_tags = []
        tags = [t.strip()[:60] for t in raw_tags if isinstance(t, str) and t.strip()][:8]
        return JudgeResult(steps=verdicts, concept_tags=tags, complete=complete), response.usage
