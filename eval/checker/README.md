# Checker evaluation corpus (Round 4, Session 4.1)

**What it is.** Labelled student working on SAT Math, GRE Quant and GMAT Quant questions that are **not** in
Prepzy's bank and not built from its templates. It measures the checker on unfamiliar work.

**How it is built** (`build.py`, every model call metered in `reports/generation/spend.jsonl`):

1. **Questions.** `gpt-5.4-2026-03-05` drafts exam-style questions with a SymPy formulation. Code solves the
   formulation, and its answer must equal the drafter's answer. A different model (`gpt-5.4-mini-2026-03-17`)
   solves each question cold and must agree. Questions whose text matches a bank stem are dropped.
2. **Correct working.** `gpt-6-luna` writes the "student" working in a given style: terse, verbose, skipped steps,
   an unconventional method, words and symbols mixed, with units, units omitted. Code keeps a solution only if
   its final answer equals the key. `gpt-6-luna` is an undated alias, so each row stores the model id the reply
   reported.
3. **Wrong working.** The writer rewrites a correct solution with **one** error at a chosen line: a named
   misconception from the library for that skill, or a slip (sign, arithmetic, copying, wrong formula, dropped
   condition, misread number). Code checks three things: the lines before the chosen line are unchanged, the
   chosen line changed, and the final answer differs from the key. If the final answer still equals the key, the
   row is labelled correct-by-luck. **Labels come from construction and are re-checked by code**; no model judges
   the label.
4. **OCR-like noise.** A deterministic code transform (spaces dropped, `*`/`x`/`×` swaps, `^2`/`²`, `1`/`l`)
   applied to a third of the rows. These rows are a separate input type.

**What it does not measure.**
- Real students' working: all of this working is model-written.
- Real handwriting: simulated handwriting via fonts and Mathpix, and model reading of handwriting (owner decision
  D13), come next.
- Questions whose answer is a choice letter or an expression: only numeric answers are covered.

**Scoring** (`score.py`):

- `--v2` scores Checker v2 (`src/prepzy_check/checker_v2.py`); without it the script scores the current engine.
- Metrics, with exact 95% bounds:
  - coverage
  - wrong verdicts
  - false alarms
  - first-wrong-line localisation
  - misconception named
  - abstentions by reason
- Reports go to `reports/checker_eval/`.

**Task 6 additions.** `score.py --v2 --cache-only` re-scores from the stored model replies with no model call possible (it
counts any miss and says so); use it for every code-only change. The report separates coverage, abstention, wrong
verdicts, false alarms, localisation (of judged wrong working and of all wrong working) and diagnosis, by exam, input
and skill, each with n and an exact 95% interval. `pilot.py` runs a small capped routed-model integration through
`/v1/check` (docs/59 section 4g). The corpus is synthetic and was tuned against: it is the regression set, not a
held-out test; real consented student working is the missing independent set.

**First-wrong-step baseline (18 Nov 2026).** `run_v1_rows.py` runs the live V1 typed path on the corpus and writes rows in the V2 row shape;
`scripts/first_wrong_step_baseline.py` recomputes the metric dictionary, the two views and the four-level taxonomy from rows (no model call);
the frozen scope definition is `SUPPORTED_DEFINITION.md`. Report: `reports/checker_eval/first_wrong_step_baseline.md`; docs/59 section 4k.
