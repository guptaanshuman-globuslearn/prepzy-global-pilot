from prepzy_english.calibration import CalibrationGate, minimum_zero_error_cases, upper_error_bound
from prepzy_english.models import EnglishTask
from prepzy_english.scoring import score_submission


def test_zero_error_sample_size_for_0_005_percent():
    assert 59000 < minimum_zero_error_cases(0.00005, 0.95) < 61000


def test_english_abstains_without_calibration():
    text = "This is a short but sufficiently long response. " * 50
    r = score_submission(EnglishTask.IELTS_WRITING_TASK2, text,
                         model_scores={"overall": 6.5, "grammar": 6.0},
                         calibration_ok=False)
    assert r.status == "abstain"
    assert r.score is None


def test_english_releases_only_with_calibrated_model():
    text = "This is a response with enough words for the task. " * 60
    r = score_submission(EnglishTask.IELTS_WRITING_TASK2, text,
                         model_scores={
                             "overall": 6.5,
                             "criteria": {
                                 "task_response": {"score": 6.5, "evidence": ["response"]},
                                 "coherence_cohesion": {"score": 6.0, "evidence": ["response"]},
                                 "lexical_resource": {"score": 6.0, "evidence": ["response"]},
                                 "grammatical_range_accuracy": {"score": 6.0, "evidence": ["response"]},
                             },
                         },
                         calibration_ok=True, calibration_version="cal-1", gate=CalibrationGate())
    assert r.status == "released"
    assert r.score == 6.5


def test_english_rejects_short_response():
    r = score_submission(EnglishTask.IELTS_WRITING_TASK2, "Too short.",
                         model_scores={"overall": 7, "criteria": {
                             "task_response": {"score": 7, "evidence": ["response"]},
                             "coherence_cohesion": {"score": 7, "evidence": ["response"]},
                             "lexical_resource": {"score": 7, "evidence": ["response"]},
                             "grammatical_range_accuracy": {"score": 7, "evidence": ["response"]},
                         }}, calibration_ok=True)
    assert r.status == "invalid"


def test_nonzero_error_requires_confidence_bound_below_target():
    assert upper_error_bound(0.0, 60000) < 0.00005
    assert upper_error_bound(1 / 60000, 60000) > 0.00005

def test_invalid_model_score_is_abstained():
    text = "This is a sufficiently long response for the assessment task. " * 60
    r = score_submission(EnglishTask.IELTS_WRITING_TASK2, text,
                         model_scores={"overall": 12, "grammar": 7},
                         calibration_ok=True, gate=CalibrationGate())
    assert r.status == "abstain"

def test_speaking_text_only_is_never_scored():
    text = "This is a sufficiently long transcript that should not be treated as audio evidence. " * 20
    r = score_submission(EnglishTask.IELTS_SPEAKING, text,
                         model_scores={"overall": 7, "fluency_coherence": 7},
                         calibration_ok=True, gate=CalibrationGate())
    assert r.status == "abstain"

from prepzy_english.models import AudioEvidence, ObjectiveItem
from prepzy_english.scoring import ielts_overall_band, ielts_writing_band, score_objective_section, validate_audio_evidence
from prepzy_english.session import AdaptiveItem, EnglishAdaptiveSession


def test_ielts_writing_task2_has_double_weight():
    t1 = {"task_achievement": 5, "coherence_cohesion": 5, "lexical_resource": 5, "grammatical_range_accuracy": 5}
    t2 = {"task_response": 7, "coherence_cohesion": 7, "lexical_resource": 7, "grammatical_range_accuracy": 7}
    assert ielts_writing_band(t1, t2) == 6.5


def test_ielts_overall_rounding():
    assert ielts_overall_band(6.5, 6.5, 5.0, 7.0) == 6.5
    assert ielts_overall_band(6.5, 6.5, 5.5, 6.0) == 6.0


def test_objective_sections_are_deterministic():
    r = score_objective_section(EnglishTask.IELTS_READING, [
        ObjectiveItem(id="1", correct=True), ObjectiveItem(id="2", correct=False), ObjectiveItem(id="3", correct=True)
    ])
    assert r.raw_score == 2 and r.max_score == 3 and r.proportion == 2 / 3


def test_speaking_audio_quality_fails_closed():
    audio = AudioEvidence(media_type="audio/wav", duration_seconds=30, sample_rate_hz=16000,
                           channels=1, transcript="hello world", transcript_confidence=0.70,
                           speech_quality=0.95, silence_ratio=0.1)
    ok, reasons = validate_audio_evidence(audio)
    assert not ok and "Transcript confidence" in reasons[0]


def test_adaptive_practice_moves_toward_weakness():
    s = EnglishAdaptiveSession("toefl", "reading")
    s.record(AdaptiveItem("a", 0.5, "vocab"), False)
    assert s.state.next_difficulty() < 0.5
