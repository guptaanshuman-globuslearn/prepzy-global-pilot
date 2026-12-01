"""Skill attribution (offbank.suggest_skill) measured on the College Readiness Math Questions collection.

    PYTHONPATH=src:scripts/dataset_eval python scripts/dataset_eval/crmq_skills.py <curated_collection.json>

Uses the recommended version of each item; reports precision (attributed skill is acceptable for the item's
label) and correct coverage, separately on a tuning half (even positions) and a held-out half (odd positions).
Dataset: The Learning Agency, CC BY 4.0. The collection itself is not stored in this repository."""
import json
import sys
import warnings
from crmq_skill_map import ACCEPT
from prepzy_check.cartridge import load_all
from prepzy_check.offbank import suggest_skill


def measure(items, cart):
    a = [(suggest_skill(i["question"], cart), ACCEPT[i["classification"]["skill"]]) for i in items]
    assigned = [(s, acc) for s, acc in a if s]
    right = sum(s in acc for s, acc in assigned)
    abstain_ok = sum(1 for s, acc in a if s is None and not acc)
    return {"n": len(a), "attributed": len(assigned), "precision": round(right / max(1, len(assigned)), 3),
            "correct_coverage": round(right / len(a), 3), "correct_abstentions": abstain_ok}


def main(path):
    warnings.filterwarnings("ignore")
    cart = load_all("cartridges")["sat_math"]
    rec = [i for i in json.load(open(path))["items"] if i["revision"]["recommended"]]
    out = {"tune": measure(rec[0::2], cart), "holdout": measure(rec[1::2], cart)}
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main(sys.argv[1])
