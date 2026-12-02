"""SAT R&W seed-spec generation: seeds are abstract, gates are code, the two-model check is mocked (no network)."""
import argparse
import copy
import json
from decimal import Decimal

import httpx
import pytest

from prepzy_check import catalog
from prepzy_check import seed_gen_sat_rw as G
from prepzy_check.cartridge import load_cartridge

SEEDS = G.load_seeds()


def seed(skill):
    return next(s for s in SEEDS if s["skill"] == skill)


# ------------------------------------------------------------------ the seed file
def test_seed_specs_cover_every_skill_and_hold_no_source_text():
    assert len(SEEDS) >= 60
    assert {s["skill"] for s in SEEDS} == set(G.KINDS)           # info_ideas is an umbrella with no question type
    assert len({s["seed_id"] for s in SEEDS}) == len(SEEDS)
    for s in SEEDS:
        assert s["source_url"].startswith("https://") and s["retrieved_on"] == "2026-11-17"
        assert s["difficulty"] in {"easy", "medium", "hard"} and s["shingle_hashes"] == [] or s["shingle_hashes"]
        for k in ("question_type", "passage_genre_topic", "reasoning_demanded"):
            assert len(s[k]) < 140, "a seed spec is a short abstract description, never source text"
        assert all(len(x) < 100 for x in s["distractor_patterns"])
    assert {s["content_area"] for s in SEEDS} == {"Craft and Structure", "Information and Ideas", "Expression of Ideas",
                                                  "Standard English Conventions"}


def test_topics_are_assigned_by_code_and_never_the_seeds_own():
    for s in SEEDS:
        banned = {w for w in G.words(s["passage_genre_topic"]) if len(w) > 3}
        for n in range(4):
            t = G.pick_topic(s, n)
            assert not banned & set(G.words(t))
            assert t == G.pick_topic(s, n)


# ------------------------------------------------------------------ drafts used by the tests
CONV = {"text": "The collection of preserved tide-pool samples ___ stored in the cold room beside the lab.",
        "stem": "Which choice completes the text so that it conforms to the conventions of Standard English?",
        "key": "is", "rationale": "The subject is the singular noun collection, not the plural samples, so the verb is singular.",
        "wrongs": [{"text": "are", "misconception": "eng.sat.agreement.nearest_noun",
                    "why": "It agrees with the nearby plural noun samples rather than the real subject."},
                   {"text": "have been", "misconception": "eng.sat.agreement.number_shift",
                    "why": "This plural verb phrase cannot go with the singular subject collection."},
                   {"text": "were", "misconception": "eng.sat.agreement.tense_shift",
                    "why": "This is plural and also shifts to the past when the sentence is present."}]}
READ = {"title": "Marsh restoration", "passage":
        "When engineers first proposed rebuilding the salt marsh along the estuary, many residents doubted that grass could slow a storm surge. "
        "A three-year monitoring project then measured wave height before and after the restored marsh matured. "
        "Waves reaching the village shrank by nearly half, even though the sea wall itself was never raised.",
        "question": "Which choice best states the main idea of the text?",
        "key": "Restoring natural marsh vegetation lowered storm waves enough to protect the village without a taller wall.",
        "key_spans": ["Waves reaching the village shrank by nearly half, even though the sea wall itself was never raised."],
        "rationale": "The measured drop in wave height after the marsh matured is the text's central result.",
        "wrongs": [{"text": "Residents of the estuary have always opposed large engineering projects.", "flaw": "unsupported", "span": None,
                    "note": "The text only reports initial doubt, never a general opposition to engineering."},
                   {"text": "Sea walls should be replaced by marshes in every coastal community.", "flaw": "too_broad",
                    "span": None, "note": "One estuary study cannot justify a rule for every coastal community."},
                   {"text": "Monitoring lasted three years in the village.", "flaw": "too_narrow",
                    "span": "A three-year monitoring project then measured wave height before and after the restored marsh matured.",
                    "note": "That detail describes the method, not the finding the passage reports."}]}
SYNTH = {"goal": "The student wants to emphasise how long the trail is. Which choice most effectively uses relevant information from the notes to accomplish this goal?",
         "notes": ["The ridge trail opened in 1958.", "The trail runs 212 kilometres from the coast to the border.",
                   "Hikers often finish it in three weeks.", "Wildflowers bloom along its lower half in June."],
         "key": "The ridge trail stretches 212 kilometres from the coast to the border.",
         "rationale": "Only this choice states the trail's length, which is the goal the student named.",
         "wrongs": [{"text": "The ridge trail opened in 1958 and has drawn hikers ever since.", "misconception": "eng.sat.synthesis.off_goal",
                     "why": "It gives the opening date and says nothing about how long the trail is."},
                    {"text": "Hikers often finish the ridge trail in about three weeks.", "misconception": "eng.sat.synthesis.partial_goal",
                     "why": "Travel time only hints at length and never states the distance."},
                    {"text": "Wildflowers bloom along the lower half of the ridge trail in June.", "misconception": "eng.sat.synthesis.off_goal",
                     "why": "It describes scenery, which does not address the length of the trail."}]}
QUANT = {"title": "Cafe visits", "intro": "A student compares average weekly visitors at three campus cafes in two terms.",
         "table": {"title": "Table 1. Weekly visitors (hundreds)", "row_header": "Cafe", "columns": ["Autumn", "Spring"],
                   "rows": {"Annex": [40, 52], "Dome": [30, 24], "Hall": [18, 19]}},
         "question": "Which choice most effectively uses data from the table to support the claim that visits did not rise at every cafe?",
         "key": "Dome fell from 30 hundred weekly visitors to 24 hundred while Annex and Hall both gained.",
         "key_claim": {"kind": "gt", "a": ["Dome", "Autumn"], "b": ["Dome", "Spring"]},
         "key_spans": ["Table 1. Weekly visitors (hundreds)"],
         "rationale": "Dome is the only cafe whose spring figure is below its autumn figure in the table.",
         "wrongs": [{"text": "Annex drew fewer spring visitors than Dome did.", "flaw": "contradicted", "span": "Annex | 40 | 52", "note": "The table shows Annex ahead of Dome in spring, so this is reversed.",
                     "claim": {"kind": "lt", "a": ["Annex", "Spring"], "b": ["Dome", "Spring"]}},
                    {"text": "Students prefer quiet cafes during exam weeks.", "flaw": "unsupported", "span": None, "note": "Nothing in the table or the context addresses student preferences.", "claim": None},
                    {"text": "Hall had the lowest visitors in both terms combined across the campus.", "flaw": "too_broad", "span": None, "note": "Combined totals across the campus are never given in the table.", "claim": None}]}
DRAFTS = {"conv": CONV, "reading": READ, "synth": SYNTH, "quant": QUANT}
SKILL_FOR = {"conv": "sat.rw.subject_verb_agreement", "reading": "sat.rw.central_ideas",
             "synth": "sat.rw.rhetorical_synthesis", "quant": "sat.rw.command_evidence_quant"}
META = {"drafter": "gpt-6-luna", "drafter_snapshot": "gpt-6-luna-2026-10-01", "confirmer": G.CONFIRMER, "topic": "tide pools"}


def build(kind, **changes):
    d = copy.deepcopy(DRAFTS[kind])
    d.update(changes)
    return G.build_item(seed(SKILL_FOR[kind]), d, f"sat-rw-sg26-test-{kind}", META)


# ------------------------------------------------------------------ building and the gates
@pytest.mark.parametrize("kind", ["conv", "reading", "synth", "quant"])
def test_valid_drafts_build_items_that_the_real_loader_accepts(kind):
    item = build(kind)
    G.loader_check(item)
    G.length_gate(item, seed(SKILL_FOR[kind]))
    G.level_sanity(item)
    assert item["review_status"] == G.STATUS != "approved"
    p = item["provenance"]
    assert p["label"] == "model-generated, model-confirmed (two models), not code-verified"
    assert (p["seed_id"], p["source_name"], p["source_url"]) == tuple(seed(SKILL_FOR[kind])[k] for k in ("seed_id", "source_name", "source_url"))
    assert p["drafter_snapshot"] == "gpt-6-luna-2026-10-01" and p["human_verified"] is False and p["official"] is False
    assert len(item["choices"]) == 4 and item["answer"]["choice"] in item["choices"]
    assert item["choices"][item["answer"]["choice"]] == DRAFTS[kind]["key"]
    assert build(kind)["choices"] == item["choices"]            # the shuffle is deterministic per id


def test_one_key_and_choice_count_gates():
    with pytest.raises(G.Reject) as e:
        build("conv", wrongs=CONV["wrongs"][:2])
    assert e.value.reason == "choice_count"
    dup = copy.deepcopy(CONV["wrongs"])
    dup[0]["text"] = "is"
    with pytest.raises(G.Reject) as e:
        build("conv", wrongs=dup)
    assert e.value.reason == "one_key"


def test_misconception_must_belong_to_the_skill():
    bad = copy.deepcopy(CONV["wrongs"])
    bad[0]["misconception"] = "eng.sat.punct.unneeded_comma"
    with pytest.raises(G.Reject) as e:
        build("conv", wrongs=bad)
    assert e.value.reason == "schema"


def test_reading_evidence_contract_is_enforced():
    with pytest.raises(G.Reject) as e:
        build("reading", key_spans=["A sentence that is not in the passage at all, written by nobody."])
    assert e.value.reason == "evidence_contract"
    copied = copy.deepcopy(READ["wrongs"])
    copied[0]["text"] = "Waves reaching the village shrank by nearly half"
    with pytest.raises(G.Reject):
        build("reading", wrongs=copied)


def test_quant_key_must_be_true_of_the_table():
    with pytest.raises(G.Reject) as e:
        build("quant", key_claim={"kind": "gt", "a": ["Annex", "Autumn"], "b": ["Annex", "Spring"]})
    assert e.value.reason == "key_claim_false"


def test_length_gate():
    item = build("reading")
    item["stimulus"]["passage"] = "Too short to be a real passage."
    with pytest.raises(G.Reject) as e:
        G.length_gate(item, seed("sat.rw.central_ideas"))
    assert e.value.reason == "length"


def test_near_copy_gate_rejects_more_than_ten_percent_overlap():
    item = build("reading")
    s = copy.deepcopy(seed("sat.rw.central_ideas"))
    s["shingle_hashes"] = sorted(G.shingles(G.item_text(item)))              # a source identical to the item
    with pytest.raises(G.Reject) as e:
        G.near_copy_gate(item, s)
    assert e.value.reason == "near_copy"
    s["shingle_hashes"] = sorted(G.shingles("an entirely different source text about orchids and rain forests in spring"))
    assert G.near_copy_gate(item, s) == {"checked": True, "overlap": 0.0}
    assert G.near_copy_gate(item, seed("sat.rw.central_ideas")) == {"checked": False, "overlap": None}
    half = sorted(G.shingles(G.item_text(item)))[: int(len(G.shingles(G.item_text(item))) * 0.09)]
    s["shingle_hashes"] = half
    assert G.near_copy_gate(item, s)["checked"]                              # 9% passes


def test_duplicate_gate_against_the_bank_and_the_run():
    bank = G.Bank()
    first = build("conv")
    bank.check_and_add(first)
    with pytest.raises(G.Reject) as e:
        bank.check_and_add(copy.deepcopy(first))
    assert e.value.reason == "duplicate"
    existing = next(iter(load_cartridge(G.CART, include_unserved=True).questions.values()))
    clone = copy.deepcopy(first)
    clone["question"], clone["choices"] = existing.question, dict(existing.choices)
    with pytest.raises(G.Reject):
        bank.check_and_add(clone)


def test_reading_level_sanity_rejects_gibberish():
    item = build("reading")
    item["stimulus"]["passage"] = "a b c d e. " * 20
    with pytest.raises(G.Reject) as e:
        G.level_sanity(item)
    assert e.value.reason == "reading_level"


# ------------------------------------------------------------------ the whole run with a mocked API
def mock_api(solve_wrong=False, level="at", mini_steps=2, mini_level="at"):
    def handler(request):
        body = json.loads(request.content)
        system, user = body["messages"][0]["content"], body["messages"][1]["content"]
        usage = {"prompt_tokens": 1000, "completion_tokens": 400}
        if body["model"] in (G.DRAFTER, G.DRAFTER_HARD):
            skill_line = user.split("\n")[0]
            kind = ("quant" if "quantitative" in skill_line else "synth" if "Rhetorical Synthesis" in skill_line
                    else "conv" if "Standard English Conventions" in skill_line else "reading")
            return httpx.Response(200, json={"model": body["model"] if body["model"] == G.DRAFTER_HARD else "gpt-6-luna-2026-10-01", "usage": usage,
                                             "choices": [{"message": {"content": json.dumps(DRAFTS[kind])}}]})
        if "tutor" in system:                       # blind solve: find the option that is the known key text
            keys = {d["key"] for d in DRAFTS.values()}
            lines = [x for x in user.splitlines() if x[:3] in {"A. ", "B. ", "C. ", "D. "}]
            hit = next(x[0] for x in lines if x[3:] in keys)
            if solve_wrong:
                hit = "A" if hit != "A" else "B"
            out = {"answer": hit, "ambiguity": "none", "confidence": 0.9, "reasoning": "x", "steps": mini_steps}
        elif body["model"] == G.MINI:
            out = {"single_defensible_answer": True, "level": mini_level, "distractors_wrong_for_stated_reason": True,
                   "wrong_options_with_problems": [], "issues": ""}
        else:
            out = {"single_defensible_answer": True, "level": level, "distractors_wrong_for_stated_reason": True,
                   "wrong_options_with_problems": [], "issues": ""}
        return httpx.Response(200, json={"model": body["model"], "usage": usage,
                                         "choices": [{"message": {"content": json.dumps(out)}}]})
    return httpx.MockTransport(handler)


@pytest.fixture()
def sandbox(tmp_path, monkeypatch):
    for name, fname in [("LEDGER_HARD", "ledger_hard.jsonl"), ("OUT", "out.jsonl"), ("DRY_OUT", "dry.jsonl"), ("LEDGER", "ledger.jsonl"),
                        ("DECISIONS", "decisions.jsonl")]:
        monkeypatch.setattr(G, name, tmp_path / fname)
    monkeypatch.setattr(G, "CACHE", tmp_path / "cache")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    return tmp_path


def args(**kw):
    base = dict(seeds_limit=3, attempts_per_seed=1, target=0, workers=1, cap_usd=1.0, dry_run=False, hard=False)
    base.update(kw)
    return argparse.Namespace(**base)


def test_run_accepts_confirmed_items_and_logs_snapshots(sandbox):
    res = G.run(args(seeds_limit=4), transport=mock_api())
    assert sum(res["accepted"].values()) == 4, res
    rows = [json.loads(x) for x in (sandbox / "out.jsonl").read_text().splitlines()]
    for it in rows:
        assert it["provenance"]["confirmer_snapshot"] == "gpt-5.4-2026-03-05"
        assert it["provenance"]["drafter_snapshot"] == "gpt-6-luna-2026-10-01"
        assert it["review_status"] == G.STATUS and it["provenance"]["code_verified"] is False
    ledger = [json.loads(x) for x in (sandbox / "ledger.jsonl").read_text().splitlines()]
    assert len(ledger) == 4 * 3                                   # draft, solve, judge per item
    assert {r["resolved_snapshot"] for r in ledger} == {"gpt-6-luna-2026-10-01", "gpt-5.4-2026-03-05"}
    assert all(r["usd"] and "resolved_snapshot" in r for r in ledger)
    assert Decimal(res["spent_usd"]) > 0 and "api_key" not in json.dumps(ledger).lower()
    assert "Accepted items: **4**" in G.summary_markdown()


def test_confirmer_disagreement_and_low_level_reject(sandbox, monkeypatch):
    res = G.run(args(seeds_limit=2), transport=mock_api(solve_wrong=True))
    assert res["accepted"] == {} and res["reasons"] == {"confirmer_disagrees": 2}
    assert not (sandbox / "out.jsonl").exists()
    monkeypatch.setattr(G, "CACHE", sandbox / "cache2")              # the reply cache would replay the wrong answers
    res = G.run(args(seeds_limit=2), transport=mock_api(level="below"))
    assert res["reasons"] == {"level_below": 1, "accepted": 1}          # an easy item judged below level is rejected
    kept = json.loads((sandbox / "out.jsonl").read_text().splitlines()[0])
    assert kept["difficulty"] == "easy" and kept["provenance"]["target_difficulty"] == "medium"
    dec = [json.loads(x) for x in (sandbox / "decisions.jsonl").read_text().splitlines()]
    assert {d["outcome"] for d in dec} == {"rejected", "accepted"}


def test_budget_cap_stops_the_run(sandbox):
    res = G.run(args(seeds_limit=4, cap_usd=0.0005), transport=mock_api())
    assert res["reasons"].get("budget_stop") and res["accepted"] == {}


def test_a_second_run_rejects_its_own_earlier_items_as_duplicates(sandbox):
    G.run(args(seeds_limit=1), transport=mock_api())
    res = G.run(args(seeds_limit=1), transport=mock_api())
    assert res["reasons"] == {"duplicate": 1}


# ------------------------------------------------------------------ hidden from students
def test_sat_rw_stays_coming_soon_and_generated_items_are_not_served():
    assert "sat_rw" not in catalog.LIVE and "sat_rw" in catalog.coming_soon({})
    served = load_cartridge(G.CART, include_unserved=True)
    assert not any(q.id.startswith(G.STOP_ID_PREFIX) for q in served.questions.values())
    if G.OUT.exists():
        json.loads((G.CART / "cartridge.json").read_text())     # the cartridge file still parses
        for line in G.OUT.read_text().splitlines():
            it = json.loads(line)
            assert it["review_status"] == G.STATUS and it["provenance"]["label"] == G.LABEL
            assert it["provenance"]["code_verified"] is False and it["provenance"]["human_verified"] is False
            assert it["provenance"]["drafter_snapshot"] and it["provenance"]["confirmer_snapshot"]
            assert {"seed_id", "source_name", "source_url"} <= set(it["provenance"])
            G.loader_check(it)


def test_no_key_in_the_module_or_reports():
    import pathlib
    for p in [pathlib.Path(G.__file__), G.SEEDS]:
        assert "sk-" + "proj" not in p.read_text()


# ------------------------------------------------------------------ hard targets
def test_hard_mode_policy(sandbox, monkeypatch):
    # a one-step solve by the small solver rejects a hard target
    res = G.run(args(seeds_limit=2, hard=True), transport=mock_api(mini_steps=1))
    assert res["reasons"] == {"one_step_hard": 2}
    # one judge saying below never relabels: the hard label stays
    monkeypatch.setattr(G, "CACHE", sandbox / "c2")
    res = G.run(args(seeds_limit=2, hard=True), transport=mock_api(level="below", mini_level="at"))
    assert res["accepted"] and sum(res["accepted"].values()) == 2
    rows = [json.loads(x) for x in (sandbox / "out.jsonl").read_text().splitlines()]
    assert all(r["difficulty"] == "hard" and r["id"].startswith(G.HARD_PREFIX) for r in rows)
    assert rows[0]["provenance"]["level_judgements"] == {G.CONFIRMER: "below", G.MINI: "at"}
    assert rows[0]["provenance"]["drafter"] == G.DRAFTER_HARD and rows[0]["provenance"]["drafter_snapshot"] == G.DRAFTER_HARD
    assert rows[0]["provenance"]["mini_solver"]["steps"] == 2
    # both below: one step down
    monkeypatch.setattr(G, "CACHE", sandbox / "c3")
    monkeypatch.setattr(G, "OUT", sandbox / "out2.jsonl")
    G.run(args(seeds_limit=1, hard=True), transport=mock_api(level="below", mini_level="below"))
    assert json.loads((sandbox / "out2.jsonl").read_text().splitlines()[0])["difficulty"] == "medium"
    led = [json.loads(x) for x in (sandbox / "ledger.jsonl").read_text().splitlines()] if (sandbox / "ledger.jsonl").exists() else []
    assert not led                                                  # the hard run wrote its own ledger, not the standard one
