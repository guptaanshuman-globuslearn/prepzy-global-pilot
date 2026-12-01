"""seed_gen_gmat: seeds hold no source text, the near-copy and level gates work, the ledger carries the snapshot id,
and the pipeline runs end to end against a mocked API (no network, no money)."""
import json
import re
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from prepzy_check import seed_gen_gmat as sg
from prepzy_check.cartridge import load_all
from prepzy_check.family_gen import Spend

ROOT = Path(__file__).resolve().parents[1]
SPEC = {"cartridge": "gmat_quant", "skill": "statistics", "answer_format": "multiple_choice_one", "params": {"c": {"int": [3, 9]}, "m1": {"int": [20, 30]}, "q": {"int": [1, 4]}, "j": {"choice": [1, 5]}, "g": {"int": [3, 9]}}, "derived": {"a": "2*c", "b": "3*c", "m2": "m1+5*q", "n": "c*j", "tot": "5*c", "s": "a*m1+b*m2", "mean12": "m1+3*q", "t": "m1+3*q+g", "m3": "m1+3*q+g+5*g*c/(c*j)"}, "constraints": ["n != tot", "n != 2*g", "n != m1", "n != g", "g != tot", "g != m1", "tot != m1", "m3 == floor(m3)"], "words": {"x": ["crates"]}, "unknown": "u", "givens": ["({s} + {m3}*u)/({tot} + u) = {t}"], "key": "n", "question": "Shelf A holds {a} boxes averaging {m1} kg and shelf B holds {b} boxes averaging {m2} kg. A third shelf holds some boxes of {m3} kg each. With all three shelves the average is {g} kg above the average of shelves A and B. How many boxes are on the third shelf?", "solution": ["A + B total = {a}*{m1} + {b}*{m2} = {s}", "A + B average = {s}/{tot} = {mean12}", "target average = {mean12} + {g} = {t}", "{s} + {m3}u = {t}({tot} + u)", "u = {n}"], "faster": "Use how far the new boxes sit above the target.", "prefix": "", "traps": [{"misconception": "gen.statistics.unweighted_group_means", "wrong_givens": ["u = {m1}"], "why": "The first shelf average was used as the count.", "corrected": "Weight by counts."}, {"misconception": "gen.statistics.omitted_added_count", "wrong_givens": ["({s} + {m3}*u)/({tot}) = {t}"], "why": "The new boxes were left out of the denominator.", "corrected": "Divide by the total count."}, {"misconception": "gen.statistics.reversed_counts", "wrong_givens": ["u = {g}"], "why": "The gap above the average was used as the count.", "corrected": "Set up the weighted mean."}, {"misconception": "gen.statistics.ignored_extreme_gap", "wrong_givens": ["u = {tot}"], "why": "The number of boxes already on shelves A and B was used.", "corrected": "Solve for the third shelf."}]}


@pytest.fixture(scope="module")
def carts():
    return load_all(str(ROOT / "cartridges"), include_unserved=True)


@pytest.fixture(scope="module")
def seeds():
    return sg.load_seeds()


def test_seed_file_shape_coverage_and_mix(seeds):
    assert len(seeds) >= 50 and len({s["seed_id"] for s in seeds}) == len(seeds)
    assert {s["skill"] for s in seeds} == set(sg.SKILLS)                      # all 7 GMAT Quant skills
    for skill in sg.SKILLS:
        rows = [s for s in seeds if s["skill"] == skill]
        assert sum(r["difficulty"] == "hard" for r in rows) / len(rows) >= 0.30          # D14
        assert sum(r["difficulty"] == "easy" for r in rows) / len(rows) <= 0.25
    for s in seeds:
        assert s["retrieved_on"] == "2026-11-17" and s["source_url"].startswith("https://")
        assert s["shingle_hashes"] and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in s["shingle_hashes"])
        assert s["operations"] and s["concepts"] and s["trap_types"] and s["answer_format"] == "multiple_choice_one"
        # abstract only: no field is long enough to hold a question stem
        for field in ("operations", "concepts", "trap_types"):
            assert all(len(x.split()) <= 8 for x in s[field])


def test_drafter_never_sees_url_hashes_or_wording(seeds):
    view = json.dumps(sg.seed_view(seeds[0]))
    assert seeds[0]["source_url"] not in view and seeds[0]["shingle_hashes"][0] not in view


def _seed(text, numbers):
    return {"seed_id": "t", "shingle_hashes": sorted(sg.shingle_hashes(text)), "number_set": numbers}


def test_near_copy_gate():
    src = "a shop sells 12 pens and 8 books and the owner wants the total price of all items sold today"
    seed = _seed(src, [12, 8])
    same = sg.near_copy(src + " in dollars", seed)
    assert same["reject"] and same["overlap"] > 0.10
    only_numbers = sg.near_copy("A ferry carries 8 cars and 12 vans across a river each hour of the morning", seed)
    assert only_numbers["same_numbers"] and only_numbers["reject"]
    fresh = sg.near_copy("A ferry carries 9 cars and 14 vans across a river each hour of the morning", seed)
    assert not fresh["reject"] and fresh["overlap"] == 0
    assert sg.number_set("1,250 sheets and 3.5 kg, -4") == {1250.0, 3.5, 4.0}


def test_gate_spec_accepts_fresh_and_rejects_copy_and_low_level(carts):
    fresh = {"seed_id": "s", "difficulty": "medium", "shingle_hashes": ["0" * 64], "number_set": [9, 4, 8, 168]}
    spec = dict(SPEC, name="g_t_seedtest")
    stats: dict = {}
    assert sg.gate_spec(spec, fresh, carts, stats, n=20) == []
    assert stats["s"]["level_share_at_or_above_target"] >= 0.8
    # a seed whose hashed shingles are those of this very family's stems: a copy
    from prepzy_check.family_spec import Spec
    import random
    item, _ = Spec(dict(spec, content_area="Arithmetic")).build_item(random.Random("seedgate-g_t_seedtest-0"))
    copy = dict(fresh, shingle_hashes=sorted(sg.shingle_hashes(item["question"])))
    problems = sg.gate_spec(spec, copy, carts, {}, n=20)
    assert problems and "near-copy" in problems[0]
    hard = dict(fresh, difficulty="hard")                                      # target band 3: this family measures 2
    assert any("level audit" in p for p in sg.gate_spec(spec, hard, carts, {}, n=20))


def _transport(calls, drafter_snapshot="gpt-6-luna-2026-11-12"):
    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        if body["model"] == sg.SEED_DRAFTER:
            content = {"spec": SPEC, "new_misconceptions": [], "note": "transformed"}
            snap = drafter_snapshot
        else:
            ids = [t["misconception"] for t in json.loads(body["messages"][1]["content"])["spec"]["traps"]]
            content = {"traps": [{"misconception": i, "matches": True, "reason": "ok"} for i in ids],
                       "one_defensible_answer": True, "exam_level": True, "band_ok": True, "original": True,
                       "issues": [], "agree": True}
            snap = sg.CONFIRMER
        return httpx.Response(200, json={"model": snap, "choices": [{"message": {"content": json.dumps(content)}}],
                                         "usage": {"prompt_tokens": 1000, "completion_tokens": 500}})
    return httpx.MockTransport(handler)


def test_end_to_end_mocked_with_ledger_snapshot_and_provenance(carts, seeds, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-not-a-key")
    from prepzy_check.family_gen import existing_shapes_for
    calls: list = []
    spend = Spend(Decimal("1"))
    ledger = tmp_path / "ledger.jsonl"
    drafter = sg.SeedClient(sg.SEED_DRAFTER, spend, tmp_path / "c", effort="medium", seed_mode=True, ledger=ledger,
                            transport=_transport(calls))
    inner = sg.SeedClient(sg.CONFIRMER, spend, tmp_path / "c", ledger=ledger, transport=_transport(calls))
    stats: dict = {}
    seed = next(s for s in seeds if s["seed_id"] == "gmat-seed-033")           # medium statistics: band 2
    idx = seeds.index(seed)
    log = []
    r = sg.run_seed(seed, idx, carts, drafter, sg.GatedConfirmer(inner, carts, stats), existing_shapes_for(carts),
                    log.append, rounds=1)
    assert r["ok"], r
    spec = r["spec"]
    p = spec["provenance"]
    assert p["source"] == "model-generated, code-verified" and p["drafter"] == "gpt-6-luna"
    assert p["drafter_snapshot"] == "gpt-6-luna-2026-11-12" and p["confirmer"] != p["drafter"]
    from prepzy_check.family_spec import spec_sha
    assert p["spec_sha256"] == spec_sha(spec) and p["seed_id"] == "gmat-seed-033"
    rows = [json.loads(x) for x in ledger.read_text().splitlines()]
    assert {x["task"] for x in rows} == {"bank-draft", "bank-confirm"} and all(x["snapshot"] for x in rows)
    assert rows[0]["snapshot"] == "gpt-6-luna-2026-11-12" and all(x["seed_id"] == "gmat-seed-033" for x in rows)
    # the drafter got the abstract seed and the transformation rules, never the url or hashes
    sent = json.dumps(calls[0])
    assert "SEED TRANSFORMATION" in sent and seed["source_url"] not in sent and seed["shingle_hashes"][0] not in sent
    prov = sg.provenance_row(seed, spec)
    assert prov["label"] == "model-generated, code-verified" and prov["drafter_snapshot"] == "gpt-6-luna-2026-11-12"
    path = tmp_path / "provenance.json"
    sg.save_provenance([prov], path)
    assert json.loads(path.read_text())["provenance"][0]["seed_id"] == "gmat-seed-033"


def test_near_copy_spec_is_bounced_without_paying_the_confirmer(carts, seeds, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-not-a-key")
    calls: list = []
    seed = dict(next(s for s in seeds if s["seed_id"] == "gmat-seed-033"))
    from prepzy_check.family_spec import Spec
    import random
    item, _ = Spec(dict(SPEC, name="g_t_seedtest", content_area="Arithmetic")).build_item(random.Random("seedgate-x-0"))
    seed["number_set"] = sorted(sg.number_set(item["question"]))             # make the source look like this stem
    spend = Spend(Decimal("1"))
    inner = sg.SeedClient(sg.CONFIRMER, spend, tmp_path / "c", ledger=tmp_path / "l.jsonl", transport=_transport(calls))
    gate = sg.GatedConfirmer(inner, carts, {})
    sg._CTX.seed = seed
    user = json.dumps({"spec": dict(SPEC, name="g_t_seedtest")})
    # the family's numbers vary per seed, so only items that hit the same number set are flagged: force by overlap
    seed["shingle_hashes"] = sorted(sg.shingle_hashes(item["question"]))
    verdict, meta = gate.ask("bank-confirm", "s", user, "v")
    assert verdict["agree"] is False and "near-copy" in verdict["issues"][0] and meta["model"] == "code"
    assert not calls                                                           # no paid call was made
