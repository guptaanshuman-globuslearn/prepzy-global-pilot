"""Retrieval-free tutor for verified SAT/ACT/GRE/GMAT attempts.

This module deliberately imports neither the legacy graph, librarian, Pinecone store nor solver
agent. The only context passed to a model is a server-built Prepzy handoff and the conversation.
"""
from __future__ import annotations

import json
from typing import Any, Protocol

from doubt_solver_app.handoff_adapter import EXAM_CLASSES, to_state
from doubt_solver_app.solution_guard import guard_tutor_reply

SYSTEM = """You are Prepzy's optional exam-mistake tutor. Start at the student's recorded mistake.
Teach only from the question, answer key, and verified worked solution supplied below. Do not use
outside knowledge, retrieval, a solver, or independent calculations. Do not invent facts or
numbers. Do not repeat the student's wrong numeric answer. Use a short, supportive Socratic style:
explain one idea, then ask one focused question that helps the student take the next step. Avoid
stating a final answer unless it is necessary; when you do, it must exactly match the verified key.
Number rule, enforced by code: write NO digits and no number words in your message (no 3, no "three", no 1/2, no equations
with numbers). Refer to quantities in words instead (the total, the first equation, the number of adults, the percentage that was
added) or ask the student to find them. If a sentence must contain a number, it has to be copied word for word, as a whole
sentence, from the question or the verified solution steps. Do not write a worked step the student has not reached.
Return one JSON object with fields: message (string), final_answer (string or null)."""


class TutorProvider(Protocol):
    name: str
    model: str

    def complete_json(self, *, system: str, prompt: str, images=None,
                      max_tokens: int = 2000): ...


class ExamTutor:
    def __init__(self, provider: TutorProvider) -> None:
        self.provider = provider

    @property
    def available(self) -> bool:
        return self.provider is not None

    def respond(self, payload: dict[str, Any], user_message: str,
                history: list[dict[str, str]] | None = None, *, max_tokens: int = 700) -> dict[str, Any]:
        exam = str(payload.get("exam") or "").upper()
        if exam not in EXAM_CLASSES:
            raise ValueError("Talk it through is only enabled for SAT, ACT, GRE and GMAT items")
        state = to_state(payload)
        context = {
            "exam": exam,
            "verified_handoff_context": state["db_context"],
            "verified_answer_key": payload.get("correct_answer"),
            "verified_solution_steps": payload.get("reference_solution"),
            "misconception_id": payload.get("misconception"),
            "misconception_name": payload.get("misconception_name"),
            "corrected_step": payload.get("corrected_step"),
        }
        conversation = (history or [])[-8:]
        prompt = json.dumps({"trusted_context": context, "conversation": conversation,
                             "student_message": user_message}, ensure_ascii=False)
        try:
            response = self.provider.complete_json(system=SYSTEM, prompt=prompt, max_tokens=int(max_tokens))
        except Exception:
            fallback, _, _ = guard_tutor_reply(payload, "", None)
            return {"message": fallback, "guarded": True, "guard_reason": "provider_error",
                    "provider": self.provider.name, "model": self.provider.model,
                    "input_tokens": 0, "output_tokens": 0, "accepted_model_reply": False}
        out = response.payload if isinstance(response.payload, dict) else {}
        message = out.get("message")
        final_answer = out.get("final_answer")
        if final_answer is not None and not isinstance(final_answer, (str, int, float)):
            message, _, _ = guard_tutor_reply(payload, "", None)
            return {"message": message, "guarded": True, "guard_reason": "invalid_final_answer_shape",
                    "provider": response.usage.provider or self.provider.name,
                    "model": response.usage.model or self.provider.model,
                    "input_tokens": int(response.usage.input_tokens),
                    "output_tokens": int(response.usage.output_tokens), "accepted_model_reply": False}
        if not isinstance(message, str) or not message.strip():
            message, accepted, reason = guard_tutor_reply(payload, "", None)
            return {"message": message, "guarded": True, "guard_reason": "invalid_model_shape",
                    "provider": response.usage.provider or self.provider.name,
                    "model": response.usage.model or self.provider.model,
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens,
                    "accepted_model_reply": False}
        checked, accepted, reason = guard_tutor_reply(payload, message, final_answer)
        usage = response.usage
        return {"message": checked, "guarded": not accepted, "guard_reason": reason,
                "provider": usage.provider or self.provider.name,
                "model": usage.model or self.provider.model,
                "input_tokens": int(usage.input_tokens), "output_tokens": int(usage.output_tokens),
                "accepted_model_reply": accepted}
