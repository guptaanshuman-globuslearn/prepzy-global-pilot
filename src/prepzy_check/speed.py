"""Speed coaching: on SAT, GRE and GMAT the score is right answers per minute.

A correct answer that took eight lines, or twice the exam's pace, is a lost minute on test day.
These notes are advice, never a verdict, so they can come from simple rules.
"""

from __future__ import annotations

from prepzy_check.answers import is_answer_line
from prepzy_check.cartridge import Question

# seconds per question in the current formats
PACE = {
    "SAT": 35 * 60 / 22,        # digital SAT Math module: 22 questions in 35 minutes
    "GRE": 47 * 60 / 27,        # GRE Quant: 27 questions, 47 minutes (two sections)
    "GMAT": 45 * 60 / 21,       # GMAT Quantitative Reasoning: 21 questions, 45 minutes
    "ACT": 50 * 60 / 45,        # enhanced ACT Math: 45 questions, 50 minutes
}


def coaching(question: Question | None, lines: list[str], verdict: str,
             seconds: float | None = None) -> list[str]:
    notes: list[str] = []
    if question is None:
        return notes
    maths = [line for line in lines if not is_answer_line(line)]
    reference = [line for line in question.solution if not is_answer_line(line)]
    if verdict == "correct" and question.faster_method and len(maths) > len(reference) + 1:
        notes.append(f"Correct, in {len(maths)} lines. Faster: {question.faster_method}")
    pace = PACE.get(question.exam)
    if seconds is not None and pace:
        if seconds > 1.5 * pace:
            notes.append(f"You took {seconds:.0f}s; test pace is about {pace:.0f}s per question."
                         + (f" Try: {question.faster_method}" if question.faster_method else ""))
        elif verdict == "incorrect" and seconds < 0.35 * pace:
            notes.append(f"You answered in {seconds:.0f}s. Rushing costs more than it saves "
                         "here: reread what the question asks before answering.")
    return notes
