# 55 · Checking algorithm review and recommended fixes (14 Nov 2026)

Status (14 Nov 2026, v0.22.1-dev): **R1–R5 implemented** after explicit approval; R6 (role binding) and R7
(a real labelled corpus) are still open. Live tests with Mathpix and gpt-6-luna are in section 7. The engine
itself (`engine/pipeline/*`) is unchanged: every fix is in the product layer (`checker.py`, `answers.py`, the
new `exam_notation.py`). The synthetic benchmark is identical before and after (0 differences in any column
of any area), and the full test suite passes.

## 1. How the checker works today (summary)

Working → per-line checkable form → **engine** (transitions between neighbouring lines, goal tracking,
arithmetic audit, chain audit, all SymPy-based with timeouts) → **product layer** `_decide` (key values,
identities, final answer against the key, known traps) → verdict with a `basis`: `proof` (shown with a
number that makes one line true and the next false), `known_trap`, or `look_again`. A model, when
configured, can only add `look_again` hints; it can never create a proof or change the answer comparison.
The design is sound. The checker's main bias is toward abstaining rather than accusing, and that bias is
correct.

## 2. What was measured

| Test | Result |
|---|---|
| Built-in synthetic benchmark (`tools benchmark --per-template 20`, 12 cartridge areas × bank/off-bank) | 0 wrong verdicts and 0 false alarms in every area. Localisation 100%. **Proof coverage only 22–67%** (most located mistakes are "take another look", not proven). Gates "FAIL" only on sample size (fewer than ~299 clean cases per area). |
| **New independent probe**, 50 hand-written SAT cases in real student styles, not from the generator templates (`scripts/probe_checker.py`) | 44/50 as expected. **1 false proof**, 2 abstentions on correct work, 3 mistakes not located. 16/21 flawed cases located with a proof. |
| Unit sweep (same correct working, 18 different unit endings) | **3 false proofs** (`°`, `degrees`, `%`), 1 more false proof with `deg`, and **7 abstentions** (`mph`, `sq units`, `cm^2`, `percent`, `students`, `apples`). |
| `=`-chain sweep | A wrong value in an `= …` continuation line is never located (e.g. `(-2)^2 - 3(-2)` / `= 4 + 6` / `= 12`). |

**The synthetic benchmark is circular.** Its cases come from the same templates the checker was tuned on,
so 0% there does not mean 0% on real students. The 50-case probe found a false proof within minutes. Ship
gates must rest on an independent labelled corpus (recommendation R7).

## 3. Defects found (most severe first)

**D1. Correct work is "proven" wrong when an angle answer carries a degree sign (severity: critical).**
`x + 3x = 180 / x = 45 / 3x = 135 degrees` → verdict *incorrect*, line 3 "proven wrong", while the same
trace says *answer: correct*. Cause: `engine/pipeline/notation.py` line 313 turns `135°` / `135 degrees` /
`135 deg` into radians `(135*pi/180)` (a CBSE trigonometry convention). Then `3x = 3π/4` is false at
x = 45, and both the engine and the key check "prove" it. `135%` does the same (→ 1.35). This is the one
failure class the product promises never to make: blaming correct work with a "proof". Mathpix writes
`^{\circ}` for a degree sign, so the photo path is exposed as soon as such lines are handed over.

**D2. Unit words and nouns after the answer stop the check (severity: high, abstention).** `135 mph`,
`= 24 sq units`, `cm^2`, `percent`, `6 students` make the line unchecked and often give `no_answer`. These
are the ordinary ways students write answers to word problems.

**D3. `=` continuation chains are not checked once a value is reached (severity: high, missed mistakes).**
After `= 4 + 6`, the line `= 12` is classed "unclear" (the engine deliberately treats a different bare
number as a possible unit change, so it never accuses). The result: the final answer is wrong, and no line
is located even as "take another look". The `=`-chain style is very common.

**D4. Prose and approximate answers are not found (severity: medium, abstention).** `greatest integer is
6`, `≈ 0.4167`, `the larger angle is 135` → `no_answer`.

**D5. Question quantities are not bound to letters (severity: medium, coverage).** `P = 5/(4+3)` for "the
probability that it is blue" cannot be proven wrong at line 1, because nothing ties `P` to the key value.
This is the main reason proof coverage stays at 22–67%.

**D6. The OpenAI provider could not run a reasoning model at low effort (fixed, section 5).**

## 4. Recommended solutions (need your approval: they touch protected files)

| # | Fix | Where | Risk control |
|---|---|---|---|
| **R1** (D1) | **Consistency guard:** never release a `proof` on a line whose stated value is the matching final answer when `answer_status == correct`. Downgrade it to "take another look" and record the conflict in the trace. | `checker._decide` | Can only *remove* accusations. A new red-team test: correct answer plus a unit never produces a proof. |
| **R2** (D1) | **Exam angle convention:** SAT, ACT, GRE and GMAT angles are in degrees. For these cartridges, a degree sign after a number is read as a unit label (dropped from the checkable form, kept on screen) unless the line contains a trig function or the question says radians. `%` after a number becomes `/100` on *both* sides only when the key is a percentage; otherwise it is a label. | `checker` pre-engine normalisation (per-cartridge flag); `notation.py` untouched | Display text is never changed. Tests per unit for each exam. |
| **R3** (D2) | **Answer units and nouns:** strip a trailing unit or noun after the last number of a line (a lexicon: length, area, volume, time, speed, currency, %, plus nouns taken from the question text such as "students"), and record the unit for the answer comparison. | `checker` normalisation and `answers.find_answer` | Only the trailing tag is removed. A variable is never stripped (`6x`); the existing `_UNIT_ALT` / `_TAG_AFTER` rules are reused. |
| **R4** (D3) | **Chain localisation (non-proof):** when the final answer is wrong and an `= value` line differs from a value the previous line was *proven* to have (with no unit on either line), mark that line "take another look", showing the computed value. | `checker._decide` (step 3) | Never a proof, so it cannot add a false accusation. It turns "no step located" into a useful hint. |
| **R5** (D4) | **Answer phrases:** `is N`, `= N` after `≈`, `answer N`, `the … is N` as answer lines, tried bottom-up with the existing *tentative* rule (the value must be one the question knows). | `answers.find_answer` | Same tentative-value guard as today. |
| **R6** (D5) | **Role binding:** bind a letter in the working to the question's asked quantity *only* when substituting the key value makes the student's own earlier, proven-true setup line true. A model may *suggest* the binding (gpt-6-luna, low effort), but code verifies it before any key-value proof uses it. | `key_check.py` | The model never decides correctness. An unverified binding gives "take another look" at most. |
| **R7** (all) | **Independent benchmark:** 300+ clean and 300+ flawed cases per area, written in real student styles (units, `=` chains, prose answers, arrows, `∴`, mixed notation), labelled by a teacher and kept out of the generator. Then the photo corpus (docs/54). Report false proofs separately: target **0 observed, upper bound < 0.5%**. | `benchmarks/` + `tools benchmark --cases` | The ship gate. Grow `scripts/probe_checker.py` into it. |

Expected effect on the probe: R1/R2 remove the false proof; R3/R5 remove both abstentions; R4 locates the
`=`-chain misses as hints; R6 raises proof coverage. Each fix is checked against the full suite, the
red-team tests and the probe before merging.

## 5. Mathpix + gpt-6-luna: recommended roles

* **Mathpix: primary reader.** Line-level LaTeX, measured line positions (now kept as anchors), its own
  confidence. Deterministic and cheap per page.
* **gpt-6-luna at `reasoning_effort=low`: second reader on uncertain lines only.** Ask it to transcribe
  the same page *without the question*. When its reading of a line differs from Mathpix's, both readings
  are offered and the student confirms. A model reading never overrides Mathpix silently, and agreement
  between the two is not a correctness signal. Per OpenAI's model page, `gpt-6-luna` accepts images and
  supports effort levels from `none` to `max`, at $0.10 / $0.50 per million input/output tokens.
* **gpt-6-luna as step judge and for R6 binding suggestions.** These only produce "take another look"
  hints or bindings that code then verifies. It is never used for proofs, the answer comparison or
  choosing a reading.

Done now (not a protected file): `OpenAIProvider(reasoning_effort=…)` and `PREPZY_LLM_REASONING_EFFORT`.
Configuration:

```
PREPZY_LLM=openai
PREPZY_LLM_MODEL=gpt-6-luna
PREPZY_LLM_REASONING_EFFORT=low
OPENAI_API_KEY=…            # secret store only, never in the repo
PREPZY_MATHPIX_APP_ID=…     # secret store only
PREPZY_MATHPIX_APP_KEY=…
```

**Not yet verified live:** the build sandbox's network policy refuses `api.openai.com` and
`api.mathpix.com`. Whether `gpt-6-luna` on this account accepts `reasoning_effort=low` together with
`response_format=json_object` on Chat Completions has not been tested against the real API. Run
`tests/test_v08_providers.py` plus one live smoke call after the domains are allowed.

## 6. Suggested order

1. R1 (guard) and R2 (degrees): same day, smallest change, removes the only false proof found.
2. R3 + R5 (units and answer phrases): removes most abstentions.
3. R4 (chain hints).
4. R7 corpus. Do not ship photo checking to students before the corpus exists.
5. R6 (role binding), measured on the corpus.


## 7. Live results with Mathpix and gpt-6-luna (14 Nov 2026)

**Test set.** No real student handwriting was available, so the test pages are *synthetic*: 38 SAT
working scripts (22 correct, 16 with a deliberate student mistake), drawn in 8 open handwriting fonts
with per-letter jitter, ruled paper, shadows, rotation and blur. Ground truth is what the "student"
wrote, mistakes included. There are three sets of 76 pages (228 lines each): *clean*, *hard* (more blur,
noise, perspective, 1100 px, JPEG quality 45–65) and *hard, read again* (gpt-6-luna re-run, to check that
its results are stable). Scripts: `scripts/handwriting_eval/`. Font pages are cleaner than real
handwriting, so treat these numbers as an upper bound on real-world accuracy and as a comparison between
methods.

**Finding 1: the app's Mathpix request collapsed whole pages into one line.** `include_line_data` returns
a stack of equations as one `\begin{array}` line, so only 5% of lines came back as lines. Fixed: the reader
now asks for `word_data` and groups it into rows. Each row keeps its own measured box and confidence.

**Reading (lines read exactly, and wrong lines accepted without asking the student):**

| Method | Clean: exact | Clean: wrong lines accepted | Hard: exact | Hard: wrong lines accepted | Hard, read again: wrong lines accepted |
|---|---|---|---|---|---|
| Mathpix, as the app requested it | 5.3% | 0 of 80 | 5.7% | 1 of 82 | 1 of 82 |
| Mathpix rows (fixed) | 96.5% | 1 (0.4%) | 82.5% | 16 (7.4%) | 16 (7.4%) |
| gpt-6-luna, low effort | 100% | 0 | 94.7% | 10 (4.4%) | 6 (2.6%) |
| **Both readers; accept only when they agree; gpt-6-luna's reading shown first** (now the default) | **100%** | **0** | **94.7%** | **0** | **0** |

"Exact" counts the reading shown first. All figures were taken after fixing a test-page defect: 4 of the
fonts have no π glyph, so π was invisible on 2 pages, and those pages were re-rendered with a fallback glyph.

What the single readers got wrong *silently* on hard pages: `x + 7` for `x + 1`, `x = 1/2` for `x = 12`,
`2^{x+7} = 3^2` for `2^{x+1} = 32` (gpt-6-luna), `14^4` for `144`, `4^5` for `45` (Mathpix), and gpt-6-luna
adding a degree sign that was not written (`3x = 135°`). Mathpix gave several of its misreads a confidence
of 1.0, so neither reader's own confidence can be trusted on its own. With two readers, the cost is
questions: the student is asked about 1 line in 25 on clean pages and about 1 in 4 on hard pages (most of
those lines were already read right, and the student only taps "matches").

Neither reader "corrected" a student's mistake. Of the 38 deliberate mistakes, two were misread on hard
pages (for example `x = 12` read as `x = 1/2`); with two readers both were put to the student.

**End to end (photo → reading → student confirms flagged lines → checker), verdict and first wrong line:**

| | Clean | Hard | Hard, read again |
|---|---|---|---|
| Perfect reading (the checker alone) | 72/76 | 72/76 | 72/76 |
| Two readers + confirmation | 72/76 | 72/76 | 72/76 |
| gpt-6-luna alone, no confirmation | 72/76 | 70/76, **1 false proof** | 71/76, **1 false proof** |

With two readers and confirmation, the result is exactly what perfect reading gives. Each of the false
proofs came from a misreading. Before R1/R2 there was one more on the hard set: the model's invented `°`
turned a correct answer into a "proven" error. The 4 misses that remain are checker limits: `P = 5/(4+3)`
(R6, role binding) and an equivalence question answered with the identity but no choice letter.

**Checker fixes (R1–R5), measured:**

| | Before | After |
|---|---|---|
| Independent probe (50 cases) | 44/50, 1 false proof | 48/50, 0 false proofs |
| Unit sweep (correct work + 19 unit endings) | 4 false proofs, 7 "no answer" | 0 false proofs, 2 "no answer" (nouns not in the question, by design) |
| `=`-chain slips | not located | located as "take another look" |
| Synthetic benchmark (all areas) | — | identical in every column |

**Configuration in production:**
```
PREPZY_LLM=openai
PREPZY_LLM_MODEL=gpt-6-luna
PREPZY_LLM_REASONING_EFFORT=low
PREPZY_MATHPIX_APP_ID / PREPZY_MATHPIX_APP_KEY / OPENAI_API_KEY   (secret store only)
PREPZY_TRANSCRIPTION_READERS=consensus                              (default)
```
Measured cost and latency per page: gpt-6-luna about 1,100 input and 400 output tokens, 4–6 s (the two
readers run in parallel, so Mathpix's 1 s is hidden).

## 8. The two files supplied on 14 Nov

* **College Readiness Math Questions Dataset** (434 SAT-style multiple-choice questions with keys, skill
  labels and reviewer comments): no handwriting and no worked steps, so it cannot measure reading or
  step checking. It is useful for **off-bank question matching and skill attribution** tests (the labels
  give the expected skill). Its licence is not stated in the files received. Confirm it on the Kaggle page
  before any use beyond internal evaluation, and do not import it into the bank or train on it until then.
* **Prepzy Ink v2** (the scratchpad): digital ink is the most accurate input this product can get. Strokes
  have exact positions, there is no blur or shadow, and the strokes themselves can be kept as the original
  (layer L0 in docs/54). Next step: render each pad page to an image, send it to `/v1/transcriptions` with
  the stroke JSON as an extra original, and use stroke bounding boxes as measured anchors.
