"""v0.12: public-data imports, licence gate, approved-only serving, LSAT logic, safe regeneration."""

import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from prepzy_check import datasets as ds
from prepzy_check.cartridge import load_all
from prepzy_check.logic import build_item, entails
from prepzy_check.practice import grade

ROOT = Path(__file__).resolve().parents[1]


def test_licence_gate_refuses_non_commercial_and_unknown():
    for bad in ("reclor", "race", "ar_lsat", "asdiv", "not_registered"):
        with pytest.raises(ds.LicenceError):
            ds.gate(bad)
    assert ds.gate("gsm8k")["licence"] == "MIT"


def test_gsm8k_verification_is_exact_and_fails_closed():
    ok = ds.verify_gsm8k("She sold 48/2 = <<48/2=24>>24.\nTotal 48+24 = <<48+24=72>>72.\n#### 72")
    assert ok.ok and ok.answer == 72 and "<<" not in " ".join(ok.steps)
    assert not ds.verify_gsm8k("x = <<48/2=25>>25\n#### 25").ok          # wrong arithmetic
    assert not ds.verify_gsm8k("x = <<48/2=24>>24\n#### 30").ok          # wrong final
    assert not ds.verify_gsm8k("x = <<__import__('os')=1>>1\n#### 1").ok  # not arithmetic
    assert ds.safe_eval("2**10") is None and ds.safe_eval("0.2*50") == 10


def test_gsm8k_is_retired_from_every_exam_bank_and_cannot_come_back(tmp_path):
    """Owner decision D2 (16 Nov 2026): GSM8K is grade-school level, below SAT, GRE and GMAT."""
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    assert not [q for c in carts.values() for q in c.questions if "-gsm8k-" in q]
    for ex in ("sat_math", "gre_quant"):
        assert not (ROOT / f"cartridges/{ex}/imported/gsm8k.jsonl").exists()
        assert (ROOT / f"cartridges/{ex}/retired/gsm8k.jsonl").exists()          # kept for history, never loaded
    src = tmp_path / "g.jsonl"
    src.write_text(json.dumps({"question": "q", "answer": "x = <<1+1=2>>2\n#### 2"}) + "\n")
    for ex in ("sat_math", "gre_quant", "gmat_quant"):
        with pytest.raises(ValueError, match="below exam level"):
            ds.import_gsm8k(src, ex, carts[ex].skills, "numeric_entry")


def test_review_queue_is_never_served(tmp_path):
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    # v0.14: code-verified AQuA items are approved into imported/ and are served; nothing still in review/ is
    queued = {json.loads(x)["id"] for ex in ("gre_quant", "gmat_quant")
              for x in (ROOT / f"cartridges/{ex}/review/aqua_rat.jsonl").read_text().splitlines() if x.strip()}
    served = {q for c in carts.values() for q in c.questions if "-aqua-" in q}
    assert not (served & queued)
    assert (ROOT / "cartridges/gre_quant/review/aqua_rat.jsonl").exists()


def test_every_logic_item_has_exactly_one_entailed_answer_and_true_traps():
    lsat = load_all(ROOT / "cartridges", include_unserved=True)["lsat"]
    for i in range(300):
        item, _ = build_item(random.Random(i))
        q = lsat.item_to_question({**item, "id": f"t{i}", "content_area": "Logical Reasoning",
                                    "skill": "conditional_reasoning",
                                    "answer_format": "multiple_choice_one"})
        assert grade(q, item["answer"]["choice"]).correct
        for t in q.traps:
            assert grade(q, t.answer).misconception == t.misconception
    A = lambda e: e["A"]  # noqa: E731
    assert entails([lambda e: (not e["A"]) or e["B"], lambda e: not e["B"]],
                   lambda e: not e["A"], ["A", "B"])
    assert not entails([lambda e: (not e["A"]) or e["B"], lambda e: e["B"]], A, ["A", "B"])


def test_regenerating_a_seed_never_loses_items(tmp_path):
    work = tmp_path / "cartridges"
    shutil.copytree(ROOT / "cartridges", work)
    before = len(load_all(work, include_unserved=True)["gmat_di"].questions)
    cmd = [sys.executable, "-m", "prepzy_check.tools", "generate", "--per-template", "20",
           "--seed", "7", "--cartridges", str(work)]
    env = {"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"}
    for _ in range(2):
        subprocess.run(cmd, check=True, capture_output=True, env=env, cwd=ROOT)
        after = len(load_all(work, include_unserved=True)["gmat_di"].questions)
        assert after >= before        # a re-run may add items, never delete them
