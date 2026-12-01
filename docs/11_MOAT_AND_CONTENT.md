# 11 · Moat and content

> Historical record (v2 (0.2), 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## Why this is defensible

A general LLM can be asked to "find the mistake in this working". It will answer confidently,
and sometimes it will be wrong. An independent study, ESTBOOK (Tang et al., arXiv 2505.17056),
evaluated frontier models step by step on SAT, GRE, GMAT, TOEFL and IELTS items. It found models
strong at setting up problems but weaker at later reasoning steps, easily pulled toward
engineered distractors, and below human testers on GMAT Problem Solving, Data Sufficiency and
GRE Numeric Entry. Its own fix was symbolic verification and stepwise constraints. Prepzy Check
is that fix, as a product. (Treat the paper's absolute accuracy numbers with care: it is a
preprint and its decoding settings may understate model accuracy. The direction of the finding,
not the exact gap, is what matters here.)

The moat has four layers. Each gets stronger with use:

1. **Proof-gated verdicts.** "Wrong" needs a SymPy proof or the answer key. Red-team tests run
   on every release. This is the trust promise to students and parents.
2. **Published accuracy.** `benchmark.py` reports five rates per exam area with 95% bounds and
   gates each area separately. Nobody else in this market publishes a false-alarm rate.
3. **Mistake library.** Misconceptions are data with ids, stages and drills. Every "look again"
   case a human reviews can add one, which turns future "look again" results into located traps.
   The library is the long-term data asset; the checks are how it grows.
4. **Content engine.** Templates compute keys, traps and labelled cases. The benchmark and the
   content library are the same asset, built once.

## Content: how to build the library at scale, safely

You said practice questions will be taken from various sources and paraphrased. Do this
carefully, because paraphrasing alone does not make an item yours:

* **Maths and skills are free; a particular question's expression is not.** A reworded item
  that keeps the scenario, numbers, structure and choices is still derived from the original.
  Test owners have litigated over item reuse: ETS sued Kaplan over memorised GRE items and the
  case settled with a payment and an undertaking not to reproduce ETS questions.
* **Never ingest recalled live items, leaked forms or "real exam" dumps.** `provenance.py`
  refuses those source types outright.
* **Adapted items must pass the gate:** wording overlap ≤ 15% (5-grams), none of the source's
  distinctive numbers, fewer than two identical choices, source recorded. Have counsel set the
  thresholds; this is an engineering control, not legal advice.

The recommended order:

1. **Templates first** (`templates.py`). Write one template per skill from the official content
   outlines (public), not from items. Each yields hundreds of original items. Today: 14
   templates, 800+ items across 5 cartridges.
2. **Original authoring** by tutors, using the outlines and the mistake library.
3. **Licensed banks** where a gap remains (record `licence_id`).
4. **Adapted items** only through the provenance gate, with the source text kept for audit.
5. **Student-supplied questions** need no hosting at all: off-bank checking works on whatever
   the student photographs (Bluebook, books, class sheets) without storing the question.

## Adding a template (the main content task)

```python
def _my_skill(rng):
    # 1. sample parameters so the key is clean
    # 2. compute the key by code
    # 3. write 2-3 phrasings
    # 4. compute each misconception's wrong answer and the numbers only it produces
    # 5. return (item, [("clean", lines, None, None), ("shortcut", ...),
    #                   ("flawed", lines, first_wrong_index, misconception_id)])
```

Then register it in `TEMPLATES`, add any new misconception to `misconceptions.py`, and run
`tools benchmark`. A template is done when its area passes the gate.
