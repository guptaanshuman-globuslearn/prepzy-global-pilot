"""The scenario matrix (tests/regression/SCENARIOS.md) names real tests: every `tests/...py::test_...`
reference must exist. A renamed or deleted test fails here until the matrix is corrected."""

import ast
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.regression

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
REF = re.compile(r"`(tests/[A-Za-z0-9_/]+\.py)::(test_[A-Za-z0-9_]+)`")


def _tests_in(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {n.name for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")}


def _refs() -> list[tuple[str, str]]:
    return REF.findall((HERE / "SCENARIOS.md").read_text(encoding="utf-8"))


def test_every_reference_in_the_matrix_is_a_real_test():
    refs = _refs()
    assert len(refs) > 100
    missing = [f"{f}::{t}" for f, t in refs
               if not (ROOT / f).is_file() or t not in _tests_in(ROOT / f)]
    assert not missing, missing

