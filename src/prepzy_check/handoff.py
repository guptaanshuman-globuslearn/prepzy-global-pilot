"""The handoff to the step-by-step doubt solver (a separate codebase).

When a check comes back `incorrect`, the student gets a "Get step-by-step help" button. This
module builds what that button sends: everything the doubt solver needs to start a guided
walkthrough at the right place, with no need to call back into this service.

Contract (version "1"), JSON:

    {
      "contract": "prepzy.doubt_solver.handoff/1",
      "check_id": "...",
      "exam": "SAT", "cartridge": "sat_math", "question_id": "sat-psda-001",
      "content_area": "Problem-Solving and Data Analysis",
      "skill": "percentages", "skill_name": "Percentages",
      "answer_format": "multiple_choice",
      "question": "...", "choices": {"A": "32", ...},
      "correct_answer": "C (50)",
      "student_lines": ["20% of 40 = 8", "40 + 8 = 48", "Answer: B"],
      "student_answer": "B",
      "first_wrong_step": {"index": 0, "line_number": 1, "text": "...", "basis": "known_trap",
                           "error_type": "concept", "reason": "..."},
      "corrected_step": "0.8P = 40",
      "reference_solution": ["Let P be the original price.", ...]
    }

How it is delivered is configuration, not code:

  DOUBT_SOLVER_URL unset   the payload is returned inside the check result (`doubt_solver`)
                           and the web page shows it; nothing leaves this service.
  DOUBT_SOLVER_URL set     the web page's button POSTs the payload to that URL (from the
                           browser) and opens the walkthrough the doubt solver returns.

The student's lines are included because the doubt solver must start from their own working.
They are a minor's data in many cases: send them only to a doubt solver covered by the same
data rules (see docs/07_DOUBT_SOLVER_HANDOFF.md).
"""

from __future__ import annotations

import os
from typing import Any

from prepzy_check.result import CheckResult

CONTRACT = "prepzy.doubt_solver.handoff/1"
# The exams whose wrong attempts can open "Talk it through". These two constants are owned here, inside the
# installed package; doubt_solver_app/handoff_adapter.py (the receiving side, a top-level folder that is not part
# of the wheel) holds the same values, and tests/test_v19_handoff_integration.py fails if they ever differ.
EXAM_CLASSES = frozenset({"SAT", "GRE", "GMAT", "ACT"})


def build_handoff(result: CheckResult, student_lines: list[str]) -> dict[str, Any]:
    q = result.question
    step = result.first_wrong_step
    payload: dict[str, Any] = {
        "contract": CONTRACT,
        "check_id": result.check_id,
        "exam": q.exam,
        "cartridge": q.cartridge,
        "question_id": q.question_id,
        "content_area": q.content_area,
        "skill": q.skill,
        "skill_name": q.skill_name,
        "answer_format": q.answer_format,
        "question": q.question,
        "choices": q.choices,
        "correct_answer": result.explanation.correct_answer if result.explanation else None,
        "student_lines": student_lines,
        "student_answer": result.student_answer,
        "first_wrong_step": step.model_dump(include={"index", "line_number", "text", "basis",
                                                     "error_type", "reason", "misconception"}) if step else None,
        "misconception": result.misconception,
        "corrected_step": result.explanation.corrected_step if result.explanation else None,
        "reference_solution": result.explanation.full_solution if result.explanation else [],
    }
    return {"url": os.environ.get("DOUBT_SOLVER_URL") or None, "payload": payload}
