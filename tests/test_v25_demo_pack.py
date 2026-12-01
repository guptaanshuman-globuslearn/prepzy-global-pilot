"""Round 5 contract C1: the marketing demo pack is built by code, proven by the real checker, and never a model reply.
The stored pack is rebuilt here and must match (built_at aside); an edit to the bank or checker that changes a demo
verdict fails this test until the pack is rebuilt."""
import json
import re
from pathlib import Path

import pytest

from prepzy_check import demo_pack as D

ROOT = Path(__file__).resolve().parent.parent
STORED = ROOT / "web" / "site" / "demo_pack.json"


@pytest.fixture(scope="module")
def stored():
    return json.loads(STORED.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def fresh(stored):
    return D.build_pack(built_at=stored["built_at"])


def test_rebuild_matches_stored_pack(stored, fresh):
    assert fresh == stored


def test_schema_and_counts(fresh):
    assert fresh["schema"] == "demo-pack-1"
    per = D.counts(fresh)
    assert set(per) == {"sat_math", "gre_quant", "gmat_quant"}
    assert all(v["total"] >= 3 for v in per.values())
    assert any(s["outcome"] == "cannot_prove" for s in fresh["samples"])
    assert len({s["sample_id"] for s in fresh["samples"]}) == len(fresh["samples"])


def test_only_open_sections(fresh):
    from prepzy_check import catalog
    assert {s["exam"] for s in fresh["samples"]} <= set(catalog.LIVE)


def test_every_sample_is_consistent(fresh):
    for s in fresh["samples"]:
        assert re.fullmatch(r"[a-z]+-\d{3}", s["sample_id"])
        assert [w["n"] for w in s["working"]] == list(range(1, len(s["working"]) + 1))
        wrong = [w for w in s["working"] if w["verdict"] == "first_wrong"]
        if s["outcome"] == "found_error":
            fw = s["first_wrong"]
            assert len(wrong) == 1 and wrong[0]["n"] == fw["line"]
            assert fw["misconception_id"] and fw["reason"].count(". ") == 0 and len(fw["reason"]) < 200
            assert not any(w["verdict"] == "valid" for w in s["working"][fw["line"] - 1:])
            assert fw["correction"] and fw["correction"] != s["working"][fw["line"] - 1]["text"]
        else:
            assert s["first_wrong"] is None and not wrong
        if s["outcome"] == "cannot_prove":
            assert any(w["verdict"] == "cannot_prove" for w in s["working"])
        assert re.fullmatch(r"[0-9a-f]{64}", s["twin"]["key_hash"])
        assert s["twin"]["stem"] != s["question"]["stem"]
        assert s["proof"]["bank_item_id"] and s["proof"]["rule_ids"]


def test_verdicts_reproduce_from_the_real_checker(fresh):
    """Run the code-only checker again on each stored working and compare, independently of the builder."""
    from prepzy_check.cartridge import load_all
    from prepzy_check.checker import Checker, CheckRequest
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    checker = Checker(carts)
    for s in fresh["samples"]:
        r = checker.check(CheckRequest(cartridge=s["exam"], question_id=s["proof"]["bank_item_id"],
                                       working_text="\n".join(w["text"] for w in s["working"])))
        fw = r.first_wrong_step
        if s["outcome"] == "found_error":
            assert fw and fw.basis == "proof" and fw.line_number == s["first_wrong"]["line"]
        elif s["outcome"] == "all_correct":
            assert r.verdict == "correct"
        else:
            assert r.verdict != "correct" and not (fw and fw.basis == "proof")
        for line in r.lines:
            if line.status == "ok":
                assert s["working"][line.index]["verdict"] == "valid"


def test_a_drifting_verdict_fails_the_build():
    bad = dict(D.SPECS[0], expect="all_correct")
    from prepzy_check.cartridge import load_all
    from prepzy_check.checker import Checker
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    with pytest.raises(D.DemoPackError):
        D.build_sample(Checker(carts), carts, bad)


def test_no_model_or_free_text_in_pack(fresh):
    text = json.dumps(fresh).lower()
    assert "gpt" not in text and "openai" not in text and "llm" not in text


def test_every_correction_is_accepted_by_the_real_checker(fresh):
    """The shown correction replaces the wrong line and the checker must no longer prove that line wrong."""
    from prepzy_check.cartridge import load_all
    from prepzy_check.checker import Checker, CheckRequest
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    checker = Checker(carts)
    for s in fresh["samples"]:
        fw = s["first_wrong"]
        if not fw:
            continue
        lines = [w["text"] for w in s["working"]]
        lines[fw["line"] - 1] = fw["correction"]
        r = checker.check(CheckRequest(cartridge=s["exam"], question_id=s["proof"]["bank_item_id"], working_text="\n".join(lines)))
        assert not any(x.status == "wrong" and x.index == fw["line"] - 1 for x in r.lines), s["sample_id"]
