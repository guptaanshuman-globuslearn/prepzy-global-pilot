# 37 · 360° review, product–market fit and roadmap (v0.14, 9 Nov 2026)

> Historical record (v0.14, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## 1. Vision (unchanged)
**Photograph your working → we prove the first wrong step (never calling a correct step wrong) →
you beat that exact mistake on fresh verified questions → spaced review → transfer → mastered.**
Exams: SAT, ACT, GRE, GMAT Focus, LSAT, IELTS, TOEFL. Channels: D2C app (web/PWA, then Play/App
Store) and a white-label Verified Step-Check API for coaching institutes.

## 2. Where v0.14 stands (evidence: tests 723 passing; docs/31–36; reports/v014)
| Dimension | State | Evidence |
|---|---|---|
| Maths checking accuracy | **Release gate 32/32 PASS** at 150/template: 0 wrong verdicts, 0 false alarms, ≥300 clean cases/area | reports/v014.md, docs/31 |
| Off-bank questions | 14 shape extractors incl. roots, QC, median, circles, functions, LSAT logic; fail closed | docs/27, docs/31 |
| Learning loop | Diagnosis → twins → review → transfer → mastery; reopen on recurrence | docs/25 |
| Exam fidelity | Formats verified from official pages (content/exam_specs.json); mocks corrected (option counts, GMAT Verbal & LSAT mocks, ACT/SAT weights, real pace) | docs/35 |
| English content | 429 items reviewed, 201 fixed; +62 longer items; every item trapped; reproducible builder | docs/28, docs/36 |
| LSAT | 400 truth-table-proven formal-logic LR items, 2×25 LR mock | docs/30 |
| App UX | Rebuilt design system, exam player (flag/navigator/break), every backend error mapped to a kind message, stimulus renderer, a11y, 360 px | docs/34 |
| Accounts & safety | Refresh/revocation, reset, Google/Apple SSO (flagged), guardian consent flow, export/erasure, retention purge, refunds/disputes | docs/29, docs/34 |
| Marketing & SEO/GEO | Home, trust page (live benchmark), 7 exam pages, legal drafts, JSON-LD, sitemap, llms.txt | docs/32, docs/33 |
| Robustness | Hostile sweep of every route (no 500s), end-to-end journey test | tests/test_robustness.py |

## 3. Product–market fit
**Who hurts most (beachhead):** quant-heavy test takers who self-study from books/official PDFs and
cannot tell *where* their working went wrong: GRE/GMAT aspirants (India is one of the largest
GRE/GMAT sender markets; MBA/MS applicants, 21–28, pay for prep) and SAT Math students (16–18,
parent pays). Pain: chatbots and photo-solvers give a full solution or a confident wrong verdict;
tutors are expensive and slow.
**Why Prepzy wins:** (1) *proven* first-wrong-step on handwritten working with published error
bounds — no competitor publishes this; (2) "beat this exact mistake" twins + mastery; (3) works on
questions from the student's own book (off-bank); (4) institute dashboard of class misconceptions.
**Where we do NOT yet fit:** IELTS/TOEFL (no listening, speaking, writing scoring), LSAT (no RC or
prose LR), verbal-only students, anyone wanting an official-score predictor.
**PMF hypothesis to test first:** GRE Quant + GMAT Quant + SAT Math, D2C India + US, ₹699/$14 per
30 days, plus 3–5 coaching-institute pilots on the white-label API. PMF signal: ≥40% "very
disappointed" (Sean Ellis), week-4 retention ≥25%, ≥3 checks/active student/week, institutes
renewing after a 30-day pilot.
**Positioning line:** "The only prep app that proves where your working went wrong — and makes sure
you never make that mistake again."

## 4. Gaps (ranked by impact on PMF)
### Accuracy
1. **Real handwriting is unmeasured.** All accuracy is on typed/synthetic working. #1 risk.
   Needs: 300–500 consented phone photos labelled by humans (harness ready, docs/22).
2. Reading/verbal keys rely on lexical heuristics + one AI review; need human editor sampling.
3. 55 AQuA keys disagree with our solver; 410 await human approval (content/qa).
### Exams / content (docs/35 §3 gap matrix)
4. GMAT Data Insights: 4 of 5 types missing (MSR, Table, Graphics, Two-Part) — needs chart/table UI.
5. GRE data-interpretation sets, SAT/ACT charts, ACT Science (0 items) — needs chart rendering.
6. LSAT Reading Comprehension and prose LR (assumption/strengthen/weaken/flaw) — largest LSAT share.
7. IELTS/TOEFL listening & speaking (audio), all essays (GRE AW, ACT, TOEFL, IELTS Writing).
8. Thin areas: SAT Advanced Math/Geometry, ACT Stats (1 item), ACT Reading (11), GRE multi-select (13).
9. Collapsed-option template items (365) excluded from mocks — fix the generators.
### Functionality / flow
10. Full SAT (R&W + break + Math, 400–1600 estimate) and full ACT composite mocks.
11. Passage sets must be served together (GMAT/LSAT RC); TOEFL multistage router.
12. Break-screen reload starts next section clock; SSO-only accounts need a password to erase.
13. Native apps: PWA done; Android TWA and iOS Capacitor wrappers not built (docs/34).
### UX / trust
14. Email verification at sign-up; sign-up reveals registered emails.
15. Guardian consent proves mailbox control, not parenthood — counsel review (DPDP s.9, COPPA).
16. Marketing at /home (app at /) — move marketing to apex domain, app to app.* subdomain.

## 5. Which engine does what (AI/vendor responsibility map)
Rule: **models read and explain; code decides.** No model output becomes a verdict or answer key
without code verification.
| Feature | Primary | Fallback | Model's role | Code's role |
|---|---|---|---|---|
| Handwriting → text (maths) | **Mathpix OCR** (handwritten math → LaTeX, line boxes, confidence) | Vision LLM (Claude/GPT) via engine/providers | transcribe only | confidence gating, student confirms lines, verifier proves steps |
| Printed question capture (off-bank) | Mathpix (PDF/photo) | Vision LLM | extract text/choices | offbank extractors recompute key or abstain |
| Step verification, keys, twins, DS, LSAT logic | — | — | none | sympy/verifier/truth tables (deterministic) |
| "Talk it through" tutor | LLM (Claude/GPT) | static solution | explain the proven error Socratically | solution_guard blocks replies that contradict key |
| Essay feedback (GRE AW, IELTS/TOEFL writing) | LLM with rubric | abstain | criterion feedback quoting the essay | calibration gate: no band shown until agreement with human-scored set is proven (prepzy_english/calibration) |
| Listening audio | TTS (multi-accent: e.g. Azure/ElevenLabs/OpenAI TTS) | — | render scripts | scripts + keys authored/validated as text first |
| Speaking | ASR (Whisper/Deepgram) + pronunciation API (e.g. Azure Pronunciation Assessment) | abstain | transcript, fluency features | indicative only; never an official band |
| Content drafting | LLM | human authors | draft original passages/items | validators, provenance gate, human review before `approved` |
| Charts for DI/data items | — | — | none | render from data tables (SVG) so keys are computable |
Data rules: no-retention vendor terms before any student photo/audio is sent; India region hosting;
guardian consent gates every model-calling route (tests/test_guardian_gates.py).

## 6. Roadmap
**Next 2 weeks (ship pilot):** Mathpix integration behind provider interface; real-photo benchmark
(300 photos); fix collapsed-option generators; email verification; deploy (India region) at
app.prepzy.ai + marketing at apex; Play Store via TWA; 3 institute pilots; analytics (activation,
checks/week, mastery events).
**Weeks 3–8:** chart renderer + GMAT DI four types + GRE DI sets + SAT/ACT charts; full SAT/ACT
mocks; LSAT RC + prose LR (human-authored); GRE AW essay workspace with calibrated feedback;
iOS app (Capacitor + Sign in with Apple).
**Months 3–4:** IELTS/TOEFL listening (TTS) and speaking (ASR); IELTS/TOEFL writing feedback after
calibration; institute dashboard GA.

## 7. Work suited to a web-only LLM (no code execution)
See HANDOFF_V013.md §"Tasks suited to a web-only assistant" and content/INGESTION_SPEC.md (exact
schema + examples). Highest value now: (a) human-style review of content/qa/aqua_verdicts_v014.jsonl
mismatches; (b) LSAT RC passages and prose LR items; (c) GMAT DI item drafts with data tables;
(d) IELTS/TOEFL listening scripts and reading sets; (e) counsel-ready edits of web/legal drafts;
(f) App/Play Store listing polish from docs/33. Every item it writes must follow INGESTION_SPEC and
pass `scripts/validate_ingest.py` before use.
