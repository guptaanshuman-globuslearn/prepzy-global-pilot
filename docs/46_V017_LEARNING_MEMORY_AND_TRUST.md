# 46 · v0.17: learning memory, question-level trust, content gaps (10 Nov 2026)

> Historical record (v0.17, 10 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## 1. What shipped

| Area | Change | Where |
|---|---|---|
| A1 Mistakes memory | One entry per misconception, merged across exams: first seen, every recurrence, "came back after progress", twins solved, review dates, mastered dates, current state. New screen **My mistakes memory** (Every mistake / This week / Patterns). | `memory.py`, `memory_routes.py`, `web/app.html` (`viewMemory`) |
| A2 Weekly report | "What you no longer get wrong": mastered this week, clean-streak lines with their evidence, came back, new. In-app note once per ISO week through `Notifications` (preferences, quiet hours, daily cap, de-dupe). Email is **opt-in, default off**, at most one per week, only with something to report, with a signed stop link. | `Memory.weekly_report / notify_weekly / email_weekly`, `python -m prepzy_check.memory` |
| A3 Ask about this question | Button after answering in practice and in mock review. Server refuses before the item is answered and while a timed section runs. The reply is grounded on the stored key, solution, the student's stored answer, the matched trap and their history with that mistake. A model reply that names a different answer or says the key is wrong is discarded for the code-built text (fail closed). Minors without consent get the code-built text and no model call. | `Assistant.ask_question`, `/v1/assistant/ask-question` |
| A4 Patterns | Pace (rushed versus not), late-section fatigue, time of day, careless versus conceptual. Each shows counts and a 95% interval; a difference is named only when the interval excludes zero, otherwise "not yet clear" or "not enough data". | `Memory.patterns` |
| A5 North star | Recurrence after mastery = of mistakes mastered **and met again**, the share that came back, with a Wilson interval. On Progress ("Do fixed mistakes stay fixed?"). Aggregate at `/v1/admin/north-star` (admin token), flagged `publishable` only at 20+ re-met masteries. | `Memory.north_star` |
| C12 Report a problem | Button on every answered question. Fixed reason list, one open report per student per item, 20 a day, refused during a timed section. Three distinct students with an answer-accuracy reason pull the item automatically. Admin triage (queue, resolve, audit) behind `PREPZY_ADMIN_TOKEN`; the audit trail holds no student identifiers and survives erasure. | `reports.py`, `trust_routes.py`, migration 0005 |
| D17 Content | ACT Reading paired passages (3 sets, 27 items); LSAT parallel reasoning (13, keyed by logical-form matching) and evaluate (7); IELTS General Training Reading (one 40-question test, raw /40, no band); IELTS Speaking cue cards (14 sets, on-device, no band). | `act_reading_v17.py`, `lsat_v17_lr.py`, `ielts_src/reading_gt_1.py`, `ielts_speaking.py`, docs/41_IELTS_GT_SPEAKING_V017.md |
| G22 Pilot kit | CSV roster import (pseudonymous refs only, dry run, formula-injection checks), class misconception dashboard (aggregates, cells under 5 students suppressed, intervals), one-pager and agreement template. Library and CLI, not routes. | `whitelabel/roster.py`, `class_dashboard.py`, `pilot_cli.py`, `docs/pilot/` |
| F21 Compliance drafts | Breach runbook, data-rights workflow, and one list of every open `[CONFIRM]` and counsel item. All legal deadlines are marked `[COUNSEL TO VERIFY]`. | `docs/compliance/` |

Data protection: new student tables `item_reports` and `report_prefs` are in `erasure.py`, the export,
`retention.py` and migrations 0005 and 0006; every new route is classified in `tests/test_guardian_gates.py`.

## 2. Evidence

Full suite: **1167 passed, 11 skipped** (Postgres-only tests skip without a server). Release gate `tools benchmark --per-template 150`: **36/36 rows PASS** (reports/v017.md). Content audit: **0 errors** in all 13 cartridges (7,519 items checked; warnings are the existing `no_machine_key` notes). New test files: `test_v17_memory.py` (13), `test_v17_item_reports.py` (16),
`test_v17_content_act_lsat.py` (15), `test_v17_ielts_gt.py`, `test_v17_ielts_speaking.py`, `test_v17_pilot_kit.py` (10).
The new screens were driven in Chromium at 390 px (light) and 1280 px (dark) with no horizontal overflow.

## 3. Decisions taken without asking (change any of these)

1. Weekly email is opt-in (default off) and follows the "Progress and results" setting. It is not treated as marketing email.
2. "No longer get wrong" needs 3 or more consecutive correct answers on the skill, no recurrence this week, and practice on it this week.
3. North-star denominator is mastered mistakes that were met again, not all mastered ones. Publishing threshold: 20.
4. Careless versus conceptual is rule-based and labelled "likely". Most misses stay "could not tell" until a skill has 4+ other answers.
5. Auto-pull after 3 distinct reporters (`PREPZY_REPORT_PULL_THRESHOLD`); "typo/display" and "other" do not count toward it.
6. A question chat ends when the student leaves the question; follow-ups without AI repeat the checked explanation.
7. Roster import ignores name and email columns; nothing identifying is stored for institutes.

## 4. Gaps and known limits

- **Not done this session:** B6 deploy, B7 live SMTP test, B8 sandbox purchases, B9 token budgets and spend cap, B10 analytics dashboard, B11 onboarding funnel, C13 human review sample, C14 photo benchmark, D15 score calibration, D16 graphing calculator, SAT R&W charts, ACT geometry breadth, E18 to E20, F21 merge of the owner's legal text.
- **Billing event names (B8):** read against `billing.py` only, not confirmed in a sandbox. Stripe `checkout.session.completed`, `charge.refunded`, `charge.dispute.created`; Razorpay `payment.captured`, `refund.processed`, `payment.dispute.created`, `payment.dispute.lost`. Delayed payment methods on Stripe complete through `checkout.session.async_payment_succeeded`, which is not handled.
- **Pulled items** (closed after v0.17.0-rc1, see `reports.py` docstring): a new IELTS full test or TOEFL Form A attempt leaves a pulled item out and scores a shortened form, labelled as such, raw only, never on the full form's scale (no alternates are declared, so none is substituted). A test in progress keeps its items, but an item pulled before its section is submitted is voided (not scored, not used for routing, not recorded). Twins skip pulled sources, pulled ids and templates with a pulled output; `/v1/next-question`, `/v1/plan`, `/v1/twin`, the question browser, objective scoring and the concept card honour the pull. Not covered: the photo/typed checker still matches and grades a pulled item a student brings themselves.
- **Helper-written content has had no human read.** Items to look at first: IELTS GT Q6, Q28, Q36, Q37 ("equipment" keyed; "tools" also appears in the text); LSAT parallel items p03 ("either/or") and p12 ("unless"); LSAT evaluate keys rest on a recorded judgement plus a structural check.
- **GT reading** has one form, and its items can also appear in adaptive IELTS Reading practice.
- **Weekly email** needs a daily scheduler entry (`python -m prepzy_check.memory`); none is configured in `docker-compose.yml` yet. Mock answers are time-stamped at section submit, which blurs time-of-day for mocks.
- **Pilot kit:** the mapping from an institute's `student_ref` to Prepzy student ids is not built. The privacy notice says institutes send no student data; a pilot with rosters changes that (docs/compliance/OPEN_ITEMS.md, G1).
- The trust page does not yet show the aggregate north-star figure; there is no real cohort to publish.
- Migrations 0005 and 0006 were not run against a PostgreSQL server here.
