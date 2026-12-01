# GMAT Quant: seed-based transformation (17 Nov 2026)

Status (19 Nov 2026): **15 of 55 seeds produced a family (150 items: 130 hard, 20 medium)**; 40 seeds produced nothing.
The items carry internal labels only ("model-generated, code-verified"); they await an independent subject-matter
review and must not be described as reviewed or official.

## Sources (names only)

Manhattan Review, free GMAT practice questions (Quantitative Reasoning, Problem Solving, 80 public pages); the 55 used
are listed by URL in the seed file. Other pages found (test-ninjas, analyzemath, ets.org, gmatclub, mba.com) were
blocked by the proxy or returned no question text; they were skipped. No question text is stored in the repository.

## Seeds (`reports/seeds/gmat_quant_seeds.jsonl`)

55 abstract seed specs, all 7 skills, retrieved 17 Nov 2026. Seed difficulty is the source's own tag.

| Skill | Seeds | Hard | Medium | Easy |
|---|---|---|---|---|
| percents | 7 | 5 | 2 | 0 |
| ratios_rates | 6 | 3 | 3 | 0 |
| statistics | 6 | 5 | 1 | 0 |
| number_properties | 7 | 4 | 3 | 0 |
| equations_inequalities | 12 | 7 | 3 | 2 |
| exponents_roots | 5 | 3 | 2 | 0 |
| word_problems | 12 | 8 | 2 | 2 |
| **All** | **55** | **35 (64%)** | **16 (29%)** | **4 (7%)** |

Every skill meets D14 on seeds (hard >= 30%, easy <= 25%); a test enforces it. Limitation, stated plainly: the fetch
tool returns a paraphrase, not the verbatim stem, so `shingle_hashes` are hashes of a close paraphrase rendition
(`shingle_basis` says so). The number-set check (exact numbers of the source) is therefore the stronger near-copy
guard, and the drafter never receives the URL, hashes or any wording.

## Pipeline (`src/prepzy_check/seed_gen_gmat.py`, `tests/test_seed_gen_gmat.py`, 6 tests pass)

- Drafter `gpt-6-luna` (undated; the API's resolved snapshot id is pinned, written to every ledger row and to
  `families/bank/provenance_gmat.json`); confirmer `gpt-5.4-2026-03-05`; `bank_gen.run_target` is wrapped, not edited.
- Gates before the confirmer is paid: near-copy (reject above 10% shared 5-word shingles or an equal number set, over
  60 built items) and level (at least 80% of items at or above the target band; target = seed difficulty, hard = band 3).
  `bank_gen` itself still requires the 200-seed key/trap re-derivation, no item below level and median band >= target.
- Label "model-generated, code-verified"; never human-verified, official or real exam question.
- Priority order: skills holding the below-level families (number_properties, exponents_roots, ratios_rates,
  word_problems), hard seeds first. Retiring the old items is left to `bank_gen --retire` after generation.

## Run results

| | Value |
|---|---|
| Drafters | `gpt-5.5-2026-04-23` (accepted all 15; hard seeds, and percents medium); `gpt-6-luna` accepted none (invalid specs) |
| Resolved ids from the API | gpt-5.5-2026-04-23, gpt-5.4-2026-03-05 (confirmer), gpt-6-luna -> gpt-6-luna (no dated id) |
| Spend (ledger `spend_seed_gmat.jsonl`, 667 paid calls) | first phase US$21.78 plus second phase US$13.58 = US$35.36 (the second US$25 was authorised; US$11.4 of it unused) |
| Accepted seeds | 007, 011, 012, 019, 022, 024, 026, 035, 042, 043, 046, 057, 058, 059, 060 |
| New items (10 per family) | statistics 40, equations_inequalities 20, word_problems 20, ratios_rates 20, percents 30, number_properties 10, exponents_roots 10 |
| Label mix of new items | hard 130, medium 20 (percents), easy 0; code-measured band 3 for 134, band 2 for 16 |
| Key check | 150 of 150 grade their key correct; keys and traps re-derived on 200 seeds per family; 0 wrong keys |
| Near-copy gate | 0 rejections |
| Level audit, GMAT Quant served 1,053 (was 913) | below level 20 (1.9%, was 30 / 3.3%); band 3 284 (was 150) |
| Content audit, gmat_quant | 1,053 checked, 0 errors, 375 warnings (pre-existing) |

D14 mix of the served bank, easy / hard share (before in brackets): statistics 38/42 (50/24), equations_inequalities
30/44 (36/33), exponents_roots 58/24 (62/19), word_problems 48/24 (57/10), percents 42/21 (53/18), number_properties
10/9 (15/4), ratios_rates 44/29 (55/12). Only statistics meets D14 (hard >= 30%, easy <= 25% is not met by any skill's easy
share except number_properties); equations_inequalities meets the hard bound only; number_properties meets the easy
bound only. The other skills miss both.

Not done: 40 seeds (all easy, most medium, 15 hard) produced no verified family; old below-level items not retired
(`bank_gen --retire` not run); number_properties, exponents_roots, word_problems and ratios_rates still short of the hard
share. Merged feature/content-review-hardening (misconceptions.json united: 504 entries).
