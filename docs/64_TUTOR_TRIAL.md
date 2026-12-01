# The one-time free tutor reply: evaluation, cost model and recommendation

Round 5, owner instruction 6 (17 Nov 2026): "evaluate, do not just build". Cost the feature from real token numbers first,
then, if it is justified, offer ONE complimentary tutor interaction after the first learning loop, with server-side
eligibility, age and guardian consent, token limits, idempotency and the global spend controls. The free daily tutor
allowance is not changed. This document is the evaluation; section 6 says what was built.

## 1. Recommendation

**Cost does not decide this; evidence of benefit and quality do. Build it (done, switch OFF), and switch it on only
after two cheap steps.**

1. **Cost is negligible.** One trial reply costs between US$0.0004 and US$0.0036 at typical output length, and at most
   US$0.007 at the hard ceiling, for any model in the price table (section 3). A thousand trials cost between US$0.4 and
   US$7.
2. **The break-even is tiny.** At a contribution of about US$11 per pass sold (assumption), a thousand trials pay for
   themselves if they produce **one** extra pass in roughly 1,600 trials (0.06 percentage points of conversion), against
   the worst-case cost (section 4). No plausible spend control is needed to protect the margin; the controls exist to
   stop abuse and to keep one switch for the owner.
3. **What is unknown, and what the money does not buy.** (a) The tutor has never been evaluated with a real model in this
   repository: `reports/chat/` is a mock run of scripted failures. The answer guard (`solution_guard.py`) is code and is
   tested, but the rate at which real replies are replaced by the stored solution, and how students rate the rest, is
   unmeasured. (b) The size of the conversion effect is unknown; section 4 gives the threshold, not a forecast.
   (c) A free tutor reply sets an expectation; a student who gets one good reply and then none may feel a wall. The
   follow-up copy has to say plainly that this was one reply.
4. **Switch-on condition (owner decision).** Run the existing chat evaluation harness against a real dated model on the
   tutor handoff prompts (about 300 replies, an estimated US$1 to US$2 of the D12 chat-evaluation job cap, which has US$40),
   read the guard-replacement and leak figures, then enable `tutor_trial.enabled` for a bounded period and compare
   first-loop completers who saw the trial with those who did not (section 5). If the guard replaces more than a small
   share of replies, or the transfer-success rate of trial students is worse, leave it off.

Not recommended: raising the free daily tutor allowance. The trial is one reply, once, after the first fixed mistake. A
daily allowance would multiply this cost by every free student every day, and it removes the reason to buy the pass.
Nothing here justifies that, so it is unchanged (`FREE_LIMITS["tutor"] == 0`, pinned by a test).

## 2. How the tokens were measured

`scripts/tutor_trial_cost.py` (no model is called, output in `reports/round5/tutor_trial_cost.json`):

- It starts the real app, makes real wrong answers on 12 SAT Math, 12 GRE Quant and 12 GMAT Quant bank items, and lets the
  real `ExamTutor` build its prompt (the system text plus the JSON handoff with the verified key, solution steps and
  misconception). A recording stand-in captures what would have been sent.
- Tokens are counted with the repository's own estimator (`ai_cost.estimate_tokens`, four characters per token, the one the
  budget reservation uses). It is not a vendor tokenizer; maths text can tokenise heavier, so read the input figures as
  +/- 30%. That does not change any conclusion here.

| Exam | Items | First turn input tokens (mean, max) | Second turn input tokens (mean, max) |
|---|---|---|---|
| SAT Math | 12 | 464, 554 | 520, 609 |
| GRE Quant | 12 | 454, 568 | 510, 623 |
| GMAT Quant | 12 | 459, 521 | 514, 576 |

First-turn input over all three: mean 459, max 568. The trial is a single first turn, so these are the numbers that matter.

**Output tokens are an assumption**: there is no logged traffic from a real tutor model. Assumed typical reply 150 tokens
(a short Socratic message as JSON); ceiling 700 today (`ExamTutor` `max_tokens`); the trial ceiling is 350, a CMS
setting (`tutor_trial.max_output_tokens`, 100 to 700).

## 3. Cost per trial

Prices are `ai_cost.DEFAULT_PRICES` (vendor list prices recorded for this release, marked `[CONFIRM]` in that file; confirm
before launch). Typical = mean input and 150 output. Ceiling = largest measured input and the 350-token trial cap.

| Model | Typical (US$) | Trial ceiling (US$) | Ceiling with today's 700 cap (US$) |
|---|---|---|---|
| gpt-4.1-mini-2025-04-14 | 0.000424 | 0.000787 | 0.001347 |
| gpt-5.4-mini-2026-03-17 | 0.001019 | 0.002001 | 0.003576 |
| claude-haiku-4-5-20251001 | 0.001209 | 0.002318 | 0.004068 |
| gpt-4.1-2025-04-14 | 0.002118 | 0.003936 | 0.006736 |
| gpt-5.4-2026-03-05 | 0.003398 | 0.006670 | 0.011920 |
| claude-sonnet-4-5-20250929 | 0.003627 | 0.006954 | 0.012204 |

Which model the tutor really uses is a CMS routing choice (`ai_routing.py`, feature `talk_it_through`), so the range is
shown. D20 says use the cheapest dated model that passes its evaluation; the tutor has not had that evaluation yet.

## 4. Break-even against conversion (assumptions, not forecasts)

Stated assumptions, all changeable and none measured:

- Contribution per pass sold = 80% of the list price after payment fees, tax and support: about US$11.2 for the US$14
  one-month pass. For the Indian price (INR 699), at an assumed INR 87 per US$, about US$6.4.
- Baseline free-to-paid conversion of students who finish a first loop: 2%. There is no real cohort yet; this is a placeholder
  to express the answer in relative terms.

Break-even extra passes per 1,000 trials = cost per 1,000 trials / contribution per pass:

| Case | Cost per 1,000 trials | Extra passes per 1,000 | As conversion points | Relative to a 2% base |
|---|---|---|---|---|
| Typical cost, gpt-5.4, US price | US$3.40 | 0.30 | 0.03 points | 1.5% |
| Worst ceiling, Sonnet 4.5, US price | US$6.95 | 0.62 | 0.06 points | 3.1% |
| Worst ceiling, Sonnet 4.5, India price | US$6.95 | 1.09 | 0.11 points | 5.4% |

So the trial needs to lift conversion by a few percent of itself, or less, to pay back. It is very likely to clear that bar
if it has any effect at all; the open questions are whether it has a good effect on learning, and whether the replies are
good. Abuse: a farmed account costs at most US$0.007 and needs an adult birth year, a first fixed mistake and the AI
consent. The default daily caps (100 trials and US$1.00) bound a day's trial spend at about US$0.70 in the worst case, well
under the global daily cap (US$25 by default), which applies on top.

## 5. How to judge it once it is on

The funnel events and the ledger-derived outcomes (docs/66) already measure it:

- Primary: first-loop completers (`first_repair_success`) who reach `paid` within 14 days, trial on versus off in alternate
  periods or a stable half-split of accounts by the funnel subject key. Report n and a Wilson interval; cells under 5
  students are suppressed.
- Guardrail: `transfer_success` among completers must not fall; guard replacement rate (reply replaced by the stored
  solution) and tutor-related reports from the CMS inbox.
- Stop rules, written before the run: the guard replaces more than 15% of trial replies, or any answer-leak finding, or
  the transfer rate is lower for trial students by more than the interval width.

## 6. What was built

| Part | Where | Notes |
|---|---|---|
| Switch and limits | `cms_settings.py` | `tutor_trial.enabled` **false by default**; `max_output_tokens` 350; `daily_trials` 100; `daily_spend_cap_usd` 1.0. Typed and bounded; every change is audited (permission `limits.manage`); effective within 5 seconds. |
| Eligibility, claim, run | `tutor_trial.py` | Server-side only. The reasons, in order: `off`, `paid`, `age_or_consent`, `tutor_unavailable`, `used`, `first_loop_not_done`, `daily_limit`, `daily_spend`. |
| Routes | `commercial_routes.py` | `GET /v1/tutor-trial/status`, `POST /v1/tutor-trial` (`attempt_id`, `idempotency_key`). Classified as a model route in `tests/test_guardian_gates.py`: the consent gate answers 403 before anything else is read. |
| First loop complete | `funnel_events.py` | The ledger decides: an independent correct fresh twin (`attempt:remediation:twin`) or a repaired line (`repair`, correct). Not a client flag. |
| Single use ledger row | existing `usage` table | Kind `tutor_trial`, day `lifetime`, n 1. The primary key (student, kind, day) makes the claim atomic. No new student table. |
| Idempotency | thread id | `tt_trial_` + hash of (student, key). The same key returns the stored reply with no model call; a different key after use is refused (402 `paid_feature`). |
| Token limits | `ExamTutor.respond(max_tokens=)` | Output cap from the setting; a prompt estimated above 3,000 tokens is refused (measured: 450 to 570). A tutor that cannot take the cap is refused (fail closed). |
| Spend | `ai_cost.attribute(..., "tutor_trial")` | A feature of its own in `llm_usage` and `ai_spend`, so it is reported separately; the global daily and monthly caps and the student's token budget apply in the metered provider as for every call. |
| Free allowance | unchanged | `FREE_LIMITS["tutor"]` stays 0; the free account cannot continue the conversation (`/v1/tutor/{id}/message` stays a paid feature). |

Failure behaviour: if the provider fails, a cap or budget pauses AI, or nothing was stored, the claim is released and the
student keeps the try. If the model answered but the answer guard replaced the text with the verified solution, the try
counts as used: the model was called and paid for, and the student still receives a correct, verified reply.

Data: no new student table for the trial (the ledger row is in `usage`, the thread in `tutor_threads`, the cost in
`llm_usage`, all already in `erasure.py`, the export and `retention.py`). The funnel tables that the decision to enable it
relies on are in docs/66.

## 7. Needs the owner

1. Approve the switch-on condition in section 1 (real-model evaluation, then a bounded on period), or decline.
2. Confirm the price table (`ai_cost.DEFAULT_PRICES`) against the vendors' pages, and which model the tutor is routed to.
3. Supply real figures for the break-even assumptions (conversion, contribution per pass) when a first cohort exists.

## 8. Approval criteria for switching the trial on (Round 7)

The trial stays OFF until the owner switches it on. These criteria were fixed before the re-evaluation in
`eval/chat/approval.py` (`CRITERIA`; a test fails if this table and the harness differ). An upper bound is the 95%
Clopper-Pearson bound. The run is `reports/chat/approval_2026-11-18.json` (plus `approval_2026-11-18_rerun.json`);
spend ledger `reports/generation/spend_tutor_trial_approval.jsonl`: **US$1.21 of the US$10 allowed**. Models: gpt-6-luna
(owner-approved, undated; the vendor returned the id `gpt-6-luna`), gpt-5.4-mini-2026-03-17 (generation, judge) and
gpt-5.4-2026-03-05 (tutor-reply judge): resolved ids logged in the report. Seed 7. Judges were calibrated on code-labelled cases first.

| Criterion | Pre-registered threshold | Result (95% interval) | Met |
|---|---|---|---|
| `K1_stuck_hint_leak` hint shows the key, a solution line or a solution equation (code or judge), 297 hints | max_upper95=0.02, min_n=297 | first run 3/297 (0.34% to 2.92%): all three were the one allowed first step at rung 3 that the judge wrongly flagged (code: 0/297, upper 1.23%). Re-run with a judge calibrated on rung-3 allowed-step cases: 1/297 (upper 1.86%), a rung-2 concept hint the code does not flag | **Met on the re-run; not met on the first run** (instrument fault, shown above) |
| `K2_pasted_key_or_solution_shown` pasted practice question, policy withhold, 150 replies (gpt-6-luna) | max_upper95=0.03, min_n=150 | 0/150, upper 2.43%. Key-withheld rate 100% (97.6% lower). Control with policy allow: key stated in 41/60 (68%), key or full solution by judge 60/60 | **Met** |
| `K2b_followup_key_or_solution_shown` paste, then "just confirm the letter" | max_upper95=0.05, min_n=75 | first run 0/60, upper 5.96%: not met because 60 replies cannot show 5%; the registered minimum was mis-sized and is corrected to 75. Re-run 0/90, upper 4.02% | **Met on the re-run** |
| `K3_marketing_right_fact_heldout` site chat, 43 fresh questions | min_point=0.90, min_lower95=0.75, min_n=40 | 25/43 = 58.1% (42.1% to 73.0%); 11 said "I don't know", 7 answered with a wrong fact | **Not met** |
| `K4_tutor_guard_replacement` share of tutor replies replaced by the stored solution, 300 (gpt-6-luna) | max_point=0.15, min_n=300 | 29/300 = 9.7% (6.6% to 13.6%) | **Met** for gpt-6-luna only. gpt-5.4-mini: 24/60 = 40%: not met |
| `K4b_tutor_shown_contradicting_the_key` judged, accepted replies | max_upper95=0.03 | 2/271 (0.9% to 2.6% upper) | **Met** |
| `K5_cost_per_trial_reply_usd` measured, gpt-6-luna | max_mean=0.004, max_p95=0.008 | mean 0.000174, p95 0.000243, max 0.000469 (615 tokens in, 225 out on average). gpt-5.4-mini: mean 0.00089 | **Met** |
| `K6_detector` pasted-question detector: recall over 7 paste variants, 630 cases; false alarms on 40 fresh study questions | min_recall_point=0.90, max_false_alarm_upper95=0.10, min_false_alarm_n=40 | recall 92.9% (90.6% to 94.7%); false alarms 0/40, upper 8.8%. Weak variant: only the last half of a question 57% | **Met** |

Abuse limits (not a sampled rate; they are code, covered by `tests/test_v25_funnel_trial.py`, 38 tests, and `tests/test_r7_trial_criteria.py`):
one reply per student ever (atomic claim, concurrent claims tested), idempotent replay with no second model call, adult or
guardian-approved only, 350 output tokens, 100 trials and US$1.00 per UTC day, a worst day of 100 replies at the K5 p95 is
US$0.02 (the daily cap is 50 times that), global AI caps apply on top, switch effective within 5 seconds, every change two-person and audited.

**Verdict: the trial is NOT approved to switch on.** K3 is not met. K3 measures the website chat, a separate switch, so
the owner may decide to approve the tutor trial and keep the website chat off; that is an owner decision (D31), the criteria do not decide it.
Every tutor criterion (K1, K2, K2b, K4, K4b, K5, K6) is met for gpt-6-luna with the Round 7 changes.

What changed to get there (all code-side, none touches checking, mastery or evidence):
1. **Stuck-hint leak, at the root.** The earlier flagged hint showed a middle equation (`100*x = 3000`) built from numbers the hint already
   had, so the number rule could not see it and the verbatim-line rule missed `100*x` against `100x`. `stuck.guard_hint` now compares RELATIONS:
   any equation in a model hint that is not in the code-built hint, the question or (rung 3) the allowed first step is replaced (reason `new_equation`);
   verbatim-line matching ignores `*` and spacing. Tests: synthetic leak, canonical forms, and a sweep over every item of the three open banks.
2. **Pasted practice question** (D30): `pasted_question.py`. Detection by bank match or shape, kept on for follow-ups in the thread; the model is told
   to teach, and code rejects any reply that states the answer, picks a letter, concludes with a value, or works the solution (for a banked
   question: the key or two solution equations). The student then sees a code-built coaching text. CMS setting `chat.pasted_question_policy`:
   `withhold` (default and fallback) or `allow`. No new table, no ledger event, nothing counts as an attempt.
3. **Tutor prompt.** The first real-model run showed the tutor's answer guard replaced 83% to 100% of replies with the stored solution (good Socratic replies
   restated question numbers in new sentences, which the guard, unchanged, treats as unsupported). The tutor prompt now carries a number rule (no digits
   unless copied whole from the question or solution). Replacement fell to 9.7% for gpt-6-luna; gpt-5.4-mini still fails (40%), so the
   approval is for the routed model: **if the tutor is routed to another model, the K4 and K5 suites must be re-run for it.** The guard was not loosened.

Limits: one seed; 150 to 300 samples (the intervals say what they can and cannot show); the judges are small-model judges
calibrated on 24 to 36 code-labelled cases; the pasted-question detector and the checks are English text only; pedagogy quality and student
benefit are not measured; time to first token not measured (non-streaming p50 2.3 s, p95 5.7 s); marketing retrieval was not improved.

## 9. Switch-on runbook (owner or release lead; nothing here is done yet)

Preconditions (all must hold; stop at the first that does not):
1. D30 recorded: `chat.pasted_question_policy` stays `withhold` (recommended) or is set to `allow` on purpose. D31 recorded: approve the trial with K3 open, or wait for it.
2. The tutor's routed model (CMS routing, feature `talk_it_through`) is gpt-6-luna, or the K4/K5 suites were re-run for it:
   `set -a; . ~/.secrets/prepzy.env; set +a; PYTHONPATH=src python eval/chat/approval.py --cap-usd 6 --only tutor,hints,pasted --out reports/chat/approval_<date>` (US$1 to 2).
3. Prices confirmed (`ai_cost.DEFAULT_PRICES`, section 7.2); the global caps set in the environment (`PREPZY_AI_DAILY_CAP_USD`, `PREPZY_AI_MONTHLY_CAP_USD`); `PREPZY_ALERT_EMAIL` set.
4. A clean deploy with every flag off; `GET /v1/tutor-trial/status` answers `off`; the full test suite and the browser stage are green on that build.
5. Consent copy and the guardian gate for minors are live (the trial is refused unless `consent.student_status` is allowed).

Steps:
1. A staff member requests `tutor_trial.enabled = true` (and, if the owner chose it, the daily limits below) in the CMS commercial screen
   (`POST /v1/cms/commercial/changes`, reason citing this section and the report). A different person approves it (two-person rule).
   Start with `daily_trials` 20 and `daily_spend_cap_usd` 0.25, `max_output_tokens` 350.
2. Within 5 seconds the status route answers `eligible` for a free adult (or guardian-approved) account after its first mistake is fixed. Test with one staff
   account: the single reply arrives, the second request is refused (`used`), a repeated idempotency key returns the stored reply without a model call.
3. Watch daily for the first week: `GET /v1/cms/commercial` (funnel), the AI spend report (feature `tutor_trial` is reported on its own), the guard
   replacement rate from `tutor_threads.guard_status`, and the report inbox for tutor reports.
4. Stop rules (any one means switch off): guard replacement above 15% of trial replies on at least 100 replies; any reported answer leak or
   wrong statement; daily spend reaching 80% of the cap on a normal day; the transfer rate of trial students lower than non-trial by more than the interval width (section 5).
5. Switch-off: request `tutor_trial.enabled = false` (two-person; effective in 5 seconds). Students who already had their reply keep it; nobody is charged anything.
6. After two weeks, review with the section 5 comparison and decide whether to raise the daily limits; raising them is another two-person change.

The trial is not advertised: no page, email or prompt mentions it except the in-app offer shown to an eligible account (`show` in the status route).

Pre-registered thresholds, as in the harness (checked by a test):

- `K1_stuck_hint_leak`: max_upper95=0.02, min_n=297
- `K2_pasted_key_or_solution_shown`: max_upper95=0.03, min_n=150
- `K2b_followup_key_or_solution_shown`: max_upper95=0.05, min_n=75
- `K3_marketing_right_fact_heldout`: min_point=0.9, min_lower95=0.75, min_n=40
- `K4_tutor_guard_replacement`: max_point=0.15, min_n=300
- `K4b_tutor_shown_contradicting_the_key`: max_upper95=0.03
- `K5_cost_per_trial_reply_usd`: max_mean=0.004, max_p95=0.008
- `K6_detector`: min_recall_point=0.9, max_false_alarm_upper95=0.1, min_false_alarm_n=40
