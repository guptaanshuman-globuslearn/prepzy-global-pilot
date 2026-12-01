# 19 · P1 English/verbal banks and P1b mistake tutor

> Historical record (v0.9.2 candidate, 8 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

**Implementation state:** six original English/verbal objective cartridges load in the student app and their seeded keys grade deterministically. An optional retrieval-free “Talk it through” tutor is connected to wrong SAT/ACT/GRE/GMAT attempts. This is a development candidate, not complete exam coverage and not an official score engine.

## 1. Current inventory (8 November 2026)

| Cartridge | Objective items | Seeded task types / domains | Honest current status |
|---|---:|---|---|
| `sat_rw` | 76 | Information and Ideas; starter items for Craft and Structure, Expression of Ideas and Standard English Conventions | Partial bank; several domains/tasks have only 1–3 items |
| `act_english` | 24 | English: topic development, organisation/cohesion, precision/concision, style/tone, sentence formation, punctuation, usage; 3 Reading reporting categories | Partial; only 3 Reading items; no optional Writing task |
| `gre_verbal` | 39 | RC one-answer, multiple-select, select-in-passage; TC one-, two- and three-blank; Sentence Equivalence | Partial; no Analyze an Issue essay bank |
| `gmat_verbal` | 12 | RC main idea/detail/inference/application/structure/style; CR assumption/evaluate/flaw/method/paradox/strengthen/weaken | Partial; one starter item per subtype, not a full section bank |
| `ielts_english` | 12 | One objective starter item for each of 12 Reading task families | Reading-only starter set; no Academic/General split, audio, writing or speaking banks |
| `toefl_english` | 54 | Complete the Words (16), Build a Sentence (32), Read in Daily Life (3), Read an Academic Passage (3) | Reading and sentence-building only; no Listening, Email, Academic Discussion or Speaking banks |
| **Total** | **217** | **6 exam families** | **Not enough for full-length mocks or reliable score estimates** |

The machine-readable source of truth for this inventory and required task families is `content/english_blueprint.json`. It records required exam formats and known gaps; it is a coverage ledger, not a completeness claim. The counts above are current seed-bank counts, not unique question counts across every possible future generated batch.

## 2. Exam facts and content scope

Exam facts below are based on the test owners' current published specifications. Any Prepzy approximation is labelled assumed. Do not copy official items or imply official endorsement.

### SAT Reading and Writing

College Board identifies four content domains: Information and Ideas, Craft and Structure, Expression of Ideas, and Standard English Conventions. The digital section uses short passages or passage pairs, each followed by one multiple-choice question; the two modules contain all four domains. Questions may integrate informational graphics.

- College Board, [Reading and Writing section](https://satsuite.collegeboard.org/sat/whats-on-the-test/reading-writing)
- College Board, [Assessment Framework for the Digital SAT Suite](https://satsuite.collegeboard.org/media/pdf/assessment-framework-for-digital-sat-suite.pdf)

Prepzy has 76 seed items, but some major task families have one or two items. Chart/table interpretation, multi-text reasoning, rhetorical synthesis and balanced domain weighting need much larger banks. Our 27-question modules are a timing/flow approximation and do not reproduce the official adaptive algorithm, pretest mix or scaled scoring.

### ACT English, Reading and optional Writing

The enhanced ACT publishes three English reporting categories: Production of Writing, Knowledge of Language, and Conventions of Standard English. Reading reports Key Ideas and Details, Craft and Structure, and Integration of Knowledge and Ideas. ACT Writing is a separate optional essay task with three perspectives; it is not part of the English multiple-choice section.

- ACT, [Description of English Test](https://www.act.org/content/act/en/products-and-services/the-act/test-preparation/description-of-english-test.html)
- ACT, [Understanding ACT Scores and reporting categories](https://www.act.org/content/act/en/products-and-services/the-act/scores/understanding-your-scores.html)
- ACT, [Exam sections and optional Writing](https://www.act.org/content/act/en/products-and-services/the-act/test-preparation/act-exam-sections-and-structure.html)
- ACT, [Description of Reading Test](https://www.act.org/content/act/en/products-and-services/the-act/test-preparation/description-of-reading-test.html)

Prepzy has 24 seed items. This is too small for a realistic English section and is especially thin in Reading. Paired-passage reading and the optional essay prompt/rubric are not implemented.

### GRE Verbal and Analytical Writing

The current shorter GRE has two Verbal sections (12 questions/18 minutes and 15 questions/23 minutes) and one 30-minute Analyze an Issue writing task. Verbal task types include Reading Comprehension (single-answer, multiple-answer, and select-in-passage), Text Completion with one to three blanks, and Sentence Equivalence (select two of six). Do not design to the retired pre-September-2023 two-essay format.

- ETS, [GRE structure](https://www.in.ets.org/gre/test-takers/general-test/prepare/test-structure.html)
- ETS, [GRE Verbal Reasoning overview and response formats](https://www.in.ets.org/gre/test-takers/general-test/prepare/content/verbal-reasoning.html)
- ETS, [GRE Analyze an Issue](https://www.in.ets.org/gre/test-takers/general-test/prepare/content/analytical-writing/issue.html)

Prepzy has examples of all three Verbal response families, including the three-blank TC and multi-select/select-in-passage RC formats, but only 39 total items. There is no AWA prompt bank or essay workspace yet. The TC/SE content needs much broader vocabulary, sentence logic and difficulty coverage.

### GMAT Verbal

The current GMAT Verbal section contains Reading Comprehension and Critical Reasoning—not legacy Sentence Correction. It has 23 questions in 45 minutes. RC includes main idea, supporting detail, inference, application, logical structure and style. CR tests argument construction/evaluation and plans of action. GMAT also permits candidates to choose section order and review/edit up to three answers after a section.

- GMAC, [Current GMAT Exam Content](https://www.mba.com/exams/gmat-exam/about/exam-content)
- GMAC, [Current GMAT Exam Structure](https://www.mba.com/exams/gmat-exam/about/exam-structure)
- GMAC, [Verbal Reasoning prep strategies](https://www.mba.com/exams/gmat-exam/prep-for-the-exam/prep-strategies/verbal-reasoning)

Prepzy has 12 starter items—one for each current RC/CR subtype in the bank. It is not a representative mock pool. Passage clusters, more nuanced argument structures and distractor-level diagnostics remain thin. Do not reintroduce Sentence Correction from the retired exam.

### IELTS Academic and General Training

Both variants assess Listening, Reading, Writing and Speaking. Listening and Speaking are shared; Reading and Writing differ. Academic Writing Task 1 describes visual information or processes, while General Training Task 1 is a letter. Both have Task 2 essay writing. Speaking has three parts: introduction/interview, individual long turn, and follow-up discussion. Reading and Listening use multiple response formats including multiple choice, matching, completion, diagram/map labelling and short answers.

- IELTS, [Academic and General Training test types](https://www.ielts.org/take-a-test/test-types)
- IELTS, [Academic Reading](https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-reading)
- IELTS, [General Training Reading](https://ielts.org/take-a-test/test-types/ielts-general-training-test/ielts-general-training-format-reading)
- IELTS, [Listening](https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-listening)
- IELTS, [Academic Writing](https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-writing)
- IELTS, [General Training Writing](https://ielts.org/take-a-test/test-types/ielts-general-training-test/ielts-general-training-format-writing)
- IELTS, [Speaking](https://www.ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-speaking)

Prepzy's 12-item IELTS bank is Reading only. It has one seed item per listed family, not a full Reading section. No listening audio, Academic/General writing prompts, speaking cue cards, recording or conversational speaking flow exist yet. Do not show bands for writing or speaking without a validated scoring pipeline.

### TOEFL iBT (format from 21 January 2026)

The current ETS specification has four sections. Reading tasks: Complete the Words, Read in Daily Life, Read an Academic Passage. Listening: Listen and Choose a Response, Conversation, Announcement, Academic Talk. Writing: Build a Sentence, Write an Email, Academic Discussion. Speaking: Listen and Repeat, Take an Interview. The test is adaptive and ETS notes that counts/timing can vary.

- ETS, [TOEFL iBT test content, after January 2026](https://www.ets.org/toefl/test-takers/ibt/about/content.html?version=after-jan-2026)
- ETS, [TOEFL iBT test content and structure](https://www.in.ets.org/toefl/institutions/ibt/about/content-structure.html)

Prepzy's 54-item bank contains the three Reading types and Build a Sentence. It does not yet contain Listening, Email, Academic Discussion or Speaking items. There is no four-section adaptive TOEFL mock.

## 3. Answer-key integrity and content provenance

### Objective items

Objective answer keys are stored in the cartridge and graded by code. The public student projection excludes answer keys, traps, evidence, provenance and solution until after submission. The LLM may draft source text and candidate facts; it does not choose the key that is sent to a student.

### Reading evidence

Passage questions store a fact value, exact support span, choice claims and contradiction spans. The loader verifies that the supporting span exists verbatim and every distractor has a required evidence span. This is deterministic lexical/span validation—not semantic entailment proof. It cannot establish that arbitrary paraphrases are true or false, so ambiguous items must be rejected or routed to editorial validation before release.

### Distractor diagnoses

SAT grammar and many SAT/GRE reading items contain mapped traps. ACT, GMAT and IELTS/TOEFL banks do not yet have comprehensive option-by-option misconception maps. When no diagnosis is stored, the tutor receives `unclassified_answer_mismatch`; it must not invent a student's cognitive error. The priority is to author and verify distractor rationales per item.

### Writing and speaking

Writing and speaking are not ordinary objective questions. They need task prompts, rubric versions, criterion-specific evidence, audio/transcript quality checks and independent calibration sets. Until a task/model has passed a representative calibration gate, provide formative feedback only or abstain—never fabricate a band or scaled score.

## 4. P1b · Optional “Talk it through” tutor

### Student journey

The web app exposes a `Talk it through` entry point from:

1. wrong practice feedback;
2. wrong items in mock review/results; and
3. recent mistakes in the mistake notebook.

The browser sends only the stored attempt identifier. The server resolves the signed-in student, loads that student's wrong attempt, reloads the cartridge item and re-runs deterministic grading. It reconstructs the handoff from server-held question, response, answer key and solution. The browser cannot choose the key, misconception, correction or solution.

### Retrieval-free exam tutor

For SAT, ACT, GRE and GMAT the tutor uses `doubt_solver_app/exam_tutor.py` and `handoff_adapter.py` directly. It does not invoke NCERT/Pinecone retrieval, the legacy retrieval graph or the solver agent. The only teaching source passed to the model is the verified bank solution plus the recorded attempt/misconception context.

### Response guard

`solution_guard.py` checks explicit final-answer claims against the verified key, checks numeric literals against trusted question/stimulus/solution text, checks numeric equations, and requires number-bearing sentences to match trusted sentences. On any failure, missing key/solution, empty response or provider error, the app displays the stored solution instead.

**Limit:** this is a conservative lexical/numeric guard, not a theorem prover or semantic fact checker for every sentence. It is designed to block explicit wrong answers and unsupported numeric claims; it does not mathematically prove every natural-language explanation. Keep tutor messages short, Socratic and source-bound. Any expansion to essay scoring or semantic explanations requires additional independent verification tests.

### Cost, account and age gates

- Paid-plan entitlement is checked on the server before model use; the usage quota is consumed server-side.
- Provider/model and input/output token counts are written to `llm_usage` against the authenticated student and thread. No prompt or email is placed in application logs.
- Age is fail-closed: accounts without a birth year are blocked. Under-18 accounts remain blocked until guardian consent is recorded. Because the current account stores only birth year, the check conservatively treats age 18 as requiring consent; exact age proof/guardian verification belongs to P5.
- The student-data routes require a registered signed Bearer token. Conversation reads and writes are scoped to the authenticated account.

### Enabling a model

The app already wires `PREPZY_LLM`, `PREPZY_LLM_MODEL` and the selected provider key through `engine/providers/http.py`. The same provider powers the optional exam tutor when configured. The provider model must be pinned and evaluated; no key is stored in the repository.

```bash
export PREPZY_LLM=anthropic  # or openai
export PREPZY_LLM_MODEL='<pinned model ID>'
export ANTHROPIC_API_KEY='<secret>'  # or OPENAI_API_KEY
```

The LLM does not grade the practice answer or set the final key. It explains a code-verified attempt. Model unavailability should leave deterministic practice working and tutor unavailable.

## 5. Competitive baseline and product direction

See [20 · Competitive analysis and English gaps](20_COMPETITIVE_ANALYSIS_AND_ENGLISH_GAPS.md) for the detailed exam-by-exam coverage comparison, competitor feature matrix and recommended product architecture. The core direction is to combine broad exam blueprint coverage with Prepzy's verified first-error diagnosis, misconception history, adaptive remediation and retrieval-free mistake tutor—not to compete on question count alone.

## 6. Engineering checks and known blockers

Run before content commits:

```bash
python -m pytest
PYTHONPATH=src python -m prepzy_check.tools content-audit
PYTHONPATH=src python -m prepzy_check.tools benchmark --per-template 6
```

The English item tests currently check that all seeded items grade their code key; SAT grammar traps grade wrong and name their misconception/drill; reading keys and distractors satisfy the exact-span contract; TOEFL typed responses grade through practice; SAT/GRE verbal mock sections have the implemented counts and return no scaled score; and the tutor is exercised from wrong SAT R&W, ACT English, GRE Verbal and GMAT Verbal attempts.

The content audit is clean for the six English cartridges. The repository-wide maths benchmark still exits non-zero on existing maths attribution failures and statistical confidence bounds from small sample sizes. Do not commit, tag or claim release readiness until those baseline maths failures are corrected with a properly sized independent benchmark. The English benchmark itself also needs to be expanded; a maths-only benchmark does not validate these English banks.
