# OpenAI spend report (Round 5 hygiene, 18 Nov 2026)

Source: every `spend*.jsonl` under `reports/generation/` in all worktrees under `/home/claude/wt/*`. No API was called.
Ledger lines are de-duplicated across worktrees (most worktrees hold copies of the same files; for each ledger name the
union of distinct lines was taken, keeping the highest repeat count of an identical line in any one worktree).
All 14 ledgers parsed without errors; every line has a `usd` field. Field names vary: `task` everywhere, plus `job`
(gre_verbal), `role`, `seed_id`, `run`, `mode` (seed ledgers); the model is in `model` and sometimes also `snapshot` or
`resolved_snapshot` (the same value). Costs are the recorded `usd`; the transcription pilot ledger marks its `usd` as an
assumed list price.

## Total

**US$258.18 across 70,357 ledger lines**, against D12 (US$400): **US$141.82 headroom** (64.5% used). This is the total
of every ledger, so it also contains Round 3 (D3) work and the English-section extension, which sit outside the D12 pool;
see the split below.

## By model

| Model | US$ |
|---|---|
| gpt-5.5-2026-04-23 | 164.26 |
| gpt-5.4-2026-03-05 | 44.33 |
| gpt-5.4-mini-2026-03-17 | 29.50 |
| "mixed" (reconciled entry, see below) | 12.21 |
| gpt-6-luna | 7.32 |
| mathpix-v3-text (not OpenAI) | 0.49 |
| gpt-5.4-nano-2026-03-17 | 0.08 |

OpenAI only (excluding Mathpix): US$257.69. The "mixed" US$12.21 is a single reconciled entry dated 16 Nov
("family runs before the ledger"), so its models are unknown.

## By ledger and task

| Ledger | Lines | US$ | Main tasks |
|---|---|---|---|
| spend.jsonl (shared) | 59,132 | 186.21 | bank-draft 111.24, checker-v2-formalise 23.07, reconciled 12.21, checker-v2-parse 10.97, checker-v2-diagnose 10.72, draft 8.71, bank-confirm 4.88, checker-corpus-* 2.86, level-judge2 0.79, diagnose-* 0.69 |
| spend_seed_gre.jsonl | 322 | 23.19 | bank-draft 22.61, bank-confirm 0.58 |
| spend_seed_gmat.jsonl | 458 | 13.08 | bank-draft 12.73, bank-confirm 0.35 |
| spend_seed_sat_rw_hard.jsonl | 1,099 | 10.35 | draft 8.60, judge 0.83, solve 0.51 |
| spend_seed_gmat_verbal.jsonl | 2,261 | 6.89 | confirm-judge 3.05, confirm-solve 2.84, draft 0.62, mini-judge 0.38 |
| spend_seed_gre_verbal.jsonl | 964 | 5.48 | judge 2.54, draft 1.85, solve 1.10 |
| spend_task5.jsonl | 190 | 3.43 | draft 3.20, confirm, merge_* |
| spend_transcription_pilot.jsonl | 1,085 | 3.21 | tx-pilot (assumed list price) |
| spend_seed_sat_rw.jsonl | 1,440 | 2.59 | judge 1.43, solve 0.90, draft 0.27 |
| spend_seed_sat.jsonl | 427 | 1.82 | seed-draft 1.15, seed-confirm 0.67 |
| spend_checker_pilot2.jsonl | 779 | 0.99 | formalise, diagnose, parse |
| spend_chat_eval.jsonl | 1,498 | 0.45 | grounding 0.38, calibration, bait, leak, marketing |
| spend_checker_pilot.jsonl | 400 | 0.35 | formalise, diagnose, parse |
| spend_sat_rw_calib.jsonl | 302 | 0.14 | calib-solve |

Shared `spend.jsonl` by day: 16 Nov US$137.80 (Round 3 exam-level generation, incl. the US$12.21 reconciliation),
17 Nov US$48.40 (Round 4 session 4.1, matching OWNER_DECISIONS: checker corpus 2.86 and Checker v2 evaluation 44.75).

## Comparison with D12 (US$400, Round 4)

| Group | US$ | Note |
|---|---|---|
| Round 3 exam-level generation (16 Nov, spend.jsonl) | 137.80 | D3 cap US$150 (OWNER_DECISIONS records 116.12 plus the 12.21 reconciliation and later 16 Nov lines) |
| Round 4 shared ledger (17 Nov) | 48.40 | checker corpus 2.86, Checker v2 evaluation 44.75 (job cap 40, over by 4.75, drawn from reserve), diagnose, level-judge2 |
| Online-seed maths (SAT, GRE, GMAT) | 38.09 | spend_seed_sat 1.82, gre 23.19, gmat 13.08; per-branch cap US$25 each, none exceeded |
| Task 5 canonicalisation | 3.43 | within the "misconception canonicalisation" job (cap 80) |
| Pilots and evaluations (checker pilots, transcription pilot, chat eval) | 5.00 | chat eval used 0.45 of the D25 US$30 |
| **English-section extension** (SAT R&W 13.08, GMAT Verbal 6.89, GRE Verbal 5.48) | **25.45** | see decision below |
| **Total** | **258.18** | D12 headroom if everything is counted against it: 141.82 |

Counting only what is plausibly Round 4 under D12 (everything except the Round 3 line and the English extension):
48.40 + 38.09 + 3.43 + 5.00 = US$94.92, i.e. US$305.08 of D12 left. Which group counts against which cap is an
interpretation; the owner has not allocated the seed ledgers to a pool.

## English extension, owner decision needed

The ledgers record US$25.45 for the English sections (SAT R&W calibration, seed and hard-target runs US$13.08 including
`spend_sat_rw_calib`; GMAT Verbal US$6.89; GRE Verbal US$5.48). SESSION_STATE and the brief describe an extra
"about US$45" budget beyond D12; the ledgers do not show US$45 spent, so either more spend is not yet in any ledger
(for example a worktree whose ledger was not saved) or US$45 is the proposed cap, not the actual. Either way the owner has not
approved it. It is recorded as pending in `docs/OWNER_DECISIONS.md` (D26). The content freeze (Part 4 item 3 of docs/67)
forbids further English-section generation until then.

## Caveats

- Ledgers in worktrees can be stale or partial; the true total can be higher if a helper spent without saving its ledger.
  Reconcile against the OpenAI usage page before the final report.
- seedgre (53 uncommitted files), seedgmat (6) and seedsat (5) hold uncommitted ledger and decision files; the ledger copies
  read here are the ones on disk.
- Cost is as recorded by each tool (token counts times its price table), not an invoice.
