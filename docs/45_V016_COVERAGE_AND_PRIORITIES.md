# 45 · v0.16 question-type coverage and next priorities (10 Nov 2026)

> Historical record (v0.16, 10 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## 1. Question types by exam (✓ banked with code- or evidence-checked keys · ◐ thin · ✗ missing)

| Exam | Section | Question types | Status | Items |
|---|---|---|---|---|
| SAT | Math | MC and student-produced response across Algebra, Advanced Math, PSDA, Geometry/Trig | ✓ (Advanced Math 120 → 470 in v0.16) | 2,309 |
| SAT | Reading and Writing | all 10 task types (central ideas, inference, textual and quantitative evidence, words in context, structure/purpose, cross-text, transitions, rhetorical synthesis, boundaries/agreement/tense/modifiers/punctuation) | ✓; ◐ charts in quantitative evidence are tables only | 204 |
| ACT | English | production, knowledge of language, conventions | ✓ | 85 |
| ACT | Math | Algebra, Functions, Geometry, Statistics and Probability, Number and Quantity, Integrating Essential Skills | ✓ (N&Q, probability, mean/median and area/volume added in v0.16); ◐ geometry beyond triangles, area and volume | 902 |
| ACT | Reading | key ideas, craft, integration; 9-question passages | ✓; ✗ paired passages | 38 |
| ACT | Science | data representation, research summaries, conflicting viewpoints | ✓ | 165 |
| ACT | Writing | perspectives essay | ✓ workspace (checklist; no score) | — |
| GRE | Quant | QC, MC one, MC multi, numeric entry, data-interpretation sets | ✓ | 1,714 |
| GRE | Verbal | TC 1/2/3-blank, SE, RC single, RC multiple-select, select-in-passage | ✓ (81 → 171 in v0.16) | 171 |
| GRE | Analytical Writing | Issue | ✓ workspace | — |
| GMAT | Quant | Problem Solving (arithmetic, algebra) | ✓ | 757 |
| GMAT | Verbal | RC; CR (assumption, strengthen, weaken, evaluate, flaw, method, paradox, bracketed role) | ✓ (80 → 125) | 125 |
| GMAT | Data Insights | DS, Table Analysis, Graphics Interpretation, Two-Part Analysis, Multi-Source Reasoning | ✓ | 338 |
| LSAT | Logical Reasoning | conditional/formal logic plus 13 prose families (assumption, sufficient assumption, strengthen, weaken, flaw, parallel flaw, method, role, principle, inference, strongly supported, paradox, main point) | ✓; ◐ parallel reasoning (non-flaw) and evaluate | 491 |
| LSAT | Reading Comprehension | single and comparative passages, all question families | ✓ (12 passages, 3 pairs) | 81 |
| LSAT | Argumentative Writing | — | ✓ workspace | — |
| IELTS | Listening | form/note/table/flow-chart/sentence completion, MC, matching, map labelling, short answer | ✓ (browser speech, play-once) | 80 |
| IELTS | Reading (Academic) | TFNG, YNNG, headings, information, features, sentence endings, completion types, diagram labels, short answer, MC | ✓; ✗ General Training reading | 92 |
| IELTS | Writing | Task 1 (chart), Task 2 | ✓ workspace (no band) | — |
| IELTS | Speaking | Parts 1–3 | ✗ (TOEFL-style on-device practice exists; IELTS cue cards not yet) | — |
| TOEFL iBT 2026 | Reading | Complete the Words, Read in Daily Life, Academic Passage; multistage | ✓ | 59 |
| TOEFL iBT 2026 | Listening | Choose a Response, Conversation, Announcement, Academic Talk; multistage | ✓ | 79 |
| TOEFL iBT 2026 | Writing | Build a Sentence, Write an Email, Academic Discussion | ✓ (email/discussion in workspace) | 42 |
| TOEFL iBT 2026 | Speaking | Listen and Repeat, Take an Interview | ✓ on-device practice (no score) | — |

## 2. Product-market-fit priorities (in order)

1. **Launch the beachhead and measure.** Deploy (docs/42), SMTP, payments in sandbox → live, analytics for activation (baseline done), weekly checks, plan adherence, week-4 retention and paid conversion. The PMF test in docs/37 §3 needs real students: run 3 institute pilots and a 200-student GRE/GMAT/SAT Math cohort.
2. **Real handwriting accuracy.** Consented photo collection, Mathpix reader, publish bounds on the trust page. This is the differentiator; it is still unmeasured.
3. **"Ask Prepzy about this question"** grounded on the code-verified solution after answering, which will be the most-used AI moment.
4. **Score calibration.** Opt-in official-score reports to calibrate practice estimates per exam.
5. **Remaining content gaps:** ACT paired Reading passages, IELTS General Training reading and IELTS Speaking cue cards, more SAT R&W (charts), ACT geometry breadth, LSAT parallel reasoning. Human review sample of all helper-written items.
6. **Delight layer** (NEXT_SESSION_PROMPT §F): milestone moments, progress rings, exam-timer states, honest loading copy.
7. **Counsel review** of docs/44 gaps before onboarding minors at scale.

## 3. The three things that decide whether Prepzy becomes a global competitor

| Pillar | What exists (v0.16) | Biggest next step |
|---|---|---|
| **1. Trust in questions, answers and explanations** | Keys computed by code (templates, DS solver, truth tables, chart-backed DI/science); reading items cite exact passage evidence; every wrong option is a named, explained mistake; content audit 0 errors; release gate 36/36 with published bounds; trust page. | Human editor sample of all helper-written verbal/LSAT/IELTS/TOEFL items with an error-report button on every question ("report a problem" → triage queue → item pulled until fixed); real-photo accuracy for handwriting. |
| **2. Simulations that genuinely resemble the exams** | Verified section counts/timing for every exam (content/exam_specs.json), routed modules (SAT, GRE), question-adaptive GMAT with 3 edits and section-order choice, LSAT intermission, ACT optional Science, IELTS play-once listening, TOEFL multistage router, sets served whole, server-held breaks. | Calibrate difficulty and score estimates against official score reports (opt-in); add the remaining formats (ACT paired passages, IELTS Speaking/General Training) and on-screen tools parity (Desmos-style graphing for SAT). |
| **3. Remembering, understanding and improving each student's weaknesses** (the differentiator) | Misconception library on every wrong option; mistake state machine (detected → twins → spaced review → transfer → mastered, reopens on recurrence); cross-exam concept graph with borrowed evidence; study plan recomputed from evidence; progress with confidence intervals and recurrence rate. | **A student "learning memory" view**: one timeline per misconception (first seen, every recurrence, fixes, current state) shared across exams, a weekly "what you no longer get wrong" report, time-of-day/pace/fatigue patterns from mock data, and the assistant grounded on that memory ("You used to flip the base in percent change; last 9 tries correct"). Then measure it: recurrence rate after mastery is the north-star metric to publish. |
