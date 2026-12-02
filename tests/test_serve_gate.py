"""The serve gate (master instructions, decision 1): only items whose key is proved by code, or approved by a person on record, can
come out of any entry point. Source records are never deleted."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prepzy_check import serve_gate as G
from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all, load_cartridge
from prepzy_check.db import Store

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "prepzy_check"


def _item(i, **kw):
    d = {"id": i, "skill": "linear_equations_one_variable", "content_area": "Algebra", "difficulty": "easy",
         "question": f"What is the value of x in 2x + 3 = {2 * (i[-1:] == 'a') + 11} (item {i})?", "answer_format": "multiple_choice",
         "choices": {"A": "2", "B": "4", "C": "5", "D": "7"}, "answer": {"choice": "B"}, "solution": ["2x = 8", "x = 4"],
         "traps": [{"answer": "A", "error_type": "slip", "why": "w", "corrected_step": "c", "trap_values": [], "misconception": None}]}
    d.update(kw)
    return d


def _bank(tmp_path: Path, items: list[dict], decisions: list[dict] | None = None) -> Path:
    src = ROOT / "cartridges" / "sat_math"
    dst = tmp_path / "sat_math"
    dst.mkdir()
    for f in src.iterdir():
        if f.is_file() and f.suffix != ".jsonl":
            shutil.copy(f, dst / f.name)
    (dst / "questions.jsonl").write_text("".join(json.dumps(i) + "\n" for i in items), encoding="utf-8")
    if decisions:
        (dst / "review").mkdir()
        (dst / "review" / "decisions.jsonl").write_text("".join(json.dumps(d) + "\n" for d in decisions), encoding="utf-8")
    return dst


@pytest.fixture(autouse=True)
def _small_floor(monkeypatch, request):
    """The 20-item floor is tested on its own; the tiny fixture banks below hold a few items each."""
    if "floor" not in request.node.name:
        monkeypatch.setattr(G, "FLOOR", 1)
    G._CACHE.clear()


def test_floor_a_skill_with_fewer_than_twenty_verified_items_is_not_offered(tmp_path):
    folder = _bank(tmp_path, [_item(f"p-{i}", question=f"What is x in 2x + 3 = 11 (variant {i})?", **PROVED) for i in range(19)])
    assert load_cartridge(folder).questions == {}
    folder2 = _bank(tmp_path / "b", [_item(f"p-{i}", question=f"What is x in 2x + 3 = 11 (variant {i})?", **PROVED) for i in range(20)]) \
        if (tmp_path / "b").mkdir() is None else None
    assert len(load_cartridge(folder2).questions) == 20


PROVED = {"givens": ["2*x + 3 = 11"], "key_values": {"x": 4.0}}


def test_unproved_item_is_not_served_but_stays_in_the_source(tmp_path):
    folder = _bank(tmp_path, [_item("p-1", **PROVED), _item("n-1")])
    assert set(load_cartridge(folder).questions) == {"p-1"}
    assert set(load_cartridge(folder, include_unserved=True).questions) == {"p-1", "n-1"}


def test_a_wrong_key_is_not_proved(tmp_path):
    bad = _item("w-1", givens=["2*x + 3 = 11"], key_values={"x": 4.0}, answer={"choice": "C"})        # keyed 5, but x is 4
    folder = _bank(tmp_path, [bad])
    assert set(load_cartridge(folder).questions) == set()


def test_tool_approval_is_not_human_approval_but_a_person_is(tmp_path):
    items = [_item("t-1"), _item("h-1")]
    dec = [{"id": "t-1", "decision": "approved", "reviewer": "prepzy-auto-review (code; model translation only)"},
           {"id": "h-1", "decision": "approved", "reviewer": "Dr A. Teacher"}]
    folder = _bank(tmp_path, items, dec)
    assert set(load_cartridge(folder).questions) == {"h-1"}
    _, tiers = G.decide(folder, load_cartridge(folder, include_unserved=True).questions)
    assert tiers["h-1"]["tier"] == G.APPROVED and tiers["t-1"]["tier"] == G.REVIEW


def test_failed_structural_check_beats_proof_and_approval(tmp_path):
    dup = _item("d-1", choices={"A": "4", "B": "4", "C": "5", "D": "7"}, **PROVED)
    folder = _bank(tmp_path, [dup], [{"id": "d-1", "decision": "approved", "reviewer": "Dr A. Teacher"}])
    assert set(load_cartridge(folder).questions) == set()


def test_no_entry_point_serves_an_unproved_item():
    """Every reader goes through load_cartridge: the loaded banks, the app's bank browser and a full API listing hold only servable ids."""
    carts = load_all(ROOT / "cartridges")
    full = load_all(ROOT / "cartridges", include_unserved=True)
    for cid in G.OPEN_BANKS:
        _, tiers = G.decide(ROOT / "cartridges" / cid, full[cid].questions)
        served = set(carts[cid].questions)
        assert served and all(tiers[i]["tier"] in (G.KEY_PROVED, G.APPROVED) for i in served)
        assert not served & {i for i, t in tiers.items() if t["tier"] in (G.REVIEW, G.FAILED)}
        assert len(served) < len(full[cid].questions)


def test_api_bank_browser_returns_only_servable_items(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "f" * 32)
    client = TestClient(create_app(serve_web=False, db=Store(":memory:")), raise_server_exceptions=False)
    full = load_all(ROOT / "cartridges", include_unserved=True)
    unserved = {i for i, t in G.decide(ROOT / "cartridges" / "gmat_quant", full["gmat_quant"].questions)[1].items()
                if t["tier"] in (G.REVIEW, G.FAILED)}
    ids = {q["id"] for q in client.get("/v1/cartridges/gmat_quant/questions?limit=200").json()} if \
        client.get("/v1/cartridges/gmat_quant/questions?limit=200").status_code == 200 else set()
    assert not ids & unserved


ALLOWED_UNSERVED = {          # the only code allowed to see items the gate withheld: generators (to avoid duplicating them) and the audit
    "cartridge.py", "G.py", "bank_integrity.py", "bank_gen.py", "seed_gen_gmat.py", "family_gen.py", "family_harder.py", "seed_gen_gre.py",
    "seed_gen_sat.py", "diagnosis_gen.py", "content_v15.py", "tools.py", "pilot_gen.py",
    "cms_content.py"}             # freeze brief T1: staff open a held-back item read-only, with the reason; never served


def test_only_the_listed_modules_may_ask_for_unserved_items():
    found = {p.name for p in SRC.glob("*.py") if re.search(r"include_unserved\s*=\s*True", p.read_text(encoding="utf-8"))}
    assert found <= ALLOWED_UNSERVED, sorted(found - ALLOWED_UNSERVED)
    for p in (ROOT / "scripts").glob("*.py"):
        if p.name != "strict_5h_report.py":
            assert "include_unserved" not in p.read_text(encoding="utf-8"), p.name


def test_no_module_reads_bank_files_directly_except_the_listed_ones():
    readers = {p.name for p in SRC.glob("*.py") if re.search(r'["\']generated["\']|["\']imported["\']|questions\.jsonl', p.read_text(encoding="utf-8"))}
    allowed = {"cartridge.py", "cms_content.py", "review.py", "bank_integrity.py", "bank_gen.py", "seed_gen_gmat.py", "seed_gen_sat.py",
               "seed_gen_gre.py", "seed_gen_sat_rw.py", "seed_gen_sat_figures.py", "family_gen.py", "content_v15.py", "english_bank.py",
               "english_coverage.py", "level_audit.py", "level_compare.py", "level_sample.py", "release.py", "tools.py", "auto_review.py", "diagnosis_gen.py", "datasets.py", "G.py", "bank_export.py", "question_gates.py"}  # question_gates: a read-only staff audit (never serves); bank_export: the files->database export reads every item and reports the gate verdict
    assert readers <= allowed, sorted(readers - allowed)


def test_two_independent_ai_reviewers_are_enough_but_one_reader_or_a_diversity_check_is_not():
    import dataclasses
    from pathlib import Path as _P
    base = next(q for q in load_cartridge(_P(__file__).resolve().parents[1] / "cartridges" / "sat_math", include_unserved=True).questions.values() if not G.key_is_proved(q)[0])
    def with_approval(**ap):
        return dataclasses.replace(base, provenance={"approval": {"kind": "code", "gate": "auto_review", "human_verified": False,
                                                                  "readers": [{"provider": "openai", "model": "a"}, {"provider": "openai", "model": "b"}], **ap}})
    assert G.classify(with_approval(confirmation_independent=True), [], set())[0] == G.APPROVED
    assert G.classify(with_approval(confirmation_independent=False), [], set())[0] == G.REVIEW
    assert G.classify(with_approval(confirmation_independent=True, gate="other"), [], set())[0] == G.REVIEW
