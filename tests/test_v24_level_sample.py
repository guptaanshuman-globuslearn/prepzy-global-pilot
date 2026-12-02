"""Independent level audit tooling (brief A8): reproducible stratified sample of served items, blind batches that
leak nothing, and compare maths on synthetic reviews. No model calls."""
import json
from collections import Counter
from pathlib import Path

import pytest

from prepzy_check import level_compare as lc
from prepzy_check import level_sample as ls
from prepzy_check.cartridge import load_all

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/level_audit/independent"
SEED = 20261117


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


@pytest.fixture(scope="module")
def drawn(carts):
    return ls.draw(carts, SEED)


def _ids(result):
    return [(r["id"], r["blind_id"]) for r in result["rows"]]


def test_alloc_is_proportional_capped_and_keeps_floors():
    got = ls.alloc({"a": 700, "b": 290, "c": 10}, 100, floor=("c",))
    assert sum(got.values()) == 100 and got["c"] >= 1 and got["a"] > got["b"]
    assert ls.alloc({"a": 2, "b": 1}, 10) == {"a": 2, "b": 1}


def test_same_seed_same_sample_other_seed_other_sample(carts, drawn):
    assert _ids(ls.draw(carts, SEED)) == _ids(drawn)
    assert _ids(ls.draw(carts, SEED + 1)) != _ids(drawn)


def test_the_committed_sample_is_frozen_and_was_drawn_before_the_serve_gate(carts):
    """The sample was drawn and reviewed on the pre-gate bank, so it is frozen history: it is never redrawn (reviews are keyed to it).
    Its items must still exist in the bank; items the gate now holds back are reported by the audit, not silently swapped."""
    key = json.loads((OUT / "sample_key.json").read_text(encoding="utf-8"))
    assert key["seed"] == SEED
    missing = [r["id"] for r in key["items"] if r["id"] not in carts[r["bank"]].questions]
    # items retired when the generated SAT bank was regenerated (single-step relabel, figure items) are the only ones allowed to be gone
    assert all("-gen-" in m or "-di-" in m or m.count("-") <= 3 for m in missing), missing[:5]
    assert len(missing) <= 0.25 * len(key["items"]), len(missing)


def test_sample_is_served_items_only(carts, drawn):
    for r in drawn["rows"]:
        assert r["id"] in carts[r["bank"]].questions          # after the retired overlay


def test_stratification_by_skill_difficulty_origin_and_qc(carts, drawn):
    for cid in ls.BANKS:
        rows = [r for r in drawn["rows"] if r["bank"] == cid]
        qs = carts[cid].questions.values()
        assert len(rows) == 100 and len({r["id"] for r in rows}) == 100
        assert {r["skill"] for r in rows} == {q.skill for q in qs}            # every skill represented
        pop_origin = Counter(ls.origin(q) for q in qs)
        got = Counter(r["origin"] for r in rows)
        for o, n in pop_origin.items():
            if n >= ls.MIN_ORIGIN_POP and o != "hand" or n >= 20:
                assert got[o] >= ls.MIN_ORIGIN, (cid, o)
        assert set(got) >= {"spec_family", "template"} and "imported" in got
        if cid != "gre_quant":                                               # proportional to the served bank
            pop = Counter(q.skill for q in qs)
            for s, n in pop.items():
                assert abs(sum(r["skill"] == s for r in rows) - 100 * n / len(carts[cid].questions)) <= 3.5, (cid, s)
            hard = sum(r["difficulty"] == "hard" for r in rows)
            assert abs(hard - 100 * sum(q.difficulty == "hard" for q in qs) / len(carts[cid].questions)) <= 5
    qc = [r for r in drawn["rows"] if r["bank"] == "gre_quant" and r["qc"]]
    assert len(qc) >= ls.QC_MIN and all(r["answer_format"] == ls.QC for r in qc)
    assert not any(r["qc"] for r in drawn["rows"] if r["bank"] != "gre_quant")


def test_blind_batches_are_25_items_and_leak_nothing(carts, drawn):
    key = json.loads((OUT / "sample_key.json").read_text(encoding="utf-8"))
    files = sorted((OUT / "blind").glob("batch_*.json"))
    assert len(files) == 12
    allowed = {"id", "exam", "answer_format", "stem", "choices", "data"}
    by_id = {r["blind_id"]: r for r in key["items"]}
    seen = []
    for f in files:
        items = json.loads(f.read_text(encoding="utf-8"))
        assert len(items) == 25 and len({i["exam"] for i in items}) == 1
        for i in items:
            seen.append(i["id"])
            assert set(i) <= allowed
            r = by_id[i["id"]]
            assert i["id"] not in (r["id"],) and r["id"] not in json.dumps(i)
            for secret in (r["skill"], r["family"], r["origin"], r["blind_id"] + "x"):
                if "_" in secret:                  # machine labels; a plain word like "mean" may be in a stem
                    assert secret not in json.dumps(i), secret
            if r["key"]["kind"] == "value":
                assert "choices" not in i or r["key"]["value"] is not None
            assert not any(("solution" in k or "key" in k or "difficulty" in k) for k in i)
        text = f.read_text(encoding="utf-8")
        for needle in ("Answer:", "sample_key", "aqua_rat", "crmq", "-gen-", "PZ-"):
            assert needle not in text, (f.name, needle)
    assert sorted(seen) == sorted(by_id)


def test_blind_view_hides_everything_from_a_concrete_item(carts):
    q = next(q for q in carts["gre_quant"].questions.values() if q.set_id)
    v = ls.blind_view(q, "Q-x", "GRE Quant")
    assert "data" in v and "src" not in json.dumps(v) and "svg" not in json.dumps(v)


def test_write_refuses_to_overwrite_a_frozen_sample(drawn, tmp_path):
    ls.write(drawn, tmp_path)
    with pytest.raises(FileExistsError):
        ls.write(drawn, tmp_path)
    ls.write(drawn, tmp_path, force=True)


# ------------------------------------------------------------------ compare maths
def test_clopper_pearson_and_kappa():
    assert lc.clopper_pearson_upper(0, 100) == pytest.approx(1 - 0.05 ** (1 / 100))
    assert lc.clopper_pearson_upper(10, 100) == pytest.approx(0.1637, abs=2e-3)
    assert lc.clopper_pearson_upper(5, 5) == 1.0 and lc.clopper_pearson_upper(0, 0) is None
    assert lc.cohen_kappa(list("aabb"), list("aabb")) == 1.0
    assert lc.cohen_kappa(list("aabb"), list("abab")) == 0.0
    assert lc.cohen_kappa(list("aaaa"), list("aaaa")) is None


def test_grade_by_code():
    ch = {"kind": "choice", "letters": ["A", "C"]}
    assert lc.grade({"key": ch}, "C, A") and not lc.grade({"key": ch}, "A")
    val = {"kind": "value", "value": "3/4", "accept": [], "tolerance": 0.0}
    assert lc.grade({"key": val}, "0.75") and lc.grade({"key": val}, "6/8") and not lc.grade({"key": val}, "0.7")
    assert not lc.grade({"key": val}, "")


def _synthetic():
    key, a, b = {}, [], []
    spec = [("sat_math", "famA", False)] * 6 + [("sat_math", "famB", False)] * 4 + [("gre_quant", "qc", True)] * 4
    for n, (bank, fam, qc) in enumerate(spec):
        bid = f"Q-{n:08d}"
        key[bid] = {"blind_id": bid, "id": f"item-{n}", "bank": bank, "family": fam, "origin": "template", "skill": "s",
                    "difficulty": "easy", "qc": qc, "weight": 2.0, "key": {"kind": "choice", "letters": ["B"]}}
        bad = fam == "famA" and n < 4
        rec = {"id": bid, "my_answer": "A" if n == 0 else "B", "key_right": None, "level": "below" if bad else "at",
               "ambiguity": n == 5, "grammar_ok": True, "note": ""}
        a.append(rec)
        b.append({**rec, "level": "below" if (bad and n != 3) else "at", "my_answer": "A" if n in (0, 1) else "B"})
    return key, a, b


def test_compare_on_synthetic_reviews():
    key, a, b = _synthetic()
    r = lc.compare(key, a, b)
    sat = r["banks"]["sat_math"]
    assert sat["primary"]["below"]["k"] == 4 and sat["primary"]["below"]["n"] == 10
    assert sat["primary"]["below"]["upper95"] == pytest.approx(lc.clopper_pearson_upper(4, 10), abs=1e-4)
    assert sat["primary"]["key_wrong"]["k"] == 1 and sat["key_wrong_confirmed_by_both"]["k"] == 1
    assert sat["both_below"]["k"] == 3 and sat["either_below"]["k"] == 4
    assert sat["primary"]["ambiguity"]["k"] == 1
    assert sat["primary"]["weighted_below_share"] == pytest.approx(0.4)
    assert r["banks"]["gre_quant"]["quantitative_comparison"]["n"] == 4        # QC reported on its own
    assert r["agreement"]["n"] == 14 and 0 <= r["agreement"]["level_agree"] < 1
    fams = {(f["bank"], f["family"]): f for f in r["failing_families"]}
    assert ("sat_math", "famA") in fams and "retire" in fams[("sat_math", "famA")]["action"]
    assert ("sat_math", "famB") not in fams
    assert sat["by_family"]["famA"]["n"] == 6


def test_validation_reports_missing_duplicate_and_malformed():
    key, a, _ = _synthetic()
    v = lc.validate(a[:-1] + [a[0], {"id": "Q-zz", "level": "meh"}], key)
    assert v["duplicates"] == ["Q-00000000"] and v["unknown_ids"] == ["Q-zz"] and v["malformed"] == ["Q-zz"]
    assert v["missing"] == ["Q-00000013"]


def test_fill_key_right_is_written_by_code(tmp_path):
    key, a, _ = _synthetic()
    d = tmp_path / "r1"
    d.mkdir()
    (d / "batch_01.json").write_text(json.dumps(a))
    assert lc.fill_key_right(d, key) == 14
    got = json.loads((d / "batch_01.json").read_text())
    assert [r["key_right"] for r in got][:2] == [False, True]


def test_difficulty_mix_is_over_the_whole_served_bank(carts):
    mix = lc.difficulty_mix(carts)
    for cid in ls.BANKS:
        qs = list(carts[cid].questions.values())
        assert mix[cid]["items"] == len(qs)
        assert mix[cid]["hard_share"] == round(sum(q.difficulty == "hard" for q in qs) / len(qs), 4)
        for _s, v in mix[cid]["skills"].items():
            assert v["passes"] == (v["hard_share"] >= 0.30 and v["easy_share"] <= 0.25)


def test_section_appends_keeps_content_and_is_idempotent(carts, tmp_path):
    key_doc = json.loads((OUT / "sample_key.json").read_text(encoding="utf-8"))
    doc = tmp_path / "doc.md"
    doc.write_text("# Title\n\nexisting text\n")
    sec = lc.render_section(key_doc, lc.difficulty_mix(carts), None)
    lc.write_section(doc, sec)
    once = doc.read_text()
    assert once.startswith("# Title\n\nexisting text\n") and "## Independent audit" in once and "Not yet run" in once
    lc.write_section(doc, sec)
    assert doc.read_text() == once


def test_report_with_results_lists_failing_families(carts):
    key, a, b = _synthetic()
    key_doc = {"version": "v", "seed": 1, "composition": {c: {"items": 0, "qc": 0, "by_difficulty": {}, "by_origin": {}}
                                                          for c in ls.BANKS},
               "meta": {c: {"skills_drawn": 0, "skills_served": 0} for c in ls.BANKS}}
    md = lc.render_section(key_doc, lc.difficulty_mix(carts), lc.compare(key, a, b), "rev1", "judge2")
    assert "Families to retire or regenerate" in md and "`famA`" in md and "Cohen's kappa" in md
