# 07 · The handoff contract ("Talk it through")

Status: current for v0.19.1. This file is the payload contract. How the pieces run and connect in the
application is in [49](49_JOURNEYS_AND_INTEGRATIONS.md) section 4.

## What the handoff is

When a student gets something wrong, Prepzy can open a guided conversation that starts at the student's own
mistake. The handoff is the server-built description of that mistake: the question, what the student wrote,
the first wrong step, the corrected step and the verified solution.

Since the tutor runs **in process**, the handoff is a Python dictionary passed inside the application, not a
network call:

| Producer | Consumer |
|---|---|
| `prepzy_check.handoff.build_handoff` (a checked working with verdict `incorrect`) | returned in the check result as `doubt_solver.payload` |
| `app_routes.verified_handoff` (a wrong practice, mock or notebook answer, re-graded on the server from the stored attempt) | `doubt_solver_app/exam_tutor.py` (`ExamTutor.respond`), through `handoff_adapter.to_state` |

The browser never supplies the key, the solution or the misconception. "Talk it through" in the student app
calls `POST /v1/tutor/start` with an `attempt_id`; the server builds the handoff itself. The tutor's reply is
checked by `doubt_solver_app/solution_guard.py` against the verified key before it is shown.

## The payload: contract `prepzy.doubt_solver.handoff/1`

From a checked working (`build_handoff`):

```json
{
  "contract": "prepzy.doubt_solver.handoff/1",
  "check_id": "3f9c1a2b7d4e",
  "exam": "SAT",
  "cartridge": "sat_math",
  "question_id": "sat-alg-001",
  "content_area": "Algebra",
  "skill": "linear_equations_one_variable",
  "skill_name": "Linear equations in one variable",
  "answer_format": "multiple_choice",
  "question": "If 3x + 5 = 20, what is the value of x?",
  "choices": {"A": "3", "B": "5", "C": "25/3", "D": "15"},
  "correct_answer": "B (5)",
  "student_lines": ["3x + 5 = 20", "3x = 25", "x = 25/3", "Answer: C"],
  "student_answer": "C",
  "first_wrong_step": {
    "index": 1, "line_number": 2, "text": "3x = 25",
    "basis": "proof", "error_type": "slip", "misconception": null,
    "reason": "5 was added to 20 instead of subtracted when it moved across the = sign. ..."
  },
  "misconception": null,
  "corrected_step": "3x = 20 - 5 = 15",
  "reference_solution": ["3x + 5 = 20", "3x = 15 (subtract 5 from both sides)", "x = 5",
                         "Answer: B"]
}
```

From a wrong practice or mock answer (`verified_handoff`) the same contract carries: `contract`, `exam`,
`question`, `stimulus`, `choices`, `content_area`, `skill`, `skill_name`, `student_answer`, `student_lines`
(one line, `"Selected answer: …"`), `misconception`, `misconception_name`, `first_wrong_step`
(`{"line_number": 1, "basis": "answer_choice", "reason": …}`), `corrected_step`, `correct_answer`,
`answer_key` and `reference_solution`. When no specific misconception is established, `misconception` is
`unclassified_answer_mismatch` and the name says so; the tutor is never told a cause that was not proven.

| Field | Use |
|---|---|
| `skill`, `content_area` | The skill the conversation is about |
| `student_lines`, `first_wrong_step` | Start at the student's own mistake, not at line 1 |
| `first_wrong_step.basis` | `proof`: "this step is wrong". `known_trap`, `look_again`, `answer_choice`: "let's look at this step together" |
| `first_wrong_step` = `null` | The answer is wrong but no step was located: walk through from the start |
| `corrected_step`, `reference_solution`, `correct_answer` | The target the guided steps lead to, and what the reply guard checks against |

Additive changes (new fields) keep version `/1`. Removing or renaming a field means a new contract version.
`CONTRACT` and `EXAM_CLASSES` (SAT, ACT, GRE, GMAT) are owned by `prepzy_check.handoff`;
`doubt_solver_app/handoff_adapter.py` holds the same values and `tests/test_v19_handoff_integration.py` fails
if they differ.

## Gates on the tutor

A model must be configured (`503 tutor_not_configured`); the student must be an adult or have guardian
consent (`403`); a prep pass is required (`402 paid_feature`); the exam must be SAT, ACT, GRE or GMAT (`422`).
For LSAT, IELTS and TOEFL the app offers "Ask Prepzy about this question" instead. The model call is metered
against the student's AI budget and the global spend caps; when it is refused the tutor returns its verified
fallback text and the paid unit is returned.

## `DOUBT_SOLVER_URL` and an external service

A check result with verdict `incorrect` also carries `doubt_solver.url`: the `DOUBT_SOLVER_URL` environment
variable, or `null`. Nothing in the application posts the payload to that URL: neither the student app nor the
server contacts an external doubt solver. The legacy service in `doubt_solver_app/main.py`
(`POST /doubt-solver/v3/from-check`) is not started by the image or by `docker-compose.yml`, and its vendors
are outside the consent and metering that cover the in-process tutor. The white-label API
(`whitelabel/verify_api.py`) passes a tenant's own URL through in the same field for the tenant's client to use.

## Data rules

`student_lines` is the student's own working, and students include minors. The payload stays inside the
application. If an external consumer is ever connected, send it only to a service covered by the same data
agreement, over HTTPS, in a request body and never in a URL query string.
