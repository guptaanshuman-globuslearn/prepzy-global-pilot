# First-wrong-step baseline: the live typed checker (V1) and Checker V2 .15, side by side

**Everything below is from synthetic, model-written student working on questions that are not in Prepzy's bank (eval/checker/README.md). It is a regression measure on a set the checkers were tuned against, not evidence of real-world reliability. No real student working, and no handwriting, is in it.** Regenerate with `PYTHONPATH=src python scripts/first_wrong_step_baseline.py`; the definitions are pinned by `tests/test_v25_first_wrong_step.py`.

## Summary

Typed working, 4,938 submissions (3,166 wrong, 1,772 right), end to end (view a) and the supported subset (view b, 70.2% (2223/3166; 68.6%-71.8%) of all wrong working):

- **Checker V1 (live path, code only)**: first-line recall 2.4% (75/3166; 1.9%-3.0%) (a), 3.3% (73/2223; 2.6%-4.1%) (b); precision 77.3% (75/97; 67.7%-85.2%) (a); abstention 94.7% (4676/4938; 94.0%-95.3%); wrong verdicts 0.6% (1/158; 0.0%-3.5%); false alarms 59.6% (62/104; 49.5%-69.1%).
- **Checker V1 (live path, with a model extractor and step judge)**: first-line recall 7.7% (244/3166; 6.8%-8.7%) (a), 8.5% (190/2223; 7.4%-9.8%) (b); precision 52.5% (244/465; 47.8%-57.1%) (a); abstention 80.3% (3964/4938; 79.1%-81.4%); wrong verdicts 21.4% (111/519; 17.9%-25.2%); false alarms 19.1% (87/455; 15.6%-23.0%).
- **Checker V2 .15 (final code, rows v2_15_rows.jsonl)**: first-line recall 26.2% (828/3166; 24.6%-27.7%) (a), 32.4% (721/2223; 30.5%-34.4%) (b); precision 98.0% (828/845; 96.8%-98.8%) (a); abstention 10.6% (525/4938; 9.8%-11.5%); wrong verdicts 0.0% (0/3029; 0.0%-0.1%); false alarms 0.0% (0/1384; 0.0%-0.3%).

Proposed release gates (docs/70; product thresholds, not industry standards), checked against Checker V2 .15 on typed working: precision at least 98% (a: 98.0%, b: 97.8%); recall on supported and readable wrong working at least 80% (b: 32.4%); recall per exam at least 75% (see the per-exam table); incorrect accusations none observed (0 wrong verdicts and 0 false alarms, upper bounds 0.12% and 0.27%). The recall gate is not met. The live V1 path has false alarms and wrong verdicts on this corpus (tables and key audit below), so the gates are not met by either path. Figures are from synthetic, model-written working: a regression measure, not real-world reliability.

## 1. Metric dictionary (docs/70, used exactly)

| Metric | Definition | Numerator / denominator / eligible set in this report |
|---|---|---|
| First-line recall | Correctly identified first errors / all eligible actual first errors | numerator: wrong submissions where the checker released an *incorrect* verdict naming exactly the labelled first wrong line; denominator: all wrong submissions with a labelled first wrong line (b: only the supported ones) |
| First-line precision | Correctly identified first errors / all first errors predicted | denominator: every released first-wrong-line prediction on any submission in the eligible set, including a line named on working that is actually right |
| Misconception accuracy | Correctly named misconceptions / adjudicated misconception predictions | adjudicated = a misconception named on a wrong submission where a verdict was released; correct = equals the labelled misconception (a slip has none, so naming one there is incorrect) |
| Abstention rate | Abstentions / all eligible submissions | abstention = any result that is not a released correct or incorrect verdict (needs review, no answer, confirm reading, an error, an explicit abstain); eligible = right and wrong submissions |
| Verdict accuracy | Correct verdicts / all submissions with a verifiable verdict | every submission has a construction label, so all are verifiable; reported end to end (an abstention is not a correct verdict) and, separately, of judged submissions only |

Intervals are exact (Clopper-Pearson) 95% bounds. A line is *found* only when the verdict is *incorrect* and the line number equals the labelled first wrong line. A line shown on a held (needs-review) result is not a verdict and is not counted as found; it is reported separately for V1.

## 2. The frozen definition of supported and readable

Version `fws-supported-2026-11-18.1`, committed in `eval/checker/SUPPORTED_DEFINITION.md` before any figure here was computed. It reads only the corpus row (lines, label, provenance); no checker output enters it, so the subset is identical for every checker and cannot be reshaped by results.

```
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
```

### Share of all wrong working the definition covers

| Set | Wrong working | Supported and readable | Share |
|---|---|---|---|
| typed | 3166 | 2223 | 70.2% (2223/3166; 68.6%-71.8%) |
| typed with OCR-like noise | 845 | 578 | 68.4% (578/845; 65.1%-71.5%) |
| both | 4011 | 2801 | 69.8% (2801/4011; 68.4%-71.3%) |
| typed, gmat_quant | 864 | 651 | 75.3% (651/864; 72.3%-78.2%) |
| typed, gre_quant | 1352 | 911 | 67.4% (911/1352; 64.8%-69.9%) |
| typed, sat_math | 950 | 661 | 69.6% (661/950; 66.5%-72.5%) |

The other wrong working (prose or meaning lines, no answer line) is still in view (a). View (b) is never offered without view (a) and this share.

## 3. Headline: typed working (4,938 submissions), two views side by side

### Checker V1 (live path, code only)

| Metric | (a) End to end: ALL wrong working, unreadable and unsupported included | (b) Supported and readable subset |
|---|---|---|
| First-line recall | 2.4% (75/3166; 1.9%-3.0%) | 3.3% (73/2223; 2.6%-4.1%) |
| First-line precision | 77.3% (75/97; 67.7%-85.2%) | 76.8% (73/95; 67.1%-84.9%) |
| Misconception accuracy | 8.3% (1/12; 0.2%-38.5%) | 10.0% (1/10; 0.3%-44.5%) |
| Abstention rate | 94.7% (4676/4938; 94.0%-95.3%) | 93.0% (3302/3549; 92.2%-93.9%) |
| Verdict accuracy, end to end (abstention = not correct) | 4.0% (199/4938; 3.5%-4.6%) | 5.3% (187/3549; 4.6%-6.1%) |
| Verdict accuracy, of judged submissions | 76.0% (199/262; 70.3%-81.0%) | 75.7% (187/247; 69.9%-80.9%) |
| Wrong verdicts (said right on wrong working), of judged wrong | 0.6% (1/158; 0.0%-3.5%) | 0.7% (1/147; 0.0%-3.7%) |
| False alarms (said wrong on right working), of judged right | 59.6% (62/104; 49.5%-69.1%) | 59.0% (59/100; 48.7%-68.7%) |
| A line named that is not the labelled first wrong line, of lines named | 22.7% (22/97; 14.8%-32.3%) | 23.2% (22/95; 15.1%-32.9%) |
| Misconception named correctly, of wrong working with a labelled misconception | 0.1% (1/1462; 0.0%-0.4%) | 0.1% (1/928; 0.0%-0.6%) |
| Eligible set | 4938 submissions (3166 wrong, 1772 right) | 3549 submissions (2223 wrong, 1326 right) |

| Exam | Wrong working | Recall (a) | Recall (b) supported | Precision (a) | Precision (b) | Abstention (a) |
|---|---|---|---|---|---|---|
| gmat_quant | 864 | 0.0% (0/864; 0.0%-0.4%) | 0.0% (0/651; 0.0%-0.6%) | n/a (0) | n/a (0) | 99.9% (1327/1328; 99.6%-100.0%) |
| gre_quant | 1352 | 2.7% (37/1352; 1.9%-3.8%) | 4.0% (36/911; 2.8%-5.4%) | 66.1% (37/56; 52.2%-78.2%) | 65.5% (36/55; 51.4%-77.8%) | 94.9% (1981/2088; 93.8%-95.8%) |
| sat_math | 950 | 4.0% (38/950; 2.8%-5.4%) | 5.6% (37/661; 4.0%-7.6%) | 92.7% (38/41; 80.1%-98.5%) | 92.5% (37/40; 79.6%-98.4%) | 89.9% (1368/1522; 88.3%-91.4%) |

| Error category (level 2) | Wrong working | Supported | Recall (a) | Recall (b) supported |
|---|---|---|---|---|
| arithmetic | 845 | 644 | 4.1% (35/845; 2.9%-5.7%) | 5.1% (33/644; 3.6%-7.1%) |
| conceptual | 1462 | 928 | 0.8% (11/1462; 0.4%-1.3%) | 1.2% (11/928; 0.6%-2.1%) |
| logical reasoning (dropped condition) | 7 | 7 | 28.6% (2/7; 3.7%-71.0%) | 28.6% (2/7; 3.7%-71.0%) |
| misread a question number | 417 | 308 | 1.2% (5/417; 0.4%-2.8%) | 1.6% (5/308; 0.5%-3.7%) |
| sign | 14 | 14 | 71.4% (10/14; 41.9%-91.6%) | 71.4% (10/14; 41.9%-91.6%) |
| transposition (copying) | 7 | 7 | 71.4% (5/7; 29.0%-96.3%) | 71.4% (5/7; 29.0%-96.3%) |
| wrong formula | 414 | 315 | 1.7% (7/414; 0.7%-3.5%) | 2.2% (7/315; 0.9%-4.5%) |

V1 detail (typed): checker errors (an exception, no result) 22 rows on 2 distinct questions, counted as abstentions; lines named by basis {'look_again': 46, 'proof': 51}; correct lines by basis {'proof': 51, 'look_again': 24}; false alarms 62, of which 10 are rows whose label is right only by luck (a false line reaching the right answer); a held (needs-review) result showed a line on 836 rows, the labelled line on 787 of the wrong ones (not counted as found).

Beyond the dictionary, counting any line V1 shows the student (a verdict line or a held "take another look" hint) as a prediction: recall 27.2% (862/3166; 25.7%-28.8%); precision 92.4% (862/933; 90.5%-94.0%). A hint is not a verdict and carries no proof, so it is not in the dictionary figures above.

V1 key audit (typed): 4680 of 4938 submissions had no key (extraction abstained, so V1 checks lines without a key); distinct questions resolved to a key: 22, by extractor and correctness against the corpus key {'rules:WRONG key': 13, 'rules:right key': 9}; rows {'rules:WRONG key': 155, 'rules:right key': 103}; false alarms that came from a wrong key 62; wrong verdicts that came from a wrong key 1.

### Checker V1 (live path, with a model extractor and step judge)

| Metric | (a) End to end: ALL wrong working, unreadable and unsupported included | (b) Supported and readable subset |
|---|---|---|
| First-line recall | 7.7% (244/3166; 6.8%-8.7%) | 8.5% (190/2223; 7.4%-9.8%) |
| First-line precision | 52.5% (244/465; 47.8%-57.1%) | 51.8% (190/367; 46.5%-57.0%) |
| Misconception accuracy | 8.3% (1/12; 0.2%-38.5%) | 10.0% (1/10; 0.3%-44.5%) |
| Abstention rate | 80.3% (3964/4938; 79.1%-81.4%) | 76.7% (2722/3549; 75.3%-78.1%) |
| Verdict accuracy, end to end (abstention = not correct) | 15.7% (776/4938; 14.7%-16.8%) | 18.1% (643/3549; 16.9%-19.4%) |
| Verdict accuracy, of judged submissions | 79.7% (776/974; 77.0%-82.2%) | 77.8% (643/827; 74.8%-80.5%) |
| Wrong verdicts (said right on wrong working), of judged wrong | 21.4% (111/519; 17.9%-25.2%) | 26.0% (109/420; 21.8%-30.4%) |
| False alarms (said wrong on right working), of judged right | 19.1% (87/455; 15.6%-23.0%) | 18.4% (75/407; 14.8%-22.5%) |
| A line named that is not the labelled first wrong line, of lines named | 47.5% (221/465; 42.9%-52.2%) | 48.2% (177/367; 43.0%-53.5%) |
| Misconception named correctly, of wrong working with a labelled misconception | 0.1% (1/1462; 0.0%-0.4%) | 0.1% (1/928; 0.0%-0.6%) |
| Eligible set | 4938 submissions (3166 wrong, 1772 right) | 3549 submissions (2223 wrong, 1326 right) |

| Exam | Wrong working | Recall (a) | Recall (b) supported | Precision (a) | Precision (b) | Abstention (a) |
|---|---|---|---|---|---|---|
| gmat_quant | 864 | 0.0% (0/864; 0.0%-0.4%) | 0.0% (0/651; 0.0%-0.6%) | n/a (0) | n/a (0) | 91.9% (1221/1328; 90.3%-93.4%) |
| gre_quant | 1352 | 10.4% (141/1352; 8.9%-12.2%) | 11.6% (106/911; 9.6%-13.9%) | 56.0% (141/252; 49.6%-62.2%) | 56.7% (106/187; 49.3%-63.9%) | 77.5% (1618/2088; 75.6%-79.3%) |
| sat_math | 950 | 10.8% (103/950; 8.9%-13.0%) | 12.7% (84/661; 10.3%-15.5%) | 48.4% (103/213; 41.5%-55.3%) | 46.7% (84/180; 39.2%-54.2%) | 73.9% (1125/1522; 71.6%-76.1%) |

| Error category (level 2) | Wrong working | Supported | Recall (a) | Recall (b) supported |
|---|---|---|---|---|
| arithmetic | 845 | 644 | 9.8% (83/845; 7.9%-12.0%) | 11.0% (71/644; 8.7%-13.7%) |
| conceptual | 1462 | 928 | 6.6% (97/1462; 5.4%-8.0%) | 6.8% (63/928; 5.3%-8.6%) |
| logical reasoning (dropped condition) | 7 | 7 | 71.4% (5/7; 29.0%-96.3%) | 71.4% (5/7; 29.0%-96.3%) |
| misread a question number | 417 | 308 | 3.8% (16/417; 2.2%-6.2%) | 4.5% (14/308; 2.5%-7.5%) |
| sign | 14 | 14 | 78.6% (11/14; 49.2%-95.3%) | 78.6% (11/14; 49.2%-95.3%) |
| transposition (copying) | 7 | 7 | 71.4% (5/7; 29.0%-96.3%) | 71.4% (5/7; 29.0%-96.3%) |
| wrong formula | 414 | 315 | 6.5% (27/414; 4.3%-9.3%) | 6.7% (21/315; 4.2%-10.0%) |

V1 detail (typed): checker errors (an exception, no result) 22 rows on 2 distinct questions, counted as abstentions; lines named by basis {'look_again': 318, 'proof': 147}; correct lines by basis {'proof': 122, 'look_again': 122}; false alarms 87, of which 11 are rows whose label is right only by luck (a false line reaching the right answer); a held (needs-review) result showed a line on 2689 rows, the labelled line on 1581 of the wrong ones (not counted as found).

Beyond the dictionary, counting any line V1 shows the student (a verdict line or a held "take another look" hint) as a prediction: recall 57.6% (1825/3166; 55.9%-59.4%); precision 57.9% (1825/3154; 56.1%-59.6%). A hint is not a verdict and carries no proof, so it is not in the dictionary figures above.

V1 key audit (typed): 4277 of 4938 submissions had no key (extraction abstained, so V1 checks lines without a key); distinct questions resolved to a key: 58, by extractor and correctness against the corpus key {'llm:WRONG key': 6, 'llm:right key': 30, 'rules:WRONG key': 13, 'rules:right key': 9}; rows {'llm:WRONG key': 66, 'llm:right key': 337, 'rules:WRONG key': 155, 'rules:right key': 103}; false alarms that came from a wrong key 86; wrong verdicts that came from a wrong key 1.

### Checker V2 .15 (final code, rows v2_15_rows.jsonl)

| Metric | (a) End to end: ALL wrong working, unreadable and unsupported included | (b) Supported and readable subset |
|---|---|---|
| First-line recall | 26.2% (828/3166; 24.6%-27.7%) | 32.4% (721/2223; 30.5%-34.4%) |
| First-line precision | 98.0% (828/845; 96.8%-98.8%) | 97.8% (721/737; 96.5%-98.8%) |
| Misconception accuracy | 31.4% (269/858; 28.3%-34.6%) | 25.6% (148/579; 22.1%-29.3%) |
| Abstention rate | 10.6% (525/4938; 9.8%-11.5%) | 7.2% (257/3549; 6.4%-8.1%) |
| Verdict accuracy, end to end (abstention = not correct) | 89.4% (4413/4938; 88.5%-90.2%) | 92.8% (3292/3549; 91.9%-93.6%) |
| Verdict accuracy, of judged submissions | 100.0% (4413/4413; 99.9%-100.0%) | 100.0% (3292/3292; 99.9%-100.0%) |
| Wrong verdicts (said right on wrong working), of judged wrong | 0.0% (0/3029; 0.0%-0.1%) | 0.0% (0/2139; 0.0%-0.2%) |
| False alarms (said wrong on right working), of judged right | 0.0% (0/1384; 0.0%-0.3%) | 0.0% (0/1153; 0.0%-0.3%) |
| A line named that is not the labelled first wrong line, of lines named | 2.0% (17/845; 1.2%-3.2%) | 2.2% (16/737; 1.2%-3.5%) |
| Misconception named correctly, of wrong working with a labelled misconception | 18.4% (269/1462; 16.4%-20.5%) | 15.9% (148/928; 13.6%-18.5%) |
| Eligible set | 4938 submissions (3166 wrong, 1772 right) | 3549 submissions (2223 wrong, 1326 right) |

| Exam | Wrong working | Recall (a) | Recall (b) supported | Precision (a) | Precision (b) | Abstention (a) |
|---|---|---|---|---|---|---|
| gmat_quant | 864 | 36.1% (312/864; 32.9%-39.4%) | 44.7% (291/651; 40.8%-48.6%) | 96.6% (312/323; 94.0%-98.3%) | 96.7% (291/301; 94.0%-98.4%) | 5.1% (68/1328; 4.0%-6.4%) |
| gre_quant | 1352 | 24.0% (324/1352; 21.7%-26.3%) | 29.4% (268/911; 26.5%-32.5%) | 98.5% (324/329; 96.5%-99.5%) | 98.2% (268/273; 95.8%-99.4%) | 11.8% (246/2088; 10.4%-13.2%) |
| sat_math | 950 | 20.2% (192/950; 17.7%-22.9%) | 24.5% (162/661; 21.3%-28.0%) | 99.5% (192/193; 97.1%-100.0%) | 99.4% (162/163; 96.6%-100.0%) | 13.9% (211/1522; 12.2%-15.7%) |

| Error category (level 2) | Wrong working | Supported | Recall (a) | Recall (b) supported |
|---|---|---|---|---|
| arithmetic | 845 | 644 | 71.0% (600/845; 67.8%-74.0%) | 77.8% (501/644; 74.4%-80.9%) |
| conceptual | 1462 | 928 | 9.8% (143/1462; 8.3%-11.4%) | 14.9% (138/928; 12.6%-17.3%) |
| logical reasoning (dropped condition) | 7 | 7 | 42.9% (3/7; 9.9%-81.6%) | 42.9% (3/7; 9.9%-81.6%) |
| misread a question number | 417 | 308 | 2.6% (11/417; 1.3%-4.7%) | 3.6% (11/308; 1.8%-6.3%) |
| sign | 14 | 14 | 92.9% (13/14; 66.1%-99.8%) | 92.9% (13/14; 66.1%-99.8%) |
| transposition (copying) | 7 | 7 | 85.7% (6/7; 42.1%-99.6%) | 85.7% (6/7; 42.1%-99.6%) |
| wrong formula | 414 | 315 | 12.6% (52/414; 9.5%-16.1%) | 15.6% (49/315; 11.7%-20.0%) |

### Checker V2 .15 earlier strong snapshot (rows v2_15_strong_rows.jsonl)

| Metric | (a) End to end: ALL wrong working, unreadable and unsupported included | (b) Supported and readable subset |
|---|---|---|
| First-line recall | 25.7% (814/3166; 24.2%-27.3%) | 32.0% (711/2223; 30.0%-34.0%) |
| First-line precision | 97.8% (814/832; 96.6%-98.7%) | 97.8% (711/727; 96.5%-98.7%) |
| Misconception accuracy | 31.3% (268/857; 28.2%-34.5%) | 25.6% (148/579; 22.1%-29.3%) |
| Abstention rate | 12.7% (628/4938; 11.8%-13.7%) | 9.0% (320/3549; 8.1%-10.0%) |
| Verdict accuracy, end to end (abstention = not correct) | 87.3% (4310/4938; 86.3%-88.2%) | 91.0% (3229/3549; 90.0%-91.9%) |
| Verdict accuracy, of judged submissions | 100.0% (4310/4310; 99.9%-100.0%) | 100.0% (3229/3229; 99.9%-100.0%) |
| Wrong verdicts (said right on wrong working), of judged wrong | 0.0% (0/3029; 0.0%-0.1%) | 0.0% (0/2139; 0.0%-0.2%) |
| False alarms (said wrong on right working), of judged right | 0.0% (0/1281; 0.0%-0.3%) | 0.0% (0/1090; 0.0%-0.3%) |
| A line named that is not the labelled first wrong line, of lines named | 2.2% (18/832; 1.3%-3.4%) | 2.2% (16/727; 1.3%-3.5%) |
| Misconception named correctly, of wrong working with a labelled misconception | 18.3% (268/1462; 16.4%-20.4%) | 15.9% (148/928; 13.6%-18.5%) |
| Eligible set | 4938 submissions (3166 wrong, 1772 right) | 3549 submissions (2223 wrong, 1326 right) |

| Exam | Wrong working | Recall (a) | Recall (b) supported | Precision (a) | Precision (b) | Abstention (a) |
|---|---|---|---|---|---|---|
| gmat_quant | 864 | 35.2% (304/864; 32.0%-38.5%) | 43.0% (280/651; 39.2%-46.9%) | 96.2% (304/316; 93.5%-98.0%) | 96.6% (280/290; 93.8%-98.3%) | 7.6% (101/1328; 6.2%-9.2%) |
| gre_quant | 1352 | 23.7% (320/1352; 21.4%-26.0%) | 29.5% (269/911; 26.6%-32.6%) | 98.5% (320/325; 96.4%-99.5%) | 98.2% (269/274; 95.8%-99.4%) | 13.0% (272/2088; 11.6%-14.5%) |
| sat_math | 950 | 20.0% (190/950; 17.5%-22.7%) | 24.5% (162/661; 21.3%-28.0%) | 99.5% (190/191; 97.1%-100.0%) | 99.4% (162/163; 96.6%-100.0%) | 16.8% (255/1522; 14.9%-18.7%) |

| Error category (level 2) | Wrong working | Supported | Recall (a) | Recall (b) supported |
|---|---|---|---|---|
| arithmetic | 845 | 644 | 70.1% (592/845; 66.8%-73.1%) | 77.2% (497/644; 73.7%-80.4%) |
| conceptual | 1462 | 928 | 9.6% (140/1462; 8.1%-11.2%) | 14.5% (135/928; 12.3%-17.0%) |
| logical reasoning (dropped condition) | 7 | 7 | 42.9% (3/7; 9.9%-81.6%) | 42.9% (3/7; 9.9%-81.6%) |
| misread a question number | 417 | 308 | 2.6% (11/417; 1.3%-4.7%) | 3.6% (11/308; 1.8%-6.3%) |
| sign | 14 | 14 | 92.9% (13/14; 66.1%-99.8%) | 92.9% (13/14; 66.1%-99.8%) |
| transposition (copying) | 7 | 7 | 85.7% (6/7; 42.1%-99.6%) | 85.7% (6/7; 42.1%-99.6%) |
| wrong formula | 414 | 315 | 11.8% (49/414; 8.9%-15.3%) | 14.6% (46/315; 10.9%-19.0%) |

## 4. Typed with OCR-like noise (1,712 submissions; V1 with a model was not run on these)

### Checker V1 (live path, code only)

| Metric | (a) End to end: ALL wrong working, unreadable and unsupported included | (b) Supported and readable subset |
|---|---|---|
| First-line recall | 1.8% (15/845; 1.0%-2.9%) | 2.6% (15/578; 1.5%-4.2%) |
| First-line precision | 62.5% (15/24; 40.6%-81.2%) | 62.5% (15/24; 40.6%-81.2%) |
| Misconception accuracy | 0.0% (0/2; 0.0%-84.2%) | 0.0% (0/2; 0.0%-84.2%) |
| Abstention rate | 94.7% (1622/1712; 93.6%-95.8%) | 93.0% (1147/1233; 91.5%-94.4%) |
| Verdict accuracy, end to end (abstention = not correct) | 3.7% (63/1712; 2.8%-4.7%) | 4.8% (59/1233; 3.7%-6.1%) |
| Verdict accuracy, of judged submissions | 70.0% (63/90; 59.4%-79.2%) | 68.6% (59/86; 57.7%-78.2%) |
| Wrong verdicts (said right on wrong working), of judged wrong | 0.0% (0/43; 0.0%-8.2%) | 0.0% (0/40; 0.0%-8.8%) |
| False alarms (said wrong on right working), of judged right | 57.4% (27/47; 42.2%-71.7%) | 58.7% (27/46; 43.2%-73.0%) |
| A line named that is not the labelled first wrong line, of lines named | 37.5% (9/24; 18.8%-59.4%) | 37.5% (9/24; 18.8%-59.4%) |
| Misconception named correctly, of wrong working with a labelled misconception | 0.0% (0/419; 0.0%-0.9%) | 0.0% (0/265; 0.0%-1.4%) |
| Eligible set | 1712 submissions (845 wrong, 867 right) | 1233 submissions (578 wrong, 655 right) |

### Checker V2 .15 (final code, rows v2_15_rows.jsonl)

| Metric | (a) End to end: ALL wrong working, unreadable and unsupported included | (b) Supported and readable subset |
|---|---|---|
| First-line recall | 9.1% (77/845; 7.3%-11.3%) | 12.3% (71/578; 9.7%-15.2%) |
| First-line precision | 97.5% (77/79; 91.2%-99.7%) | 97.3% (71/73; 90.5%-99.7%) |
| Misconception accuracy | 31.9% (72/226; 25.8%-38.4%) | 25.9% (38/147; 19.0%-33.7%) |
| Abstention rate | 16.1% (275/1712; 14.4%-17.9%) | 11.1% (137/1233; 9.4%-13.0%) |
| Verdict accuracy, end to end (abstention = not correct) | 83.9% (1437/1712; 82.1%-85.6%) | 88.9% (1096/1233; 87.0%-90.6%) |
| Verdict accuracy, of judged submissions | 100.0% (1437/1437; 99.7%-100.0%) | 100.0% (1096/1096; 99.7%-100.0%) |
| Wrong verdicts (said right on wrong working), of judged wrong | 0.0% (0/806; 0.0%-0.5%) | 0.0% (0/556; 0.0%-0.7%) |
| False alarms (said wrong on right working), of judged right | 0.0% (0/631; 0.0%-0.6%) | 0.0% (0/540; 0.0%-0.7%) |
| A line named that is not the labelled first wrong line, of lines named | 2.5% (2/79; 0.3%-8.8%) | 2.7% (2/73; 0.3%-9.5%) |
| Misconception named correctly, of wrong working with a labelled misconception | 17.2% (72/419; 13.7%-21.1%) | 14.3% (38/265; 10.4%-19.1%) |
| Eligible set | 1712 submissions (845 wrong, 867 right) | 1233 submissions (578 wrong, 655 right) |

## 5. Four-level error taxonomy on every wrong submission

Level 1 input problem (from the corpus row; handwriting does not occur here): transcription noise, incomplete working, prose or meaning line (fails the frozen readability test), key unverified, or readable typed working. One category per row, in that priority. Level 2 mathematical error: the construction label (arithmetic, sign, transposition, distribution, conceptual, wrong formula, logical reasoning, plus the corpus's own *misread a question number*). Level 3 checker outcome: correct line identified, **wrong line identified** (its own outcome), no line identified, abstained, incorrect verdict. Level 4 misconception: correct, incorrect, none identified. The family is the corpus *skill*. *Correct line identified* is shown in every table so each denominator is visible; the failed cases are everything else.

### Checker V1 (live path, code only): typed

Wrong working: 3166. Level 3 totals: correct line identified 75, wrong line identified 4, no line identified 78, abstained 3008, incorrect verdict (said the working is right) 1.

**By exam**

| Exam | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| gmat_quant | 864 | 0 (0%) | 0 (0%) | 0 (0%) | 864 (100%) | 0 (0%) |
| gre_quant | 1352 | 37 (3%) | 3 (0%) | 29 (2%) | 1282 (95%) | 1 (0%) |
| sat_math | 950 | 38 (4%) | 1 (0%) | 49 (5%) | 862 (91%) | 0 (0%) |

**By level 1 (input problem)**

| Input problem | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| incomplete working (no answer line) | 19 | 0 (0%) | 0 (0%) | 0 (0%) | 19 (100%) | 0 (0%) |
| prose or meaning line (no equation to check) | 924 | 2 (0%) | 0 (0%) | 9 (1%) | 913 (99%) | 0 (0%) |
| readable typed working | 2223 | 73 (3%) | 4 (0%) | 69 (3%) | 2076 (93%) | 1 (0%) |

**By level 2 (mathematical error)**

| Error | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| arithmetic | 845 | 35 (4%) | 0 (0%) | 9 (1%) | 801 (95%) | 0 (0%) |
| conceptual | 1462 | 11 (1%) | 0 (0%) | 36 (2%) | 1415 (97%) | 0 (0%) |
| logical reasoning (dropped condition) | 7 | 2 (29%) | 0 (0%) | 3 (43%) | 1 (14%) | 1 (14%) |
| misread a question number | 417 | 5 (1%) | 2 (0%) | 15 (4%) | 395 (95%) | 0 (0%) |
| sign | 14 | 10 (71%) | 0 (0%) | 2 (14%) | 2 (14%) | 0 (0%) |
| transposition (copying) | 7 | 5 (71%) | 1 (14%) | 0 (0%) | 1 (14%) | 0 (0%) |
| wrong formula | 414 | 7 (2%) | 1 (0%) | 13 (3%) | 393 (95%) | 0 (0%) |

**Level 1 by level 2, failed cases only**

| Input problem | Failed total | arithmetic | conceptual | logical reasoning (dropped condition) | misread a question number | sign | transposition (copying) | wrong formula |
|---|---|---|---|---|---|---|---|---|
| incomplete working (no answer line) | 19 | 0 | 17 | 0 | 1 | 0 | 0 | 1 |
| prose or meaning line (no equation to check) | 922 | 199 | 517 | 0 | 108 | 0 | 0 | 98 |
| readable typed working | 2150 | 611 | 917 | 5 | 303 | 4 | 2 | 308 |

**Level 3 by level 4 (misconception), failed cases only**

| Checker outcome | Failed total | correct | incorrect | none identified |
|---|---|---|---|---|
| abstained | 3008 | 0 | 0 | 3008 |
| incorrect verdict (said the working is right) | 1 | 0 | 0 | 1 |
| no line identified | 78 | 1 | 5 | 72 |
| wrong line identified | 4 | 0 | 1 | 3 |

**By family (the corpus skill, within its exam)**

| Family | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| gmat_quant: exponents_roots | 194 | 0 (0%) | 0 (0%) | 0 (0%) | 194 (100%) | 0 (0%) |
| gmat_quant: number_properties | 240 | 0 (0%) | 0 (0%) | 0 (0%) | 240 (100%) | 0 (0%) |
| gmat_quant: percents | 132 | 0 (0%) | 0 (0%) | 0 (0%) | 132 (100%) | 0 (0%) |
| gmat_quant: ratios_rates | 138 | 0 (0%) | 0 (0%) | 0 (0%) | 138 (100%) | 0 (0%) |
| gmat_quant: statistics | 113 | 0 (0%) | 0 (0%) | 0 (0%) | 113 (100%) | 0 (0%) |
| gmat_quant: word_problems | 47 | 0 (0%) | 0 (0%) | 0 (0%) | 47 (100%) | 0 (0%) |
| gre_quant: algebraic_comparison | 56 | 33 (59%) | 2 (4%) | 12 (21%) | 8 (14%) | 1 (2%) |
| gre_quant: averages | 51 | 0 (0%) | 0 (0%) | 0 (0%) | 51 (100%) | 0 (0%) |
| gre_quant: circles | 67 | 0 (0%) | 0 (0%) | 0 (0%) | 67 (100%) | 0 (0%) |
| gre_quant: data_interpretation | 96 | 0 (0%) | 0 (0%) | 0 (0%) | 96 (100%) | 0 (0%) |
| gre_quant: fractions_percents | 75 | 0 (0%) | 0 (0%) | 0 (0%) | 75 (100%) | 0 (0%) |
| gre_quant: integers_divisibility | 108 | 1 (1%) | 0 (0%) | 7 (6%) | 100 (93%) | 0 (0%) |
| gre_quant: median_mode_range | 106 | 0 (0%) | 0 (0%) | 0 (0%) | 106 (100%) | 0 (0%) |
| gre_quant: percent_change | 14 | 3 (21%) | 1 (7%) | 10 (71%) | 0 (0%) | 0 (0%) |
| gre_quant: primes_factors | 150 | 0 (0%) | 0 (0%) | 0 (0%) | 150 (100%) | 0 (0%) |
| gre_quant: probability | 172 | 0 (0%) | 0 (0%) | 0 (0%) | 172 (100%) | 0 (0%) |
| gre_quant: quadratic_equations | 20 | 0 (0%) | 0 (0%) | 0 (0%) | 20 (100%) | 0 (0%) |
| gre_quant: quadrilaterals | 86 | 0 (0%) | 0 (0%) | 0 (0%) | 86 (100%) | 0 (0%) |
| gre_quant: solids | 100 | 0 (0%) | 0 (0%) | 0 (0%) | 100 (100%) | 0 (0%) |
| gre_quant: statistics_sets | 56 | 0 (0%) | 0 (0%) | 0 (0%) | 56 (100%) | 0 (0%) |
| gre_quant: triangles | 74 | 0 (0%) | 0 (0%) | 0 (0%) | 74 (100%) | 0 (0%) |
| gre_quant: word_problems_arithmetic | 121 | 0 (0%) | 0 (0%) | 0 (0%) | 121 (100%) | 0 (0%) |
| sat_math: center_spread | 62 | 0 (0%) | 0 (0%) | 0 (0%) | 62 (100%) | 0 (0%) |
| sat_math: circles | 71 | 0 (0%) | 0 (0%) | 0 (0%) | 71 (100%) | 0 (0%) |
| sat_math: equivalent_expressions | 64 | 0 (0%) | 0 (0%) | 0 (0%) | 64 (100%) | 0 (0%) |
| sat_math: exponential_equations | 8 | 0 (0%) | 0 (0%) | 0 (0%) | 8 (100%) | 0 (0%) |
| sat_math: linear_functions | 103 | 17 (17%) | 1 (1%) | 34 (33%) | 51 (50%) | 0 (0%) |
| sat_math: linear_inequalities | 48 | 10 (21%) | 0 (0%) | 11 (23%) | 27 (56%) | 0 (0%) |
| sat_math: lines_angles | 102 | 0 (0%) | 0 (0%) | 0 (0%) | 102 (100%) | 0 (0%) |
| sat_math: nonlinear_functions | 102 | 11 (11%) | 0 (0%) | 4 (4%) | 87 (85%) | 0 (0%) |
| sat_math: percentages | 82 | 0 (0%) | 0 (0%) | 0 (0%) | 82 (100%) | 0 (0%) |
| sat_math: probability | 169 | 0 (0%) | 0 (0%) | 0 (0%) | 169 (100%) | 0 (0%) |
| sat_math: quadratics | 13 | 0 (0%) | 0 (0%) | 0 (0%) | 13 (100%) | 0 (0%) |
| sat_math: ratios_rates | 21 | 0 (0%) | 0 (0%) | 0 (0%) | 21 (100%) | 0 (0%) |
| sat_math: right_triangles | 26 | 0 (0%) | 0 (0%) | 0 (0%) | 26 (100%) | 0 (0%) |
| sat_math: trigonometry | 79 | 0 (0%) | 0 (0%) | 0 (0%) | 79 (100%) | 0 (0%) |

### Checker V1 (live path, code only): typed_ocr_noise

Wrong working: 845. Level 3 totals: correct line identified 15, wrong line identified 0, no line identified 28, abstained 802, incorrect verdict (said the working is right) 0.

**By exam**

| Exam | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| gmat_quant | 228 | 0 (0%) | 0 (0%) | 0 (0%) | 228 (100%) | 0 (0%) |
| gre_quant | 359 | 7 (2%) | 0 (0%) | 11 (3%) | 341 (95%) | 0 (0%) |
| sat_math | 258 | 8 (3%) | 0 (0%) | 17 (7%) | 233 (90%) | 0 (0%) |

**By level 1 (input problem)**

| Input problem | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| transcription noise (OCR-like) | 845 | 15 (2%) | 0 (0%) | 28 (3%) | 802 (95%) | 0 (0%) |

### Checker V1 (live path, with a model extractor and step judge): typed

Wrong working: 3166. Level 3 totals: correct line identified 244, wrong line identified 143, no line identified 21, abstained 2647, incorrect verdict (said the working is right) 111.

**By exam**

| Exam | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| gmat_quant | 864 | 0 (0%) | 0 (0%) | 0 (0%) | 825 (95%) | 39 (5%) |
| gre_quant | 1352 | 141 (10%) | 73 (5%) | 9 (1%) | 1085 (80%) | 44 (3%) |
| sat_math | 950 | 103 (11%) | 70 (7%) | 12 (1%) | 737 (78%) | 28 (3%) |

**By level 1 (input problem)**

| Input problem | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| incomplete working (no answer line) | 19 | 1 (5%) | 0 (0%) | 0 (0%) | 18 (95%) | 0 (0%) |
| prose or meaning line (no equation to check) | 924 | 53 (6%) | 34 (4%) | 9 (1%) | 826 (89%) | 2 (0%) |
| readable typed working | 2223 | 190 (9%) | 109 (5%) | 12 (1%) | 1803 (81%) | 109 (5%) |

**By level 2 (mathematical error)**

| Error | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| arithmetic | 845 | 83 (10%) | 26 (3%) | 5 (1%) | 731 (87%) | 0 (0%) |
| conceptual | 1462 | 97 (7%) | 52 (4%) | 9 (1%) | 1267 (87%) | 37 (3%) |
| logical reasoning (dropped condition) | 7 | 5 (71%) | 0 (0%) | 0 (0%) | 1 (14%) | 1 (14%) |
| misread a question number | 417 | 16 (4%) | 39 (9%) | 2 (0%) | 320 (77%) | 40 (10%) |
| sign | 14 | 11 (79%) | 1 (7%) | 0 (0%) | 2 (14%) | 0 (0%) |
| transposition (copying) | 7 | 5 (71%) | 1 (14%) | 0 (0%) | 1 (14%) | 0 (0%) |
| wrong formula | 414 | 27 (7%) | 24 (6%) | 5 (1%) | 325 (79%) | 33 (8%) |

**Level 1 by level 2, failed cases only**

| Input problem | Failed total | arithmetic | conceptual | logical reasoning (dropped condition) | misread a question number | sign | transposition (copying) | wrong formula |
|---|---|---|---|---|---|---|---|---|
| incomplete working (no answer line) | 18 | 0 | 16 | 0 | 1 | 0 | 0 | 1 |
| prose or meaning line (no equation to check) | 871 | 189 | 484 | 0 | 106 | 0 | 0 | 92 |
| readable typed working | 2033 | 573 | 865 | 2 | 294 | 3 | 2 | 294 |

**Level 3 by level 4 (misconception), failed cases only**

| Checker outcome | Failed total | correct | incorrect | none identified |
|---|---|---|---|---|
| abstained | 2647 | 0 | 0 | 2647 |
| incorrect verdict (said the working is right) | 111 | 0 | 0 | 111 |
| no line identified | 21 | 0 | 3 | 18 |
| wrong line identified | 143 | 0 | 4 | 139 |

**By family (the corpus skill, within its exam)**

| Family | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| gmat_quant: exponents_roots | 194 | 0 (0%) | 0 (0%) | 0 (0%) | 194 (100%) | 0 (0%) |
| gmat_quant: number_properties | 240 | 0 (0%) | 0 (0%) | 0 (0%) | 237 (99%) | 3 (1%) |
| gmat_quant: percents | 132 | 0 (0%) | 0 (0%) | 0 (0%) | 120 (91%) | 12 (9%) |
| gmat_quant: ratios_rates | 138 | 0 (0%) | 0 (0%) | 0 (0%) | 130 (94%) | 8 (6%) |
| gmat_quant: statistics | 113 | 0 (0%) | 0 (0%) | 0 (0%) | 103 (91%) | 10 (9%) |
| gmat_quant: word_problems | 47 | 0 (0%) | 0 (0%) | 0 (0%) | 41 (87%) | 6 (13%) |
| gre_quant: algebraic_comparison | 56 | 40 (71%) | 6 (11%) | 1 (2%) | 8 (14%) | 1 (2%) |
| gre_quant: averages | 51 | 4 (8%) | 3 (6%) | 0 (0%) | 42 (82%) | 2 (4%) |
| gre_quant: circles | 67 | 11 (16%) | 3 (4%) | 0 (0%) | 52 (78%) | 1 (1%) |
| gre_quant: data_interpretation | 96 | 4 (4%) | 2 (2%) | 0 (0%) | 83 (86%) | 7 (7%) |
| gre_quant: fractions_percents | 75 | 18 (24%) | 3 (4%) | 1 (1%) | 48 (64%) | 5 (7%) |
| gre_quant: integers_divisibility | 108 | 4 (4%) | 4 (4%) | 0 (0%) | 98 (91%) | 2 (2%) |
| gre_quant: median_mode_range | 106 | 6 (6%) | 2 (2%) | 0 (0%) | 94 (89%) | 4 (4%) |
| gre_quant: percent_change | 14 | 10 (71%) | 1 (7%) | 3 (21%) | 0 (0%) | 0 (0%) |
| gre_quant: primes_factors | 150 | 6 (4%) | 8 (5%) | 2 (1%) | 134 (89%) | 0 (0%) |
| gre_quant: probability | 172 | 6 (3%) | 2 (1%) | 0 (0%) | 164 (95%) | 0 (0%) |
| gre_quant: quadratic_equations | 20 | 0 (0%) | 0 (0%) | 0 (0%) | 20 (100%) | 0 (0%) |
| gre_quant: quadrilaterals | 86 | 7 (8%) | 7 (8%) | 1 (1%) | 65 (76%) | 6 (7%) |
| gre_quant: solids | 100 | 2 (2%) | 5 (5%) | 0 (0%) | 90 (90%) | 3 (3%) |
| gre_quant: statistics_sets | 56 | 6 (11%) | 10 (18%) | 0 (0%) | 39 (70%) | 1 (2%) |
| gre_quant: triangles | 74 | 0 (0%) | 0 (0%) | 0 (0%) | 74 (100%) | 0 (0%) |
| gre_quant: word_problems_arithmetic | 121 | 17 (14%) | 17 (14%) | 1 (1%) | 74 (61%) | 12 (10%) |
| sat_math: center_spread | 62 | 2 (3%) | 2 (3%) | 4 (6%) | 50 (81%) | 4 (6%) |
| sat_math: circles | 71 | 11 (15%) | 8 (11%) | 0 (0%) | 51 (72%) | 1 (1%) |
| sat_math: equivalent_expressions | 64 | 3 (5%) | 3 (5%) | 0 (0%) | 58 (91%) | 0 (0%) |
| sat_math: exponential_equations | 8 | 7 (88%) | 1 (12%) | 0 (0%) | 0 (0%) | 0 (0%) |
| sat_math: linear_functions | 103 | 28 (27%) | 28 (27%) | 3 (3%) | 42 (41%) | 2 (2%) |
| sat_math: linear_inequalities | 48 | 12 (25%) | 8 (17%) | 1 (2%) | 27 (56%) | 0 (0%) |
| sat_math: lines_angles | 102 | 0 (0%) | 0 (0%) | 0 (0%) | 94 (92%) | 8 (8%) |
| sat_math: nonlinear_functions | 102 | 10 (10%) | 3 (3%) | 2 (2%) | 85 (83%) | 2 (2%) |
| sat_math: percentages | 82 | 19 (23%) | 7 (9%) | 1 (1%) | 50 (61%) | 5 (6%) |
| sat_math: probability | 169 | 4 (2%) | 2 (1%) | 1 (1%) | 161 (95%) | 1 (1%) |
| sat_math: quadratics | 13 | 0 (0%) | 0 (0%) | 0 (0%) | 13 (100%) | 0 (0%) |
| sat_math: ratios_rates | 21 | 2 (10%) | 0 (0%) | 0 (0%) | 15 (71%) | 4 (19%) |
| sat_math: right_triangles | 26 | 0 (0%) | 0 (0%) | 0 (0%) | 25 (96%) | 1 (4%) |
| sat_math: trigonometry | 79 | 5 (6%) | 8 (10%) | 0 (0%) | 66 (84%) | 0 (0%) |

### Checker V2 .15 (final code, rows v2_15_rows.jsonl): typed

Wrong working: 3166. Level 3 totals: correct line identified 828, wrong line identified 17, no line identified 2184, abstained 137, incorrect verdict (said the working is right) 0.

**By exam**

| Exam | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| gmat_quant | 864 | 312 (36%) | 11 (1%) | 526 (61%) | 15 (2%) | 0 (0%) |
| gre_quant | 1352 | 324 (24%) | 5 (0%) | 946 (70%) | 77 (6%) | 0 (0%) |
| sat_math | 950 | 192 (20%) | 1 (0%) | 712 (75%) | 45 (5%) | 0 (0%) |

**By level 1 (input problem)**

| Input problem | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| incomplete working (no answer line) | 19 | 1 (5%) | 0 (0%) | 15 (79%) | 3 (16%) | 0 (0%) |
| prose or meaning line (no equation to check) | 924 | 106 (11%) | 1 (0%) | 767 (83%) | 50 (5%) | 0 (0%) |
| readable typed working | 2223 | 721 (32%) | 16 (1%) | 1402 (63%) | 84 (4%) | 0 (0%) |

**By level 2 (mathematical error)**

| Error | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| arithmetic | 845 | 600 (71%) | 3 (0%) | 207 (24%) | 35 (4%) | 0 (0%) |
| conceptual | 1462 | 143 (10%) | 10 (1%) | 1239 (85%) | 70 (5%) | 0 (0%) |
| logical reasoning (dropped condition) | 7 | 3 (43%) | 0 (0%) | 4 (57%) | 0 (0%) | 0 (0%) |
| misread a question number | 417 | 11 (3%) | 2 (0%) | 387 (93%) | 17 (4%) | 0 (0%) |
| sign | 14 | 13 (93%) | 0 (0%) | 1 (7%) | 0 (0%) | 0 (0%) |
| transposition (copying) | 7 | 6 (86%) | 0 (0%) | 1 (14%) | 0 (0%) | 0 (0%) |
| wrong formula | 414 | 52 (13%) | 2 (0%) | 345 (83%) | 15 (4%) | 0 (0%) |

**Level 1 by level 2, failed cases only**

| Input problem | Failed total | arithmetic | conceptual | logical reasoning (dropped condition) | misread a question number | sign | transposition (copying) | wrong formula |
|---|---|---|---|---|---|---|---|---|
| incomplete working (no answer line) | 18 | 0 | 16 | 0 | 1 | 0 | 0 | 1 |
| prose or meaning line (no equation to check) | 818 | 102 | 513 | 0 | 108 | 0 | 0 | 95 |
| readable typed working | 1502 | 143 | 790 | 4 | 297 | 1 | 1 | 266 |

**Level 3 by level 4 (misconception), failed cases only**

| Checker outcome | Failed total | correct | incorrect | none identified |
|---|---|---|---|---|
| abstained | 137 | 0 | 0 | 137 |
| no line identified | 2184 | 257 | 510 | 1417 |
| wrong line identified | 17 | 2 | 1 | 14 |

**By family (the corpus skill, within its exam)**

| Family | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| gmat_quant: exponents_roots | 194 | 145 (75%) | 2 (1%) | 47 (24%) | 0 (0%) | 0 (0%) |
| gmat_quant: number_properties | 240 | 72 (30%) | 7 (3%) | 152 (63%) | 9 (4%) | 0 (0%) |
| gmat_quant: percents | 132 | 22 (17%) | 0 (0%) | 105 (80%) | 5 (4%) | 0 (0%) |
| gmat_quant: ratios_rates | 138 | 32 (23%) | 1 (1%) | 105 (76%) | 0 (0%) | 0 (0%) |
| gmat_quant: statistics | 113 | 29 (26%) | 1 (1%) | 82 (73%) | 1 (1%) | 0 (0%) |
| gmat_quant: word_problems | 47 | 12 (26%) | 0 (0%) | 35 (74%) | 0 (0%) | 0 (0%) |
| gre_quant: algebraic_comparison | 56 | 43 (77%) | 2 (4%) | 11 (20%) | 0 (0%) | 0 (0%) |
| gre_quant: averages | 51 | 13 (25%) | 0 (0%) | 38 (75%) | 0 (0%) | 0 (0%) |
| gre_quant: circles | 67 | 14 (21%) | 0 (0%) | 53 (79%) | 0 (0%) | 0 (0%) |
| gre_quant: data_interpretation | 96 | 26 (27%) | 0 (0%) | 62 (65%) | 8 (8%) | 0 (0%) |
| gre_quant: fractions_percents | 75 | 20 (27%) | 0 (0%) | 50 (67%) | 5 (7%) | 0 (0%) |
| gre_quant: integers_divisibility | 108 | 27 (25%) | 0 (0%) | 75 (69%) | 6 (6%) | 0 (0%) |
| gre_quant: median_mode_range | 106 | 17 (16%) | 0 (0%) | 89 (84%) | 0 (0%) | 0 (0%) |
| gre_quant: percent_change | 14 | 2 (14%) | 0 (0%) | 12 (86%) | 0 (0%) | 0 (0%) |
| gre_quant: primes_factors | 150 | 27 (18%) | 0 (0%) | 75 (50%) | 48 (32%) | 0 (0%) |
| gre_quant: probability | 172 | 35 (20%) | 2 (1%) | 135 (78%) | 0 (0%) | 0 (0%) |
| gre_quant: quadratic_equations | 20 | 0 (0%) | 0 (0%) | 20 (100%) | 0 (0%) | 0 (0%) |
| gre_quant: quadrilaterals | 86 | 16 (19%) | 0 (0%) | 68 (79%) | 2 (2%) | 0 (0%) |
| gre_quant: solids | 100 | 18 (18%) | 0 (0%) | 74 (74%) | 8 (8%) | 0 (0%) |
| gre_quant: statistics_sets | 56 | 12 (21%) | 1 (2%) | 43 (77%) | 0 (0%) | 0 (0%) |
| gre_quant: triangles | 74 | 18 (24%) | 0 (0%) | 56 (76%) | 0 (0%) | 0 (0%) |
| gre_quant: word_problems_arithmetic | 121 | 36 (30%) | 0 (0%) | 85 (70%) | 0 (0%) | 0 (0%) |
| sat_math: center_spread | 62 | 9 (15%) | 0 (0%) | 53 (85%) | 0 (0%) | 0 (0%) |
| sat_math: circles | 71 | 16 (23%) | 0 (0%) | 55 (77%) | 0 (0%) | 0 (0%) |
| sat_math: equivalent_expressions | 64 | 11 (17%) | 0 (0%) | 53 (83%) | 0 (0%) | 0 (0%) |
| sat_math: exponential_equations | 8 | 4 (50%) | 0 (0%) | 4 (50%) | 0 (0%) | 0 (0%) |
| sat_math: linear_functions | 103 | 22 (21%) | 1 (1%) | 73 (71%) | 7 (7%) | 0 (0%) |
| sat_math: linear_inequalities | 48 | 0 (0%) | 0 (0%) | 48 (100%) | 0 (0%) | 0 (0%) |
| sat_math: lines_angles | 102 | 25 (25%) | 0 (0%) | 76 (75%) | 1 (1%) | 0 (0%) |
| sat_math: nonlinear_functions | 102 | 31 (30%) | 0 (0%) | 57 (56%) | 14 (14%) | 0 (0%) |
| sat_math: percentages | 82 | 21 (26%) | 0 (0%) | 61 (74%) | 0 (0%) | 0 (0%) |
| sat_math: probability | 169 | 32 (19%) | 0 (0%) | 137 (81%) | 0 (0%) | 0 (0%) |
| sat_math: quadratics | 13 | 4 (31%) | 0 (0%) | 9 (69%) | 0 (0%) | 0 (0%) |
| sat_math: ratios_rates | 21 | 6 (29%) | 0 (0%) | 15 (71%) | 0 (0%) | 0 (0%) |
| sat_math: right_triangles | 26 | 7 (27%) | 0 (0%) | 19 (73%) | 0 (0%) | 0 (0%) |
| sat_math: trigonometry | 79 | 4 (5%) | 0 (0%) | 52 (66%) | 23 (29%) | 0 (0%) |

### Checker V2 .15 (final code, rows v2_15_rows.jsonl): typed_ocr_noise

Wrong working: 845. Level 3 totals: correct line identified 77, wrong line identified 2, no line identified 727, abstained 39, incorrect verdict (said the working is right) 0.

**By exam**

| Exam | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| gmat_quant | 228 | 38 (17%) | 0 (0%) | 186 (82%) | 4 (2%) | 0 (0%) |
| gre_quant | 359 | 19 (5%) | 2 (1%) | 316 (88%) | 22 (6%) | 0 (0%) |
| sat_math | 258 | 20 (8%) | 0 (0%) | 225 (87%) | 13 (5%) | 0 (0%) |

**By level 1 (input problem)**

| Input problem | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| transcription noise (OCR-like) | 845 | 77 (9%) | 2 (0%) | 727 (86%) | 39 (5%) | 0 (0%) |

### Checker V2 .15 earlier strong snapshot (rows v2_15_strong_rows.jsonl): typed

Wrong working: 3166. Level 3 totals: correct line identified 814, wrong line identified 18, no line identified 2197, abstained 137, incorrect verdict (said the working is right) 0.

**By exam**

| Exam | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| gmat_quant | 864 | 304 (35%) | 12 (1%) | 533 (62%) | 15 (2%) | 0 (0%) |
| gre_quant | 1352 | 320 (24%) | 5 (0%) | 950 (70%) | 77 (6%) | 0 (0%) |
| sat_math | 950 | 190 (20%) | 1 (0%) | 714 (75%) | 45 (5%) | 0 (0%) |

**By level 1 (input problem)**

| Input problem | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| incomplete working (no answer line) | 19 | 1 (5%) | 0 (0%) | 15 (79%) | 3 (16%) | 0 (0%) |
| prose or meaning line (no equation to check) | 924 | 102 (11%) | 2 (0%) | 770 (83%) | 50 (5%) | 0 (0%) |
| readable typed working | 2223 | 711 (32%) | 16 (1%) | 1412 (64%) | 84 (4%) | 0 (0%) |

**By level 2 (mathematical error)**

| Error | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| arithmetic | 845 | 592 (70%) | 4 (0%) | 214 (25%) | 35 (4%) | 0 (0%) |
| conceptual | 1462 | 140 (10%) | 9 (1%) | 1243 (85%) | 70 (5%) | 0 (0%) |
| logical reasoning (dropped condition) | 7 | 3 (43%) | 0 (0%) | 4 (57%) | 0 (0%) | 0 (0%) |
| misread a question number | 417 | 11 (3%) | 2 (0%) | 387 (93%) | 17 (4%) | 0 (0%) |
| sign | 14 | 13 (93%) | 0 (0%) | 1 (7%) | 0 (0%) | 0 (0%) |
| transposition (copying) | 7 | 6 (86%) | 0 (0%) | 1 (14%) | 0 (0%) | 0 (0%) |
| wrong formula | 414 | 49 (12%) | 3 (1%) | 347 (84%) | 15 (4%) | 0 (0%) |

**Level 1 by level 2, failed cases only**

| Input problem | Failed total | arithmetic | conceptual | logical reasoning (dropped condition) | misread a question number | sign | transposition (copying) | wrong formula |
|---|---|---|---|---|---|---|---|---|
| incomplete working (no answer line) | 18 | 0 | 16 | 0 | 1 | 0 | 0 | 1 |
| prose or meaning line (no equation to check) | 822 | 106 | 513 | 0 | 108 | 0 | 0 | 95 |
| readable typed working | 1512 | 147 | 793 | 4 | 297 | 1 | 1 | 269 |

**Level 3 by level 4 (misconception), failed cases only**

| Checker outcome | Failed total | correct | incorrect | none identified |
|---|---|---|---|---|
| abstained | 137 | 0 | 0 | 137 |
| no line identified | 2197 | 257 | 514 | 1426 |
| wrong line identified | 18 | 2 | 1 | 15 |

**By family (the corpus skill, within its exam)**

| Family | Wrong working | correct line identified | wrong line identified | no line identified | abstained | incorrect verdict (said the working is right) |
|---|---|---|---|---|---|---|
| gmat_quant: exponents_roots | 194 | 133 (69%) | 3 (2%) | 58 (30%) | 0 (0%) | 0 (0%) |
| gmat_quant: number_properties | 240 | 72 (30%) | 7 (3%) | 152 (63%) | 9 (4%) | 0 (0%) |
| gmat_quant: percents | 132 | 22 (17%) | 0 (0%) | 105 (80%) | 5 (4%) | 0 (0%) |
| gmat_quant: ratios_rates | 138 | 36 (26%) | 1 (1%) | 101 (73%) | 0 (0%) | 0 (0%) |
| gmat_quant: statistics | 113 | 29 (26%) | 1 (1%) | 82 (73%) | 1 (1%) | 0 (0%) |
| gmat_quant: word_problems | 47 | 12 (26%) | 0 (0%) | 35 (74%) | 0 (0%) | 0 (0%) |
| gre_quant: algebraic_comparison | 56 | 43 (77%) | 2 (4%) | 11 (20%) | 0 (0%) | 0 (0%) |
| gre_quant: averages | 51 | 13 (25%) | 0 (0%) | 38 (75%) | 0 (0%) | 0 (0%) |
| gre_quant: circles | 67 | 8 (12%) | 0 (0%) | 59 (88%) | 0 (0%) | 0 (0%) |
| gre_quant: data_interpretation | 96 | 26 (27%) | 0 (0%) | 62 (65%) | 8 (8%) | 0 (0%) |
| gre_quant: fractions_percents | 75 | 20 (27%) | 0 (0%) | 50 (67%) | 5 (7%) | 0 (0%) |
| gre_quant: integers_divisibility | 108 | 27 (25%) | 0 (0%) | 75 (69%) | 6 (6%) | 0 (0%) |
| gre_quant: median_mode_range | 106 | 17 (16%) | 0 (0%) | 89 (84%) | 0 (0%) | 0 (0%) |
| gre_quant: percent_change | 14 | 2 (14%) | 0 (0%) | 12 (86%) | 0 (0%) | 0 (0%) |
| gre_quant: primes_factors | 150 | 27 (18%) | 0 (0%) | 75 (50%) | 48 (32%) | 0 (0%) |
| gre_quant: probability | 172 | 35 (20%) | 2 (1%) | 135 (78%) | 0 (0%) | 0 (0%) |
| gre_quant: quadratic_equations | 20 | 0 (0%) | 0 (0%) | 20 (100%) | 0 (0%) | 0 (0%) |
| gre_quant: quadrilaterals | 86 | 17 (20%) | 0 (0%) | 67 (78%) | 2 (2%) | 0 (0%) |
| gre_quant: solids | 100 | 19 (19%) | 0 (0%) | 73 (73%) | 8 (8%) | 0 (0%) |
| gre_quant: statistics_sets | 56 | 12 (21%) | 1 (2%) | 43 (77%) | 0 (0%) | 0 (0%) |
| gre_quant: triangles | 74 | 18 (24%) | 0 (0%) | 56 (76%) | 0 (0%) | 0 (0%) |
| gre_quant: word_problems_arithmetic | 121 | 36 (30%) | 0 (0%) | 85 (70%) | 0 (0%) | 0 (0%) |
| sat_math: center_spread | 62 | 9 (15%) | 0 (0%) | 53 (85%) | 0 (0%) | 0 (0%) |
| sat_math: circles | 71 | 14 (20%) | 0 (0%) | 57 (80%) | 0 (0%) | 0 (0%) |
| sat_math: equivalent_expressions | 64 | 11 (17%) | 0 (0%) | 53 (83%) | 0 (0%) | 0 (0%) |
| sat_math: exponential_equations | 8 | 4 (50%) | 0 (0%) | 4 (50%) | 0 (0%) | 0 (0%) |
| sat_math: linear_functions | 103 | 22 (21%) | 1 (1%) | 73 (71%) | 7 (7%) | 0 (0%) |
| sat_math: linear_inequalities | 48 | 0 (0%) | 0 (0%) | 48 (100%) | 0 (0%) | 0 (0%) |
| sat_math: lines_angles | 102 | 25 (25%) | 0 (0%) | 76 (75%) | 1 (1%) | 0 (0%) |
| sat_math: nonlinear_functions | 102 | 31 (30%) | 0 (0%) | 57 (56%) | 14 (14%) | 0 (0%) |
| sat_math: percentages | 82 | 21 (26%) | 0 (0%) | 61 (74%) | 0 (0%) | 0 (0%) |
| sat_math: probability | 169 | 32 (19%) | 0 (0%) | 137 (81%) | 0 (0%) | 0 (0%) |
| sat_math: quadratics | 13 | 4 (31%) | 0 (0%) | 9 (69%) | 0 (0%) | 0 (0%) |
| sat_math: ratios_rates | 21 | 6 (29%) | 0 (0%) | 15 (71%) | 0 (0%) | 0 (0%) |
| sat_math: right_triangles | 26 | 7 (27%) | 0 (0%) | 19 (73%) | 0 (0%) | 0 (0%) |
| sat_math: trigonometry | 79 | 4 (5%) | 0 (0%) | 52 (66%) | 23 (29%) | 0 (0%) |

