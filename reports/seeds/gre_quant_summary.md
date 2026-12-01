# GRE Quant seed-based generation: summary (17-18 Nov 2026)

Items are model-generated, code-verified (never human-verified, not official or real exam questions). Source stems are not stored: `reports/seeds/gre_quant_seeds.jsonl` holds abstract seed specs and shingle hashes only.

- Seeds: 102 specs, 18 skills, 36 QC (20 algebraic_comparison), 16 multi-answer, 17 numeric entry. Sources (names): ETS GRE sample questions (official free PDF), AnalyzeMath, Online Math Learning, Manhattan Review, Menlo Coaching, Dummies, Magoosh, Galvanize, Princeton Review, Open Exam Prep, Test Ninjas, Mometrix.
- Families accepted (code verification on 200 draws + different-model confirmation): 25 (19 QC, 6 select-one/numeric). Accepted events in the log: 28; 3 accepted in a killed run were not saved.
- New items served: 120 (QC 60). Only QC families with 3 named traps are served (v23 bank test: every wrong option needs its own misconception); 13 of the 19 QC families (2 traps each) are saved but not materialised.
- Rejected for near-copy: 9 drafting rounds (gate: >10% shared 5-word shingles or same number set).
- Level audit (level-2026-11-17.1), gre_quant: before 1712 items, 221 below level; after 1832 items, 221 below level (the same 221; none of the new items are below). New items by measured band: {3: 80, 2: 40}.
- Content audit gre_quant: 1832 checked, 0 issues. Key check: every new item's key grades correct and no trap grades correct (0 failures); QC keys are re-derived by code on a grid of values of the free variables (grid-verified, not a proof) and confirmed by gpt-5.4-2026-03-05.
- algebraic_comparison: 80 served, of which 40 new exam-level (the gap needed 38): the 38 flagged items can now be retired without going under 40 (80 served, 42 non-flagged remain after retiring).

## D14 mix per skill (hard share / easy share, items)

| Skill | Before | After | New items |
|---|---|---|---|
| algebraic_comparison | 5% / 82% (40) | 28% / 41% (80) | 40 ({'hard': 20, 'medium': 20}) |
| averages | 10% / 80% (221) | 12% / 71% (251) | 30 ({'medium': 20, 'hard': 10}) |
| circles | 20% / 41% (51) | 20% / 41% (51) | 0 ({}) |
| data_interpretation | 38% / 12% (96) | 38% / 12% (96) | 0 ({}) |
| fractions_percents | 21% / 53% (94) | 21% / 53% (94) | 0 ({}) |
| integers_divisibility | 10% / 10% (212) | 9% / 9% (222) | 10 ({'medium': 10}) |
| linear_equations | 29% / 37% (75) | 29% / 37% (75) | 0 ({}) |
| median_mode_range | 33% / 33% (60) | 33% / 33% (60) | 0 ({}) |
| percent_change | 29% / 38% (69) | 29% / 38% (69) | 0 ({}) |
| primes_factors | 33% / 33% (61) | 33% / 33% (61) | 0 ({}) |
| probability | 12% / 42% (83) | 11% / 38% (93) | 10 ({'medium': 10}) |
| quadratic_equations | 7% / 77% (136) | 7% / 72% (146) | 10 ({'medium': 10}) |
| quadrilaterals | 25% / 48% (81) | 25% / 48% (81) | 0 ({}) |
| ratios_algebra | 25% / 42% (83) | 23% / 38% (93) | 10 ({'medium': 10}) |
| solids | 25% / 48% (80) | 25% / 48% (80) | 0 ({}) |
| statistics_sets | 16% / 34% (62) | 16% / 34% (62) | 0 ({}) |
| triangles | 18% / 63% (111) | 17% / 58% (121) | 10 ({'medium': 10}) |
| word_problems_arithmetic | 21% / 47% (97) | 21% / 47% (97) | 0 ({}) |

Labels follow the target band of the seed (easy 1, medium 2, hard 3); several items measure one band higher than labelled and no label was lowered. D14 (hard >= 30%, easy <= 25% per skill) is still unmet in most skills because the old bank is large; the new items move it but cannot fix it alone.

## Spend and models

| Model | Resolved snapshot | Calls | USD |
|---|---|---|---|
| gpt-6-luna | gpt-6-luna | 122 | 0.31 |
| gpt-5.4-2026-03-05 | gpt-5.4-2026-03-05 | 54 | 0.58 |
| gpt-5.5-2026-04-23 | gpt-5.5-2026-04-23 | 146 | 22.30 |

Total US${sum(spend.values()):.2f} of the US$25 cap. Drafter gpt-6-luna (undated; resolved id logged in every ledger line and in provenance) for medium seeds with gpt-5.5-2026-04-23 for hard seeds and as fallback; confirmer gpt-5.4-2026-03-05. Ledger: `reports/generation/spend_seed_gre.jsonl`; decisions: `reports/generation/seed_gre_decisions.jsonl`.

## Not done

- Multi-answer (16 seeds) and data-interpretation (5 seeds) were not generated: the spec formats cannot express them. Seeds are recorded.
- The drill families (avg, rem, tri, rootsum, succ, probint) got only a few accepted select-one/numeric families (6) and 2 served QC families (averages, triangles); gpt-5.5 hard drafting used 96% of the cap. 13 QC families need a third trap (a re-draft) before they can be served.
- Existing items were not retired.

## Update, second budget (18 Nov 2026; owner approved a further US$25)

- Merged feature/content-review-hardening (clean). Third-trap top-up (gpt-5.5-2026-04-23 drafts the trap, gpt-5.4-2026-03-05 confirms): 7 of the 13 two-trap QC families now have 3 traps and are served; 6 are still unserved. Then 24 + 24 more seeds were run (select-one, numeric, QC).
- Families accepted in total: 39 (23 QC, 16 select-one/numeric). Items served from this job: 330 (170 QC, 130 select-one, 30 numeric entry); none below level; measured band 3 for 220, band 2 for 110. Key check: 0 failures (every key grades correct, no trap grades correct). Content audit gre_quant: 2,042 checked, 0 errors, 0 warnings.
- Level audit gre_quant: 2,042 served, 221 below level (all old items; was 1,712 / 221). `algebraic_comparison`: 170 served, 130 new exam-level, hard share 5% to 19%, easy share 82% to 31%.
- Per-skill new items and hard/easy share (before to after): algebraic_comparison 130 (hard 30, medium 80, easy 20; 5/82 to 19/31), averages 50 (20 hard, 30 medium; 10/80 to 15/65), median_mode_range 20 (10 hard; 33/33 to 38/25), percent_change 20 (10 hard; 29/38 to 34/29), solids 10 hard (25/48 to 33/42), statistics_sets 10 hard (16/34 to 28/29), triangles 30 (10 hard; 18/63 to 21/50), integers_divisibility 10, primes_factors 10, probability 10, quadratic_equations 10, ratios_algebra 10, word_problems_arithmetic 10 (all medium). No new items for circles, data_interpretation, fractions_percents (the 20 earlier QC items were not served after a third-trap rule), linear_equations, quadrilaterals.
- D14 is met in few skills: easy share still above 25% for most skills because of the old bank; retiring the flagged items is the lever, not more generation.
- Defect found and fixed: with parallel workers, a misconception registered in-process by a failed family could be used by another family without being persisted. One family (seed 054) was dropped; `save()` now refuses such a family.
- Second-budget spend US$16.93 (ledger lines 323 on); all spend US$40.11. Near-copy rejections in the decision log: 11 rounds. Models: gpt-5.5-2026-04-23 drafts hard (and fallback), gpt-6-luna (resolved id gpt-6-luna) drafts medium, gpt-5.4-2026-03-05 confirms.
- Left: 6 QC families without a third trap; multi-answer and data-interpretation seeds (not expressible); rem, rootsum, succ drill families (old templates) are covered only through integers_divisibility/averages/probability items; no existing items retired.
