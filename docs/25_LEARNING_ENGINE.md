# 25 · The learning loop (Learning Intelligence Engine, core)

> Historical record (v0.11, Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## Scope decision
One complete student journey was built to a high standard rather than many partial modules:

  mistake -> evidence-graded diagnosis -> hints -> fresh misconception twin (independent)
  -> spaced review -> transfer question -> mastery, reopened if the mistake recurs.

Subject scope follows the exams we serve (SAT, ACT, GRE, GMAT, LSAT, TOEFL, IELTS): quantitative
reasoning (arithmetic, algebra, functions, geometry/trigonometry, data analysis), verbal
reasoning and English. None of these exams tests calculus, physics, chemistry, biology or
economics as subjects, so no engines were built for them. LSAT (logical reasoning, reading
comprehension; the logic-games section was retired after the June 2024 test, verified
2026-11-09 at https://www.lsac.org/blog/what-to-expect-starting-with-august-2024-lsat; see
docs/35_EXAM_FORMATS_V014.md) has since been added for Logical Reasoning only (v0.13 cartridge,
v0.14 two-section practice simulation).

## Rules (each enforced in code and covered by a test)
| Rule | How |
|---|---|
| No misconception without evidence | No trap match -> `unclassified`, no name. One trap match -> `suspected`. Same pattern on a second *distinct* item, or a checker step proven wrong (`proof`/`known_trap`) -> `confirmed`. Unknown ids are discarded. |
| Never trust the client about help | Hints are logged server-side; an answer with any logged hint is not independent and does not count. |
| Only served items count | The answer must be to the item served for the current step; repeat requests return the same pending item (no shopping for an easier one). Each item counts once. |
| One correct answer is not mastery | 2 consecutive independent twins -> review due (+3 days) -> independent delayed review -> independent transfer item from a different template -> mastered. Pure guessing passes all four 4-choice steps with probability (1/4)^4 = 0.39%. |
| Twins are exact | Twins come from one template that sets the recorded misconception; before serving, code checks the key grades correct and the trap grades wrong naming that misconception (fail closed). |
| Transfer is genuinely different | Template differs from the origin item's and from every twin served; generated if the bank has none; if the skill has only one generator, nothing is marked mastered. |
| Recurrence reopens | The same misconception after review/mastery -> `reopened`, history kept, streak reset. |

## Data (shared Store; plain SQL, PostgreSQL-ready)
* `learning_events`: append-only; attempt (practice / mock / check / remediation), served, hint,
  diagnosis; every row of a mistake carries `mistake_id`, including the originating attempt.
* `mistakes`: one row per (student, exam, skill, misconception); state, evidence,
  occurrences, distinct items, streak, review_due, reopened count, mastered_at.
States: detected, diagnosed, practising, review_due, provisionally_mastered, mastered, reopened.

## Integration
Practice answers, finished mock answers and checker verdicts all call `Learning.observe`.
API: `GET /v1/learning/mistakes`, `GET /v1/learning/mistakes/{id}` (timeline),
`POST /v1/learning/mistakes/{id}/next | hint | answer`. The student app's "Fix my mistakes"
and Today's "Do this first" use it. The legacy `/v1/notebook` and its `progress_stage` (a weaker parallel
mastery rule: no transfer step) were removed in v0.13; the route now answers `410 Gone`.

## Status
Implemented and tested: everything above (tests/test_learning_loop.py, 11 tests;
tests/test_learning_api.py, end-to-end through HTTP). Browser-checked: Fix my mistakes list,
fix flow with hint and answer.
Implemented, not fully tested: tutor handoff from the new notebook (reuses the existing tutor).
Designed, not implemented: skill prerequisite graph; retention decay of mastery; per-
intervention learning-effect measurement (the event log records what is needed).
Needs external evidence: whether the 2-twin / 3-day / transfer thresholds are the right ones
(measure 7- and 30-day retention and transfer by intervention once real students use it).
