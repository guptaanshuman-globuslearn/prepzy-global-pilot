"""Production-grade English assessment primitives for Prepzy English.

Supports IELTS Academic/General and the post-21-Jan-2026 TOEFL task taxonomy. Objective
sections are scored deterministically from item responses; productive tasks require calibrated
model evidence and speaking requires validated audio evidence.
"""
from .models import AudioEvidence, CriterionScore, EnglishScore, EnglishSection, EnglishTask, ObjectiveItem, ObjectiveSectionScore
from .scoring import ielts_overall_band, ielts_writing_band, score_objective_section, score_submission, validate_audio_evidence

__all__ = ["AudioEvidence", "CriterionScore", "EnglishScore", "EnglishSection", "EnglishTask",
           "ObjectiveItem", "ObjectiveSectionScore", "ielts_overall_band", "ielts_writing_band",
           "score_objective_section", "score_submission", "validate_audio_evidence"]
