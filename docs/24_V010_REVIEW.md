# 24 · Review of the OpenAI "v0.9.2 product UX upgrade" and the v0.10.0-rc1 fixes

> Historical record (v0.10, Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## Verdict
A substantial, mostly well-engineered step: 6,400 lines across 68 files, 195 tests passing,
no weakened tests (several were strengthened: every student endpoint now needs a Bearer token,
photo checks are metered before any model call), no chat artefacts, and an unusually honest
report of its own limits. The weak area is **English content quality**, where items pass
code checks but do not yet test what the real exams test.

## What it added (kept)
* Six English/verbal cartridges: SAT R&W, GRE Verbal, GMAT Verbal, ACT English, IELTS, TOEFL
  (217 items), with task catalogues and blueprints; verbal mock formats for SAT R&W
  (2 × 27 q / 32 min) and GRE Verbal (12 q / 18 min, 15 q / 23 min).
* Photo flow: read, student reviews and corrects the OCR text, then verification; single-use
  account-bound preview tickets; metering before the paid model call.
* Exam tutor connected to the doubt solver, with a solution guard.
* Real-photo benchmark harness (consented, human-labelled data); latency logging.
* Checker handoffs from practice feedback, mock review and the notebook.

## Problems found and fixed in v0.10.0-rc1
| # | Problem | Impact | Fix |
|---|---|---|---|
| 1 | All 10 GRE Sentence Equivalence items lacked a context clue, so the antonym pair among the distractors was equally valid | Correct students marked wrong: the English version of a false alarm | Clue in every stem; regression test |
| 2 | SAT grammar: all three traps in an item shared one explanation (a tense error was "explained" as a nearest-noun error); the solution was generic boilerplate | Remediation told students the wrong thing | Per-misconception explanations from the library; rule-specific solution |
| 3 | Off-bank GMAT exponent questions attributed to "equations" (bug from v0.9's new template); work-rate questions not extractable | Benchmark attribution failures | Extractor rules; 0 attribution errors |
| 4 | OCR text from photos kept up to a day, purged only on the next preview | Retention beyond the 15-minute need (minors) | Deleted after 20 minutes and on startup; test |
| 5 | Highlighter yellow (reserved for mistakes) used on "Start a check"; photo check made the loudest action; hedging mock copy; "select all" shown on "select TWO" items | UX signals | Fixed |

## Problems found, not yet fixed (next brief)
1. **Reading items are literal fact look-ups** ("how many sessions?" → "six sessions"). Real
   SAT R&W and GRE reading test inference, central idea, purpose and evidence. The GRE set
   also reuses the SAT passages. Drilling these practises the wrong skill and inflates
   readiness.
2. **Most English items have no traps** (every coverage file: 0), so a wrong answer gives no
   diagnosis. Explanations are often reused across items.
3. **Banks are too thin for the mocks they power**: SAT R&W 76 items for a 54-question mock;
   GRE Verbal 39 for 27; GMAT Verbal and IELTS 12 each.
4. **The committed English content cannot be regenerated from code**: `build_seed_banks()`
   fails its own validator (a fifth GRE choice was patched into files afterwards).
5. **Off-bank abstention** stays above 15% for question shapes with no extractor (ratios,
   remainders, comparisons, medians, successive percentages, circles, composition). Safe, but
   it keeps the release gate red. Do not loosen the gate; add extractors.
6. Release gate also needs a large benchmark sample (~300 clean cases per area).

## Next brief for OpenAI (paste with the zip)
```
Continue from tag v0.10.0-rc1. Read docs/24_V010_REVIEW.md first. Same non-negotiable rules
as before (code decides; never trust the client; minors; no copied items; cite exam facts;
fail closed; one feature per commit; report changed / verified / assumed separately).

E1. Rebuild reading items around the skills real exams test: central idea, inference,
    purpose/structure, evidence (textual and quantitative), words in context, cross-text.
    Verification: the key must be entailed by a cited span; each distractor must carry a
    labelled flaw type (too broad, too narrow, contradicted, unsupported, wrong scope) that
    a reviewer can check. Separate GRE passages (denser, argument-driven) from SAT ones.
    Done when: no item answers by copying a phrase from the passage, and each distractor
    names its flaw.
E2. Every English item gets traps mapped to named misconceptions with specific explanations.
    Done when: content-audit reports 0 English items without traps.
E3. Grow banks to at least 3 full mocks per verbal format without repeats
    (SAT R&W >= 162, GRE Verbal >= 81), plus >= 60 each for GMAT Verbal and ACT English.
E4. Make English content reproducible: build_seed_banks() must regenerate the committed
    files exactly; add a test that compares them.
M1. Add off-bank extractors for: ratio splits, remainders, Quantitative Comparison, median,
    successive percent change, circle area, function composition. Done when off-bank
    abstention <= 15% in every area with 0 false alarms.
M2. Run the benchmark at >= 150 per template and report every area against the gate.
```
