# Findings: Prepzy Check v2 baseline

> Historical record (v2 (0.2), 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Synthetic benchmark, 100 template items per template, seed 1, about 14,000 checks. Full table:
`reports/benchmark_baseline.md` (and `.json`). Reproduce:
`PYTHONPATH=src python -m prepzy_check.tools benchmark --per-template 100 --out reports/run`

## Headline
* **Wrong verdicts 0 and false alarms 0 in every area on bank questions**, across SAT, ACT,
  GRE, GMAT Quant and GMAT Data Sufficiency.
* **SAT Algebra and SAT Problem-Solving & Data Analysis pass every gate**, bank and off-bank:
  400 clean cases each with zero false alarms (95% upper bound 0.7%).
* Other areas show zero errors but have fewer than about 300 clean cases, so the bound is still
  above 1%: **not yet shippable by the rules, only for lack of evidence.** Geometry areas are
  small because the templates have few distinct right-triangle triples; add templates.
* Off-bank (questions we do not host): zero abstention, 100% topic attribution; one residual
  defect (below), fixed after the run.

## Defects found and fixed
| # | Defect | Effect before fix | Fix |
|---|---|---|---|
| 1 | Fuzzy search matched a different bank question that shared numbers (inherited) | Student checked against the wrong key | Same numbers, order, relations, operators and choices required |
| 2 | Engine read unmatched question prose (inherited) | Off-bank false alarms 20–78% per area | Engine sees only equations cut from the question |
| 3 | Setup error made with true arithmetic located at a later proven line | Proof in the wrong place | Earlier known-trap line wins unless it holds at the key |
| 4 | Trap number that also appears in valid working moved the location | Localisation 50% in geometry | Rule 3 skips lines true at the key; template trap value removed |
| 5 | "x² + 5x − 14 = 0" matched "x² − 5x − 14 = 0" (found in this run: SAT Advanced Math off-bank, 2 false alarms in 200) | Wrong key | Operator sequence must match too (fixed after the run; re-run to confirm) |

## Read with care
* Synthetic cases are clean transcriptions. They measure checking, not handwriting reading.
  Ship decisions need the real-photo benchmark (docs/13, Phase A).
* "Proof share" (40–100%) is how many flawed scripts get a proof rather than "take another
  look". Concept errors made with true arithmetic cannot be proven; the mistake library turns
  them into located known traps. Off-bank items have no traps yet, so off-bank localisation is
  lower in some areas (next step: attach library misconceptions to extracted items by skill).
