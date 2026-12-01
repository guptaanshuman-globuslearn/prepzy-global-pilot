"""Unified Prepzy Global exam intelligence layer.

Shared infrastructure for SAT, GRE, GMAT, IELTS and TOEFL across quantitative
and language/verbal domains. Exam-specific engines remain responsible for their
own scoring rules; this package owns stable IDs, skill metadata, mastery updates,
and next-best-skill selection.
"""
from .taxonomy import EXAM_SKILLS, Exam, Domain, Skill
from .mastery import MasteryState, MasteryUpdate, update_mastery, recommend_skill
from .attempts import Attempt, AttemptResult

__all__ = [
    "EXAM_SKILLS", "Exam", "Domain", "Skill", "MasteryState", "MasteryUpdate",
    "update_mastery", "recommend_skill", "Attempt", "AttemptResult",
]
