# 71. Checker V2 production routing: decision sheet (18 Nov 2026)

For the owner. Nothing in this sheet changes configuration, code or `docs/59`. The `checker_v2` flag stays OFF, at 0%, in
`NEVER_ADVERTISED`. Models were not called to write it: every number is read from the committed reports and spend
ledgers, or computed from them (the method is stated under each figure).

Read with `docs/59_CHECKER_V2.md` (sections 4g, 4h, 4j, 5, 9), `docs/OWNER_DECISIONS.md` (D13, D20, D27, D27a) and
`reports/checker_eval/v2_15*.md`. All accuracy figures are from synthetic, model-written working on 423 questions the
checker was tuned on (4,938 typed rows): a regression measure, not proof of real-world reliability.

## 1. The decision in one line

Which model pair formalises each off-bank typed question in production, and is it fixed or a cascade? Every option below
kept 0 wrong verdicts and 0 false alarms on the corpus; they differ in typed coverage (the share of checks the code can
judge; the rest abstain and fall back to v1) and in cost per check.

## 2. Options

Typed coverage is of all 4,938 typed rows (D13's floor is 95%; no option reaches it). "Judged" is correct or incorrect.

| | A. Strong pair | B. Cascade (cheap pair first, `gpt-5.5` on abstain) | C. Cheap pair |
|---|---|---|---|
| Formalisers | `gpt-5.4-2026-03-05` + `gpt-5.5-2026-04-23` | first pass C; second pass `gpt-5.4` + `gpt-5.5` on abstain only | `gpt-5.4-2026-03-05` + `gpt-5.4-mini-2026-03-17` |
| Parse and diagnose | `gpt-5.4-mini-2026-03-17` | same | same |
| Typed coverage | **89.4%** (4,413; 95% 88.5-90.2). SAT 86.1, GRE 88.2, GMAT 94.9 | **about 89.5%** (4,421), an estimate, see 3.2 | **80.0%** (3,953; 95% 78.9-81.2). SAT 71.7, GRE 79.7, GMAT 90.1 |
| Wrong verdicts | 0 / 3,029 (upper 0.12%) | 0 in the estimate | 0 / 2,760 (upper 0.13%) |
| False alarms | 0 / 1,384 (upper 0.27%) | 0 in the estimate | 0 / 1,193 (upper 0.31%) |
| Agreed key on the 423 questions (formalisation probe) | 406 (96.0%), 0 agreed and wrong | not separately probed | 372 (87.9%), 0 agreed and wrong, 3 disagreements |
| Cost per check (US$, estimate, section 4) | **about 0.0136** | **about 0.0074** (0.0072 to 0.0074) | **about 0.0054** |
| Cost per judged check (cost / coverage) | about 0.0152 | about 0.0082 | about 0.0068 |
| Per 1,000 typed off-bank checks | about US$13.6 | about US$7.4 | about US$5.4 |
| Code change needed to run it | none (configuration, plus the catalogue entry in section 5) | **yes**: a cascade path in the checker and a routing feature; not built | none |
| Latency | two parallel-able formalisations | the same, plus a second round on about 1 check in 5 (not measured) | like A, with a faster second model (not measured) |

Rejected for safety, not for cost: a mini-first pair of `mini` + `nano` as the first pass. On the first prompt draft that
pair produced agreed wrong keys (2 of 423 in the probe, one of which, `ceiling(8/2)` and `ceiling(16/5)`, only the later
integer-search rule removed), and a cascade escalates only on abstain or disagreement, so an agreed wrong key would pass
without a second look. `nano` also has no price in `ai_cost.DEFAULT_PRICES` and no catalogue entry; the evaluation metered it
at the mini price. Option B above uses the cheap pair that has the 0 agreed-and-wrong probe result.

## 3. What the numbers rest on

### 3.1 Coverage and safety

- A and C: `reports/checker_eval/v2_15.md` (final code, typed rows 89.4%) and `reports/checker_eval/v2_15_routed.md` (80.0%).
  `v2_15_strong.md` shows 87.3% because it was scored before the final code change; the final 89.4% is in `v2_15.md` and
  `v2_15_parse2.md`. The 70-brief quotes first-line figures from `v2_15_strong`; use the same file when comparing.
- The strong pair is the pair `docs/59` section 4j says "raises coverage"; the routed pair scores 80.0%, below the
  81.9% of the `.14` run it replaced (`gpt-5.4` + undated `gpt-6-luna`), which is why the older recommendation fell.

### 3.2 The cascade estimate (not a run)

Computed by joining the committed per-row files (`v2_15_routed_rows.jsonl` and `v2_15_parse2_rows.jsonl`, same 4,938 rows in
the same order, labels equal on every row): take the cheap pair's verdict when it judged, otherwise the strong pair's.

| | Rows |
|---|---|
| Judged by the cheap pair (first pass) | 3,953 (80.0%) |
| Escalated (cheap pair abstained) | 985 (20.0%) |
| Of those, judged by the strong pair | 468 |
| Cascade judged | 4,421 (89.5%); strong pair alone 4,413 |
| Rows where both judged and the two verdicts differ | 0 |
| Wrong verdicts in the cascade | 0 |
| By exam (cheap / strong / cascade) | SAT 71.7 / 86.1 / 86.1; GRE 79.7 / 88.2 / 88.6; GMAT 90.1 / 94.9 / 94.9 |

Limits of the estimate. The routed file was scored with the code before the final change and the strong file with it, so
this is an upper-looking join, not a run of one cascade; the second parser is in the `parse2` file (its effect on coverage
was two rows gained, two lost); a real cascade must also decide what happens on disagreement, which never occurred in
these rows. The first-line named differs between the two passes on 28 rows judged by both, so which pass names the line
matters for first-wrong-step claims. It needs a zero-cost cache-only scoring through the real cascade code before it is
trusted.

## 4. Cost per check

### 4.1 Method

Per-call averages from the ledgers (`reports/generation/spend_checker_v2_coverage.jsonl` for the final `.15` prompt, and
`spend_checker_pilot2.jsonl` for diagnosis), at the list prices in `ai_cost.DEFAULT_PRICES`
(`gpt-5.5` 5.00 / 30.00, `gpt-5.4` 2.50 / 15.00, `gpt-5.4-mini` 0.75 / 4.50 US$ per million tokens, all marked [CONFIRM]).

| Call | Ledger rows | Mean tokens in / out | Mean cost (US$) |
|---|---|---|---|
| Formalise, `gpt-5.5-2026-04-23` | 423 | 899 / 150 | 0.00901 |
| Formalise, `gpt-5.4-2026-03-05` | 846 | 857 / 47 | 0.00285 |
| Formalise, `gpt-5.4-mini-2026-03-17` | 846 | 857 / 53 | 0.00088 |
| Parse, `gpt-5.4-mini-2026-03-17` | 2,540 | 430 / 63 | 0.00061 |
| Diagnose, `gpt-5.4-mini-2026-03-17` (pilot 2) | 123 for 300 items | 3,349 / 34 | 0.00266, about 0.41 calls per check, so 0.0011 |
| Second parser, `gpt-5.4-2026-03-05` (optional) | 680 | 434 / 74 | 0.00219, on about 14% of rows, so 0.0003 |

Per check: A = 0.00285 + 0.00901 + 0.00061 + 0.0011 = 0.0136. C = 0.00285 + 0.00088 + 0.00061 + 0.0011 = 0.0054.
B = C + 0.20 x (0.00901 + 0.00061 re-parse) = 0.0074, or 0.0072 if the parse is reused. The second parser is not an
option in production (there is no routing feature for it, and it did not change coverage), so it is left out.

Cross-check against a metered run: the 300-item pilot with the older, shorter prompt cost US$0.00329 per item for the cheap
pair (`docs/59` 4h); the `.15` prompt sends about 1.9 times the input tokens (857 against 458), so 0.0054 is the consistent figure
for the current prompt.

### 4.2 What is not measurable from the ledgers

- **Production cost at all.** No checks have run on real student working with Checker V2; the flag has never been on in
  production. Token counts come from the synthetic corpus; real questions and working may be longer or shorter.
- **Diagnosis frequency in production** (the 0.41 calls per check is from a 300-item pilot sample on the older prompt;
  it applies only to judged-wrong working).
- **Retries, timeouts and abstentions that still cost a call.** Abstained checks are paid for and then fall back to v1;
  the per-judged-check row above charges for them, but the real abstention rate on real working is unknown.
- **Latency of any option**, and of the cascade's second round.
- **Prices.** The list prices are marked [CONFIRM] in `ai_cost.py`; `gpt-5.5`'s output price is the largest term in A.
  Batch discounts or prompt caching are not assumed.
- **Cost per student per month.** It needs checks per student per day, which has no data until the pilot. Per 1,000 checks
  is the only honest unit here. The existing per-student token budget and global spend caps (`ai_cost.py`) apply to any
  option, and a refused call is an abstention, not an error.
- **Reviewer cost.** D27a assumes reviews come with account creation; no reviewer queue is built (`docs/59` section 9).

## 5. The documented recommendation, the production catalogue and docs/59

| Where | What it says or contains | Difference |
|---|---|---|
| `docs/59` 4h and 9 | Recommended routed pair: `checker_v2_primary` = mini, `checker_v2_second` = `gpt-5.4`, parse = mini (72.3% on the pilots) | Mini as primary with `gpt-5.4` second was the 72.3% pilot pair; the nearest corpus-scale pair (`gpt-5.4` + mini, option C) scores 80.0%. 4j already says the recommendation changed to `gpt-5.4` + `gpt-5.5`, but 4h, 5 and 9 were not updated |
| `docs/59` section 4 (method) | `gpt-5.4` + undated `gpt-6-luna` formalise; version `.14` | `gpt-6-luna` is undated, refused by the production pin rule, and no longer the scored pair; version is now `.15` |
| `ai_routing.BUILTIN_CATALOG` | contains `gpt-5.4-2026-03-05` and `gpt-5.4-mini-2026-03-17` | **no `gpt-5.5-2026-04-23`**: the CMS refuses it ("not in the model catalog") until it is added to `PREPZY_AI_CATALOG` or the built-in list. No `nano` either |
| `ai_cost.DEFAULT_PRICES` | has `gpt-5.5-2026-04-23`, `gpt-5.4`, `gpt-5.4-mini`; production refuses a model with no price | `gpt-5.5` is priced, so metering would work once the catalogue allows it |
| `ai_routing` features | `checker_v2_primary`, `checker_v2_second`, `checker_v2_parse` (parse defaults to primary) | Diagnosis also runs on the parse model (`checker.py`). If `checker_v2_parse` is left unset, parse and diagnosis run on primary (`gpt-5.4`), not mini as every evaluation did. That changes cost (parse 0.00219 against 0.00061, diagnosis about 0.0036 against 0.0011 per check) and was not scored. Set the parse feature to mini |
| Evaluation harness | `score.py` pins parse, diagnose and the second parser separately, and can use a second parser | Production has no second-parser feature; the corpus coverage 89.4% is the same with or without it (two rows gained, two lost) |
| `OWNER_DECISIONS.md` D27 | says `gpt-5.4` + mini gives 80.0% and the strong pair 89.4% | Matches this sheet. D27a (2) asks for the cascade to be costed: done in section 2 as an estimate, not a run |

## 6. Recommendation

1. **Do not enable anything now.** The pilot meets the live v1 checker; Checker V2 is off. This sheet is for staging later.
2. **If the owner wants a decision that needs no new code: Option A** (`gpt-5.4` + `gpt-5.5`, parse and diagnose mini).
   It is the only fixed pair that gets near the ceiling, at about US$13.6 per 1,000 checks. Preconditions: add
   `gpt-5.5-2026-04-23` to the catalogue; set `checker_v2_parse` explicitly to mini; confirm list prices.
3. **If the owner wants the lowest cost for the same coverage (the D27a(2) intent): Option B**, but only after (a) a cascade
   path is built, (b) it is scored with zero-cost cache-only scoring through that code and shows 0 wrong verdicts and 0
   false alarms with an equal first-line precision, and (c) a decision on which pass names the line. Expected saving
   about 45% against A. Until then it is an estimate.
4. **Option C is not recommended as the production pair**: 9.4 points less coverage (SAT 71.7%), and a lower cost per check
   only because it judges fewer checks. It is the right first pass of B.
5. None of this lifts D13 (95% typed coverage with the safety bar). Coverage on real working is unknown. First-wrong-line
   recall is about 27% on every option, which routing does not fix (`docs/70`; `docs/72` for the human gold set).

## 7. Owner decisions needed

1. Pick A, B or C (or "none yet"), recorded in `docs/OWNER_DECISIONS.md`.
2. If B: approve building the cascade path (a checker change, outside this helper's scope) and a cache-only evaluation.
3. Approve adding `gpt-5.5-2026-04-23` to the model catalogue (configuration), and confirm the vendor list prices.
4. Confirm the budget ceiling per 1,000 checks you will accept, and whether the existing spend caps are enough.
5. Whether `docs/59` sections 4, 4h, 5 and 9 should be rewritten to match the decision (done only after it is made).
