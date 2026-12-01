from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence

from .calibration import CalibrationGate
from .models import AudioEvidence, CriterionScore, EnglishScore, EnglishSection, EnglishTask, ObjectiveItem, ObjectiveSectionScore
from .rubrics import MIN_WORDS, OBJECTIVE_TASKS, RUBRICS, SCORE_BOUNDS, SPEAKING_TASKS

_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_SENTENCE = re.compile(r"[^.!?]+[.!?]", re.S)


def _words(text: str) -> list[str]:
    return _WORD.findall(text)


def deterministic_text_checks(text: str) -> dict[str, float | int | bool | str]:
    words = _words(text)
    sentences = _SENTENCE.findall(text)
    unique = len({w.lower() for w in words})
    paragraphs = [p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    return {
        "word_count": len(words),
        "sentence_count": len(sentences) or (1 if words else 0),
        "lexical_diversity": round(unique / len(words), 4) if words else 0.0,
        "avg_sentence_words": round(len(words) / max(1, len(sentences)), 2),
        "paragraph_count": len(paragraphs),
        "nonempty": bool(text.strip()),
    }


def _valid_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _validate_model_scores(task: EnglishTask, model_scores: Mapping[str, object]) -> tuple[bool, str | None]:
    required = set(RUBRICS.get(task, ()))
    if not required:
        return False, "No analytic rubric is defined for this task."
    raw_criteria = model_scores.get("criteria")
    if not isinstance(raw_criteria, Mapping) or set(raw_criteria) != required:
        return False, f"Scoring model criteria must exactly match {sorted(required)}."
    lo, hi = SCORE_BOUNDS[task]
    overall = model_scores.get("overall")
    if not _valid_number(overall) or not lo <= float(overall) <= hi:
        return False, f"Overall score is outside the permitted task scale {lo}-{hi}."
    for name in required:
        value = raw_criteria[name]
        if not isinstance(value, Mapping) or not _valid_number(value.get("score")) or not lo <= float(value["score"]) <= hi:
            return False, f"Criterion '{name}' has an invalid score."
    return True, None


def _evidence_quality(model_scores: Mapping[str, object], response: str) -> float:
    criteria = model_scores.get("criteria")
    if not isinstance(criteria, Mapping):
        return 0.0
    checks = []
    lower = response.lower()
    for value in criteria.values():
        if not isinstance(value, Mapping):
            checks.append(0.0)
            continue
        ev = value.get("evidence", [])
        if not isinstance(ev, list) or not ev:
            checks.append(0.0)
            continue
        valid = sum(isinstance(x, str) and x.strip() and x.lower() in lower for x in ev)
        checks.append(valid / len(ev))
    return round(sum(checks) / len(checks), 4) if checks else 0.0


def ielts_overall_band(reading: float, listening: float, writing: float, speaking: float) -> float:
    """IELTS overall band: arithmetic mean, rounded to nearest half band with .25/.75 rules."""
    vals = (reading, listening, writing, speaking)
    if any(not _valid_number(v) or not 0 <= float(v) <= 9 for v in vals):
        raise ValueError("IELTS section bands must be finite numbers from 0 to 9")
    return math.floor(sum(vals) * 2 / 4 + 0.5) / 2


def ielts_writing_band(task1_criteria: Mapping[str, float], task2_criteria: Mapping[str, float]) -> float:
    """Calculate Writing band: Task 2 weighted twice Task 1; each task averages four criteria."""
    required1 = {"task_achievement", "coherence_cohesion", "lexical_resource", "grammatical_range_accuracy"}
    required2 = {"task_response", "coherence_cohesion", "lexical_resource", "grammatical_range_accuracy"}
    if set(task1_criteria) != required1 or set(task2_criteria) != required2:
        raise ValueError("IELTS Writing criteria are incomplete or contain unknown criteria")
    t1 = sum(float(v) for v in task1_criteria.values()) / 4
    t2 = sum(float(v) for v in task2_criteria.values()) / 4
    if any(not 0 <= v <= 9 for v in (*task1_criteria.values(), *task2_criteria.values())):
        raise ValueError("IELTS criteria must be 0-9")
    return math.floor(((t1 + 2 * t2) / 3) * 2 + 0.5) / 2


# Indicative raw-score (out of 40) to band tables for IELTS practice sets, as commonly
# published for Listening and Academic Reading. Official conversion varies slightly by test
# version, so the result is labelled indicative, never official.
_IELTS_BANDS = {
    "ielts_listening": [(39, 9.0), (37, 8.5), (35, 8.0), (32, 7.5), (30, 7.0), (26, 6.5),
                        (23, 6.0), (18, 5.5), (16, 5.0), (13, 4.5), (10, 4.0), (8, 3.5),
                        (6, 3.0), (4, 2.5), (0, 0.0)],
    "ielts_reading": [(39, 9.0), (37, 8.5), (35, 8.0), (33, 7.5), (30, 7.0), (27, 6.5),
                      (23, 6.0), (19, 5.5), (15, 5.0), (13, 4.5), (10, 4.0), (8, 3.5),
                      (6, 3.0), (4, 2.5), (0, 0.0)],
}


def indicative_ielts_band(task: EnglishTask, raw: int, out_of: int) -> float | None:
    """Band for a full 40-question practice set; None for other lengths or tasks."""
    table = _IELTS_BANDS.get(task.value)
    if table is None or out_of != 40 or not 0 <= raw <= 40:
        return None
    return next(band for floor, band in table if raw >= floor)


def score_objective_section(task: EnglishTask, items: Sequence[ObjectiveItem], *, reported_score: float | None = None) -> ObjectiveSectionScore:
    if task not in OBJECTIVE_TASKS:
        raise ValueError(f"{task.value} is not an objective section")
    if not items:
        raise ValueError("at least one item is required")
    raw = sum(1 for item in items if item.correct)
    max_score = len(items)
    section = EnglishSection.READING if "reading" in task.value else EnglishSection.LISTENING
    scale = "ielts_9_band" if task.value.startswith("ielts") else "toefl_1_6"
    if reported_score is not None and not (0 <= reported_score <= 9 if scale == "ielts_9_band" else 1 <= reported_score <= 6):
        raise ValueError("reported score is outside the task scale")
    if reported_score is None and scale == "ielts_9_band":
        reported_score = indicative_ielts_band(task, raw, max_score)
    return ObjectiveSectionScore(section=section, raw_score=raw, max_score=max_score,
                                 proportion=raw / max_score, reported_score=reported_score,
                                 score_scale=scale, items=list(items))


def validate_audio_evidence(audio: AudioEvidence) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if audio.media_type not in {"audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp4", "audio/webm", "audio/ogg"}:
        reasons.append("Unsupported audio media type.")
    if audio.transcript_confidence < 0.90:
        reasons.append("Transcript confidence is below 0.90.")
    if audio.speech_quality < 0.90:
        reasons.append("Speech quality is below 0.90.")
    if audio.silence_ratio > 0.45:
        reasons.append("Audio contains excessive silence.")
    return not reasons, reasons


def score_submission(task: EnglishTask, text: str, *, model_scores: Mapping[str, object] | None = None,
                     calibration_ok: bool = False, calibration_version: str | None = None,
                     model_version: str | None = None, gate: CalibrationGate | None = None,
                     evidence_quality: float | None = None) -> EnglishScore:
    text = text.strip()
    checks = deterministic_text_checks(text)
    minimum = MIN_WORDS.get(task, 1)
    if task in MIN_WORDS and checks["word_count"] < minimum:
        return EnglishScore(task=task, status="invalid", score_scale="task_native",
                            deterministic_checks=checks,
                            reasons=[f"Response is below the minimum recommended length ({minimum} words)."])
    if task in SPEAKING_TASKS:
        return EnglishScore(task=task, status="abstain", score_scale="task_native",
                            deterministic_checks=checks,
                            reasons=["Speaking tasks require validated audio evidence; text-only scoring is disabled."])
    if task in OBJECTIVE_TASKS:
        return EnglishScore(task=task, status="invalid", score_scale="task_native",
                            deterministic_checks=checks,
                            reasons=["Objective Reading/Listening tasks require item-level responses, not a free-text essay."])
    if not model_scores:
        return EnglishScore(task=task, status="abstain", score_scale="task_native", deterministic_checks=checks,
                            reasons=["No calibrated scoring model supplied."])
    valid, reason = _validate_model_scores(task, model_scores)
    if not valid:
        return EnglishScore(task=task, status="abstain", score_scale="task_native", deterministic_checks=checks,
                            reasons=[reason or "Invalid model output."], model_version=model_version,
                            calibration_version=calibration_version)
    if not calibration_ok or gate is None:
        return EnglishScore(task=task, status="abstain", score_scale="task_native", deterministic_checks=checks,
                            reasons=["Scoring model is not yet calibrated to the required release gate."],
                            model_version=model_version, calibration_version=calibration_version)
    eq = evidence_quality if evidence_quality is not None else _evidence_quality(model_scores, text)
    if eq < 0.75:
        return EnglishScore(task=task, status="abstain", score_scale="task_native", deterministic_checks=checks,
                            reasons=["Model evidence is insufficiently grounded in the submitted response."],
                            model_version=model_version, calibration_version=calibration_version, evidence_quality=eq)
    criteria = []
    raw_criteria = model_scores.get("criteria")
    assert isinstance(raw_criteria, Mapping)
    for k in sorted(raw_criteria):
        v = raw_criteria[k]
        assert isinstance(v, Mapping)
        criteria.append(CriterionScore(name=k, score=float(v["score"]),
                                       evidence=[str(x) for x in v.get("evidence", [])],
                                       confidence=float(v.get("confidence", 0.0))))
    return EnglishScore(task=task, status="released", score=float(model_scores["overall"]), score_scale="task_native",
                        criteria=criteria, deterministic_checks=checks, model_version=model_version,
                        calibration_version=calibration_version, evidence_quality=eq)
