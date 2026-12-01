# 16 · Review of v0.7 and what v0.8 changes

> Historical record (v0.8, 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## Verdict on v0.7

v0.7 kept the v2 core intact and added real structure: release fingerprints, an adaptive
practice selector, a content audit, CI on three Python versions, and an English subsystem
that models the current IELTS and post-January-2026 TOEFL task taxonomy honestly (it abstains
rather than invent a score). That discipline is right and was kept.

It also had problems that a student or client would hit:

| # | Problem in v0.7 | Who it hurts | v0.8 |
|---|---|---|---|
| 1 | `/v1/global/observe` and `/v1/global/next-skill` took a raw `student_id` with no token, in an unbounded in-memory dict: anyone could read or overwrite any student's record (minors) | Students, legal | Token-gated through the same HMAC profile store; tests |
| 2 | `/v1/english/objective-score` counted the client's own `correct` flags | Anyone relying on the score | Correctness computed from response vs expected |
| 3 | No item had a difficulty, so the adaptive engine's difficulty fit and "transfer to harder items" never fired | Students: practice was not adaptive | `difficulty.py`: prior + within-skill tertiles + measured blend |
| 4 | No model provider, so photo checks, LLM extraction and English scoring could not run | Everyone: the headline feature was unusable | Anthropic and OpenAI providers over HTTP; env wiring |
| 5 | CI security grep could never fail (`&& exit 1 \|\| true`); release audit silently ignored | Engineering | Grep fails the job; audit prints a visible warning |
| 6 | Two parallel mastery models (BKT profile and an untested `StudentModel`) | Data quality | API uses one profile store; `prepzy_global` kept as a library |
| 7 | Chat-tool citation tokens in the English README, duplicate doc number 15, empty folders, README still "v2 / 83 tests", no 0.7 notes | Readers | Cleaned; docs/releases/; CHANGELOG |
| 8 | No student-facing answer to "what now?" after a mistake | Students | Twins, score impact, readiness, daily plan |
| 9 | No class-level view for institutes | B2B clients | Cohort insights in the white-label API |

## What v0.8 adds for students and clients

* **Verified twins** (`twins.py`, `GET /v1/twin`, "Beat this mistake" button): a fresh question
  that sets the same trap, with a code-computed key. Stateless ids, so nothing is stored.
* **Score impact and readiness** (`impact.py`): questions at stake per skill from the exam
  blueprint (SAT official shares; ACT approximate; GRE/GMAT marked estimate) and a readiness
  range that narrows with evidence.
* **Daily plan** (`GET /v1/plan`): fix my recurring mistakes with twins, practise the skills
  worth most points, recheck mastered skills that are due.
* **Class insights** (white label, `GET /v1/cohorts/{cohort}/insights`): what a batch gets wrong
  most, by misconception and stage, with a class drill. Counts only; small counts suppressed.
* **Indicative IELTS bands** from 40-item practice sets, labelled indicative.

## What is next (in order)

1. **Real-script benchmark** (docs/13 phase A). Nothing ships as "verified" until each area has
   about 300 real clean scripts with zero false alarms. This is the single biggest gap.
2. **Pin and benchmark a vision model** with the new providers; set thresholds with
   `stats.calibrate_threshold` from that data.
3. **Persist profiles in a database** (the JSON store is for development) and add parental
   consent flows for under-18 students in each market.
4. **Measured difficulty**: replace the prior with `difficulty.measured()` once attempts exist.
5. **English calibration set**: licensed, human-marked scripts per task before any band is
   released from the essay scorer.
6. **More templates** (about 30) so every skill has twins; today twins exist for templated skills.
