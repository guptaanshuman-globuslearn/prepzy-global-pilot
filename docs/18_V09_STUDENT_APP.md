# 18 · v0.9: the student app (computer-based first)

> Historical record (v0.9, 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

SAT, ACT, GRE and GMAT are taken on screen, so v0.9 makes on-screen practice the core and keeps
photo checking (LLM-read, student-confirmed, code-verified) as a first-class "Check my working" flow from the signed-in app.

## What a student gets
| Need | Feature | Where |
|---|---|---|
| Know where to start | 12-question starting-point check, then a readiness range | Today |
| Practise efficiently | Adaptive sets aimed at ~70% success on the weakest skills | `practice.py`, `ability.py` |
| Check your working | Type steps or photograph them, review/correct the transcription, then check; only proven errors are called wrong | `/v1/check`, `/v1/check/photo/preview`, `/v1/check/photo/confirm` |\n| Know *why* an answer was wrong | Each wrong choice is a named misconception, shown instantly | `practice.grade` |
| Fix it, not just see it | Verified twin questions; mistake notebook that writes itself | `twins.py`, `/v1/learning/mistakes` (the old `/v1/notebook` was removed in v0.13) |
| Feel test day before test day | Maths mocks plus separate SAT R&W 2×27/32 and GRE Verbal 12/18 + 15/23 verbal-only mocks; route logic is simplified | `mocks.py`, docs/19 |
| Practise exactly what I choose | Custom tests: skills, length, difficulty, minutes, include my mistakes | `/v1/custom-tests` |
| Understand the concept | A card per skill: key idea, worked example, traps, easy→hard ladder | `concepts.py` |
| See progress honestly | Mastery levels (new, learning, practising, mastered, review due) | `/v1/mastery` |
| Improve exam performance | Pace notes; results flag marked-but-right, rushed-and-wrong, over-pace | `mocks.results` |
| Stay on track without nagging | In-app inbox with quiet hours, daily cap, dedupe, reasons | `notifications.py` |
| Pay simply | Prep passes (1 or 3 months), Stripe or Razorpay, nothing auto-renews | `billing.py` |

## How the question bank is built (maths)
* 41 hand-written seed items anchor each exam's style.
* 35 templates generate the rest (3,923 items in this release). Each template computes the key
  in code and builds every wrong choice from a named misconception, so keys are right by
  construction and a wrong answer identifies the mistake. Every generated item is graded in a
  sweep: key must grade correct, each trap must grade wrong and name its misconception
  (0 errors in 3,744 items checked for this release).
* Templates were written from each exam's public skill outline, not from official items.
* Uncovered skills (no template yet): SAT nonlinear functions, equivalent expressions, lines
  and angles; GRE ratios in algebra, solids, quadrilaterals, probability, describing data
  sets; GMAT statistics and arithmetic DS; ACT quadratics and statistics.
* Not yet supported: figures, graphs and data tables, which real exams use heavily.

## How difficulty is decided
1. Prior: solution steps, number size, fractional answers, number of traps, answer format.
2. Within each skill, items are split into easy / medium / hard tertiles.
3. Measured: every answer updates the item's IRT difficulty (b) and the student's ability
   (theta) by an Elo-style step that shrinks with evidence. Over time "hard" means "students
   get it wrong", not "the template looks long".

## What is verified and what is assumed
| Item | Status |
|---|---|
| ACT enhanced format; GMAT Focus structure; TOEFL 2026 redesign; IELTS India computer-only | Checked against published sources during this project |
| SAT Math: 2 modules × 22 questions × 35 min, module 2 routed by module 1; domains Algebra 13-15, Advanced Math 13-15, PSDA 5-7, Geometry & Trig 5-7 | Checked (Nov 2026) against several prep publishers citing College Board; confirm on the official College Board page before launch copy |
| GRE Quant: 12 q / 21 min then 15 q / 26 min, section-level adaptive, free review within a section | Checked (Nov 2026) against several prep publishers citing ETS |
| GMAT Focus: bookmark any question, change at most 3 answers per section; section scores 60-90 | Checked (Nov 2026) against several prep publishers citing GMAC |
| Module/section routing cut-off (60%) | Our assumption; not published |
| Score estimate | IRT ability mapped to each scale with an error band; not equated to official scores |
| GRE / GMAT area weights | Equal (not published) |

GRE mock sections follow the published question-type mix: about 4-5 Quantitative Comparison
and 1-2 multi-answer questions per section (12-question section: 4 and 1; 15-question: 5 and 2),
the rest single-answer or numeric entry (`Mocks._gre_format_mix`).

## English and verbal: initial P1 banks added

P1 adds original objective practice banks for TOEFL Complete the Words / Build a Sentence,
SAT Reading & Writing grammar/conventions plus literal-detail reading, and GRE Verbal reading
comprehension / single-blank Text Completion / Sentence Equivalence. The item contracts now
support typed word-completion and word-order responses, passage stimuli, deterministic grading,
and separate verbal-only SAT/GRE mock sections. These are **initial partial banks**, not complete
exam coverage. The current English bank contains 142 seed items across three cartridges; ACT
English and GMAT Verbal are not in P1. IELTS remains a calibrated-or-abstain scoring contract
without an objective bank.

See [docs/19_P1_ENGLISH_VERBAL.md](19_P1_ENGLISH_VERBAL.md) for the full item inventory, official
source links checked on 8 November 2026, key-verification contracts, assumptions, LLM-key setup,
and limitations. In particular, reading evidence validation is literal span checking rather than
full semantic entailment; verbal-only mock results show raw section outcomes and no scaled score.

## Running it
```bash
export PREPZY_AUTH_SECRET=<32+ random chars> PROFILE_SECRET=<32+ random chars>
export PREPZY_DB=.data/prepzy.db
PYTHONPATH=src uvicorn prepzy_check.api:app --port 8000      # open http://localhost:8000
```
Payments (optional): `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `RAZORPAY_KEY_ID`,
`RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, `PREPZY_PUBLIC_URL`. Point Stripe's webhook at
`/v1/billing/webhooks/stripe` (event `checkout.session.completed`) and Razorpay's at
`/v1/billing/webhooks/razorpay` (event `payment.captured`). Use test keys first.

Set `PREPZY_ENV=production` in production: the app then refuses to start without
`PREPZY_AUTH_SECRET`. Sign-in allows 5 failed attempts per email per 15 minutes.

## Before production
* Postgres instead of SQLite once you run more than one server; profiles move from JSON files
  into it. A scheduled call to the notification sweep for students who have not opened the app.
* Guardian consent flow for under-18s (the account already records the guardian email).
* Email/push channels for notifications (the `channels` column is ready).
* Real-student data to replace difficulty priors and to validate the score estimate.


## Next-upgrade candidate (unreleased)

The signed-in app now asks students to review the lines read from every photo before running the
checker. This reduces the chance that a transcription error is mistaken for a mathematics error.
Wrong practice answers, mock review items and notebook entries can deep-link into Check my working.
See [docs/22_PHOTO_REVIEW_AND_ACCURACY.md](22_PHOTO_REVIEW_AND_ACCURACY.md) for the short-lived
photo-ticket contract, latency instrumentation and real-photo benchmark protocol.
