"""Evaluate handwriting transcription and proof-checking on labelled real-photo cases.

Manifest JSONL schema (one case per line)::

    {"case_id":"p001", "cartridge":"sat_math", "question_id":"sat-alg-001",
     "images":["p001-1.jpg"], "expected_lines":["3x+5=20", "3x=15", "x=5"],
     "expected_wrong":false, "expected_first_wrong_line":null}

Paths are relative to ``image_dir``. This module deliberately contains no sample student
photos; an institution must supply consented, labelled data before accuracy can be measured.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Any

from prepzy_check.checker import CheckRequest, Checker


class PhotoBenchmarkError(ValueError):
    pass


def _normalise(text: str) -> str:
    return "".join(unicodedata.normalize("NFKC", text).split())


def _edit_distance(a: str, b: str) -> int:
    """Levenshtein distance with linear memory."""
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def _wilson(successes: int, total: int, z: float = 1.96) -> list[float] | None:
    """Two-sided 95% Wilson confidence interval for a binomial proportion."""
    if total <= 0:
        return None
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * ((p * (1 - p) / total + z * z / (4 * total * total)) ** 0.5) / denom
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def run_photo_benchmark(checker: Checker, manifest_path: str | Path,
                        image_dir: str | Path) -> dict[str, Any]:
    """Run the supplied labelled image cases through the complete Checker pipeline.

    The report measures recognition and the first proven wrong line separately. A benchmark
    sample is never silently dropped: malformed manifest rows, missing images or reader errors
    raise ``PhotoBenchmarkError`` with the source line so the data can be corrected.
    """
    manifest = Path(manifest_path)
    root = Path(image_dir).resolve()
    per_case: list[dict[str, Any]] = []
    char_errors = expected_chars = line_hits = expected_line_count = 0
    solution_exact = false_proven_wrong = clean_cases = 0
    wrong_line_hits = wrong_line_cases = 0
    abstentions = 0

    for source_line, raw in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        try:
            item = json.loads(raw)
            case_id = str(item["case_id"])
            cartridge = str(item["cartridge"])
            image_names = item["images"]
            expected_lines = item["expected_lines"]
            if not isinstance(image_names, list) or not 1 <= len(image_names) <= 4:
                raise ValueError("images must contain 1 to 4 paths")
            if not isinstance(expected_lines, list) or not expected_lines:
                raise ValueError("expected_lines must be a non-empty list")
            image_bytes = []
            for name in image_names:
                path = (root / str(name)).resolve()
                if root not in path.parents:
                    raise ValueError("image path must stay inside image_dir")
                if not path.is_file():
                    raise ValueError(f"missing image: {name}")
                image_bytes.append(path.read_bytes())
            expected_wrong = item.get("expected_wrong")
            if not isinstance(expected_wrong, bool):
                raise ValueError("expected_wrong must be true or false")
            expected_first = item.get("expected_first_wrong_line")
            if expected_first is not None and (not isinstance(expected_first, int) or expected_first < 1):
                raise ValueError("expected_first_wrong_line must be a positive 1-based integer or null")
        except (KeyError, TypeError, ValueError, OSError) as exc:
            raise PhotoBenchmarkError(f"manifest line {source_line}: {exc}") from exc

        try:
            result = checker.check(CheckRequest(
                cartridge=cartridge,
                question_id=item.get("question_id"),
                question_text=item.get("question_text"),
                images=image_bytes,
            ))
        except Exception as exc:
            raise PhotoBenchmarkError(f"case {case_id!r} at manifest line {source_line}: {exc}") from exc

        actual = [line.text for line in result.lines]
        exp_norm = [_normalise(str(line)) for line in expected_lines]
        act_norm = [_normalise(str(line)) for line in actual]
        exp_joined, act_joined = "\n".join(exp_norm), "\n".join(act_norm)
        char_errors += _edit_distance(exp_joined, act_joined)
        expected_chars += len(exp_joined)
        exact_lines = sum(i < len(act_norm) and act_norm[i] == line
                          for i, line in enumerate(exp_norm))
        line_hits += exact_lines
        expected_line_count += len(exp_norm)
        exact_solution = act_norm == exp_norm
        solution_exact += int(exact_solution)

        predicted = result.first_wrong_step
        predicted_proven = bool(predicted and predicted.basis == "proof")
        if not expected_wrong:
            clean_cases += 1
            false_proven_wrong += int(predicted_proven)
        if expected_first is not None:
            wrong_line_cases += 1
            wrong_line_hits += int(bool(predicted_proven and predicted.line_number == expected_first))
        if result.verdict in {"confirm_reading", "needs_review", "no_answer"}:
            abstentions += 1

        per_case.append({
            "case_id": case_id,
            "line_exact_matches": exact_lines,
            "expected_lines": len(exp_norm),
            "solution_exact": exact_solution,
            "verdict": result.verdict,
            "predicted_first_wrong_line": predicted.line_number if predicted_proven else None,
            "expected_first_wrong_line": expected_first,
        })

    n = len(per_case)
    if n == 0:
        raise PhotoBenchmarkError("manifest contains no benchmark cases")
    return {
        "cases": n,
        "character_error_rate": round(char_errors / max(1, expected_chars), 4),
        "line_exact_match_rate": round(line_hits / max(1, expected_line_count), 4),
        "solution_exact_match_rate": round(solution_exact / n, 4),
        "false_proven_wrong_rate_on_clean_cases": round(false_proven_wrong / clean_cases, 4)
            if clean_cases else None,
        "false_proven_wrong_95pct_wilson": _wilson(false_proven_wrong, clean_cases),
        "first_wrong_line_localisation_accuracy": round(wrong_line_hits / wrong_line_cases, 4)
            if wrong_line_cases else None,
        "abstention_rate": round(abstentions / n, 4),
        "clean_cases": clean_cases,
        "labelled_wrong_step_cases": wrong_line_cases,
        "per_case": per_case,
    }
