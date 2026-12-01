"""E4: the committed English content is exactly what the builders generate."""
from __future__ import annotations

import json
from pathlib import Path

from prepzy_check.cartridge import load_all
from prepzy_check.english_bank import build_english_files
from prepzy_check.english_content import build_seed_banks, validate_reading_item

ROOT = Path(__file__).resolve().parents[1]


def _canon(text: str, rel: str):
    if rel.endswith(".jsonl"):
        return sorted((json.loads(x) for x in text.splitlines() if x.strip()),
                      key=lambda r: json.dumps(r, sort_keys=True))
    return json.loads(text)


def test_committed_english_files_equal_builder_output():
    built = build_english_files()
    assert built, "builder produced nothing"
    for rel, text in built.items():
        path = ROOT / rel
        assert path.exists(), f"builder file missing from repo: {rel}"
        assert _canon(path.read_text(encoding="utf-8"), rel) == _canon(text, rel), rel


def test_committed_english_files_are_byte_identical_to_builder_output():
    # Stronger than parsed equality: a hand edit that re-orders keys or whitespace is also caught.
    for rel, text in build_english_files().items():
        assert (ROOT / rel).read_text(encoding="utf-8") == text, rel


def test_no_orphan_generated_english_files():
    built = set(build_english_files())
    english = ["act_english", "gmat_verbal", "gre_verbal", "ielts_english", "sat_rw", "toefl_english"]
    for cid in english:
        for f in (ROOT / "cartridges" / cid / "generated").glob("*.jsonl"):
            if f.name.startswith("seedgen"):
                continue   # model-drafted and ledgered (seed_gen_*), not reproducible offline; never shown to users
            assert f.relative_to(ROOT).as_posix() in built, f"{f} is not produced by the builder"


def test_builder_is_deterministic_and_seed_banks_pass_their_own_validator():
    assert build_english_files() == build_english_files()
    for rows in build_seed_banks().values():
        for row in rows:
            if (row.get("stimulus") or {}).get("type") == "passage":
                validate_reading_item(row)   # GRE 5-choice items used to fail here


def test_every_builder_item_loads_and_ids_are_unique():
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    seen: set[str] = set()
    for rel, text in build_english_files().items():
        if rel.endswith(".jsonl") and rel.startswith("cartridges/"):
            for line in text.splitlines():
                qid = json.loads(line)["id"]
                assert qid not in seen, qid
                seen.add(qid)
                assert qid in carts[rel.split("/")[1]].questions
