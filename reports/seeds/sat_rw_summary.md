# SAT Reading and Writing: seed-spec generation summary

Label for every item: **model-generated, model-confirmed (two models), not code-verified**. Not human-verified, not official. Items are saved in `cartridges/sat_rw/generated/seedgen2026.jsonl` with `review_status: model_confirmed_unreviewed`, so the loader does not serve them; `sat_rw` stays out of `catalog.LIVE` (coming soon) and no public page counts them.

## Seeds
- Seed specs: **85** in `reports/seeds/sat_rw_seeds.jsonl` (abstract specs only; no source text stored).
- Sources (names): College Board SAT Practice Test 10 (digital), Reading and Writing; College Board SAT Practice Test 6 (digital), Reading and Writing; College Board SAT Practice Test 8 (digital), Reading and Writing.
- Seeds with shingle hashes: 0 of 85. Where there are none, the near-copy gate could not run against the source (the source text was not retrievable as raw text here); the topic is assigned by code and the drafter is never shown source text.

## Items
- Accepted items: **471**; attempts logged: 1566; acceptance rate: 30.1%

| Skill | easy | medium | hard | total | seeds |
|---|---|---|---|---|---|
| sat.rw.central_ideas | 18 | 6 | 8 | 32 | 8 |
| sat.rw.command_evidence_quant | 9 | 17 | 3 | 29 | 6 |
| sat.rw.command_evidence_text | 14 | 8 | 7 | 29 | 6 |
| sat.rw.cross_text | 18 | 8 | 6 | 32 | 2 |
| sat.rw.inferences | 18 | 2 | 7 | 27 | 10 |
| sat.rw.modifier_placement | 20 | 13 | 2 | 35 | 3 |
| sat.rw.pronoun_agreement | 15 | 7 | 2 | 24 | 2 |
| sat.rw.punctuation | 15 | 19 | 1 | 35 | 5 |
| sat.rw.rhetorical_synthesis | 20 | 2 | 8 | 30 | 7 |
| sat.rw.sentence_boundaries | 16 | 20 | 1 | 37 | 4 |
| sat.rw.subject_verb_agreement | 9 | 19 | 5 | 33 | 4 |
| sat.rw.text_structure | 15 | 6 | 6 | 27 | 7 |
| sat.rw.transitions | 21 | 9 | 6 | 36 | 4 |
| sat.rw.verb_tense | 20 | 10 | 6 | 36 | 5 |
| sat.rw.words_context | 15 | 6 | 8 | 29 | 12 |

## Rejects by reason
- evidence_contract: 359
- duplicate: 297
- distractor_reason: 126
- length: 93
- schema: 84
- not_single_defensible: 75
- confirmer_disagrees: 20
- ambiguous: 11
- one_step_hard: 8
- level_below: 5
- one_key: 5
- key_claim_false: 4
- seed_echo: 3
- reading_level: 3
- choice_count: 2

## Spend and models
- Spend: US$12.9464 of a US$15 cap (ledger `reports/generation/spend_seed_sat_rw.jsonl`, 2539 calls).
- Drafter: `gpt-6-luna` (undated alias; resolved snapshot ids seen: gpt-6-luna).
- Confirmer and judge: `gpt-5.4-2026-03-05` (resolved ids seen: gpt-5.4-2026-03-05).


## Hard-target run (drafter `gpt-5.5-2026-04-23`, rubric per skill, two judges, one-step proxy)
- Attempts: 456; accepted 169 of which labelled hard 76, medium 93 (both judges said below: one step down); acceptance 37.1%.
- Label policy: the target label stays unless BOTH `gpt-5.4-2026-03-05` and `gpt-5.4-mini-2026-03-17` say below; both judgements are in each item's provenance.
- One-step proxy: a hard target is rejected when the blind `gpt-5.4-mini-2026-03-17` solver is right with at most one reasoning step: 8 rejects (1.8% of attempts). Among accepted hard-mode items the small solver was right on 164 of 169 (97%), so solver accuracy still does not separate difficulty.
- Hard-run rejects: evidence_contract 94, duplicate 78, distractor_reason 39, not_single_defensible 23, schema 19, length 14, one_step_hard 8, key_claim_false 4, reading_level 3, confirmer_disagrees 3, seed_echo 1, choice_count 1
- Hard-run spend: US$10.3543 of a US$12 cap (`reports/generation/spend_seed_sat_rw_hard.jsonl`); resolved ids: drafter gpt-5.5-2026-04-23.

## Honest notes
- **Difficulty labels are not calibrated.** They come from the drafter's target, the judges and a rubric; real difficulty can only be calibrated with real student response data (item statistics). Solver accuracy and judge opinions are weak proxies.
- The first 302 items were labelled by a single strict judge that moved labels down one step, so they skew easy; the hard-target run above adds items under the two-judge policy. Existing items were not deleted or relabelled.
- Resumed twice (usage-limit stop, then sparse skills: cross-text key spans, per-skill quotas); the reply cache and the duplicate gate made the re-runs idempotent. The acceptance rate counts every logged attempt, duplicates from replayed cached drafts included.
- The drafter's reported id is the alias `gpt-6-luna` itself (the API returned no dated snapshot), so that is what is logged.
- No shingle hashes (see Seeds), so the near-copy gate was inactive; the seed-echo gate and code-assigned topics were used instead.
- Model-confirmed only: no human has reviewed these items. They stay unreviewed and unserved.