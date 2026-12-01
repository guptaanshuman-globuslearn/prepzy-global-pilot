# 05 · Inside the maths engine (`src/engine/`)

Status: current for 0.22.1-dev (engine version `1.0.32-satgre-ref`, unchanged since v0.19.1).

The engine is Prepzy Check's checking core, reused unchanged except for the trims listed in
[02](02_ARCHITECTURE.md) section 4. It takes lines of working plus (optionally) the question, and returns
which lines are proven valid, the first proven error and an explanation. It knows nothing about
exams or cartridges.

## Entry point

```python
from engine.config import Settings
from engine.domain.models import ParsedWorking, Step
from engine.pipeline.judge import StepJudge
from engine.pipeline.orchestrator import CheckPipeline
from prepzy_check.plugins import NoLLM

pipeline = CheckPipeline(Settings(), StepJudge(NoLLM()))
working = ParsedWorking(question_text="3*x + 5 = 20",
                        steps=[Step(index=0, latex="3x + 5 = 20", sympy="3x + 5 = 20"),
                               Step(index=1, latex="3x = 25", sympy="3x = 25")])
outcome, usage = pipeline.run(working, subject="mathematics", board="SAT")
outcome.verdict          # "error_found"
outcome.first_error      # step_index=1, error_type=sign, reason=..., evidence="x = 5 makes ..."
outcome.steps            # per line: correct / machine_checked / uncertain
outcome.decision_trace   # why
```

`Step.latex` is what is displayed. `Step.sympy` is what is checked: plain maths like `3x + 5 =
20`, `x^2`, `sqrt(2)`, `pi`. Implicit multiplication is understood. `sympy=None` marks a line of
words, which is never checked and never blamed.

## What `CheckPipeline.run` does (`pipeline/orchestrator.py`)

1. **Low-confidence lines** (`read_confidence < 0.70`) on or before the deciding line are listed
   for the student to confirm.
2. **Transitions** (`verifier.verify_working`). Each pair of neighbouring lines is classified
   first (`transitions.py`: rewrite, continuation, new quantity, substitution, separate
   calculation, alternative case). Only rewrites and continuations are compared, as
   equivalent / not equivalent / unknown, with timeouts and safe parsing. Solution sets are
   followed: losing or adding a root is detected. Line 1 is also compared with the question's
   maths when it can be read.
3. **Goal tracking** (`goal.py`, run in a killable child process via `isolation.py` for heavy
   inputs). For recognised tasks (solve, simplify, factorise, differentiate, integrate, limit),
   every line must keep what the question asks for. This finds where working went wrong even
   when a neighbouring line is unreadable.
4. **Arithmetic audit** (`arithmetic.py`). Every number-only line must be true, allowing for the
   rounding written.
5. **Chain audit** (`verifier.chain_audit`). The parts of `a = b = c` must agree with each other.
6. **Release gate.** If the engines proved every line up to the deciding one, the result is
   final and the judge is skipped. Otherwise the judge is asked (`judge.py`); with `NoLLM` it is
   "uncertain", so the result is held: `suspected_error` / `undetermined` rather than a guess.
   Further guards hold results back when the question's wording may change the meaning (rounding,
   lengths, "approximately"), when an error rests only on the question parse, or when the line is
   prose.
7. **Explanation.** For a proven error, `explain.py` writes the reason from the proof itself
   ("When +5 moves to the other side of the = sign, it becomes −5…"). `evidence.py` finds a number
   that proves it ("x = 5 makes the line before true, but not this line"). Both come from SymPy,
   not a model.

## Reading a `decision_trace`

Every `CheckResult.decision_trace` holds the product layer's steps, plus the engine's own trace
lines (prefixed `engine:`). For example:

```
question: sat-alg-001 by id
engine: symbolic: 3 transitions, 2 proven valid, first invalid=1
engine: judge skipped: every deciding line settled by the engines
engine: judge first error=None
engine: rule: every deciding line proven by the deterministic engines
answer: incorrect (C)
key checks: line 2 proven false
key checks: lines [1] proven true
trap: answer matches trap 0, first trap value on line 2
decision: line 2 proven wrong
```

(That is `3x + 5 = 20 / 3x = 25 / x = 25/3 / Answer: C`. The engine and the key both prove
line 2 wrong, and the trap for choice C points at the same line.)

Read it top to bottom: what was matched, what the engine proved, what the key said, which row of
the decision table fired.

## Settings (`engine/config.py`)

| Setting | Default | Meaning |
|---|---|---|
| `auto_release_threshold` | 0.85 | The engine's confidence needed to release without review |
| `read_confirm_threshold` | 0.70 | A photo line below this is shown back to the student |
| `written_answer_auto_release` | False | Prose answers are never auto-released |

These are the defaults Prepzy Check shipped with. They have not been calibrated on labelled photos
of exam working ([09](09_LIMITATIONS.md) section 1).

## Things the engine does that these exams rarely need

The engine also handles calculus, limits, complex numbers, logarithms with bases and degree-mode
trigonometry, all from CBSE. They are left in because removing them would mean editing
`verifier.py`, and they never fire on plain exam algebra. `topics.py`, the largest file, is
used by goal tracking to recognise task types.
