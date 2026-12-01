"""seed_gen_gre: seed specs hold no stem text, the near-copy gate works, QC families re-derive their keys."""
import json
import random

from prepzy_check import seed_gen_gre as g

SKILLS18 = 18


def test_seed_file_shape_and_mix():
    seeds = g.load_seeds()
    assert len(seeds) >= 60
    assert len({s["skill"] for s in seeds}) == SKILLS18
    assert sum(s["answer_format"] == "quantitative_comparison" for s in seeds) >= 20
    assert {"multiple_choice_multi", "numeric_entry"} <= {s["answer_format"] for s in seeds}
    assert sum(s["skill"] == "algebraic_comparison" for s in seeds) >= 15
    by = {}
    for s in seeds:
        by.setdefault(s["skill"], []).append(s["difficulty"])
    for skill, ds in by.items():                       # D14: hard >= 30%, easy <= 25% per skill
        assert ds.count("hard") / len(ds) >= 0.30, skill
        assert ds.count("easy") / len(ds) <= 0.25, skill
    for s in seeds:
        assert "stem" not in s and "question" not in s
        assert s["source_url"].startswith("https://") and s["shingle_hashes"] is not None


def test_near_copy_gate():
    seed = g.make_seed("t-1", source_url="https://x", source_name="x", retrieved_on="2026-11-17", skill="averages",
                       content_area="Data Analysis", operations=[], concepts=[], answer_format="numeric_entry",
                       difficulty="hard", trap_types=[],
                       stem="The mean of five numbers is 12 and four of them are 10, 11, 14 and 15. What is the fifth?")
    same = "The mean of five numbers is 12 and four of them are 10, 11, 14 and 15. What is the fifth?"
    assert g.near_copy(same, seed)["reject"]
    assert g.near_copy("A set of six scores has average 9; five of them are 4, 7, 8, 10 and 12. Find the sixth.", seed)["reject"] is False
    only_numbers = "Four of the weights are 15, 14, 11 and 10 kg and the other uses 12 as mean over five items."
    assert g.near_copy(only_numbers, seed)["same_numbers"]
    assert seed["shingle_hashes"] and all(len(h) == 64 for h in seed["shingle_hashes"])


def test_saved_qc_families_rederive_keys():
    fams = g.load_qc()
    assert fams, "no QC family saved"
    for raw in fams:
        spec = g.QCSpec(raw)
        for i in range(5):
            item = spec.build_item(random.Random(f"t-{spec.name}-{i}"))
            assert item["answer"]["choice"] == spec.answer
            assert len({t["answer"] for t in item["traps"]}) == len(item["traps"])
            assert raw["provenance"]["source"] == "model-generated, code-verified"


def test_provenance_file_does_not_break_family_loader():
    from prepzy_check import family_spec
    prov = json.loads(g.PROVENANCE_PATH.read_text(encoding="utf-8"))["family_provenance"]
    assert prov and all(v["drafter"] != v["confirmer"] and v["label"] == "model-generated, code-verified" for v in prov.values())
    assert family_spec.load_dir() is not None
