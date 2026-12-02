import os
os.environ.setdefault("PREPZY_DB", ":memory:")      # tests never write a database file
# the suite exercises every exam's content; the default "coming soon" gating (catalog.py) has its own tests
os.environ.setdefault("PREPZY_COMING_SOON", "none")
# older tests sign up without the Terms checkbox; tests/test_v23_consent_legal.py turns the requirement on
os.environ.setdefault("PREPZY_REQUIRE_TERMS", "0")
import json as _json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from prepzy_check.cartridge import load_all  # noqa: E402
from prepzy_check.checker import Checker, CheckRequest  # noqa: E402


@pytest.fixture(scope="session")
def cartridges():
    return load_all(ROOT / "cartridges", include_unserved=True)


@pytest.fixture(scope="session")
def checker(cartridges):
    return Checker(cartridges)


@pytest.fixture
def check(checker):
    """check("sat_math", "sat-psd-001", "line 1", "line 2", ...) -> CheckResult"""
    def run(cartridge, question_id, *lines, question_text=None):
        return checker.check(CheckRequest(cartridge=cartridge, question_id=question_id,
                                          question_text=question_text,
                                          working_text="\n".join(lines)))
    return run


# --- test stages (docs/51 section 2a): fast / standard / nightly -------------------------------------------------
# Every file under tests/ (except tests/e2e, which has its own marker and job) gets exactly one stage marker from
# tests/stages.json; a file that is not listed there is `fast`. The stage commands are cumulative:
#   fast = -m fast      standard = -m "fast or standard"      nightly = -m "fast or standard or nightly" (everything)

_STAGES_FILE = Path(__file__).resolve().parent / "stages.json"


def stage_map() -> dict[str, str]:
    """{"tests/test_x.py": "standard"|"nightly"} for every file that is not fast."""
    data = _json.loads(_STAGES_FILE.read_text(encoding="utf-8"))
    out = {}
    for stage in ("standard", "nightly"):
        for f in data.get(stage, {}):
            out[f] = stage
    return out


def pytest_collection_modifyitems(config, items):
    stages = stage_map()
    for item in items:
        rel = item.path.resolve().relative_to(ROOT).as_posix()
        if rel.startswith("tests/e2e/"):
            continue
        item.add_marker(getattr(pytest.mark, stages.get(rel, "fast")))
