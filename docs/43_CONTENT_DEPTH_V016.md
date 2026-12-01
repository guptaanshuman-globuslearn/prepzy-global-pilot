# 43. Content depth for repeated full tests (v0.16, branch v16-lsat)

> Historical record (v0.16, 10 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Goal (docs/38 section 4.3): enough items for three full LSAT and three full GRE tests with no repeated question.
All content is original, authored through the build-v15 path (`content_v15.build()`), deterministic.

## Changed

| Area | Before | After |
|---|---|---|
| LSAT items (all) | 466 | 572 |
| LSAT RC passages / questions / comparative pairs | 6 / 41 / 1 | 12 / 81 / 3 |
| LSAT prose LR items | 25 | 91 (66 new, `lsat-lr-16-NN`) |
| GRE Quant DI sets (3 questions each) | 30 | 42 (12 new, `gre-quant-di-16-NNN`) |
| GRE quant cartridge items | 1678 | 1714 |
| Tests | 770 | 783 |

Commits (oldest first):
1. `80afd7e` six RC passages (4 singles, 2 pairs; law, humanities, natural science, social science), 40 questions. Module `lsat_v16_rc.py`. Each key cites spans and has a rationale; distractors carry flaw labels (too_broad, too_narrow, contradicted, unsupported, wrong_scope).
2. `82c2c73` mocks: full tests draw without repeats across tests. `_pool` tiers (unseen first, then reuse only when the bank is exhausted), RC section composed as 1 pair plus 3 singles (27 questions), LR section 15 prose plus formal items, `full_availability()["tests"]` reports how many disjoint tests the bank supports.
3. `78521f9` 66 prose LR items in 13 types (necessary assumption 6; sufficient, strengthen, weaken, flaw, principle, parallel flaw, method, must be true, most strongly supported, paradox, main conclusion, role 5 each). Each stores `evidence.argument` = premises (exact stimulus spans), conclusion (exact span, or none), gap. Eight new LR skills mapped in `intelligence.py`. Pair-purpose RC items now use skill `lsat.rc.structure`; the translating-poetry pair was lengthened to reach 450 words (a change to the commit 1 content).
4. GRE: `gre_di_set_v16` (line-graph and grouped-bar scenarios; percent change, mean, difference, share of total, largest rise). Existing 30 sets are unchanged. Sets are rejected at generation unless the intended answer wins by a margin (largest rise by 15 units, largest percent rise by 6 points, share at least 0.2 point from a rounding boundary, no option within 2 points of the key).
5. `tests/test_v16_full_tests.py`: three LSAT and three GRE tests created up front, run, and asserted disjoint; LSAT section sizes and 1 pair per RC section; fallback when five tests are requested.
6. Regenerated `web/exams/*.html` and `web/site_facts.json` (counts only).

New tests: `tests/test_v16_depth.py`, `tests/test_v16_gre_di.py` (keys recomputed from `figure.spec`), `tests/test_v16_full_tests.py`. No existing test or threshold was weakened.

Strict-editor pass: every new RC question and LR item was reviewed for a second defensible answer; items with a second defensible option were rewritten (distractors replaced, stems narrowed). This was a single-author review, not an independent one.

## Verified

- `PYTHONPATH=src python -m pytest -q` -> `783 passed in 215.29s (0:03:35)`
- `PYTHONPATH=src python -m prepzy_check.tools content-audit` -> `lsat: checked=572 errors=0 warnings=400`, `gre_quant: checked=1714 errors=0 warnings=1329` (no errors in any cartridge)
- `PYTHONPATH=src python scripts/build_english_banks.py --check` -> `ok`
- `python scripts/build_site.py --check` -> `ok`
- `PYTHONPATH=src python -m prepzy_check.tools build-v15` is reproducible (tests/test_v15_exams.py) and leaves a clean tree.
- Three non-overlapping LSAT tests (231 distinct items) and three GRE tests assemble and run.

## Assumed or open

- v15 RC passages (176-345 words) are below the 450-550 target; only the new ones meet it (comparative pairs: 450-550 words combined).
- "Realistic proportion" read as 15 prose plus 10 formal-logic items per LR section; the formal items are practice, not real-exam-like.
- 66 LR items were added rather than 65; necessary assumption has 6.
- The v15 LSAT items trip the `key_length_cue` rule's 1.3x threshold in 34 of 66 prose cases (the audit rule applies to English cartridges only). New items keep the key under about 1.25x the longest distractor.
- "Half right" distractors are labelled `contradicted` or `too_narrow` in the machine labels; the entailment contract has no separate flaw type.
- gre_verbal has exactly 81 exam-shaped items, so three GRE verbal sections cannot be disjoint without reuse beyond the gate (the test still passes because of how the routed sections draw; confirm before relying on it).
- Reuse appears only after the bank is exhausted (fallback), by design.
- Generated v16 content is still written to `generated/v15.jsonl`.
- 400 pre-existing `no_machine_key` warnings on lsat are unchanged.
- No official LSAT/GRE facts were added; none need verification.
