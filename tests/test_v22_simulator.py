"""Session 2 contract C: a simulated learner per diagnosable (skill, misconception) pair of the live maths cartridges
goes detect, twin, twin, review (+3 days), transfer. Every pair with a targeted transfer reaches mastered; every
other pair is named with the gap that stops it, and is never marked mastered."""
import importlib.util
import json
from pathlib import Path

import pytest

from prepzy_check import catalog
from prepzy_check.cartridge import load_all
from prepzy_check.learning_metrics import transfer_coverage

ROOT = Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location("simulate_learners", ROOT / "scripts" / "simulate_learners.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def sim():
    return _script()


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


@pytest.fixture(scope="module")
def report(sim, carts):
    return sim.simulate(carts)


@pytest.fixture(scope="module")
def coverage(carts):
    return transfer_coverage(carts)


def test_every_diagnosable_pair_is_simulated(report, coverage):
    assert set(coverage) == {c for c in catalog.LIVE}
    for cid, cov in coverage.items():
        mine = [k for k in report["pairs"] if k.startswith(cid + ":")]
        assert len(mine) == cov["patterns"], (cid, len(mine), cov["patterns"])


def test_pairs_with_a_targeted_transfer_reach_mastered(report, coverage):
    gaps = {f"{cid}:{g}" for cid, cov in coverage.items() for g in cov["gaps"]}
    stuck = {k: v for k, v in report["pairs"].items() if k not in gaps and v != "mastered"}
    assert not stuck, stuck


def test_pairs_without_one_are_named_and_never_mastered(report, coverage):
    gaps = {f"{cid}:{g}" for cid, cov in coverage.items() for g in cov["gaps"]}
    assert gaps <= set(report["pairs"])
    for k in gaps:
        assert report["pairs"][k] != "mastered", k
        assert report["pairs"][k].strip(), k


def test_report_totals_are_consistent(report):
    pairs, t = report["pairs"], report["totals"]
    mastered = sum(1 for v in pairs.values() if v == "mastered")
    assert t["pairs"] == len(pairs) == t["mastered"] + t["gaps"]
    assert t["mastered"] == mastered
    assert sum(t["by_reason"].values()) == t["gaps"]
    assert sum(c["pairs"] for c in t["by_cartridge"].values()) == t["pairs"]
    assert sum(c["mastered"] for c in t["by_cartridge"].values()) == t["mastered"]
    assert all(v == "mastered" or v in t["by_reason"] for v in pairs.values())


def test_the_script_writes_the_report(sim, tmp_path):
    out = tmp_path / "simulator.json"
    assert sim.main(["--out", str(out), "--only", "gmat_quant"]) == 0
    data = json.loads(out.read_text())
    assert data["pairs"] and all(k.startswith("gmat_quant:") for k in data["pairs"])
    assert data["totals"]["pairs"] == len(data["pairs"])
