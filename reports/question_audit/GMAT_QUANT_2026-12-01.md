# GMAT Quant question audit (1 Dec 2026)

Scope: every served GMAT Quant item (`prepzy_check.cartridge.load_all("cartridges")["gmat_quant"]`, 629 items on
`release-4` after the 1 Dec question-quality review): question, options, key, verified solution, trap notes and the
plain explanation a student actually reads (`plain_explanations.solution` / `trap_why`). No paid model calls. No question
file was edited: content fixes go through the CMS with two-person approval. The only content-side change is
`cartridges/gmat_quant/retired/quarantine.json` (11 items added).

GMAT Focus Quant standard used: Problem Solving only, five options, arithmetic and algebra, no geometry, no Data
Sufficiency, no calculator.

## Method

1. **By code, every item (629).**
   - Options: five letters A to E, every option parsed exactly (sympy rationals), no two numerically equal; key in the
     options; no trap note on the key letter; trap letters valid and not repeated.
   - Solution: the final `Answer:` line equals the key; `key_values` equal the keyed option.
   - Givens: each item's `givens` equation solved with sympy; the root equals the key (629/629; 30 items carry only a
     trivial `n = 8`-style given, so this is not independent for them).
   - **Independent recompute from the stem text** (no givens, key values or solutions read): one exact solver per
     template family (65 families), using `Fraction`, `math.comb`/`lcm`, brute force where the stem is a count or a
     search (absolute-value ranges, remainder conditions, weighted-median location, average-equals-median roots), and
     sympy for the exponent equations. Each solver also checks the conditions the stem implies (data sets that can
     exist, roots in their interval, a unique value in a stated range, a pump time inside the total time). Result:
     629/629 recompute to the key; no other option equals the recomputed value; 11 stems are self-contradictory.
   - Scope: geometry wording (area, perimeter, triangle, circle, angle, radius, coordinate, slope, volume, side length,
     degree, ...) and Data Sufficiency wording ("Statement (1)", "sufficient").
   - No calculator: option or stem numbers of 100,000 or more, three or more decimals, or a 3-digit denominator.
   - Plain explanations (551 approved rows; 540 served, 11 fall back to the original because they no longer fit): the
     served text states the keyed `Answer:` line, adds no number absent from the live item (the module's `_fits` /
     `trap_why` rules, re-run), states the key value; trap notes scanned for citing another option's value as the
     result of their own error (52 hits, each read: 2 real).
   - Exact duplicates: same family and same numbers (only nouns differ).
2. **Read by me, every item (629)**: stem, five options and key for all items, full solution, trap notes and plain
   explanation for the first two items of each family and the last solution lines for the rest; every family
   re-solved by hand once before its solver was written.
3. Classes: **HOLD** (wrong or ambiguous key, two correct options, explanation states a wrong answer, out of scope,
   unanswerable or self-contradictory): quarantined. **FIX LATER** (wording, weak explanation, awkward numbers, level,
   duplicates): still served, CMS edit suggested.

## Counts

| | Items |
|---|---|
| Served before | 629 |
| Checked by code | 629 |
| Read | 629 |
| Key recomputed independently and correct | 629 |
| Options distinct, five, key present, no trap on key, solution answer = key | 629 |
| **HOLD (quarantined now)** | **11** (10 in family `0facfe`, 1 in `02edf1`) |
| **FIX LATER, new in this audit** | **141** items (13 findings below) |
| FIX LATER carried from the 1 Dec review (`reports/question_gates/REVIEW_2026-12-01.md`) | 54 (1 overlaps a new finding) |
| FIX LATER in total among served items | 195 |
| Served after | **618** (all cartridges 6,868 to 6,857; open sections 3,929 to 3,918) |

No item has a wrong key, two correct options, or an explanation that states a wrong final answer. No Data Sufficiency
item is served. The only geometry-pattern hits (10, the word "degree") are the `0facfe` polynomial items, held below
for other reasons; `523fd9` (stations "along a straight corridor") is a number-line distance problem and is in scope.

## HOLD (11, added to `cartridges/gmat_quant/retired/quarantine.json`)

| Item | Class | Evidence | Suggested CMS edit (restore after two-person approval) |
|---|---|---|---|
| gmat-quant-gen-g_xgma_0facfe_b3-2026-0001 | HOLD | Out of scope: sum of the roots of a monic fifth-degree polynomial (Vieta) is not GMAT Focus Quant. Self-contradictory: the stem says the z^3 coefficient is 0, but the keyed roots 7, -6, 12, 17, 9 give 461. | Retire the family, or rewrite as plain algebra: "Five numbers have sum 39. Three of them are 7, -6 and 12; the other two differ by 8. What is the larger?" (no polynomial, no z^3 clause). |
| gmat-quant-gen-g_xgma_0facfe_b3-2026-0002 | HOLD | As 0001; roots 7, -8, 10, 15, 6 give z^3 coefficient 213, not 0. | As 0001. |
| gmat-quant-gen-g_xgma_0facfe_b3-2026-0003 | HOLD | As 0001; roots 8, -6, 11, 20, 12 give 630. | As 0001. |
| gmat-quant-gen-g_xgma_0facfe_b3-2026-0004 | HOLD | As 0001; roots 5, -7, 10, 17, 9 give 306. | As 0001. |
| gmat-quant-gen-g_xgma_0facfe_b3-2026-0005 | HOLD | As 0001; roots 8, -7, 11, 15, 7 give 324. | As 0001. |
| gmat-quant-gen-g_xgma_0facfe_b3-2026-0006 | HOLD | As 0001; roots 5, -6, 11, 15, 7 give 284. | As 0001. |
| gmat-quant-gen-g_xgma_0facfe_b3-2026-0007 | HOLD | As 0001; roots 9, -6, 10, 20, 15 give 731. | As 0001. |
| gmat-quant-gen-g_xgma_0facfe_b3-2026-0008 | HOLD | As 0001; roots 8, -6, 11, 15, 9 give 421. | As 0001. |
| gmat-quant-gen-g_xgma_0facfe_b3-2026-0009 | HOLD | As 0001; roots 8, -6, 12, 19, 12 give 638. | As 0001. |
| gmat-quant-gen-g_xgma_0facfe_b3-2026-0010 | HOLD | As 0001; roots 7, -6, 12, 15, 9 give 417. | As 0001. |
| gmat-quant-gen-g_xgma_02edf1_b3-2026-0007 | HOLD | Unanswerable data: 11 scores, average 57 (total 627); the stem's figures force minimum 18, score below the median 41, median 87, maximum 112. Even with every free score at its least value the total is at least 18 + 3(18) + 41 + 87 + 4(87) + 112 = 660 > 627, so no such data set exists. The other nine items of the family pass this check. | Choose new figures for which the least possible total (minimum + 3 × minimum + score below median + median + 4 × median + maximum) does not exceed 11 × the average, re-key, and have the generator reject impossible data sets. |

## FIX LATER (new in this audit, 141 items; still served)

| # | Items | Class | Evidence | Suggested CMS edit |
|---|---|---|---|---|
| F1 | gmat-quant-gen-g_xgma_a88b7c_b2-2026-0001 to -0010 | FIX LATER (explanation error) | The served solution (original and plain) says "Multiply both sides by 1003" (1002, 1004, 1005, 1006, 1008 in the others): `100*3` lost its operator, so students read a wrong number. Keys correct. | Change the step to "Multiply both sides by 100 × 3 (= 300)" (100 × denominator in each item). |
| F2 | gmat-quant-gen-g_xgma_9fad65_b3-2026-0001 to -0010 | FIX LATER (weak explanation) | Solution and plain explanation end "Their average is u = 30/2." and never state 15 (the keyed value; 15.5, 20, 15, 19, 16, 19.5, 18.5, 20.5, 17 in the others). | Append "= 15" (the key) to that step. |
| F3 | gmat-quant-gen-g_xgma_f43a71_b2-2026-0001 | FIX LATER (trap note on wrong option) | The plain note for B (18) says "If you use 28 as the answer, you are stopping at the overall average": that is option C's error. B comes from 8 × 28 - 80 = 144, 144/8 = 18. | Replace B's plain note: "You multiplied the overall average 28 by only the 8 later days (8 × 28 = 224); the total is 12 × 28 = 336." |
| F4 | gmat-quant-gen-g_xgma_ed3c44_b3-2026-0010 | FIX LATER (trap note number wrong) | The plain note for B (80) says adding the setup fee makes you "land on 90". Adding it gives (210 + 30)/2 = 120 per copy, 20 + 60 = 80 pages; 90 is option D (all pages at $1). | Replace with "Adding the $30 fee gives (210 + 30)/2 = 120 per copy, so 20 + 60 = 80 pages." |
| F5 | gmat-quant-gen-g_xgma_a0e218_b3-2026-0001 to -0010 | FIX LATER (wording) | The values are called "inspection ratings", "quality scores" or "test scores", but the keyed sum includes a negative x (-6, -4, -1, -8, -7, -2, -5, -7, -9, -2). A student who rejects a negative score sums the other two (48 in 0001), which is not an option, so the key stays unique, but the context contradicts it. | Say "A list of four numbers consists of 5, 13, 24 and x." |
| F6 | gmat-quant-gen-g_xgma_4a8b20_b2-2026-0001 to -0010 | FIX LATER (weak explanation) | Steps such as "h/112 = 1 - (12*1)/(4*14) - (12*1)/(8*14)" and "h = 112(1 - (9*1)/(2*14)) = 8*14 - 36*1" are correct but read as generator scaffolding, not GMAT teaching. | "Together they do 12/56 + 12/112 = 9/28 of the batch; B does the remaining 19/28 at 1/112 per hour: 19/28 × 112 = 76." |
| F7 | gmat-quant-gen-g_xgma_ed3c44_b3-2026-0001 to -0010 | FIX LATER (weak explanation) | "Total page charges = 700 - 100 = 700 - 100" (tautology; the value 600 is never stated). | "= 600" (the computed page total in each item). |
| F8 | g_xgma_30da8c_b3-0008 (= 0003); 4814c8_b1-0006 (= 0002), -0007 (= 0003); 4a8b20_b2-0008 (= 0007), -0009 (= 0004); 6853d0_b1-0005 (= 0002), -0008 (= 0001), -0010 (= 0003); 7a7ead_b1-0003 (= 0001); 7b1b28_b1-0010 (= 0004); 8ee3c2_b1-0004 (= 0003), -0009 (= 0008), -0010 (= 0001); a0e218_b3-0008 (= 0005); a5b531_b1-0007 (= 0006); c1c147_b3-0005 (= 0001), -0006 (= 0004); f146c4_b1-0005, -0007 (= 0002), -0010 (= 0004); fba829_b1-0007 (= 0004), -0008 (= 0003) (all `gmat-quant-gen-...-2026-NNNN`) | FIX LATER (duplicate) | 22 items repeat an earlier item of the same family with the same numbers (only the object noun changes), so a student can meet the same question twice. | Give each copy new numbers through the CMS, or retire the copy. |
| F9 | gmat-quant-gen-g_xgma_18ed5c_b3-2026-0001 to -0010; gmat-quant-gen-g_xgma_cf8d55_b3-2026-0003 to -0010; gmat-quant-gen-g_xgma_ec7870_b2-2026-0002, -0004 to -0010 | FIX LATER (no-calculator numbers, level) | 18ed5c: two remainder conditions with moduli 34 to 126 (lcm up to 2,520) counted up to 25,457: a CRT computation beyond GMAT mental maths. cf8d55: every wrong option is a dollar fraction such as $150050/2679 or $14905/282, and amounts such as $1267.5. ec7870: keys and options such as 108/17, 270/29, 424/29 hours and 8.32 hours. (The review of 1 Dec already lists cf8d55-0001/-0002 and ec7870-0001/-0003.) | 18ed5c: moduli under 20 (e.g. remainder 2 mod 6 and 3 mod 8, up to 200). cf8d55: options as whole dollars from named errors. ec7870: pump times whose rates sum to a unit fraction (e.g. 6 and 12 hours). |
| F10 | gmat-quant-gen-g_xgma_30da8c_b3-2026-0001, -0003, -0004, -0008, -0010; 546ccf_b3-0001, -0008, -0009; a88b7c_b2-0002, -0004; c1c147_b3-0002, -0004, -0005, -0007, -0008, -0009; 787357_b1-0001, -0003, -0006; ea6875_b2-0003, -0010; ec7870_b2-0001, -0005 | FIX LATER (wording) | Article and number errors in the stem: "A archive label", "A inventory code", "a assembly room", "a equipment pass", "In a annual allocation", "In a operating plan", "a $8 reservation fee", "1 are left over", "for 1 hours". | "An archive label", "an inventory code", "an assembly room", "an equipment pass", "an annual", "an operating", "an $8", "1 is left over", "for 1 hour"; fix the generator's article rule. |
| F11 | gmat-quant-gen-g_xgma_07ace2_b2-2026-0001 to -0010; gmat-quant-gen-g_xgma_246c0b_b2-2026-0001 to -0004, -0006 to -0008 | FIX LATER (wording, style) | 07ace2: "packets of millet seed and oat seed are mixed in the ratio 8 to 9" leaves open whether the ratio is of packets or seeds; the key assumes seeds. Unreduced ratios that GMAT would not print: "2 to 4", "2 to 6" (07ace2-0002, -0010), "3 to 9", "4 to 2", "6 to 4", "10 to 2", "9 to 3", "2 to 4", "3 to 6" (246c0b). | 07ace2: "Millet seeds and oat seeds are mixed in the ratio 8 to 9 by number of seeds." Reduce ratios to lowest terms (keep the totals divisible). |
| F12 | gmat-quant-gen-g_xgma_ea6875_b2-2026-0003, -0008 | FIX LATER (weak item) | The second condition is redundant (stacks of 12 imply stacks of 6 or 4 with the same remainder), so the item tests one condition, not an lcm. | Use two non-nested stack sizes (e.g. 8 and 12). |
| F13 | gmat-quant-gen-g_xgma_523fd9_b3-2026-0001 to -0010 | FIX LATER (weak distractor) | One option is the sum of squared distances (e.g. 18288, 11964), several hundred times the key and dimensionally different, so it eliminates itself. | Replace it with a named error of the right size, e.g. the total when the cabinet is placed at the unweighted median of the four stations (midway between the 2nd and 3rd). |

## Carried over (still FIX LATER, unchanged)

The 54 GMAT items in `reports/question_gates/REVIEW_2026-12-01.md` (filler distractors in `avgnew`, `mean`,
`gmat-alg-001/-002`, `gmat-ari-002`; awkward numbers in `0aebbe`, `3bdbfa`, `a7a5ce`, `cf8d55-0001/-0002`,
`ec7870-0001/-0003`) were re-checked: keys still recompute and the classification stands. `ec7870-0001` also appears in
F10.

## Also checked, no finding

- Plain explanations: 11 approved rewrites no longer fit their live item and the original is shown (already reported
  by the audit as `plain_solution_falls_back`); every served plain explanation states the keyed answer line and adds no
  number absent from the live item.
- Original trap notes: none sits on the key; every trap letter is a real option.
- Feasibility checks that pass: `30c9a0` (least, greatest and middle average consistent), `9fad65` (two distinct
  integers between the median and the greatest reading exist), `f93a05`, `a7a5ce` (sealing time inside the total time),
  `ea6875` (exactly one value in the stated range), `02edf1` (the other nine items).
- Five-option format, no Data Sufficiency, and no other geometry wording anywhere in the served set.

## Reproduce

The two scripts used (code checks; per-family independent solvers) were run from the session scratchpad with
`PYTHONPATH=src .venv/bin/python`; they read only `cartridges/` and `src/prepzy_check/plain_explanations.py`.
