# 20 · Competitive analysis and English coverage gaps

> Historical record (v0.9.2 candidate, 8 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

**Research date:** 8 November 2026  
**Scope:** SAT, ACT, GRE, GMAT, IELTS Academic/General Training and TOEFL iBT in the format effective 21 January 2026.  
**Purpose:** product and engineering gap analysis for Prepzy Global; not a market-share report.

## Executive assessment

Prepzy now has 217 original objective seed items spread across six English cartridges. That is a useful technical proof that the content model can span multiple exam families, but it is not yet a comprehensive English preparation product. The banks are too small for reliable diagnostics or full-length mocks, and IELTS/TOEFL Listening, Writing and Speaking are largely absent. GRE Analytical Writing and optional ACT Writing are also absent. Current GMAT Verbal has only 12 starter items against a 23-question section. SAT and ACT have important domains with very few items.

The strongest product opportunity is not generic AI chat. It is the combination of (1) task-type-complete original question banks, (2) answer and evidence verification, (3) named misconception diagnosis where the evidence supports it, (4) mistake-specific tutoring, and (5) a daily adaptive plan with transparent progress. A bank with 217 questions cannot yet deliver that promise at exam scale.

## 1. Current Prepzy inventory

| Exam family | Current objective items | Current bank coverage | Most important shortfall |
|---|---:|---|---|
| SAT Reading & Writing | 76 | 4 domains represented; strong grammar starter set; multiple reading families | Sparse domain/task coverage, graphics and cross-text depth, insufficient item volume |
| ACT English/Reading | 24 | 7 English task groupings and 3 Reading reporting categories | No full-length item pool, paired-passage reading or optional Writing |
| GRE Verbal | 39 | 3 core Verbal response families, including all RC response formats and 1–3 TC blanks | No Analyze an Issue essay prompts; shallow skill/difficulty coverage |
| GMAT Verbal | 12 | RC and CR; six RC subskills and starter CR families | One question per listed skill; no robust passage clusters or full Verbal mock |
| IELTS Reading | 12 | 12 reading task families, one seed item each | No listening, writing, speaking, Academic/General separation or full tests |
| TOEFL iBT | 54 | all 3 Reading tasks plus Build a Sentence | no Listening, Email, Academic Discussion or Speaking items |
| **Total** | **217** | six exam families | not full exam coverage; not psychometrically calibrated |

The exact item/task-type count is in `content/english_blueprint.json`. It should be treated as a build-time inventory and updated whenever the bank changes.

## 2. Exam-by-exam gap analysis

### SAT Reading and Writing

Official structure: four domains—Information and Ideas, Craft and Structure, Expression of Ideas, Standard English Conventions. Questions are short-passage or passage-pair based; each item is single multiple choice. Passages are typically 25–150 words. Informational graphics may be integrated into reading/reasoning tasks. Both modules cover all four domains.

Current Prepzy gaps:
- Standard English Conventions has 30 grammar/conventions starters, but only a few grammar rule families are represented.
- Information and Ideas is mostly literal, exact-fact passage questions. Inference and evidence-based reasoning have very small counts.
- Craft and Structure and Expression of Ideas are underfilled (e.g. word-in-context, cross-text, rhetorical synthesis, transitions have only a few examples).
- No meaningful graphic-integrated reading bank or passage-pair clusters.
- A 27-question module cannot be composed from a stable representative pool without repeated exposure.

Build next: 50–100 unique items per major SAT skill family as an initial minimum for pilot diagnostics, with passage sets rather than isolated passages. This is a product planning target, not a College Board requirement. Each wrong distractor should have a rationale linked to a named misconception only when that diagnosis is justified.

Official source: [College Board SAT Reading and Writing](https://satsuite.collegeboard.org/sat/whats-on-the-test/reading-writing).

### ACT English, Reading and Writing

Official enhanced structure: English has 50 questions (40 scored) in 35 minutes; Reading has 36 questions (27 scored) in 40 minutes. English reports Production of Writing, Knowledge of Language and Conventions of Standard English. Reading reports Key Ideas and Details, Craft and Structure, and Integration of Knowledge and Ideas. ACT Writing is optional (one 40-minute essay) and is a separate task where the student develops a position in relation to three perspectives.

Current Prepzy gaps:
- 24 items are nowhere near sufficient for a realistic 50-question English or 36-question Reading experience.
- Reading only has one starter in each reporting category; passage diversity and paired passages are missing.
- The current item bank has no comprehensive distractor-to-misconception mappings. The tutor must honestly label such responses as unclassified.
- Optional ACT Writing needs original prompts, perspective planning, typed response capture and a rubric aligned to the four published scoring domains.

Build next: increase English bank volume with full passage-level sets; add long and paired Reading stimuli; add optional Writing prompt workflow as a separate section. Do not blend the optional writing score into English or composite practice results.

Official sources: [ACT English test description](https://www.act.org/content/act/en/products-and-services/the-act/test-preparation/description-of-english-test.html), [ACT Reading test description](https://www.act.org/content/act/en/products-and-services/the-act/test-preparation/description-of-reading-test.html), [ACT Writing section](https://www.act.org/content/act/en/products-and-services/the-act/test-preparation/act-exam-sections-and-structure.html).

### GRE Verbal and Analytical Writing

Official structure: two Verbal sections (12 questions/18 minutes and 15 questions/23 minutes) and one 30-minute Analyze an Issue essay. Verbal has Reading Comprehension, Text Completion and Sentence Equivalence. RC includes one-answer, select-one-or-more and select-in-passage. TC has 1–3 blanks. SE selects two from six and has no partial credit for an incomplete pair.

Current Prepzy gaps:
- The objective formats exist but only 39 items support two full Verbal sections.
- RC should span single and multi-paragraph passages in humanities, social sciences and natural sciences, with main idea, function, inference, evidence, argument and vocabulary-in-context questions.
- TC is vocabulary-heavy and requires a much larger calibrated lexical corpus, including one-, two- and three-blank coherence patterns.
- SE needs carefully curated word-pair/context validation; simple synonym identity is insufficient.
- No Analyze an Issue prompt bank, essay editor, word count/time controls or calibrated analytic feedback.

Build next: passage clusters, calibrated vocabulary bands, multi-blank TC templates, and an AWA prompt/workspace. Writing feedback should cite specific evidence in the student's response and not output a GRE score until validated.

Official sources: [ETS GRE structure](https://www.in.ets.org/gre/test-takers/general-test/prepare/test-structure.html), [ETS GRE Verbal types](https://www.in.ets.org/gre/test-takers/general-test/prepare/content/verbal-reasoning.html), [ETS Analyze an Issue](https://www.in.ets.org/gre/test-takers/general-test/prepare/content/analytical-writing/issue.html).

### GMAT Verbal

Official current GMAT Verbal has 23 Reading Comprehension and Critical Reasoning questions in a 45-minute section. RC includes main idea, supporting idea, inference, application, logical structure and style. CR focuses on analyzing/evaluating arguments and plans of action. Current GMAT should not be confused with the retired version that had Sentence Correction.

Current Prepzy gaps:
- 12 items (one per starter subskill) cannot support a representative 23-question section or a stable diagnostic.
- RC passages need multiple linked questions and a wider range of argument structure, science/social science/business topics and passage lengths.
- CR needs more nuanced assumption, strengthen/weaken, flaw, evaluate, inference and plan-of-action items.
- Distractor rationales and named error diagnoses are missing from the existing 12 item bank.
- Full current GMAT mocks need section order choice and review/edit behavior, not only question presentation.

Build next: at least several hundred original RC/CR items across difficulty bands, with linked passages, one-question-per-skill shouldn't be treated as a bank. Include Data Insights verbal/table/multi-source text comprehension as cross-domain rather than confusing it with the Verbal section.

Official sources: [GMAC GMAT exam content](https://www.mba.com/exams/gmat-exam/about/exam-content), [GMAT structure](https://www.mba.com/exams/gmat-exam/about/exam-structure), [Verbal preparation strategies](https://www.mba.com/exams/gmat-exam/prep-for-the-exam/prep-strategies/verbal-reasoning).

### IELTS Academic and General Training

Official structure: all four skills over approximately 2 hours 45 minutes. Listening and Speaking are common to Academic and General Training; Reading and Writing differ. Reading includes multiple choice, True/False/Not Given, Yes/No/Not Given, matching information/headings/features/sentence endings, completion formats (sentence, summary/note/table/flow chart), diagram labels and short answers. Listening includes multiple choice, matching, plan/map/diagram labelling, form/note/table/flow-chart completion, sentence completion and short answers. Academic Writing Task 1 is visual/process description; General Training Task 1 is a letter; both have Task 2. Speaking has Part 1 interview, Part 2 long turn and Part 3 discussion.

Current Prepzy gaps:
- All 12 items are Reading-only; each is a single example rather than a usable 40-item Reading pool.
- There is no Academic vs General Training profile that changes Reading text genres and Writing Task 1 content.
- There are no listening audio assets, audio playback, replay policy, timestamps, or answer-entry controls for the range of listening types.
- There is no Writing Task 1/Task 2 bank, Speaking part-by-part flow, voice recording, ASR or pronunciation feedback.
- No calibrated criterion-level writing/speaking assessment or band estimate.

Build next: create separate Academic and General Training pathways, share Listening/Speaking banks, and build a reusable media-backed audio item architecture. A listening question must contain a playable recording and answer key, not merely a transcript shown as reading text. Writing and speaking need rubric-aware response capture and calibration before numerical score outputs.

Official sources: [IELTS test types](https://www.ielts.org/take-a-test/test-types), [Academic Reading](https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-reading), [General Training Reading](https://ielts.org/take-a-test/test-types/ielts-general-training-test/ielts-general-training-format-reading), [Listening](https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-listening), [Academic Writing](https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-writing), [General Training Writing](https://ielts.org/take-a-test/test-types/ielts-general-training-test/ielts-general-training-format-writing), [Speaking](https://www.ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-speaking).

### TOEFL iBT after 21 January 2026

ETS lists Reading (Complete the Words, Read in Daily Life, Read an Academic Passage), Listening (Listen and Choose a Response, Conversation, Announcement, Academic Talk), Writing (Build a Sentence, Write an Email, Academic Discussion) and Speaking (Listen and Repeat, Take an Interview). The test is adaptive and section/item counts can vary.

Current Prepzy gaps:
- 54 items cover Reading plus Build a Sentence; Email and Academic Discussion are not yet banked.
- No Listening question family or media player.
- No Speaking microphone capture, ASR, repeat-task alignment or interview turn-taking.
- No four-skill adaptive mock or validated 1–6 score reporting.

Build next: use a task-based bank where each item can reference an audio asset, original audio script, transcript, timecodes, speaker IDs, accent/voice metadata and response format. For speaking, use pronunciation/fluency/content dimensions only after benchmark calibration; never rely on a raw LLM impression as score ground truth.

Official source: [ETS TOEFL iBT content, post-January 2026](https://www.ets.org/toefl/test-takers/ibt/about/content.html?version=after-jan-2026).

## 3. Competitor benchmark

This is a feature comparison from public product pages, not an independent product quality test or market-share estimate.

| Competitor / official prep | What the public offer emphasizes | What Prepzy must match or exceed |
|---|---|---|
| College Board + Khan Academy (SAT) | Free official SAT preparation, official practice, personalized practice and an adapting study plan | Trustworthy blueprint coverage, adaptive sequencing and a genuinely useful study plan; official questions are a proprietary/licensed advantage we cannot copy |
| UWorld SAT | 2,000+ exam-style questions, customizable tests, detailed explanations and progress tracking | Much greater question volume, strong distractors, custom practice and transparent performance reports |
| Magoosh GRE | 1,600+ practice questions, licensed official GRE material, video explanations, full practice tests, study schedules and score predictor | Deep GRE verbal/AWA coverage, clear worked explanations, full tests and credible calibration; avoid unvalidated score prediction |
| E2 IELTS | Hundreds of practice questions across four skills, full mock tests, writing/speaking feedback and band-descriptor-based assessments | Complete four-skill practice, media-based tasks and rubric-linked response feedback; our advantage must be transparent evidence and low-latency practice rather than pretending to replace examiner validation |

Sources: [College Board on Official SAT Practice with Khan Academy](https://satsuite.collegeboard.org/help-center/official-sat-practice-khan-academy-as-good-as-expensive-test-prep), [UWorld SAT QBank](https://collegeprep.uworld.com/sat/question-bank-with-practice-questions-online/), [Magoosh GRE plans](https://gre.magoosh.com/plans), [E2 IELTS courses and mocks](https://www.e2language.com/pages/ielts).

### Competitive feature checklist

| Capability | Market expectation evidenced by the reviewed products | Prepzy status |
|---|---|---|
| Broad, exam-version-specific question pool | Official SAT prep, UWorld SAT and Magoosh GRE all stress substantial practice volumes | **Gap:** 217 across six families; each bank is small |
| Timed/full-length practice | UWorld/Magoosh/E2 provide practice tests or mock exams | **Partial:** SAT/GRE verbal sections exist, but ACT/GMAT/IELTS/TOEFL English mocks are incomplete or absent |
| Clear item explanations | UWorld and Magoosh make explanations a central feature | **Partial:** deterministic solutions exist but many English distractors lack tailored explanation/trap diagnosis |
| Adaptive plan and skill reporting | Khan Academy personalizes practice; UWorld and Magoosh report progress/weaknesses | **Partial:** adaptive/mistake infrastructure exists, but English task calibration and plan coverage are not ready |
| Video or guided teaching | Magoosh emphasizes video explanations/lessons; E2 includes classes and coaching | **Gap:** no comprehensive English lesson library or topic-level micro-lessons |
| Writing/speaking feedback | E2 offers criterion-based writing and speaking feedback; Magoosh offers AWA feedback/analysis | **Gap:** no production-ready IELTS/TOEFL/ACT/GRE open-response scoring pipeline |
| Confidenceworthy scores | Competitors advertise score/band predictors; official scores depend on exam-specific calibration | **Intentionally withheld:** Prepzy should show raw performance and calibrated ranges only after validation |
| Student-specific remediation | Many competitors offer explanations; Prepzy's opportunity is error-first remediation | **Differentiator in development:** first-error/math diagnosis, recurring mistake notebook and Talk it through; English distractor mapping still incomplete |

## 4. What the product is missing beyond question count

### A. Content model and item architecture

Use one versioned content ontology:

`exam_version → section → domain → skill → task_type → response_format → stimulus_type → rubric_version → scoring_policy`

Every item needs at minimum:
- immutable item ID and item version;
- original author/template/source plus provenance/licence status;
- exam version and blueprint mapping;
- skill, task type, difficulty prior and later measured difficulty;
- typed response schema and deterministic grader/key verifier;
- stimulus link (passage, passage pair, table/figure, audio, prompt, cue card);
- key evidence spans or derivation proof;
- option-level distractor rationale and misconception ID where justified;
- worked solution, hint ladder and targeted drill;
- duplicate/fingerprint identity and content review status.

Passage-based questions should share one passage/stimulus record and reference spans. Do not duplicate the passage into each question. A multi-source GMAT DI item should preserve each tab/passage/table as a distinct source and record which evidence supports the response. IELTS/TOEFL listening items must reference an audio asset plus a transcript used for answer validation; a transcript displayed to the student is not listening practice.

### B. Objective vs open-response boundary

Keep deterministic answer keys for objective formats: multiple choice, multi-select, matching, cloze, word order, exact completion and sentence selection. Use code to derive keys from templates/facts and validate every distractor.

For open responses—IELTS essays/letters/speaking, TOEFL email/discussion/speaking, GRE Issue essay, ACT optional Writing—store prompts and rubrics separately from objective items. A model may provide criterion-level feedback with quotes/evidence, but numeric band/scale output must abstain until the exact task, prompt type, response length, scoring rubric and model version are calibrated against a representative holdout set.

### C. Audio and speaking architecture

Build one shared media pipeline:
- original script + licensed/owned audio file;
- media ID/version/hash, duration, codec, language/accent and speaker count;
- timestamps by utterance/sentence/answer-bearing span;
- playback speed and replay rules for practice vs mock mode;
- transcript withheld during timed listening unless the format allows it;
- ASR transcript with token/time confidence and a low-confidence abstain path;
- audio upload consent, short retention and deletion policy;
- speaking prompt/recording, turn boundaries, preparation clock, response clock and repeat/interview modes.

Do not use TTS audio if it makes names, numbers, stress or prosody unnatural. Every generated recording should pass text-to-audio alignment, pronunciation, clipping and intelligibility checks before being used.

### D. Student experience and learning loop

Recommended full loop:
1. onboarding: exam version, target date, target school/program where volunteered, weekly study time and preferred session length;
2. diagnostic: a balanced, version-specific set—not a few random questions;
3. plan: explain the top three skill gaps, estimated study time and the next session;
4. practice: one question at a time, visible progress, passage/media context, timer, accessibility and confidence marker;
5. feedback: correct answer, evidence/working, why each distractor is wrong, misconception when proven, one short drill;
6. mistake notebook: error history, similar-but-not-identical reattempt, spaced review and measurable recurrence reduction;
7. tutor: optional Talk it through from the exact wrong attempt, with safe stored-solution fallback;
8. mock: realistic timing/navigation, flag/review where the official exam permits it, section routing and a clear raw result;
9. results: section/domain/task-type performance, accuracy, time, confidence calibration, recurring errors and next-best action.

Current experience gaps include sparse question pools, limited English-specific adaptive calibration, no audio/media experience, no complete writing/speaking flow, limited full-length mocks and limited topic lessons/video explanations. A student should always know whether a result is a deterministic raw score, a formative rubric comment, or a calibrated estimate.

### E. Measurement, quality and calibration

- Split data by passage/prompt/template family; never place near-duplicates from the same source in train and test.
- Track attempts, p-correct, discrimination, omission, timing, differential item functioning and item flags.
- Estimate item difficulty from student attempts only once minimum sample and stability thresholds are met; keep priors until then.
- Build separate benchmarks by exam, task type, response format and failure mode. A single aggregate benchmark hides the hard cases.
- Measure false-positive grading, false-negative grading, answer-key integrity, distractor ambiguity, evidence-span correctness, abstention quality and score calibration separately.
- For a 99.995% reliability claim, define exactly what event is counted as an error and test on a large independent representative holdout. Under an idealised independent Bernoulli model, demonstrating a 0.005% upper error rate with zero observed errors requires roughly 60,000 independent error-free trials for a one-sided 95% bound. Real item/task stratification and distribution shift demand more careful design; a passing unit-test suite is not enough.

### F. LLM/API strategy

Use LLM APIs as bounded services:
- **Authoring:** draft original reading passages, prompt variants and fact ledgers; code validates source spans, answer keys, provenance, uniqueness and schema.
- **Distractors:** suggest candidates/rationales; code checks factual contradiction/support, and only approved misconception IDs may be assigned.
- **TTS:** create original audio from scripts, then verify alignment/quality.
- **ASR:** transcribe student recordings; confidence thresholds trigger repeat/abstain.
- **Tutoring:** answer from a server-built verified handoff only; the browser never supplies the solution/key.
- **Writing/speaking feedback:** criterion-based feedback only after calibration; no numeric score from a generic chat response.

Record provider, pinned model, prompt version, schema, latency and tokens. Keep student PII out of prompts unless strictly needed and consented; do not store raw conversations in logs. Avoid sending minors' data to a vendor without appropriate retention/processing terms.

### G. Content rights and quality moat

Do not scrape/reproduce official SAT, ACT, ETS, GMAC or IELTS questions or closely paraphrase them. Use original templates, original passages/audio, or explicitly licensed content. Record provenance and licensing per item. Competitors with licensed official question pools enjoy a real content advantage; Prepzy cannot close that gap by silently copying.

The defensible Prepzy moat should be the accumulated verified link between a skill, a specific wrong response, a valid misconception, a remedial drill and later mastery improvement—not merely a large generated bank.

## 5. Prioritised build sequence

1. **Complete objective coverage and depth.** Increase SAT R&W and ACT English/Reading bank volume; create meaningful GRE Verbal/GMAT RC/CR pools and distractor diagnostics. Build the remaining supported Reading tasks for IELTS and TOEFL.
2. **Add open-response task shells.** Create original IELTS Academic/General Writing, TOEFL Email/Academic Discussion, GRE Issue and ACT Writing prompts. Keep their output formative/abstain until calibrated.
3. **Build audio infrastructure.** Add owned audio and media player, task-specific listening interactions, ASR/quality checks, and speaking recording/turn-taking.
4. **Create exam-accurate mocks.** Full section lengths, task mixes, timers, navigation, review controls and no invented scaled score. TOEFL adaptive logic should be explicitly labelled assumed until validated.
5. **Make mistake diagnosis comprehensive.** Option-by-option distractor rationales, named misconception only when evidence supports it, correction, next drill and notebook history.
6. **Calibrate and measure.** Student attempt benchmarks, item difficulty, discrimination, score calibration and subgroup/fairness checks.
7. **Improve guided learning UX.** Diagnostic plan, concise lessons, worked examples, hints, spaced review, video/audio support and clear next action.

## 6. Sources and research links

Exam-owner sources:
- College Board, [SAT Reading and Writing](https://satsuite.collegeboard.org/sat/whats-on-the-test/reading-writing)
- ACT, [English test description](https://www.act.org/content/act/en/products-and-services/the-act/test-preparation/description-of-english-test.html)
- ACT, [Reading test description](https://www.act.org/content/act/en/products-and-services/the-act/test-preparation/description-of-reading-test.html)
- ACT, [Writing section](https://www.act.org/content/act/en/products-and-services/the-act/test-preparation/act-exam-sections-and-structure.html)
- ETS, [GRE structure](https://www.in.ets.org/gre/test-takers/general-test/prepare/test-structure.html)
- ETS, [GRE Verbal Reasoning](https://www.in.ets.org/gre/test-takers/general-test/prepare/content/verbal-reasoning.html)
- ETS, [GRE Analyze an Issue](https://www.in.ets.org/gre/test-takers/general-test/prepare/content/analytical-writing/issue.html)
- GMAC, [GMAT content](https://www.mba.com/exams/gmat-exam/about/exam-content)
- GMAC, [GMAT structure](https://www.mba.com/exams/gmat-exam/about/exam-structure)
- IELTS, [test types](https://www.ielts.org/take-a-test/test-types)
- IELTS, [Academic Reading](https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-reading)
- IELTS, [General Reading](https://ielts.org/take-a-test/test-types/ielts-general-training-test/ielts-general-training-format-reading)
- IELTS, [Listening](https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-listening)
- IELTS, [Academic Writing](https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-writing)
- IELTS, [General Writing](https://ielts.org/take-a-test/test-types/ielts-general-training-test/ielts-general-training-format-writing)
- IELTS, [Speaking](https://www.ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-speaking)
- ETS, [TOEFL iBT content after January 2026](https://www.ets.org/toefl/test-takers/ibt/about/content.html?version=after-jan-2026)

Competitor product pages:
- College Board, [Official SAT Practice on Khan Academy](https://satsuite.collegeboard.org/help-center/official-sat-practice-khan-academy-as-good-as-expensive-test-prep)
- UWorld, [SAT question bank](https://collegeprep.uworld.com/sat/question-bank-with-practice-questions-online/)
- Magoosh, [GRE plans and features](https://gre.magoosh.com/plans)
- E2Language, [IELTS preparation, mocks and feedback](https://www.e2language.com/pages/ielts)
