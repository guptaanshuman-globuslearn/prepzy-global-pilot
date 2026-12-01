# 01 · Product flow: Check my working

Status: current for v0.19.1. This page covers one flow, checking a student's working, and every verdict it can
give. The rest of the student journey (onboarding, practice, mocks, plan, chat, checkout) is in
[49](49_JOURNEYS_AND_INTEGRATIONS.md).

## What the student does

1. **Open Check my working** in the student app, signed in. Step-by-step checking is offered for the four
   quantitative sections: SAT Math, ACT Math, GRE Quant and GMAT Quant. Each is a cartridge.
2. **Give the question.** They can:
   - pick it from the bank or search it by a few words or numbers;
   - type it (the checker searches the cartridge for it; a question that is not in the bank is read by rules,
     or by the model when one is configured, and then checked without a stored key); or
   - photograph it (needs a configured model to transcribe it, then the same search).
3. **Give the working.** Either:
   - type it, one step per line, ending with the answer (`Answer: C`); or
   - photograph it, up to four photos (needs a configured handwriting reader). The app shows what was read;
     the student corrects it and confirms, and the confirmed text is checked by code.
4. **Press "Check my working"** and get one of the verdicts below. Each check uses one unit of the plan's
   daily allowance.
5. **If incorrect**, the mistake enters the learning loop (a fresh question for that mistake, then spaced
   review) and, for a bank question, **"Talk it through"** opens the guided tutor
   ([07](07_DOUBT_SOLVER_HANDOFF.md)).

A bank question that has been pulled from serving is refused, not graded. When AI is paused (budget or spend
cap), a typed check still runs on proofs and the key; a photo cannot be read and the unit is returned.

## Worked example (the jacket question)

Question `sat-psd-001`: *A jacket costs $40 after a 20% discount. What was its original price?
(A) $32 (B) $48 (C) $50 (D) $60*

| Stage | What happens |
|---|---|
| Find | The typed question matches `sat-psd-001` by search (score 1.0). Skill: percentages (Problem-Solving and Data Analysis). |
| Read | `20% of 40 = 8` · `40 + 8 = 48` · `Answer: B` (typed, so read confidence is 1.0) |
| Check | Answer B ≠ key C: **incorrect** (proven by the key). B is a known trap: "20% taken of the sale price". Its marker value 8 first appears on line 1. |
| Verdict | *"Your answer is incorrect. Take another look at line 1."* The location is a trap match, not a proof, so by default it is worded as "take another look" ([04](04_CHECKING_RULES.md)). |
| Explain | Error type: concept. Corrected step: `0.8P = 40`. Correct answer: C ($50). Full solution. Faster method: backsolve from the choices. |
| Hand off | The handoff payload carries the question, the student's lines, line 1, the skill and the reference solution. |

Compare a slip the engine can prove: `3x + 5 = 20 → 3x = 25` gives *"Line 2 is wrong"* with the
proof *"x = 5 makes the line before true, but not this line"*.

## Every verdict a student can get

| `verdict` | Meaning | When |
|---|---|---|
| `correct` | Answer right, no step proven wrong | The final answer matches the key. Or, for a question not in the cartridge, the engine proved every line. |
| `incorrect` | Something is wrong, and we can say what | A step is proven wrong, or the final answer is proven wrong by the key |
| `confirm_reading` | We may have misread the handwriting | A photo line read below the confidence threshold. Show it back and ask. |
| `no_answer` | No final answer in the working | Ask for an `Answer:` line |
| `needs_review` | We cannot decide without guessing | The question is not in the cartridge and nothing is proven. Held back, not answered. |

When the verdict is `incorrect`, `first_wrong_step.basis` sets the wording:

| `basis` | Shown as | Evidence behind it |
|---|---|---|
| `proof` | **"Line N is wrong."** with a worked number | The engine or the answer key proved it |
| `known_trap` | "Your working went off track at line N." | A curated trap matched. Off by default ([09](09_LIMITATIONS.md)). |
| `look_again` | "Take another look at line N." | A trap match, an engine suspicion or a model's view. Never a proof. |

A right answer reached through a proven wrong step ("two wrongs make a right") is still
`incorrect`, with the headline *"Your final answer is right, but line N is wrong."*

## Line marks

Each line comes back with a status, shown as a mark in the UI and CLI:

`ok` ✓ proven · `wrong` ✗ proven wrong · `off_track` / `look_again` ? · `unchecked` · (nothing
could prove it either way) · `answer` → the answer line · `after_error` (greyed: after the first
mistake, not judged)
