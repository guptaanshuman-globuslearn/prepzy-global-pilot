# 26 · Public datasets and logical reasoning (v0.12)

> **v0.22.1 (16 Nov 2026):** the review queue is now reviewed by the app itself: `python -m prepzy_check.tools auto-review --exam <exam>` (docs/58 section 4). Code decides; a model only translates; only exact solvers may reject; nothing needs `--human-verified`, which remains an optional override.


> Historical record (v0.12, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Licences checked 9 Nov 2026 (re-check before each commercial release); register in
`src/prepzy_check/datasets.py`. Non-commercial sets are refused in code.

| Dataset | Licence | Use |
|---|---|---|
| GSM8K | MIT | Imported: 400 items each for GRE Quant and SAT Math; every calculator step and final answer re-computed by a safe parser (15-20% of rows rejected) |
| AQuA-RAT | Apache-2.0 | 500 rows queued for review (GRE, GMAT); NOT served: crowd-sourced, known wrong keys |
| MATH, MathQA | MIT / Apache-2.0 | Registered, not yet imported |
| ReClor, RACE, AR-LSAT, ASDiv | research-only / official-exam / NC | Refused |

Only items with `review_status: approved` (or code-generated) are served; `review/` is never loaded.

LSAT: original logical-reasoning items; each answer proven by truth table, each labelled trap
classified by structure (v0.13: 8 generators, 4 skills, 46 scenarios plus 14 class pairs, 400
bank items; details and verification in docs/30). Reading Comprehension and informal argument
questions (assumption, strengthen, weaken, flaw in prose) need human-written, reviewed items.

AQuA-RAT review: `tools review --exam gre_quant [--list | --approve ID | --reject ID --reason ...]`
(docs/30). Code re-solves what it can; the rest needs an explicit `--human-verified`.

Fixed: `tools generate` deleted items on re-run (counted its own file as taken, then
overwrote it; a smaller --per-template shrank the file). It now merges by id.

Next: MathQA import using its programs for code verification; more AQuA solvers; LSAT
Reading Comprehension and informal-argument items written and reviewed by a human;
English/verbal items per docs/24.
