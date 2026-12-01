# Maths blueprints: SAT Math, GRE Quant, GMAT Quant, GMAT Data Insights

**Status: APPROVED by the owner as drafted on 16 Nov 2026 (decision D10 in `docs/OWNER_DECISIONS.md`)**, including the
targets in section 5.

**Sources:** the official publishers' pages only (owner decision D9), fetched on **16 Nov 2026**, plus the format facts in
`content/exam_specs.json` (checked against official pages on 9 Nov 2026). Every fact below names its source.
Anything not on an official page is marked **[Prepzy proposal]**. A Prepzy proposal is a target, not a fact about the exam.

| Ref | Official page | Fetched |
|---|---|---|
| CB1 | https://satsuite.collegeboard.org/k12-educators/about/alignment/math (SAT Suite, Table 1) | 16 Nov 2026 |
| CB2 | https://satsuite.collegeboard.org/sat/whats-on-the-test/math/overview | 16 Nov 2026 |
| CB3 | https://international.collegeboard.org/toolkit/sat-policy/understanding-sat/format-digital-content-scoring | 16 Nov 2026 |
| ETS1 | https://www.ets.org/gre/test-takers/general-test/prepare/test-structure.html | 16 Nov 2026 |
| ETS2 | https://www.ets.org/gre/test-takers/general-test/transcript/preparing-for-the-quantitative-reasoning-measure.html | 16 Nov 2026 |
| ETS3 | https://ets.org/gre/revised_general/about/content/quantitative_reasoning (topic lists) | 16 Nov 2026 |
| GM1 | https://www.mba.com/exams/gmat-focus-edition/about/exam-content | 16 Nov 2026 |
| GM2 | https://www.gmac.com/gmat-other-assessments/about-the-gmat-focus-edition/exam-overview | 16 Nov 2026 |
| GM3 | https://www.mba.com/exams/gmat-exam/prep-for-the-exam/prep-strategies/quantitative-reasoning | 16 Nov 2026 |
| SPEC | `content/exam_specs.json` entries `sat.math`, `gre.quant`, `gmat.quant`, `gmat.di` | 9 Nov 2026 |

## 1. SAT Math (digital)

**Structure:** 44 questions in 70 minutes: two modules of 35 minutes, each with 20 operational and 2 pretest questions,
about 1 min 35 s per question (CB1). Multistage adaptive: module 2 is harder or easier depending on module 1, and
questions in each module run from easiest to hardest (CB2, CB3). Scored 200-800 in 10-point steps (SPEC).
**Formats:** multiple choice (4 options) and student-produced response (CB2; 4 options from SPEC). The split between
them is not stated on the cited pages. **Calculator:** allowed (SPEC). **Context:** about 30% of questions are set in
context: science, social studies or real-world settings (CB2, CB3).

| Domain (CB1, CB2) | Questions | Share | Skill / knowledge testing points (CB1) | Prepzy skill today |
|---|---|---|---|---|
| Algebra | 13-15 | about 35% | Linear equations in 1 variable; linear equations in 2 variables; linear functions; systems of 2 linear equations in 2 variables; linear inequalities in 1 or 2 variables | `linear_equations_one_variable`, `linear_functions`, `linear_systems`, `linear_inequalities` (no skill for linear equations in 2 variables) |
| Advanced Math | 13-15 | about 35% | Equivalent expressions; nonlinear equations in 1 variable and systems of equations in 2 variables; nonlinear functions | `equivalent_expressions`, `quadratics`, `exponential_equations`, `nonlinear_functions` |
| Problem-Solving and Data Analysis | 5-7 | about 15% | Ratios, rates, proportional relationships and units; percentages; one-variable data (distributions, centre and spread); two-variable data (models and scatterplots); probability and conditional probability; inference from sample statistics and margin of error; evaluating statistical claims (observational studies and experiments) | `ratios_rates`, `percentages`, `center_spread`, `probability` (**missing:** two-variable data, inference and margin of error, evaluating statistical claims) |
| Geometry and Trigonometry | 5-7 | about 15% | Area and volume; lines, angles and triangles; right triangles and trigonometry; circles | `lines_angles`, `right_triangles`, `trigonometry`, `circles` (**missing:** area and volume) |

## 2. GRE Quantitative Reasoning

**Structure (since 22 Sep 2023):** two sections, 12 questions in 21 minutes and 15 questions in 26 minutes (ETS1),
about 1 min 45 s per question. The second section is chosen by performance on the first (ETS2). Scored 130-170 in
1-point steps (SPEC). ETS2 still quotes the older 20-question, 35-minute sections; ETS1 states which structure is current.
**Level:** high-school mathematics and statistics, generally no higher than Algebra II; no trigonometry, calculus or
higher mathematics; no proofs (ETS2). **Calculator:** on-screen, four functions, square root, memory, parentheses (ETS2).

**Formats (ETS2, SPEC):** quantitative comparison (4 fixed options); multiple choice, select one (5 options); multiple
choice, select one or more (no partial credit); numeric entry (one box, or two boxes for a fraction); data interpretation
sets (several questions on one table or graph). The mix of formats per section is not stated officially.

| Content area | Topics (ETS3, abridged from its "including" lists) | Prepzy skill today |
|---|---|---|
| Arithmetic | integers (divisibility, factorization, primes, remainders, odd and even); operations, exponents and roots; estimation, percent, ratio, rate, absolute value, the number line, decimal representation, sequences | `integers_divisibility`, `primes_factors`, `fractions_percents`, `percent_change`, `word_problems_arithmetic` |
| Algebra | operations with exponents; factoring and simplifying expressions; relations, functions, equations and inequalities; linear and quadratic equations and inequalities; simultaneous equations and inequalities; word problems; coordinate geometry (graphs, intercepts, slopes) | `linear_equations`, `quadratic_equations`, `ratios_algebra`, `algebraic_comparison` (**missing:** coordinate geometry) |
| Geometry | parallel and perpendicular lines; circles; triangles (isosceles, equilateral, 30-60-90); quadrilaterals; other polygons; congruent and similar figures; 3-dimensional figures; area, perimeter, volume; the Pythagorean theorem; angles in degrees | `triangles`, `circles`, `quadrilaterals`, `solids` |
| Data analysis | mean, median, mode, range, standard deviation, interquartile range; quartiles and percentiles; tables and graphs (line, bar, circle, boxplots, scatterplots, frequency distributions); probability of compound and independent events; conditional probability; random variables and distributions, including normal; counting methods (combinations, permutations, Venn diagrams) | `averages`, `median_mode_range`, `statistics_sets`, `probability`, `data_interpretation` (**missing:** counting methods) |

ETS does not publish a share per content area. **[Prepzy proposal]** equal weight across the four areas.

## 3. GMAT Focus Edition: Quantitative Reasoning

**Structure:** 21 Problem Solving questions (GM1) in 45 minutes (GM2, SPEC), about 2 min 9 s per question. Scored 60-90
(SPEC). **Content:** "algebraic and arithmetic foundational knowledge and how you apply this knowledge to solve problems"
(GM1, GM3). **Calculator:** "You cannot use a calculator while working on this section" (GM1). **Format:** Problem
Solving only (GM1); 5 options (SPEC, from official sample questions, confidence medium). Geometry is not named on the
official content pages; Prepzy keeps no geometry skill in GMAT Quant.

| Area | Prepzy skill today | Topics the brief asks for (A4) |
|---|---|---|
| Arithmetic | `percents`, `ratios_rates`, `statistics`, `number_properties` | number properties, rates, work |
| Algebra | `equations_inequalities`, `exponents_roots`, `word_problems` | inequalities and absolute value, overlapping sets, combinatorics and probability |

GMAC does not publish a list of topics or a share per area on the cited pages. The topic list in the right-hand column
comes from the brief and is a **[Prepzy proposal]** to be checked against GMAC's Official Guide before release.

## 4. GMAT Focus Edition: Data Insights

**Structure:** 20 questions in 45 minutes (GM1, GM2). **Content:** "the ability to analyze and interpret data and apply
it to real-world business scenarios" (GM1). **Calculator:** on-screen calculator allowed (GM1). **Question types (GM1):**
Data Sufficiency (5 fixed options), Multi-Source Reasoning, Table Analysis, Graphics Interpretation, Two-Part Analysis.
Response mechanics are in SPEC (medium confidence: official prep text and sample questions).

## 5. Level and targets [Prepzy proposal, for approval]

### 5.1 What "exam level" means in Prepzy (used by the level audit, `docs/content/LEVEL_AUDIT.md`)

An item is **below exam level** when its verified solution has **at most one reasoning step**, or **at most two steps
using a single concept with no context** (the bare drill, e.g. "Solve 7x + 8 = 71"). Any item that is not from an
exam-style source is also below level (GSM8K was removed for this reason, decision D2). A bank passes when **10% or
fewer** of its items are below level, and **no item labelled "hard" is single-step**.

Target band per item, from code-measured evidence (steps, concepts, context), mapped to score ranges:

| Band | SAT Math | GRE Quant | GMAT Quant | Typical item |
|---|---|---|---|---|
| 1 Foundation | 200-550 | 130-150 | 60-74 | 2-3 steps, one concept, may be in context |
| 2 Core | 560-680 | 151-160 | 75-82 | 3-4 steps or two concepts, usually in context |
| 3 Advanced | 690-800 | 161-170 | 83-90 | 4 or more steps and two or more concepts, or a structural insight |

The score ranges are Prepzy's proposal. No publisher states a mapping from item features to scores, so the bands are
labelled "provisional" in the app until live item statistics (IRT) exist (brief A3).

### 5.2 Target counts (minimums before a bank counts as covered)

| Exam | Per skill | Per band in each skill | Variety | New skills to add |
|---|---|---|---|---|
| SAT Math | 60 items | 15 in band 1, 25 in band 2, 20 in band 3 | at least 3 distinct families per skill; 25-35% in context; 20-30% student-produced response | linear equations in 2 variables; two-variable data; inference and margin of error; evaluating statistical claims; area and volume |
| GRE Quant | 60 items | 15 / 25 / 20 | every content area has all 4 formats; at least 30% quantitative comparison; at least 10% select-one-or-more; at least 10% numeric entry; 6 data interpretation sets per data skill | counting methods; coordinate geometry |
| GMAT Quant | 60 items | 10 / 25 / 25 | Problem Solving only, 5 options, solvable without a calculator | combinatorics and probability; overlapping sets; inequalities and absolute value; work |
| GMAT Data Insights | 40 items per type | 10 / 15 / 15 | each of the 5 types; data sufficiency uses the 5 fixed options | (types exist; banks are thin) |

At the per-skill minimum this is about 1,260 SAT items (21 skills), 1,200 GRE items (20 skills), 660 GMAT Quant items
(11 skills) and 200 Data Insights items. Items come from spec families (model-drafted, code-verified, confirmed by a
different model). Each family yields many seeded items, so drafting cost scales with families, not items. This is about
350 new families, within the US$150 cap at Session 2's cost (US$21.68 for 52 families).

### 5.3 Exam separation (brief A7)

SAT, GRE and GMAT banks, skills and mastery stay separate. No stem appears in SAT and in GRE or GMAT. A stem shared by
GRE and GMAT carries the same difficulty label in both. The level audit reports any breach.

## 6. SAT Reading and Writing (digital): verbal addendum, 17 Nov 2026

**Status:** a working blueprint for the seed-spec generation job (`src/prepzy_check/seed_gen_sat_rw.py`). The section is
coming soon and none of this is shown to students. It is not part of the owner-approved maths blueprint (D10).
**Sources**, fetched 17 Nov 2026 (official publisher pages only; the page text reached the session as fetch-tool
summaries): CB4 https://satsuite.collegeboard.org/digital/whats-on-the-test/reading-writing;
CB5 https://satsuite.collegeboard.org/higher-ed-professionals/sat-validity/content-domains;
CB6 https://satsuite.collegeboard.org/media/pdf/assessment-framework-for-digital-sat-suite.pdf (chapter 3, read in part).
Anything not on those pages is marked **[Prepzy proposal]**.

**Structure (CB4, CB6):** two adaptive modules; each module has 27 questions (25 scored, 2 pretest), so 54 per section
(50 scored). Every module draws on all four domains. Each question is a single four-option multiple-choice item with one
keyed answer, attached to a short passage (25 to 150 words) or a pair of passages, or to a table or graph (informational
graphic). Passages come from literature, history and social studies, the humanities, and science. Questions of the same
skill are grouped and run from easiest to hardest; Standard English Conventions questions are ordered by difficulty
only. The page text does not state the total time; it is not used here.

| Domain (CB5, CB6) | Scored questions (CB6) | Share | Skills (CB5) | What each tests (CB6, paraphrased) | Prepzy skill today |
|---|---|---|---|---|---|
| Information and Ideas | 12-14 | about 26% | Central Ideas and Details; Command of Evidence (Textual); Command of Evidence (Quantitative); Inferences | main idea and supporting details; the quotation or finding that best supports or weakens a claim; using a table or graph to complete a claim; the conclusion a text supports | `central_ideas`, `command_evidence_text`, `command_evidence_quant`, `inferences` (`info_ideas` is an umbrella skill with no question type of its own) |
| Craft and Structure | 13-15 | about 28% | Words in Context; Text Structure and Purpose; Cross-Text Connections | the word or phrase that fits meaning and tone; how a text is organised or what a sentence does; a reasonable link between two related texts | `words_context`, `text_structure`, `cross_text` |
| Expression of Ideas | 8-12 | about 20% | Rhetorical Synthesis; Transitions | combining a student's notes to meet a stated goal; the connective that matches the logic between ideas | `rhetorical_synthesis`, `transitions` |
| Standard English Conventions | 11-15 | about 26% | Boundaries; Form, Structure, and Sense | sentence boundaries and punctuation (joins, colons, dashes, commas, apostrophes); agreement, verb tense and form, pronouns, modifiers | `sentence_boundaries`, `punctuation` (Boundaries); `subject_verb_agreement`, `verb_tense`, `pronoun_agreement`, `modifier_placement` (Form, Structure, and Sense) |

**Question types seen in the public practice tests** (abstract specs in `reports/seeds/sat_rw_seeds.jsonl`): word
completion with one blank; main purpose, overall structure and function of an underlined sentence; the other text's
response to a claim; character feeling or attitude; the finding or quotation that supports or weakens a claim; table or
graph lookup and comparison; logical completion; punctuation and verb, pronoun and agreement choices in a blank;
transition word; notes-based goal (emphasise a feature, a similarity, a contrast, an aim, a category).

**Generation rules [Prepzy proposal].** Items are original texts on topics a code step assigns (never the seed's topic),
four options, one key, a named reason each wrong option fails (`eng.reading.*` and `eng.sat.*` misconception ids), and the
entailment contract in `english_reading.py` for reading items. Verbal keys cannot be proven by code, so every item is
labelled "model-generated, model-confirmed (two models), not code-verified". Targets (a proposal, not an exam fact):
at least 20 confirmed items per skill with all three difficulty labels, spread to follow the domain shares above.
