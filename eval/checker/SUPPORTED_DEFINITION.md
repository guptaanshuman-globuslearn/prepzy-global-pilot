# Frozen definition of "supported and readable" (first-wrong-step benchmark)

Version: `fws-supported-2026-11-18.1`
SHA-256 of the definition text: `052959e1ea67fd902871639db134d6f42a756ad7c8b110ad2ff4e4d8503a099a`

Frozen on 18 Nov 2026 in a commit that precedes every first-wrong-step baseline figure (docs/70, Metric dictionary:
"Freeze the definition of supported before evaluation"). The code is `src/prepzy_check/first_wrong_step.py`; the text
below is `DEFINITION_TEXT` there, and `tests/test_v25_first_wrong_step.py` fails if either changes without this file
and the version changing together.

## Definition

A submission is SUPPORTED AND READABLE when all of these hold (inputs and labels only, never a checker result):
 S1. The question's key was verified by code and agreed by the cold verifier (provenance.verified_by_code and
     provenance.verifier_agreed are both true).
 S2. The working has an answer line: some line starts (after non-word characters) with "Answer" or "Final answer".
 S3. Every line before the answer line is a FORMAL line, and for a wrong submission every line up to and
     including the labelled first wrong line is a FORMAL line.
A FORMAL line contains at least one equation run. An equation run is a maximal stretch of numbers (with $ , . % and a
degree sign), single-letter variables (with an optional digit tail, e.g. h1), the words sqrt sin cos tan log ln abs pi,
the operators + - * x / ^ and brackets, and a relation (= < > <= >= != or the approximation, order and not-equal
signs), with an operand on each side of the relation. A run that starts the line with a relation (a chain line such
as "= 30/4") needs an operand only on its right. Words outside the run are allowed (a lead-in such as "Then divide:")
and never make a line unreadable; a relation whose left side is a word ("Favorable outcomes = 5") is not an equation
run. A line with no equation run is prose or a meaning line and is not formal.
The supported subset of ALL wrong submissions is reported next to the all-wrong view and never replaces it.

## Why it is safe against subset-shaping

- It reads only the corpus row (lines, label, provenance). No checker result, verdict, abstention or reason enters it,
  so the subset is identical for every checker version and cannot be reshaped by results.
- It was written before any V1 or V2 first-wrong-step figure was computed for this benchmark; the share of all wrong
  working it covers is reported next to every supported-subset figure, and the all-wrong view (a) is always reported
  beside it.
- Changing it means a new version string and a new hash, and the report must say the subset changed.

## What it is not

It is a structural test on typed, model-written working. It says nothing about handwriting, and a line that passes it can
still be one a checker cannot prove. All working in the corpus is synthetic and model-written.
