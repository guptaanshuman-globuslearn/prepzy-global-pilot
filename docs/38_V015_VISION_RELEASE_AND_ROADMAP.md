# 38 · Vision, v0.15 release and roadmap (9 Nov 2026)

> Historical record (v0.15, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## 1. Vision (v0.15 wording)

**Become the world's most trusted exam-preparation platform: one intelligent place where students
from every country, school system and exam pathway prepare for the tests that open their futures.**

1. **One ecosystem for every major exam.** SAT, ACT, GRE, GMAT, LSAT, IELTS and TOEFL today, built
   so the next academic and professional assessments plug in as cartridges, not rewrites.
2. **A platform that understands how each student thinks.** Not a question bank, video course or
   generic chatbot: a model of how this student reasons, where their working breaks, and which
   misconception caused it.
3. **Every session has a purpose.** Find the gap, name the misconception, prove the error, and turn
   the weakness into a measured strength.
4. **A journey that adapts.** The plan follows the student's target score, test date, weekly time,
   pace and progress, and is recomputed from fresh evidence every time they open it.
5. **The full exam, practised properly.** The broadest exam-shaped practice, step-by-step feedback,
   full-length simulations in the real format, and mastery that lasts (spaced review, transfer).
6. **Expert-quality preparation for everyone.** Affordable, available around the clock, on any
   phone, and independent of geography, background or access to coaching.
7. **A new standard of trust in AI education.** Code decides every verdict and answer key; every
   estimate carries its range; every rate carries its confidence bound; when we are unsure we say
   "take another look" instead of guessing.
8. **An intelligence layer that learns from every interaction.** Every answer, mistake and fix
   sharpens the model of the student, across every exam they take, and of every question.
9. **The platform students turn to instinctively.** Not just to practise for an exam, but to build
   the knowledge, confidence and mastery to excel in it.

**Operating principles (unchanged, now enforced in more places):** models read, explain and
converse; code decides verdicts, keys and scores. Fail closed. Publish error rates with bounds.
Original content only. Minors protected by default (consent gates every model call).

## 2. What v0.15 adds (evidence: tests, `reports/v015.*`, this doc)

| Vision point | v0.15 delivery | Where |
|---|---|---|
| 1 Every exam | GMAT Data Insights now has **all five types** (TA, GI, TPA, MSR + DS). New **ACT Science** cartridge (88 items, 16 passages). **LSAT Reading Comprehension** (4 passages incl. a comparative pair) and **prose Logical Reasoning** (assumption, strengthen, weaken, flaw, main conclusion). **GRE data-interpretation sets**. +36 ACT English, +27 ACT Reading (three 9-question passages). **Writing workspace** for GRE, ACT, LSAT, IELTS and TOEFL tasks. | `data_insights.py`, `act_science.py`, `lsat_v15.py`, `act_*_v15.py`, `writing.py` |
| 2, 8 Understands the student | **Cross-exam skill graph**: 33 concepts with prerequisite edges, every SAT/ACT/GRE/GMAT/LSAT skill mapped. Evidence in one exam informs another at half weight, labelled as borrowed. | `intelligence.py` (`SkillGraph`, `ConceptModel`), `/v1/skill-graph`, `/v1/intelligence/concepts` |
| 3, 4 Purposeful, adaptive journey | **Goals** (exam, target, test date, weekly hours) and a **study planner**: diagnose → build → simulate → taper weeks, minute splits, full-mock weeks, foundation-first, three daily actions; recomputed from evidence on every request. | `StudyPlanner`, `/v1/goals`, `/v1/study-plan`, app **My plan** |
| 5 Full exam practice | **Full-length simulations**: SAT (R&W + 10-min break + Math, 400–1600), ACT (English, Math, break, Reading, optional Science; composite = mean of E/M/R), GRE (V+Q, 260–340), GMAT (Q, V, optional break, DI; 205–805), LSAT (LR, RC, intermission, LR; 120–180). Passage and data sets served whole, including in one-at-a-time GMAT sections, which now content-balance across question types. | `mocks.py` (`FULL_EXAMS`), `/v1/mocks/full` |
| 5 Charts | **Charts drawn from data**: deterministic SVG (bar, line, scatter) shipped as images with alt text and the data table; keys read the same numbers. | `charts.py` |
| 6 Always there | **Ask Prepzy live chat** on every screen except timed exams: streamed, formatted replies; Gemini-style mic (live transcript, send on pause, conversation mode); interrupt by tapping, typing or talking and it stops and waits. Keyless deterministic guide when AI is off. | `assistant.py`, `/v1/assistant/*`, app widget |
| 7 Trust | **Progress** with Wilson intervals, an "improved" claim only when Newcombe's interval excludes zero, mistake recurrence with its bound; pace labels documented as heuristics. Practice estimates always shown with ranges. | `Progress`, `/v1/progress`, app **Progress** |
| Launch | **Enumeration-proof sign-up with email verification** (default in production); **server-held breaks** (reloading a break screen no longer starts the next clock); **Mathpix reader** (primary handwriting reader when configured); **365 collapsed-option items fixed** (every item now has the real exam's option count). | `verification.py`, `mocks.py`, `plugins.py`, `templates.py` |

## 3. Which engine does what (update to docs/37 §5)

| Feature | Primary | Fallback | Model role | Code role |
|---|---|---|---|---|
| Handwriting → text | **Mathpix** (`PREPZY_MATHPIX_APP_ID/KEY`) | vision LLM | transcribe | LaTeX → checkable form by our converter; confidence gating; student confirms; verifier proves |
| Ask Prepzy chat | LLM `complete_text` | deterministic guide | converse, explain | consent gate, daily allowance (free 15 / paid 150), no help in timed exams, safe Markdown, 30-day retention |
| DI / science / GRE DI keys | — | — | none | computed from stored data; ambiguity margins enforced |
| Essays | — | — | none yet | checklist only; bands stay off until calibrated |

## 4. Honest gaps (ranked)

1. **Real handwriting is still unmeasured** (synthetic benchmark only). Run the photo benchmark on 300–500 consented photos, now with Mathpix as reader.
2. **Score estimates are uncalibrated**: item difficulties are priors plus Prepzy practice data; full-test totals are not mapped to official score reports. Collect paired official scores (opt-in).
3. **Content depth**: LSAT prose LR (10) and RC (4 passages) and GRE DI (12 sets) are thin for repeated full tests; a second full LSAT draws repeats. Human-written items with the ingestion spec next.
4. **Listening and speaking** (IELTS, TOEFL) still need audio (TTS scripts) and ASR; essay scoring still needs calibration sets.
5. **Pace labels** in the planner are heuristics until outcome data exist.
6. **Voice** depends on the browser's speech recognition (Chrome, Edge, Safari); Firefox users type. Barge-in uses an echo filter, not acoustic echo cancellation; headphones work best.
7. Section order is fixed in the GMAT simulation (real test lets the student choose).

## 5. Roadmap

**Next 2 weeks:** deploy (India region), Mathpix photo benchmark, email in production (SMTP),
AI chat with a pinned model and token budget, analytics on plan adherence and recurrence.
**Weeks 3–8:** second LSAT RC/LR batch and GRE DI sets (human-written, `content/INGESTION_SPEC.md`),
GMAT section-order choice, paired-passage ACT Reading, opt-in official-score collection to
calibrate estimates, iOS/Android wrappers.
**Months 3–4:** IELTS/TOEFL listening (TTS) and speaking (ASR), calibrated essay feedback,
institute dashboard on the cross-exam concept model.

## 6. How to verify

```bash
PYTHONPATH=src python -m pytest -q                                   # full suite
PYTHONPATH=src python -m prepzy_check.tools build-v15                # rebuild v15 content (deterministic)
PYTHONPATH=src python scripts/build_english_banks.py                 # English banks incl. ACT v15
PYTHONPATH=src python -m prepzy_check.tools benchmark --per-template 150 --out reports/v015
PYTHONPATH=src python -m prepzy_check.tools content-audit
```
