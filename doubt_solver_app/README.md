# Doubt solver app

Status at v0.19.1. This folder holds two things:

1. **Used by the application, in process:** `exam_tutor.py` (the "Talk it through" tutor), `handoff_adapter.py`
   (turns the handoff payload into the tutor's context) and `solution_guard.py` (a reply must agree with the
   verified key). The student app reaches them through `/v1/tutor/*`; their model call is metered and
   consent-gated like every other. See `docs/49_JOURNEYS_AND_INTEGRATIONS.md` section 4 and
   `docs/07_DOUBT_SOLVER_HANDOFF.md`. Tests: `tests/test_exam_tutor.py`, `tests/test_v19_handoff_integration.py`.
2. **Legacy, not started by the image or by `docker-compose.yml`:** the CBSE/NEET doubt-solver service
   (`main.py`, `workflow/`, `agents/`, `vector_store.py`, `cache.py`, `llm.py`). The rest of this page describes
   that service. Its vendors (Groq, Pinecone, Typesafe) are outside the application's consent and metering.

## The legacy service

The CBSE/NEET doubt solver, extended to take students from a Prepzy Check result.

| Change | File |
|---|---|
| `POST /doubt-solver/v3/from-check` accepts the `prepzy.doubt_solver.handoff/1` payload and starts the walkthrough at the student's first wrong step, with the checker's verified solution; no retrieval, solver call or cache | `handoff_adapter.py`, `main.py` |
| Exam classes (SAT, ACT, GRE, GMAT): an LLM solution must end on the answer key (`answer_key` in the request) or it is replaced and never cached | `solution_guard.py`, `main.py` |
| Opening line: "line N is where it goes wrong" only when the checker had a proof; otherwise "let's take a closer look" | `handoff_adapter.opening_line` |
| Persistent conversations: set `DOUBT_SOLVER_CHECKPOINT_DB` (needs `langgraph-checkpoint-sqlite`) | `workflow/graph.py` |

Running the LLM parts needs the keys in `config.py`. Every vendor there must be on
no-retention, no-training terms before student working (minors) is sent. The adapter and guard
are tested without keys in `tests/test_v2.py`.

Note on the cache: questions with digits already skip the semantic lookup, so near-identical
maths questions do not collide. The risk the guard closes is different: an unverified wrong
solution, once cached, would be served to every later student with the same question.
