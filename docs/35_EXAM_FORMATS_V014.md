# 35 — Exam formats verified (v0.14 exams track)

> Historical record (v0.14, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Goal: practice simulations that behave like the real exams. Every fact below was checked against an
official page on **2026-11-09**; the machine-readable version, with the source URLs and a confidence
level for each entry, is `content/exam_specs.json`. "TBV" means to be verified: it was not stated on an
official page that could be read. Prepzy mocks are labelled practice simulations and never report an
official score.

## 1. Current real formats

| Exam / section | Stages: questions / minutes | Adaptive | Answer formats (options) | Calculator / tools | Unscored | Scale |
|---|---|---|---|---|---|---|
| SAT Reading & Writing | 2 modules × 27 q / 32 min | module 2 harder or easier | single MC (4) | none; mark for review | 2 pretest per module | 200–800 |
| SAT Math | 2 modules × 22 q / 35 min | module | MC (4); student-produced response | built-in Desmos (graphing and scientific) + own calculator; reference sheet | 2 pretest per module | 200–800; total 400–1600 |
| SAT whole test | 98 q, 134 min; 10-min break between sections | | | | | |
| ACT English (enhanced) | 50 q (40 scored) / 35 min | none | MC (4) | none | 10 field-test | 1–36 |
| ACT Math (enhanced) | 45 q (41 scored) / 50 min | none | MC (**4**, down from 5) | own calculator; Desmos built in online; no CAS | 4 field-test | 1–36 |
| ACT Reading | 36 q (27 scored) / 40 min | none | MC (4) | none | 9 field-test | 1–36 |
| ACT Science (**optional**) | 40 q (34 scored) / 40 min | none | MC (4; medium confidence) | none | 6 field-test | 1–36, not in Composite; adds STEM |
| ACT Writing (optional) | 1 essay / 40 min | | essay | | | 2–12 |
| ACT Composite | English + Math + Reading only (from Sept 2025); 125 min (165 with Science); 10–15 min break after Math | | | | | 1–36 |
| GRE Analytical Writing | 1 Issue task / 30 min, always first | | essay | | | 0–6 (0.5 steps) |
| GRE Verbal | 12 q / 18 min, then 15 q / 23 min | section level | RC select one (5), select one or more (3, 1–3 right), select in passage; TC 1 blank (5) or 2–3 blanks (3 per blank); SE 6 pick 2; no partial credit | mark and review, free navigation | possible unidentified unscored section, or identified research section at the end | 130–170 |
| GRE Quant | 12 q / 21 min, then 15 q / 26 min | section level | QC (4), MC one (5), MC one or more, numeric entry; data-interpretation sets | basic on-screen calculator | as above | 130–170; whole test about 1 h 58 min |
| GMAT Quant | 21 q / 45 min | question level | Problem Solving (5; medium) | **no calculator**; bookmark; review & edit up to 3 changes | — | 60–90 |
| GMAT Verbal | 23 q / 45 min | question level | RC + CR (5); no Sentence Correction | bookmark; review & edit (3) | — | 60–90 |
| GMAT Data Insights | 20 q / 45 min | question level | DS (5), Multi-Source Reasoning, Table Analysis (yes/no statements), Graphics Interpretation (drop-downs), Two-Part Analysis (2 columns) | on-screen calculator; bookmark; review & edit (3) | — | 60–90; total 205–805 (ends in 5), 2 h 15 min, one optional 10-min break, any section order |
| LSAT (Aug 2024 – Jun 2027) | 2 LR + 1 RC scored + 1 unscored LR/RC, each 35 min; 10-min break after section 2 | none | MC (5); LR about 24–26 q (2026 disclosed form: 26, 25), RC 4 sets of 5–8 q (disclosed: 27) | — | 1 variable section | 120–180, number right, no penalty |
| LSAT Argumentative Writing | 15 min prewriting + 35 min essay, unscored, required for score release | | | | | |
| LSAT from **August 2027** | RC first (52 min, 40 q, 27 scored), then 2 × LR (45 min, 32 q, 25 scored); unscored items embedded; two 10-min breaks | | | | | |
| TOEFL iBT Reading (from 21 Jan 2026) | 50 items, about 30 min; router + lower/upper module | multistage | Complete the Words (30, type letters), Read in Daily Life (5–15, MC 4), Read an Academic Passage (5–15, MC 4) | | unscored items included | 1–6 (0.5) |
| TOEFL iBT Listening | 47 items, about 29 min; router + module | multistage | Choose a Response (15–19), Conversation (10), Announcement (6–10), Academic Talk (8–16); all MC 4; played once | | included | 1–6 |
| TOEFL iBT Writing | 12 items / 23 min | linear | Build a Sentence (10), Write an Email (7 min), Academic Discussion (10 min) | | | 1–6 |
| TOEFL iBT Speaking | 11 items / 8 min | linear | Listen and Repeat (7), Take an Interview (4 × 45 s) | | | 1–6; overall = mean rounded to 0.5; 0–120 comparable shown for two years |
| IELTS Listening | 4 parts, 40 q, about 30 min (+10 min transfer on paper) | none | MC, matching, plan/map/diagram labels, form/note/table/flow-chart completion, sentence completion, short answer; heard once | | | band 1–9 (0.5) |
| IELTS Reading Academic / General Training | 3 sections, 40 q, 60 min; 2,150–2,750 words | none | 11 task types (MC, TFNG, YNNG, 4 matching types, sentence/summary/diagram completion, short answer) | | | 1–9 |
| IELTS Writing | 2 tasks / 60 min: Task 1 ≥150 words (Academic: visual; GT: letter), Task 2 ≥250 words, counts double | | essay | | | 1–9 |
| IELTS Speaking | 11–14 min, 3 parts, face to face, recorded | | speech | | | 1–9 |
| IELTS delivery | One Skill Retake: computer-delivered original only, once, within 60 days. From mid-2026 paper is withdrawn (all on computer, optional handwritten Writing in some markets) | | | | | |

Changes confirmed: the enhanced ACT is shorter (131 items with no Science), Science is optional and out of
the Composite, and Math has 4 options. The GRE has been the shorter test since 22 September 2023 (Issue task
only, 12+15 questions per measure). The GMAT has three 45-minute sections with review & edit (3 changes).
The LSAT has had no logic games since August 2024, and a further restructure follows in August 2027. The
TOEFL redesign of January 2026 brought multistage adaptive Reading and Listening, new task types and a 1–6
band scale. IELTS is moving to computer-only delivery.

Not stated on the pages read (TBV): SAT score increment and Bluebook annotate/eliminator tools; the share of
SAT student-produced responses; the number of options in GMAT PS/DS (taken from official samples, so medium
confidence); LSAT highlight/flag tools; IELTS computer listening check time; and the TOEFL module timings.
The 2026 blueprint and the test overview give different module minutes, so the TOEFL timer is not fixed yet.

## 2. What changed in the product (backend)

| Area | Before | Now |
|---|---|---|
| Answer options in mocks/custom tests | Any item, including template items whose distractors collapsed to 2–3 options (27 ACT Math, 229 GMAT Quant, 85 GRE Quant MC-one with 3–4 options, 24 SAT Math) | `mocks.CHOICES` + `exam_shaped()`: a mock or custom test serves only items with the real option count. Practice still serves them (content fix needed, see open items) |
| Sections that exist | No GMAT Verbal or LSAT simulation | `gmat_verbal` (23 q, 45 min, in order with bookmarks, then review with up to 3 changes, no calculator); `lsat` (2 × 25 LR, 35 min, free navigation, no calculator) |
| Partial-coverage honesty | Formats endpoint listed sections only | `/v1/mocks/formats` adds a `coverage` field per section, e.g. "Data Sufficiency items only…", "Two Logical Reasoning sections only…" |
| ACT Math blueprint | Integrating Essential Skills 42% (legacy-like) | Enhanced shares: IES 20%, Algebra/Functions/Geometry 18.5%, Statistics 13.5%. These are renormalised because there is no Number & Quantity area yet |
| SAT R&W blueprint | Equal shares | Official ≈26/28/20/26% by domain (50 scored) |
| Test pace | Verbal/LSAT cartridges used a generic 90 s | Real section pace: SAT R&W 71 s, GRE Verbal 90 s, GMAT Verbal 117 s, ACT English 42 s, LSAT 84 s |
| Scaled scores | — (unchanged) | Estimates are shown only for SAT Math, ACT Math, GRE Quant, GMAT Quant and GMAT DI, on the verified scales (200–800, 1–36, 130–170, 60–90). There is no estimate for verbal, LSAT or partial mocks |

Already correct and left unchanged: SAT module counts and times, module routing, calculator and reference;
ACT Math 45/50 linear; GRE 12/21 + 15/26 and 12/18 + 15/23 with section routing; GMAT 21 or 20 questions in
45 minutes, in order with 3 edits; GMAT Quant has no calculator and DI has one.

`web/app.html` has no hard-coded format data: it renders `/v1/mocks/formats`. These UI changes are needed
(owner: UI track):
1. Show the new `coverage` string under each format.
2. The results header for a mock without a scale says "Custom test results". It should say "Practice
   simulation results".
3. Bookmark wording for GMAT: "mark" → "bookmark".
4. SAT/ACT: label the calculator as a graphing calculator and add an answer eliminator.
5. A 10-minute break screen (SAT between sections, LSAT after section 2), once full multi-section mocks exist.
6. GMAT: skip review when the section times out (the backend already submits on timeout).

## 3. Gap matrix (real exam × section × task type vs product)

Columns: **Real** = on the current exam; **Items** = banked items (exam-shaped count in brackets when it
differs); **Grade** = auto-scored by code (`practice.grade`); **Mock** = in a timed simulation. Needs list
the feature work required.

| Exam | Section | Task type | Real | Items | Grade | Mock | Gap / needs |
|---|---|---|---|---|---|---|---|
| SAT | Math | MC (4) + SPR, 4 domains | yes | 1,949 (1,925) | yes; photo checker | yes | Advanced Math (113) and Geometry/Trig (103) thin vs 35/15% blueprint; nonlinear functions, equivalent expressions and lines/angles have 1 item each |
| SAT | R&W | 4 domains, 10 skill types | yes | 162 | yes | yes (no scale) | Quantitative evidence uses tables only; needs **chart rendering**; passages shorter than official |
| SAT | — | Full 2-section test with break | yes | — | — | no | Combined R&W + Math mock with 10-min break and 400–1600 estimate |
| ACT | English | 7 skill families | yes | 49 | yes | no | Need ≥50 per form (≥150 for 3 forms) on passage-based layout |
| ACT | Math | 4 options | yes | 549 (522) | yes; photo checker | yes | Statistics and Probability: 1 item (real 12–15%); no Number & Quantity; 27 collapsed-option items |
| ACT | Reading | 3 categories, paired passages | yes | 11 | yes | no | Need 36 per form, long and paired passages |
| ACT | Science (optional) | data representation, investigations, arguments | yes | 0 | — | no | New cartridge; needs **chart/table rendering** |
| ACT | Writing (optional) | 3-perspective essay | yes | 1 prompt | no | no | Essay workspace + **calibrated LLM rubric scoring (2–12, 4 domains)** |
| GRE | AW | Analyze an Issue | yes | 1 prompt | no | no | Essay timer + **calibrated LLM scoring 0–6** |
| GRE | Verbal | RC one/multi/select-in-passage | yes | 30 (1 select-in-passage, 1 multi) | yes | yes | Longer passages, more multi-select and select-in-passage |
| GRE | Verbal | TC 1–3 blanks | yes | 29 (5 multi-blank) | yes | yes | More 2–3 blank items |
| GRE | Verbal | SE 6 pick 2 | yes | 22 | yes | yes | Lexical validation is curated only |
| GRE | Quant | QC (4) | yes | 154 | yes | yes | — |
| GRE | Quant | MC one (5) | yes | 345 (260) | yes | yes | 85 items with 3–4 options |
| GRE | Quant | MC one or more | yes | 13 | yes | yes | Too few: a mock uses 3 per test, so repeats start after about 4 mocks |
| GRE | Quant | Numeric entry | yes | 1,065 | yes | yes | — |
| GRE | Quant | Data-interpretation sets (shared graph) | yes | 0 | — | no | **Chart rendering** + shared-stimulus sets |
| GMAT | Quant | Problem Solving (5) | yes | 750 (521) | yes; photo checker | yes | 229 collapsed-option items; statistics 1, word problems 20 |
| GMAT | Verbal | RC (5) | yes | 25 | yes | yes (new) | Passage sets should be served together; longer passages |
| GMAT | Verbal | CR (5) | yes | 35 | yes | yes (new) | Separate stimulus/stem; entailment check |
| GMAT | DI | Data Sufficiency (5) | yes | 203 (all algebra) | yes (ds.py) | yes | Add arithmetic/word DS |
| GMAT | DI | Multi-Source Reasoning | yes | 0 | — | — | Tabbed sources UI + new formats |
| GMAT | DI | Table Analysis | yes | 0 | — | — | Sortable table UI + yes/no statement format |
| GMAT | DI | Graphics Interpretation | yes | 0 | — | — | **Chart rendering** + drop-down format |
| GMAT | DI | Two-Part Analysis | yes | 0 | — | — | Two-column response format |
| LSAT | LR | formal logic (conditional, necessary/sufficient, fallacy) | yes (subset) | 400 | yes (truth table) | yes (new, 2 × 25) | — |
| LSAT | LR | assumption, strengthen, weaken, flaw, principle, inference in prose | yes | 0 | — | — | Human-written, reviewed items (largest LR share) |
| LSAT | RC | 4 sets incl. comparative reading | yes | 0 | — | — | New content + passage-set player |
| LSAT | Argumentative Writing | 15 + 35 min | yes (unscored) | 0 | — | — | Timed workspace only (no score needed) |
| TOEFL | Reading | Complete the Words | yes | 16 | yes | no | Need 30 per form |
| TOEFL | Reading | Daily Life / Academic Passage (MC 4) | yes | 3 + 3 | yes | no | Need 5–15 each; multistage adaptive player (router + module) |
| TOEFL | Listening | 4 task types | yes | 4 scripts, audio pending | — | — | **TTS audio pipeline**, play-once player, transcripts kept for validation |
| TOEFL | Writing | Build a Sentence | yes | 32 | yes | no | — |
| TOEFL | Writing | Email, Academic Discussion | yes | 1 + 1 prompts | no | no | **Calibrated LLM scoring 0–5** |
| TOEFL | Speaking | Listen and Repeat, Interview | yes | 1 + 1 prompts | no | no | **Recording + ASR + pronunciation scoring**; TTS prompts |
| IELTS | Listening | 6 task families | yes | 3 scripts, audio pending | — | — | **TTS (several accents)**, play-once, map/diagram images |
| IELTS | Reading | 11 task types, Academic vs GT | yes | 12 (1 per type) | yes | no | Need 40 per form; GT section-1/2 everyday/workplace texts; diagrams |
| IELTS | Writing | Academic T1 (visual), GT T1 (letter), T2 | yes | 4 prompts | no | no | **Chart rendering** for T1; **calibrated LLM band scoring** (4 criteria) |
| IELTS | Speaking | Parts 1–3 | yes | 3 prompts | no | no | **Recording, ASR, examiner-style turn taking**, prep timer for Part 2 |

Headline: objective, text-only task types are covered and auto-graded for SAT, GRE, GMAT Quant/Verbal and
DS, and LSAT formal-logic LR. Every audio, speech, essay and chart-based task type is missing: TOEFL and
IELTS Listening and Speaking, all essays, GMAT DI (4 of 5 types), GRE data interpretation, ACT Science and
SAT graphs. Those need four platform features (TTS audio, speech capture with ASR, calibrated LLM rubric
scoring, chart rendering), not just more items. Bank depth is the second gap: ACT English/Reading, LSAT
RC/informal LR, TOEFL and IELTS Reading are below one full form.

## 4. Verified

```
$ PYTHONPATH=src python -m pytest -q tests/test_exam_specs.py
........................................ 40 passed
$ PYTHONPATH=src python -m pytest -q
500 passed in 142.82s
```
(The 3 offbank_shape tests listed as known-failing in RULES.md passed at this base.)

## 5. Assumed or open

- **Content track:** fix the template distractor generation that leaves 2–3 options (act_math fog, gmat_quant
  pctchg/lin, sat_math prob, gre_quant MC-one). Those items are excluded from mocks, but practice still
  shows them.
- The LSAT mock uses 25 questions per LR section (the official range is about 24–26, from disclosed forms).
  Revisit before August 2027, when LR becomes 32 questions in 45 minutes and RC comes first.
- TOEFL module timings conflict between the blueprint and the overview PDF (TBV). No TOEFL/IELTS mock was
  added: the banks cannot fill one form.
- Unscored pretest/field-test items are not simulated. Every mock item counts, and the coverage note says so.
- The GMAT Verbal mock is question-adaptive item by item, so RC passages may not be served as contiguous sets.
- Secondary sources were not needed: every fact cites an official page.
