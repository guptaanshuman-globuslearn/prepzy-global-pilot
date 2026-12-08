"""content/INGESTION_SPEC.md stays true: its examples are real bank rows and the validator works."""
from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "content" / "INGESTION_SPEC.md"


def _bank_rows() -> dict[str, list[dict]]:
    rows: dict[str, list[dict]] = {}
    for path in (ROOT / "cartridges").glob("**/*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                rows.setdefault(d["id"], []).append(d)
    return rows


# Examples in the spec for item types of the exams removed in the maths-only cut (SAT R&W, GMAT Data Insights and
# Verbal, GRE Verbal, IELTS, TOEFL): their banks are gone, so they can no longer be checked against a bank row.
REMOVED_EXAMPLE_PREFIXES = ("sat-rw-", "gmat-ds-", "gmat-v-", "gre-rc-", "gre-tc-", "ielts-", "toefl-")


def test_every_example_in_the_spec_is_an_unchanged_bank_row():
    rows = _bank_rows()
    blocks = re.findall(r"```json\n(.*?)\n```", SPEC.read_text(encoding="utf-8"), re.S)
    examples = [json.loads(b) for b in blocks]
    examples = [e for e in examples if "id" in e and not e["id"].startswith(REMOVED_EXAMPLE_PREFIXES)]
    assert len(examples) >= 8
    for e in examples:
        assert e in rows.get(e["id"], []), f"{e['id']} differs from the bank"


def _run(batch: Path, exam: str) -> subprocess.CompletedProcess:
    env = {"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin"}
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_ingest.py"), str(batch), "--exam", exam],
                          capture_output=True, text=True, env=env, cwd=ROOT)


def test_validate_ingest_accepts_a_clean_row_and_rejects_a_broken_one(tmp_path):
    good = _bank_rows()["sat-alg-001"][0]
    ok = {**copy.deepcopy(good), "id": "sat-alg-ext-0001", "review_status": "draft"}
    bad = copy.deepcopy(ok)
    bad["id"] = "sat-alg-ext-0002"
    bad["traps"][0]["answer"] = bad["answer"]["choice"]          # a trap equal to the key
    dup = {**copy.deepcopy(good)}                       # same id as a bank row
    f = tmp_path / "batch.jsonl"
    f.write_text("\n".join(json.dumps(x) for x in (ok, bad, dup)) + "\n", encoding="utf-8")
    res = _run(f, "sat_math")
    assert res.returncode == 1
    assert "sat-alg-ext-0001" not in res.stdout
    assert "sat-alg-ext-0002: ERROR trap_equals_answer" in res.stdout
    assert "duplicate id" in res.stdout
    f.write_text(json.dumps(ok) + "\n", encoding="utf-8")
    clean = _run(f, "sat_math")
    assert clean.returncode == 0, clean.stdout + clean.stderr
    assert "1 clean, 0 with problems" in clean.stdout
