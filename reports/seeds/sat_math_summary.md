# SAT Math seed-to-family generation: summary (17 Nov 2026)

Status: seeds and pipeline are built and tested; the paid generation run did NOT happen. Every call to
`api.openai.com` from this sandbox is refused by the egress proxy (HTTP 403 on CONNECT, "connect_rejected"; the host is
not on the session's allowlist). The block was not circumvented. Spend is US$0.0000 and no family or item was added.
Re-run where `api.openai.com` is reachable:

    set -a; . ~/.secrets/prepzy.env; set +a
    PYTHONPATH=src python -m prepzy_check.seed_gen_sat --cap-usd 25 --limit 3 --no-save    # 3-seed dry run, check by eye
    PYTHONPATH=src python -m prepzy_check.seed_gen_sat --cap-usd 25                         # full run
    PYTHONPATH=src python -m prepzy_check.bank_gen --materialise                            # then materialise

## Seeds (`reports/seeds/sat_math_seeds.jsonl`)
86 abstract seed specs from 11 free, publicly viewable pages (no source text stored; only shingle hashes and the
number set). All 16 SAT skills are covered. Pages that could not be fetched or showed no question text
(Manhattan Review, test-guide.com, highschooltestprep.com, formbuilder.ai marketplace, truly-free-testing json) were
skipped; direct `curl` to the practice sites is blocked by the proxy and was not worked around.

| Source | Seeds | Stem text available for hashing |
|---|---|---|
| Yocket Prep: hardest SAT math questions | 17 | paraphrase only (hashes weak; number-set gate applies) |
| AnalyzeMath: Digital SAT Practice Test 9 (advanced) | 11 | verbatim |
| AnalyzeMath: Digital SAT Practice Test 1 | 11 | verbatim |
| AnalyzeMath: Digital SAT Hard Grid-In Set 1 | 11 | 4 verbatim, 8 condensed |
| test-ninjas.com: SAT hardest math questions | 10 | verbatim |
| AnalyzeMath: Digital SAT Practice Test 5 | 9 | verbatim |
| Target Test Prep: Digital SAT math questions | 7 | verbatim |
| UWorld College Prep: exam-like SAT math questions | 4 | abbreviated |
| LearnQ blog (two pages) | 4 | verbatim |
| The Princeton Review: SAT math practice | 2 | image stems; none |

Hash basis per seed is recorded in `shingle_basis` (52 verbatim, 11 verbatim-or-condensed, 4 abbreviated, 17
fetch-paraphrase, 2 none). Where the stem could not be read in full, the 5-word-shingle gate is weak and the
number-set gate carries the check; a human near-copy spot check is advised before release.

Target mix per skill (the generated families are never band 1; `target_band` 3 = hard):

| Skill | Seeds | Target hard | Target easy |
|---|---|---|---|
| linear_equations_one_variable | 5 | 2 | 0 |
| linear_systems | 4 | 2 | 0 |
| linear_functions | 5 | 3 | 0 |
| linear_inequalities | 3 | 2 | 0 |
| quadratics | 10 | 7 | 0 |
| exponential_equations | 5 | 3 | 0 |
| nonlinear_functions | 7 | 6 | 0 |
| equivalent_expressions | 7 | 4 | 0 |
| percentages | 4 | 3 | 0 |
| ratios_rates | 6 | 4 | 0 |
| center_spread | 5 | 3 | 0 |
| probability | 4 | 2 | 0 |
| right_triangles | 6 | 4 | 0 |
| trigonometry | 4 | 2 | 0 |
| circles | 7 | 5 | 0 |
| lines_angles | 4 | 2 | 0 |

The cartridge has no area-and-volume skill, so two volume seeds sit under `lines_angles`. One seed (`YO-2b`) borrows the
cost structure of a tiered-pricing question for a budget inequality because no inequality source with text was found;
it is a structure borrow and its question type changes.

## D14 mix and level audit (before; unchanged, nothing was added)
Level audit (`level-2026-11-17.1`, distinct operations): 2,296 SAT items, 529 below exam level (23.0%), 0 hard
single-step; bands 1/2/3 = 1,257 / 616 / 423; context share 35.1%.

D14 mix by stored difficulty label (easy / medium / hard %), before = after:
center_spread 81/10/9, circles 46/34/20, equivalent_expressions 44/43/12, exponential_equations 21/59/20,
linear_equations_one_variable 44/27/29, linear_functions 43/30/26, linear_inequalities 5/85/10, linear_systems
31/40/29, lines_angles 26/50/24, nonlinear_functions 56/27/18, percentages 26/69/5, probability 81/9/10,
quadratics 73/18/8, ratios_rates 67/23/10, right_triangles 63/19/18, trigonometry 42/28/30.
Skills meeting D14 today (hard >= 30%, easy <= 25%): none (trigonometry hard is 30% but easy is 42%).

## Pipeline checks
- Near-copy gate: reject any generated stem (40 built items per family) whose 5-word shingles overlap the source's
  hashed shingles above 10%, or whose number set equals the source's. Rejected for near-copy so far: 0 (no run).
- Level gate: every one of the 40 built items must rate at or above the target band under `level_audit.audit_item`,
  on top of `family_spec.verify` (200 seeds, keys and traps re-derived, median band, no seed below level).
- Confirmer (`gpt-5.4-2026-03-05`) must also answer `transformed` and `same_type` true.
- Provenance per family: `src/prepzy_check/families/bank/provenance_sat.json` (seed_id, source_name, source_url,
  transformation_note, drafter and resolved snapshot, confirmer). Label: "model-generated, code-verified".
- Ledger: `reports/generation/spend_seed_sat.jsonl`, one row per paid call with `resolved_snapshot`.

## Models and spend
Drafter `gpt-6-luna` (undated; resolved snapshot id: not obtained, no reply received). Confirmer
`gpt-5.4-2026-03-05`. Cap US$25. Spend US$0.0000 (3-seed dry run: 3 seeds x 3 rounds all `ProxyError`, nothing billed).
Tests: `tests/test_seed_gen_sat.py` (7 passed; the pipeline is exercised with fake model replies and a mock transport).

## Update 18 Nov 2026: generation run
Status: run done in part. 49 families accepted of 86 seeds (27 hard, 22 medium), 490 items materialised, all code-verified
on 200 seeds (keys and traps re-derived; 0 wrong keys), 0 near-copy rejections. New spend US$14.95 of the US$25 allowed
(gpt-5.5-2026-04-23 14.51, gpt-5.4-2026-03-05 0.39, gpt-6-luna 0.05); luna resolved snapshot id is `gpt-6-luna`.

Items added per skill (hard / medium; none easy): center_spread 10/20, circles 20/0, equivalent_expressions 30/20,
exponential_equations 10/10, linear_equations_one_variable 0/20, linear_functions 10/20, linear_inequalities 0/10,
linear_systems 20/10, lines_angles 0/20, nonlinear_functions 20/0, percentages 20/10, probability 20/10, quadratics 60/30,
ratios_rates 20/10, right_triangles 20/20, trigonometry 10/10.

Left: 37 seeds not accepted (most hard ones failed the 3-round gates: wrong measured band, too few distinct questions,
unparsable wording); 4 removed families to re-run; a medium luna run of 8 seeds produced nothing before it hung and was
stopped. The D14 mix is still short of target: no skill reaches hard >= 30% and easy <= 25% yet, because the easy
items are not retired by this work. About US$10 of the cap is unspent.
