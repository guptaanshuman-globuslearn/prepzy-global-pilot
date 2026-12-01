# Held-out Checker V2 pilot: spend estimate (written before any call)

Hard cap for everything in this job: **US$60** (owner-approved). One ledger: `reports/generation/spend_heldout.jsonl`.
Every call goes through `family_gen.Client` / `Spend`; the cap passed to `Spend` is US$58 minus what the ledger already
shows (so the cap holds across processes and resumes), and a call whose worst case would pass it is refused.
Only dated snapshots are called. `gpt-6-luna` (undated) is used only as the student-working writer, its resolved id is
stored per row, and it is METERED AT THE gpt-5.4-mini PRICE (US$0.75 / 4.50 per 1M), higher than the ledger's own luna
price, so its cost can only be overstated.

Unit costs come from the committed ledgers (docs/71 section 4.1: formalise gpt-5.5 0.0090, gpt-5.4 0.00285, mini 0.00088,
parse mini 0.00061; cascade mean 0.0077 per check). Held-out questions may be longer, so the "conservative" column uses
about 1.6x those figures for the checker and a generous output allowance for the solve/draft calls. A smoke run of about
US$1 replaces these guesses with measured unit costs before the large jobs run.

| # | Job | Model | Calls | Cost per call (conservative) | Job cost | Running total |
|---|---|---|---|---|---|---|
| 0 | Smoke: 6 questions, 12 workings, 12 checks, measure unit costs | mixed | ~80 | | 1.00 | 1.00 |
| 1 | Draft candidate questions (3 exams, ~24 calls x 6 questions per exam, ~430 candidates) | gpt-5.5-2026-04-23 | 72 | 0.08 | 5.80 | 6.80 |
| 2 | Independent second solve of every candidate (key kept only if both agree) | gpt-5.4-2026-03-05 | ~430 | 0.010 | 4.30 | 11.10 |
| 3 | Student working: 3 correct + 4 one-error attempts per kept question (~330 questions) | gpt-6-luna (metered at mini price) | ~2,300 | 0.0015 | 3.50 | 14.60 |
| 4 | Checker cascade on the frozen TEST split (about 60% of rows, ~1,300) | gpt-5.4 + mini, gpt-5.5 on abstain; parse mini | ~1,300 checks | 0.012 | 15.60 | 30.20 |
| 5 | Checker cascade on the DEV split (about 40%, ~900 rows; for abstention analysis only, never tuned on) | same | ~900 checks | 0.012 | 10.80 | 41.00 |
| 6 | Reserve for retries, refills of question attrition and a second draft round | mixed | | | 9.00 | 50.00 |
| | **Planned total** | | | | | **about 50 of 60** |

Stop rule: any job stops when the next call would take the ledger total past US$58. If the dev split does not fit it is
skipped, and the test split is run first. The frozen test split is run once; nothing is tuned on it (no checker code or
prompt is changed in this job).

Full-corpus extrapolation (1,500 rows) is given in RESULTS.md from the measured unit costs.
