"""Accept Prepzy Check's handoff (contract prepzy.doubt_solver.handoff/1).

The CBSE/NEET doubt solver started every conversation from a typed query and searched NCERT
indexes for context. For SAT/GRE/GMAT the checker already knows the question, the student's
lines, the first wrong step and a verified solution, so the walkthrough starts AT the
student's mistake with the reference solution, and no retrieval or solver call is needed.
"""

from __future__ import annotations

from typing import Any

CONTRACT = "prepzy.doubt_solver.handoff/1"
EXAM_CLASSES = {"SAT", "GRE", "GMAT", "ACT"}


class HandoffError(ValueError):
    pass


def opening_line(step: dict[str, Any] | None) -> str:
    """Proof -> say it is wrong; otherwise begin with a neutral prompt (never accuse)."""
    if step is None:
        return "Let's work through this one together from the start."
    if step.get("basis") == "answer_choice":
        return "Let's start from the choice you made and unpack the idea behind it."
    n = step.get("line_number")
    if step.get("basis") == "proof":
        return f"Line {n} is where it goes wrong. Let's fix that step together."
    return f"Let's take a closer look at line {n} together."


def to_state(payload: dict[str, Any]) -> dict[str, Any]:
    """Initial graph state for a walkthrough seeded from a check."""
    if payload.get("contract") != CONTRACT:
        raise HandoffError(f"expected contract {CONTRACT}")
    for key in ("exam", "question", "reference_solution"):
        if not payload.get(key):
            raise HandoffError(f"handoff missing '{key}'")
    step = payload.get("first_wrong_step")
    lines = payload.get("student_lines") or []
    context = [f"Question: {payload['question']}"]
    if payload.get("choices"):
        context.append("Choices: " + "; ".join(f"{k}) {v}" for k, v in payload["choices"].items()))
    context.append("Student's working:\n" + "\n".join(f"{i + 1}. {l}" for i, l in enumerate(lines)))
    if payload.get("student_answer") is not None:
        context.append(f"Student's submitted answer: {payload['student_answer']}")
    if payload.get("stimulus"):
        context.append("Source stimulus: " + str(payload["stimulus"]))
    if payload.get("misconception_name"):
        context.append("Misconception: " + str(payload["misconception_name"]))
    if step:
        context.append(f"First wrong step: line {step.get('line_number')} ({step.get('basis')}): "
                       f"{step.get('reason')}")
    if payload.get("corrected_step"):
        context.append(f"Corrected step: {payload['corrected_step']}")
    solution = [{"step_no": i + 1, "title": f"Step {i + 1}", "explanation": text}
                for i, text in enumerate(payload["reference_solution"])]
    return {
        "user_queries": [payload["question"]],
        "class_name": payload["exam"],
        "sub_name": payload.get("content_area") or "MATHEMATICS",
        "db_context": "\n\n".join(context),
        "solution": solution,
        "concept_cards": [],
        "sources": {"Subject": payload.get("skill_name") or payload.get("skill") or ""},
        "conversation_history": [{"role": "assistant", "content": opening_line(step)}],
        "llm_responses": [opening_line(step)],
        "is_first_query": False,
        "cache_hit": True,             # nothing to retrieve or cache: the solution is verified
        "skill": payload.get("skill"),
        "misconception": payload.get("misconception"),
        "correct_answer": payload.get("correct_answer"),
        "student_answer": payload.get("student_answer"),
        "reference_solution": list(payload.get("reference_solution") or []),
    }
