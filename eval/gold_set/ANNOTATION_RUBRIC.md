# Annotation rubric, first-wrong-step gold set (DRAFT v0.1, 18 Nov 2026)

Status: draft for the Phase 1 plan in `docs/72_GOLD_SET_AND_BENCHMARK_PLAN.md`. Not yet piloted, not yet approved. The
rubric version is recorded in every label. Any change after the pilot bumps the version and re-labels the pilot cases.

You are labelling a student's written working on an SAT Math, GRE Quant or GMAT Quant question. Decide what a careful
human tutor would decide. You are not helping or testing any software. You will not see any software output. Label each
case alone; do not discuss cases with the other labeller until adjudication.

## 1. What you are given for each case

- The question (and any table or description of a figure).
- The official key (final answer) and a worked solution.
- The student's working, already split into numbered lines. Do not re-split. If a line is two statements, judge the
  whole line and note it.
- The input type: `typed` or `handwritten`. For handwritten work you see the image and a numbered transcription; judge the
  image, and flag any transcription error you notice.

## 2. Steps, in this order

1. Solve the question yourself first, in your own way, before reading the student's working.
2. Decide the line status for every line (section 3).
3. Decide the case verdict (section 4), the first wrong line (section 5), the error type (section 6) and the misconception
   (section 7).
4. Give a confidence (1 sure, 2 fairly sure, 3 unsure) and write a note when the case is not obvious.

## 3. Line status (one per line)

| Code | Meaning | Test |
|---|---|---|
| `V` | valid | True as written, given the question and the lines before it. |
| `F` | false | A statement that is not true as written (wrong arithmetic, wrong sign, an equation that does not follow, a wrong formula, a misused condition, a number copied wrongly). |
| `G` | gap | True, or probably intended, but it jumps over work the student has not shown, so it cannot be confirmed from the page. A gap is not a wrong line. |
| `N` | not maths | A label, restatement of the question, a plan in words, "Answer: ..." with no claim to check, or a comment. |
| `U` | unclear | You cannot tell what the student meant (illegible, ambiguous notation, or the line can reasonably be read two ways that differ in truth). |
| `X` | after the first error | Optional. A line after the first `F` that you do not judge. Judge it as `V`/`F` if it is easy; otherwise `X`. |

Rules.
- Judge a line against the lines before it, not against the official solution. A student may take a different valid route.
- A line that correctly follows from an earlier wrong line is `V` (it is true given the earlier line) and is not the first
  wrong line. Mark the earlier line `F`.
- A line that restates the question wrongly (a misread number) is `F`: it is a false statement of the givens.
- Rounding: a line that rounds early is `F` only if the rounding changes the final answer at the precision the question asks
  for; otherwise `V`. Note it.
- Units: a missing unit alone is `V`. A wrong unit conversion is `F`.
- Do not mark a line `F` because it is inelegant, slow or unconventional.

## 3a. The final-answer line

The line that states the final answer is `V` if it equals the key and is consistent with the line before it, `F` if it differs
from the key, `N` if there is no answer stated. Record `final_answer_correct` (Y/N/none) separately.

## 4. Case verdict (one per case)

| Verdict | Use when |
|---|---|
| `correct` | Every math line is `V` or `G` or `N`, there is no `F`, and the final answer equals the key. |
| `incorrect` | At least one line is `F`, or the final answer is wrong. |
| `correct_by_flawed_reasoning` | The final answer equals the key but at least one line is `F` (a right answer reached by a wrong line, a lucky cancellation, or a guess dressed as working). Also set `first_wrong_line`. |
| `cannot_judge` | Too many `U` lines, or the question cannot be judged from the text (needs a figure you do not have), or the working is too incomplete to say. Give the reason. |

A case with only `G` lines and a right answer is `correct` and the gaps are listed in the note (they matter for the policy
"right answer with unread lines"). A case with `G` lines and a wrong answer and no `F` line is `incorrect` with
`first_wrong_line` = none and the reason "wrong answer, no false line found".

## 5. First wrong line

- `first_wrong_line` = the number of the first line with status `F`. If there is none, write `none`.
- If two lines could both be the first wrong line (the student wrote the error across two lines), choose the first and write
  the other in `alt_first_wrong_line`. Do not leave it blank when you are unsure; choose and set confidence 3.
- Several independent errors: label the first by position. Mark `multiple_errors` = Y and list the line numbers of the
  others in `other_wrong_lines`.
- An error that is masked (a later line looks right because a second error cancels the first): the first wrong line is still the
  first `F`.
- A wrong answer with no false line shown (a leap to the answer): `first_wrong_line` = none, verdict `incorrect`.

## 6. Error type (of the first wrong line; choose one primary, optionally one secondary)

`arithmetic`, `sign`, `transposition` (digits or terms swapped), `copying` (a number copied wrongly), `misread` (question
number or condition read wrongly), `dropped_condition`, `distribution` (distribution or expansion), `wrong_formula`,
`conceptual` (the idea is wrong), `logical` (a step does not follow), `notation`, `other` (explain).
Use `none` when there is no `F` line.

Source of the categories: the four-level error taxonomy in `docs/70_NEXT_BUILD_BRIEF.md` (level 2, mathematical error). The
labeller does not assign levels 1, 3 or 4; those come from comparing the labels with the checker's output.

## 7. Misconception (optional, only when the error type is `conceptual`, `wrong_formula`, `distribution` or `logical`)

Name the idea the student seems to hold, in a short sentence ("treats the percent change as the new value", "averages two
averages without weights"). If the Prepzy misconception library has a matching entry, you will be given the list for the skill
after you have labelled; map to it then. Never invent a misconception when the error is a slip; write `slip`.

## 8. Supported flags (set by the case builder, not by you)

`typed`/`handwritten`; `in_scope` (the case builder's frozen definition of supported working, `docs/72`); source. You do not
decide these.

## 9. Worked examples (replace with real cases before the pilot)

Examples are to be added from the 20-case pilot, one per status code and per verdict, written by the lead tutor and not drawn
from any case that will be in the gold set.

## 10. Disagreements

Do not change a label after you have seen the other labeller's. The adjudicator sees both labels and your notes, decides, and
writes the reason. Both original labels are kept.
