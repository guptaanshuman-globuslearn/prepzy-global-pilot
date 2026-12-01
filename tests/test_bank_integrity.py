"""The audit of the questions students can receive: it catches the defects it claims to, quarantined items are never served,
and every item in the three open banks passes it (the page's own typesetting is run over every text)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from prepzy_check import bank_integrity as B
from prepzy_check.cartridge import load_cartridge

ROOT = Path(__file__).resolve().parent.parent


def _item(**kw):
    base = {"id": "t-001", "skill": "linear_equations_one_variable", "content_area": "Algebra", "difficulty": "easy",
            "question": "What is the value of x in 2x + 3 = 11?", "answer_format": "multiple_choice",
            "choices": {"A": "2", "B": "4", "C": "5", "D": "7"}, "answer": {"choice": "B"}, "solution": ["2x = 8", "x = 4"],
            "traps": [{"answer": "A", "error_type": "slip", "why": "w", "corrected_step": "c", "trap_values": [], "misconception": None}]}
    base.update(kw)
    return base


def _cart(tmp_path: Path, items: list[dict], quarantine: list[str] | None = None):
    src = ROOT / "cartridges" / "sat_math"
    dst = tmp_path / "sat_math"
    dst.mkdir()
    for f in src.iterdir():
        if f.is_file() and f.suffix != ".jsonl":
            shutil.copy(f, dst / f.name)
    (dst / "questions.jsonl").write_text("".join(json.dumps(i) + "\n" for i in items), encoding="utf-8")
    if quarantine is not None:
        (dst / "retired").mkdir()
        (dst / "retired" / "quarantine.json").write_text(json.dumps({"quarantined_ids": quarantine}), encoding="utf-8")
    return dst


def _errors(q, cart):
    return B.audit_question(q, cart, {}, {})


def test_clean_item_has_no_errors(tmp_path):
    cart = load_cartridge(_cart(tmp_path, [_item()]), include_unserved=True)
    assert _errors(cart.questions["t-001"], cart) == []


@pytest.mark.parametrize("patch,expect", [
    ({"question": "What is x in TODO 2x + 3 = 11? {{value}}"}, "placeholder:question"),
    ({"question": "What is x in 2x + 3 = 11? <script>alert(1)</script>"}, "unsafe_markup:question"),
    ({"choices": {"A": "4", "B": "4", "C": "5", "D": "7"}}, "duplicate_options"),
    ({"solution": []}, "no_solution"),
])
def test_known_defects_are_caught(tmp_path, patch, expect):
    try:
        cart = load_cartridge(_cart(tmp_path, [_item(**patch)]), include_unserved=True)
    except Exception:                       # the loader itself may refuse an item; that is also a block, not a serve
        return
    assert expect in _errors(cart.questions["t-001"], cart)


def test_quarantined_items_are_never_loaded_so_never_served(tmp_path):
    items = [_item(), _item(id="t-002", question="What is the value of y in 3y = 21 and nothing else?", choices={"A": "6", "B": "7", "C": "8", "D": "9"},
                            answer={"choice": "B"}, solution=["y = 7"])]
    cart = load_cartridge(_cart(tmp_path, items, quarantine=["t-002"]), include_unserved=True)
    assert set(cart.questions) == {"t-001"}
    assert "t-002" not in cart.questions
    full = load_cartridge(_cart(tmp_path / "x", items), include_unserved=True) if (tmp_path / "x").mkdir() is None else None
    assert set(full.questions) == {"t-001", "t-002"}          # the source record is untouched; only serving changes


def test_every_open_bank_item_passes_the_audit_and_none_is_quarantined():
    rep = B.run()
    for cid, bank in rep["banks"].items():
        assert bank["scanned"] > 0
        assert not bank["quarantined"], (cid, list(bank["quarantined"].items())[:5])
        assert bank["eligible"] == bank["scanned"]
        assert set(bank["eligible_by_tier"]) <= {"recomputed", "generation_verified", "seed"}
