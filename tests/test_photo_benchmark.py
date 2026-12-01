import json
from types import SimpleNamespace

from prepzy_check.photo_benchmark import run_photo_benchmark


class FakeChecker:
    def check(self, request):
        assert request.images
        if request.question_id == "clean":
            return SimpleNamespace(
                lines=[SimpleNamespace(text="x + 1 = 3"), SimpleNamespace(text="x = 2")],
                first_wrong_step=None, verdict="correct",
            )
        return SimpleNamespace(
            lines=[SimpleNamespace(text="3x + 5 = 20"), SimpleNamespace(text="3x = 16")],
            first_wrong_step=SimpleNamespace(basis="proof", line_number=2),
            verdict="incorrect",
        )


def test_photo_benchmark_reports_reading_false_wrong_and_localisation(tmp_path):
    (tmp_path / "clean.jpg").write_bytes(b"clean")
    (tmp_path / "wrong.jpg").write_bytes(b"wrong")
    manifest = tmp_path / "manifest.jsonl"
    cases = [
        {"case_id": "clean-1", "cartridge": "sat_math", "question_id": "clean",
         "images": ["clean.jpg"], "expected_lines": ["x + 1 = 3", "x = 2"],
         "expected_wrong": False, "expected_first_wrong_line": None},
        {"case_id": "wrong-1", "cartridge": "sat_math", "question_id": "wrong",
         "images": ["wrong.jpg"], "expected_lines": ["3x + 5 = 20", "3x = 16"],
         "expected_wrong": True, "expected_first_wrong_line": 2},
    ]
    manifest.write_text("\n".join(json.dumps(c) for c in cases), encoding="utf-8")
    report = run_photo_benchmark(FakeChecker(), manifest, tmp_path)
    assert report["cases"] == 2
    assert report["character_error_rate"] == 0
    assert report["line_exact_match_rate"] == 1
    assert report["solution_exact_match_rate"] == 1
    assert report["false_proven_wrong_rate_on_clean_cases"] == 0
    assert report["first_wrong_line_localisation_accuracy"] == 1
    assert report["abstention_rate"] == 0


def test_photo_benchmark_rejects_paths_outside_image_directory(tmp_path):
    outside = tmp_path.parent / "not_for_benchmark.jpg"
    outside.write_bytes(b"not a real student photo")
    manifest = tmp_path / "manifest.jsonl"
    manifest.write_text(json.dumps({
        "case_id": "bad", "cartridge": "sat_math", "images": ["../not_for_benchmark.jpg"],
        "expected_lines": ["1+1=2"], "expected_wrong": False,
    }), encoding="utf-8")
    from prepzy_check.photo_benchmark import PhotoBenchmarkError
    import pytest
    with pytest.raises(PhotoBenchmarkError, match="stay inside"):
        run_photo_benchmark(FakeChecker(), manifest, tmp_path)
