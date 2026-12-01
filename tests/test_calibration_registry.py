import json
from prepzy_english.registry import CalibrationRegistry


def test_registry_does_not_release_legacy_overall_only_evidence(tmp_path):
    p = tmp_path / "cal.json"
    p.write_text(json.dumps([{
        "task": "ielts_writing_task2", "model_version": "m1", "calibration_version": "c1",
        "n": 60000, "mae": 0.0, "exact_error": 0.0
    }]))
    r = CalibrationRegistry.from_json(p)
    assert r.get("ielts_writing_task2", "m1", criteria=("task_response",)) is None


def test_registry_requires_every_rubric_criterion(tmp_path):
    criteria = {name: {"n": 60000, "mae": 0.0, "exact_error": 0.0}
                for name in ("task_response", "coherence_cohesion", "lexical_resource", "grammatical_range_accuracy")}
    p = tmp_path / "cal.json"
    p.write_text(json.dumps([{
        "task": "ielts_writing_task2", "model_version": "m1", "calibration_version": "c1",
        "n": 60000, "mae": 0.0, "exact_error": 0.0, "criteria": criteria
    }]))
    r = CalibrationRegistry.from_json(p)
    evidence = r.get("ielts_writing_task2", "m1",
                     criteria=tuple(criteria))
    assert evidence is not None and evidence.eligible
