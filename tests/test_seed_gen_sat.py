"""Seed-to-family generation for SAT Math: seed specs, near-copy gate, pipeline wiring (no network, no spend)."""
import json
from collections import Counter, defaultdict
from decimal import Decimal

import httpx

from prepzy_check import seed_gen_sat as sg
from prepzy_check.bank_gen import BANK_DIR
from prepzy_check.cartridge import load_all
from prepzy_check.family_gen import ROOT, Spend

SEEDS = sg.load_seeds()


def test_seed_specs_cover_all_sixteen_skills_with_a_hard_weighted_mix():
    assert len({s["seed_id"] for s in SEEDS}) == len(SEEDS) >= 60
    by = defaultdict(list)
    for s in SEEDS:
        by[s["skill"]].append(s)
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    # the five blueprint skills added on 30 Nov 2026 have no public-practice seeds; prepzy_check.pilot_gen drafts them
    from prepzy_check.pilot_gen import SAT_NEW
    assert set(by) == set(carts["sat_math"].skills) - set(SAT_NEW) and len(by) == 16
    for skill, rows in by.items():
        targets = Counter(r["target_band"] for r in rows)
        assert targets[3] / len(rows) >= 0.30, skill          # D14: hard at least 30%
        assert targets[1] / len(rows) <= 0.25, skill          # D14: easy at most 25%
        for r in rows:
            assert r["difficulty"] in ("easy", "medium", "hard") and r["answer_format"] in carts["sat_math"].answer_formats
            assert r["content_area"] == carts["sat_math"].skills[skill]["content_area"]
            assert len(r["operations"]) >= 2 and r["trap_types"] and r["source_url"].startswith("https://")


def test_no_source_text_is_stored():
    raw = (ROOT / "reports" / "seeds" / "sat_math_seeds.jsonl").read_text()
    for s in SEEDS:
        assert all(len(h) == 64 for h in s["shingle_hashes"])
        assert not {"stem", "question", "text"} & set(s)
    assert "In the xy-plane" not in raw and "sales tax" not in raw


def test_shingles_and_near_copy_gate():
    src = "A jacket is discounted 20 percent and then an 8 percent sales tax is added to the discounted price"
    seed = {"shingle_hashes": sg.shingle_hashes(src), "number_set": sg.number_set(src)}
    assert sg.near_copy(src, seed)                                        # identical: rejected
    assert sg.near_copy("A jacket is discounted 20 percent and then an 8 percent sales tax is added to a bill", seed)
    assert sg.near_copy("A bike costs less after 5 percent off, then 7 percent fee is added at the till.", seed) is None
    same_numbers = "A tank holds 8 litres; a pump removes 20 percent per hour. Eventually 8 and 20 matter."
    assert sg.near_copy(same_numbers, {"shingle_hashes": [], "number_set": ["8", "20"]}) == \
        "uses exactly the source's set of numbers"
    assert sg.overlap("", seed["shingle_hashes"]) == 0.0


def test_family_names_are_valid_bank_names():
    import re
    for s in SEEDS:
        n = sg.family_name(s, s["target_band"])
        assert re.fullmatch(r"g_xsat_s\d{3}_b[123]", n)


def test_logged_client_writes_the_resolved_snapshot_to_the_ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-not-a-key")

    def handler(request):
        return httpx.Response(200, json={"model": "gpt-6-luna-2026-11-01", "usage": {"prompt_tokens": 100,
                              "completion_tokens": 50}, "choices": [{"message": {"content": "{\"a\": 1}"}}]})
    spend = Spend(Decimal("1"), None)
    c = sg.LoggedClient("gpt-6-luna", spend, tmp_path / "cache", ledger=tmp_path / "l.jsonl",
                        transport=httpx.MockTransport(handler))
    payload, meta = c.ask("t", "sys", "user", "v1")
    assert payload == {"a": 1} and meta["snapshot"] == "gpt-6-luna-2026-11-01"
    c.ask("t", "sys", "user", "v1")                                       # cached: no second ledger row
    rows = [json.loads(x) for x in (tmp_path / "l.jsonl").read_text().splitlines()]
    assert len(rows) == 1 and rows[0]["resolved_snapshot"] == "gpt-6-luna-2026-11-01" and rows[0]["model"] == "gpt-6-luna"


class _Fake:
    def __init__(self, reply):
        self.reply, self.calls, self.model = reply, 0, "fake"

    def ask(self, task, system, user, version):
        self.calls += 1
        return self.reply, {"snapshot": "fake-snapshot", "model": "fake", "at": "t"}


def _bank_family(band=3):
    fams = json.loads((BANK_DIR / "sat_math.json").read_text())["families"]
    return next(f for f in fams if f["provenance"]["band"] == band and f["answer_format"] == "student_produced_response"
                and not f["name"].startswith("g_xsat_s"))


def test_pipeline_accepts_a_good_family_and_rejects_a_near_copy(tmp_path):
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    fam = _bank_family(3)
    spec = {k: v for k, v in fam.items() if k not in ("provenance", "name", "cartridge", "skill", "answer_format")}
    seed = {"seed_id": "sat-seed-999", "source_name": "test", "source_url": "https://example.org", "retrieved_on": "x",
            "skill": fam["skill"], "content_area": fam["content_area"], "operations": ["a", "b", "c"], "concepts": ["c"],
            "answer_format": fam["answer_format"], "difficulty": "hard", "target_band": 3, "trap_types": ["t"],
            "shingle_hashes": [], "number_set": []}
    base = {(fam["skill"], fam["answer_format"]): {"skill_name": "x", "avoid": [], "library": []}}
    confirm = {"traps": [{"misconception": t["misconception"], "matches": True} for t in spec["traps"]],
               "new_misconceptions": [], "one_defensible_answer": True, "exam_level": True, "band_ok": True,
               "original": True, "transformed": True, "same_type": True, "issues": [], "agree": True}
    out = sg.run_seed(seed, carts, _Fake({"spec": spec, "new_misconceptions": [], "note": "n"}), _Fake(confirm),
                      set(), lambda e: None, base, rounds=1)
    assert out["ok"], out
    if True:
        assert out["spec"]["provenance"]["source"] == "model-generated, code-verified"
        assert out["provenance"]["drafter_snapshot"] == "fake-snapshot" and out["provenance"]["seed_id"] == "sat-seed-999"
        # the same family against a source whose hashed shingles are its own stems is a near copy
        cart = carts["sat_math"]
        q = sg.sample_items(out and __import__("prepzy_check.family_spec", fromlist=["Spec"]).Spec(out["spec"]), cart, 1)[0]
        seed["shingle_hashes"] = sg.shingle_hashes(q.question)
        again = sg.run_seed(seed, carts, _Fake({"spec": spec, "new_misconceptions": [], "note": "n"}), _Fake(confirm),
                            set(), lambda e: None, base, rounds=1)
        assert not again["ok"] and again["near_rejects"] == 1


def test_provenance_file_keeps_the_families_key(tmp_path):
    p = tmp_path / "provenance_sat.json"
    sg.save_provenance("g_xsat_s001_b3", {"seed_id": "sat-seed-001"}, p)
    doc = json.loads(p.read_text())
    assert doc["families"] == [] and doc["provenance"]["g_xsat_s001_b3"]["seed_id"] == "sat-seed-001"
