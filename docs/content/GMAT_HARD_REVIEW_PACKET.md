# GMAT Quant: subject-matter review packet for the 90 new hard questions (nine families)

Prepared 18 Nov 2026 for an independent GMAT Quantitative Reasoning reviewer. Companion file with all 90 items and a blank
verdict sheet: `docs/content/gmat_hard_review_items.csv`.

## Status, stated plainly

- **Not reviewed by a human subject-matter expert.** These 90 items were drafted by `gpt-5.5-2026-04-23`, confirmed by a
  different model (`gpt-5.4-2026-03-05`), and every key and wrong-option rule was recomputed by code on 200 random seeds per
  family (`reports/seeds/gmat_quant_summary.md`). Their `review_status` of "approved" in the files is that automated review, not
  a person.
- "Hard" and "band 3" are **internal labels** (the project's own level heuristic, `docs/60_LEVEL_AUDIT.md`). They are not a
  claim that an item matches an official GMAT item of any difficulty.
- **Until this review is done and recorded, nothing may describe these questions to students as exam-level**, "GMAT-level",
  "official-style" or equivalent, in the app, the site, emails or sales copy. After review, only items the reviewer accepts may
  be described that way, and only in the reviewer's own terms. Items the reviewer rejects are retired or regenerated; they are
  not edited in place.
- Format: GMAT Focus Quantitative Reasoning is a Problem Solving section with five answer choices. All 90 items are
  single-answer, five choices (A to E), as the official section requires. No Data Sufficiency (that belongs to Data Insights,
  which stays hidden).
- Not copied from any official item: each family was derived from an abstract spec of a public practice page, with a number-set and
  five-word-shingle similarity gate (`docs/content/BLUEPRINTS.md`, seed summary). The paraphrase limitation of that gate is
  stated in the seed summary. Please flag any item you recognise from an official or commercial source.

## Preparer's observations (not a review)

Written by the assistant that assembled this packet after reading the first item of each family. They are hypotheses for the
reviewer to confirm or dismiss, and they are the reason the "exam-level" wording is held back.

- Family `g_xgma_0facfe_b3` (equations_inequalities): the item uses the sum of the roots of a fifth-degree polynomial from its
  coefficients. Vieta's formulas for polynomials above degree 2 are probably outside what GMAT Quantitative Reasoning tests.
- Family `g_xgma_0aebbe_b3` (word_problems): a combinations count with an eleven-digit wrong option (20758550400) and large
  products to compute without a calculator; GMAT Problem Solving options are rarely like this, and the time may exceed
  the section's pace.
- Family `g_xgma_18ed5c_b3` (number_properties): two simultaneous remainder conditions with moduli that share a factor (102 and 108),
  then a count up to 10,986. That is Chinese-remainder territory; the official section's remainder questions are usually simpler.
- Family `g_xgma_523fd9_b3` (statistics): minimising weighted total absolute distance (a weighted median). This is a
  known technique but not a standard GMAT statistics topic (mean, median, standard deviation, quartiles and range).
- Several families look like multi-step puzzles built from a template with changed numbers (ten near-variants per family). The
  reviewer should say whether ten variants of one structure are too similar for a practice bank.
- The "faster method" lines read as hints to a solver already holding the structure; the reviewer should say whether
  they are useful to a student.
- Wrong options are described by the error each models; the reviewer should say whether a real candidate would make that error.

## What the reviewer is asked to decide, per item

Solve each item yourself before you read the key. Then record:

| Field | Question |
|---|---|
| `key_correct` | Does the stated key equal the correct answer? (Y/N; if N, your answer) |
| `unique_best` | Is exactly one option correct, with nothing ambiguous in the wording? (Y/N) |
| `wording_ok` | Is the question clear, grammatical and free of an unintended reading? (Y/N, note) |
| `solution_ok` | Is the worked solution correct and clear? (Y/N) |
| `gmat_style` | Does it read like a GMAT Quantitative Reasoning Problem Solving question (language, context, not a textbook drill)? (Y/N, note) |
| `level` | Your own difficulty judgement for the GMAT Focus Quant section: easy, medium, hard, harder than the section (the project does not tell you its label until you finish) |
| `time` | Realistic solving time for a well-prepared candidate (seconds) |
| `distractors` | Are the four wrong options plausible errors that a real candidate would make? (Y/N, note) |
| `faster_method` | Is the "faster method" line true and useful? (Y/N) |
| `verdict` | accept as is / accept after rewording (give the rewording) / reject |

Family-level questions: is the family a sound exam-style structure; are the ten items too similar to each other; does the
content area (Algebra or Arithmetic) fit the GMAT's own classification.

## How to read the samples

For each family: skill, count, and three of its ten items in full (the first, a middle and the last by id), with the stated
key, the worked solution, the faster method and the wrong options with the error each is meant to catch. The full ten are in
the CSV. Samples are not chosen for quality.

## Families


### 1. `g_xgma_0facfe_b3`: equations_inequalities (Algebra), 10 items, all labelled hard

Wrong-option rules in this family (the error each distractor models):

- concept: The 0 coefficient on z^3 was incorrectly used to make the sum of all roots 0.
- slip: The coefficient on z^4 was used without changing its sign.
- misread: The difference between the two remaining roots was ignored, so their sum was split as if the roots were equal.
- misread: The smaller of the remaining roots was reported instead of the larger.

**`gmat-quant-gen-g_xgma_0facfe_b3-2026-0001`**

A monic fifth-degree polynomial has coefficient -39 on z^4 and coefficient 0 on z^3. Among its roots are 7, -6, and 12. The remaining pair of roots differ by 8. If w is the larger of that remaining pair, what is w?

- (A) -22
- (B) 13
- (C) -2.5
- (D) 17
- (E) 9

Stated key: **(D) 17**

Worked solution:

1. For a monic fifth-degree polynomial, the sum of all roots is the negative of the coefficient on z^4.
2. So the sum of all roots is -(-39).
3. The known roots sum to 7 + (-6) + 12 = 13.
4. Thus the remaining pair has sum -(-39) - 13 = 26.
5. If the larger remaining root is w, the smaller is w - 8.
6. Therefore w + (w - 8) = 26.
7. 2w - 8 = 26, so w = 17.
8. Answer: D

Faster method: Use only the z^4 coefficient for the root sum: total root sum is -(-39), so the unknown pair sums to 26; split two numbers with difference 8.

Wrong options:

- (A) -22: The coefficient on z^4 was used without changing its sign.
- (B) 13: The difference between the two remaining roots was ignored, so their sum was split as if the roots were equal.
- (C) -2.5: The 0 coefficient on z^3 was incorrectly used to make the sum of all roots 0.
- (E) 9: The smaller of the remaining roots was reported instead of the larger.

**`gmat-quant-gen-g_xgma_0facfe_b3-2026-0006`**

A monic fifth-degree polynomial has coefficient -32 on z^4 and coefficient 0 on z^3. Among its roots are 5, -6, and 11. The remaining pair of roots differ by 8. If w is the larger of that remaining pair, what is w?

- (A) 11
- (B) -17
- (C) 7
- (D) 15
- (E) -1

Stated key: **(D) 15**

Worked solution:

1. For a monic fifth-degree polynomial, the sum of all roots is the negative of the coefficient on z^4.
2. So the sum of all roots is -(-32).
3. The known roots sum to 5 + (-6) + 11 = 10.
4. Thus the remaining pair has sum -(-32) - 10 = 22.
5. If the larger remaining root is w, the smaller is w - 8.
6. Therefore w + (w - 8) = 22.
7. 2w - 8 = 22, so w = 15.
8. Answer: D

Faster method: Use only the z^4 coefficient for the root sum: total root sum is -(-32), so the unknown pair sums to 22; split two numbers with difference 8.

Wrong options:

- (A) 11: The difference between the two remaining roots was ignored, so their sum was split as if the roots were equal.
- (B) -17: The coefficient on z^4 was used without changing its sign.
- (C) 7: The smaller of the remaining roots was reported instead of the larger.
- (E) -1: The 0 coefficient on z^3 was incorrectly used to make the sum of all roots 0.

**`gmat-quant-gen-g_xgma_0facfe_b3-2026-0010`**

A monic fifth-degree polynomial has coefficient -37 on z^4 and coefficient 0 on z^3. Among its roots are 7, -6, and 12. The remaining pair of roots differ by 6. If w is the larger of that remaining pair, what is w?

- (A) 12
- (B) 15
- (C) -22
- (D) -3.5
- (E) 9

Stated key: **(B) 15**

Worked solution:

1. For a monic fifth-degree polynomial, the sum of all roots is the negative of the coefficient on z^4.
2. So the sum of all roots is -(-37).
3. The known roots sum to 7 + (-6) + 12 = 13.
4. Thus the remaining pair has sum -(-37) - 13 = 24.
5. If the larger remaining root is w, the smaller is w - 6.
6. Therefore w + (w - 6) = 24.
7. 2w - 6 = 24, so w = 15.
8. Answer: B

Faster method: Use only the z^4 coefficient for the root sum: total root sum is -(-37), so the unknown pair sums to 24; split two numbers with difference 6.

Wrong options:

- (A) 12: The difference between the two remaining roots was ignored, so their sum was split as if the roots were equal.
- (C) -22: The coefficient on z^4 was used without changing its sign.
- (D) -3.5: The 0 coefficient on z^3 was incorrectly used to make the sum of all roots 0.
- (E) 9: The smaller of the remaining roots was reported instead of the larger.

Family sign-off: reviewer ____________  verdict (accept / rewrite / reject family) ________  notes ______________________


### 2. `g_xgma_30da8c_b3`: exponents_roots (Algebra), 10 items, all labelled hard

Wrong-option rules in this family (the error each distractor models):

- slip: The factor needed for prime 5 was omitted when forming the cube-making multiplier.
- concept: The multiplier was chosen to make all exponents even instead of making all exponents multiples of 3.
- strategy: One factor of each prime was added without checking how far each exponent was from the next multiple of 3.

**`gmat-quant-gen-g_xgma_30da8c_b3-2026-0001`**

A archive label is assigned the value 12^1 × 45^2 × 98^1. What is the least positive integer by which this value must be multiplied so that the result is a perfect cube?

- (A) 21
- (B) 15
- (C) 105
- (D) 6
- (E) 210

Stated key: **(C) 105**

Worked solution:

1. 12^1 × 45^2 × 98^1 = (2^2·3)^1(3^2·5)^2(2·7^2)^1
2. The prime exponents are 2: 3, 3: 5, 5: 2, and 7: 2.
3. To make a perfect cube, each exponent must be a multiple of 3.
4. The needed added exponents are 2: 0, 3: 1, 5: 1, and 7: 1.
5. w = 2^0·3^1·5^1·7^1
6. w = 105
7. Answer: C

Faster method: Factor each base first, then add only the smallest exponents needed to bring each prime's total exponent up to a multiple of 3.

Wrong options:

- (A) 21: The factor needed for prime 5 was omitted when forming the cube-making multiplier.
- (B) 15: The factor needed for prime 7 was omitted when forming the cube-making multiplier.
- (D) 6: The multiplier was chosen to make all exponents even instead of making all exponents multiples of 3.
- (E) 210: One factor of each prime was added without checking how far each exponent was from the next multiple of 3.

**`gmat-quant-gen-g_xgma_30da8c_b3-2026-0006`**

A batch number is assigned the value 12^2 × 45^4 × 98^1. What is the least positive integer by which this value must be multiplied so that the result is a perfect cube?

- (A) 450
- (B) 126
- (C) 2
- (D) 3150
- (E) 210

Stated key: **(D) 3150**

Worked solution:

1. 12^2 × 45^4 × 98^1 = (2^2·3)^2(3^2·5)^4(2·7^2)^1
2. The prime exponents are 2: 5, 3: 10, 5: 4, and 7: 2.
3. To make a perfect cube, each exponent must be a multiple of 3.
4. The needed added exponents are 2: 1, 3: 2, 5: 2, and 7: 1.
5. w = 2^1·3^2·5^2·7^1
6. w = 3150
7. Answer: D

Faster method: Factor each base first, then add only the smallest exponents needed to bring each prime's total exponent up to a multiple of 3.

Wrong options:

- (A) 450: The factor needed for prime 7 was omitted when forming the cube-making multiplier.
- (B) 126: The factor needed for prime 5 was omitted when forming the cube-making multiplier.
- (C) 2: The multiplier was chosen to make all exponents even instead of making all exponents multiples of 3.
- (E) 210: One factor of each prime was added without checking how far each exponent was from the next multiple of 3.

**`gmat-quant-gen-g_xgma_30da8c_b3-2026-0010`**

A archive label is assigned the value 12^3 × 45^2 × 98^4. What is the least positive integer by which this value must be multiplied so that the result is a perfect cube?

- (A) 180
- (B) 1260
- (C) 210
- (D) 3
- (E) 252

Stated key: **(B) 1260**

Worked solution:

1. 12^3 × 45^2 × 98^4 = (2^2·3)^3(3^2·5)^2(2·7^2)^4
2. The prime exponents are 2: 10, 3: 7, 5: 2, and 7: 8.
3. To make a perfect cube, each exponent must be a multiple of 3.
4. The needed added exponents are 2: 2, 3: 2, 5: 1, and 7: 1.
5. w = 2^2·3^2·5^1·7^1
6. w = 1260
7. Answer: B

Faster method: Factor each base first, then add only the smallest exponents needed to bring each prime's total exponent up to a multiple of 3.

Wrong options:

- (A) 180: The factor needed for prime 7 was omitted when forming the cube-making multiplier.
- (C) 210: One factor of each prime was added without checking how far each exponent was from the next multiple of 3.
- (D) 3: The multiplier was chosen to make all exponents even instead of making all exponents multiples of 3.
- (E) 252: The factor needed for prime 5 was omitted when forming the cube-making multiplier.

Family sign-off: reviewer ____________  verdict (accept / rewrite / reject family) ________  notes ______________________


### 3. `g_xgma_18ed5c_b3`: number_properties (Arithmetic), 10 items, all labelled hard

Wrong-option rules in this family (the error each distractor models):

- strategy: The repeat length 1836 was reported instead of counting how many qualifying tags occur up to 10986.
- concept: The divisors 102 and 108 share a factor, so their product is not the repeat length.
- concept: Adding the two divisors does not give the spacing between numbers that satisfy both remainder conditions.
- slip: The starting qualifying tag 1783 was omitted from the count.

**`gmat-quant-gen-g_xgma_18ed5c_b3-2026-0001`**

A warehouse prints numbered carton tags from 1 through 10986. A tag is marked for audit if its number leaves remainder 49 when divided by 102 and remainder 55 when divided by 108. How many tags are marked for audit?

- (A) 5
- (B) 1
- (C) 44
- (D) 6
- (E) 1836

Stated key: **(D) 6**

Worked solution:

1. gcd(102, 108) = 6, and 49 and 55 leave the same remainder when divided by 6, so the two conditions are compatible.
2. Write x = 49 + 102k = 49 + 6*17k.
3. Modulo 108 = 6*18, this becomes 8 + 17k ≡ 9 (mod 18) after subtracting 1 and dividing by 6.
4. Since 17 ≡ -1 (mod 18), -k + 8 ≡ 9 (mod 18), so k ≡ 17 (mod 18).
5. Thus x = 1783 + 1836t, because lcm(102, 108) = 1836.
6. 1783 + 1836t ≤ 10986, so t ≤ floor((10986 - 1783)/1836) = 5.
7. There are 5 + 1 = 6 possible integer values of t.
8. u = 6.
9. Answer: D

Faster method: Use the shared factor 6 to reduce the second congruence to a condition on k, get the first qualifying tag 1783, then count terms spaced by lcm(102,108) = 1836.

Wrong options:

- (A) 5: The starting qualifying tag 1783 was omitted from the count.
- (B) 1: The divisors 102 and 108 share a factor, so their product is not the repeat length.
- (C) 44: Adding the two divisors does not give the spacing between numbers that satisfy both remainder conditions.
- (E) 1836: The repeat length 1836 was reported instead of counting how many qualifying tags occur up to 10986.

**`gmat-quant-gen-g_xgma_18ed5c_b3-2026-0006`**

A warehouse prints numbered carton tags from 1 through 17541. A tag is marked for audit if its number leaves remainder 36 when divided by 95 and remainder 16 when divided by 100. How many tags are marked for audit?

- (A) 10
- (B) 9
- (C) 2
- (D) 1900
- (E) 88

Stated key: **(A) 10**

Worked solution:

1. gcd(95, 100) = 5, and 36 and 16 leave the same remainder when divided by 5, so the two conditions are compatible.
2. Write x = 36 + 95k = 36 + 5*19k.
3. Modulo 100 = 5*20, this becomes 7 + 19k ≡ 3 (mod 20) after subtracting 1 and dividing by 5.
4. Since 19 ≡ -1 (mod 20), -k + 7 ≡ 3 (mod 20), so k ≡ 4 (mod 20).
5. Thus x = 416 + 1900t, because lcm(95, 100) = 1900.
6. 416 + 1900t ≤ 17541, so t ≤ floor((17541 - 416)/1900) = 9.
7. There are 9 + 1 = 10 possible integer values of t.
8. u = 10.
9. Answer: A

Faster method: Use the shared factor 5 to reduce the second congruence to a condition on k, get the first qualifying tag 416, then count terms spaced by lcm(95,100) = 1900.

Wrong options:

- (B) 9: The starting qualifying tag 416 was omitted from the count.
- (C) 2: The divisors 95 and 100 share a factor, so their product is not the repeat length.
- (D) 1900: The repeat length 1900 was reported instead of counting how many qualifying tags occur up to 17541.
- (E) 88: Adding the two divisors does not give the spacing between numbers that satisfy both remainder conditions.

**`gmat-quant-gen-g_xgma_18ed5c_b3-2026-0010`**

A warehouse prints numbered carton tags from 1 through 11921. A tag is marked for audit if its number leaves remainder 49 when divided by 114 and remainder 25 when divided by 120. How many tags are marked for audit?

- (A) 2280
- (B) 6
- (C) 49
- (D) 1
- (E) 5

Stated key: **(B) 6**

Worked solution:

1. gcd(114, 120) = 6, and 49 and 25 leave the same remainder when divided by 6, so the two conditions are compatible.
2. Write x = 49 + 114k = 49 + 6*19k.
3. Modulo 120 = 6*20, this becomes 8 + 19k ≡ 4 (mod 20) after subtracting 1 and dividing by 6.
4. Since 19 ≡ -1 (mod 20), -k + 8 ≡ 4 (mod 20), so k ≡ 4 (mod 20).
5. Thus x = 505 + 2280t, because lcm(114, 120) = 2280.
6. 505 + 2280t ≤ 11921, so t ≤ floor((11921 - 505)/2280) = 5.
7. There are 5 + 1 = 6 possible integer values of t.
8. u = 6.
9. Answer: B

Faster method: Use the shared factor 6 to reduce the second congruence to a condition on k, get the first qualifying tag 505, then count terms spaced by lcm(114,120) = 2280.

Wrong options:

- (A) 2280: The repeat length 2280 was reported instead of counting how many qualifying tags occur up to 11921.
- (C) 49: Adding the two divisors does not give the spacing between numbers that satisfy both remainder conditions.
- (D) 1: The divisors 114 and 120 share a factor, so their product is not the repeat length.
- (E) 5: The starting qualifying tag 505 was omitted from the count.

Family sign-off: reviewer ____________  verdict (accept / rewrite / reject family) ________  notes ______________________


### 4. `g_xgma_3bdbfa_b3`: ratios_rates (Arithmetic), 10 items, all labelled hard

Wrong-option rules in this family (the error each distractor models):

- concept: The second fractional drain was subtracted from the starting amount instead of from the amount left after the first drain.
- strategy: This finds the amount just before the timed outlet drain, then stops before undoing the two fractional drains.
- misread: The 30 minutes were treated as 30 hours in the constant-rate drain.
- slip: The minutes-to-hours conversion was applied twice, making the timed drain too small.

**`gmat-quant-gen-g_xgma_3bdbfa_b3-2026-0001`**

A reserve tank held some liquid at the start of a shift. First, 1/11 of the liquid then in the container was drained. Next, 1/19 of what remained was drained. Finally, an outlet drained liquid at a constant rate of 128 gallons per hour for 30 minutes. If 1376 gallons remained, how many gallons were in the container at the start of the shift?

- (A) 1672
- (B) 272536/45
- (C) 1440
- (D) 1079276/675
- (E) 300960/179

Stated key: **(A) 1672**

Worked solution:

1. Timed drain = 128*30/60 = 64 gallons
2. Amount before the timed drain = 1376 + 64 = 1440
3. After the first fractional drain, the remaining factor is (11-1)/11
4. After the second fractional drain, the remaining factor is (19-1)/19
5. Combined remaining fraction = ((11-1)*(19-1))/(11*19)
6. ((11-1)*(19-1)/(11*19))*u = 1440
7. u = 1440*11*19/((11-1)*(19-1)) = 1672
8. Answer: A

Faster method: Work backward: add the hour-rate drain converted to minutes, then divide by the two remaining fractional factors.

Wrong options:

- (B) 272536/45: The 30 minutes were treated as 30 hours in the constant-rate drain.
- (C) 1440: This finds the amount just before the timed outlet drain, then stops before undoing the two fractional drains.
- (D) 1079276/675: The minutes-to-hours conversion was applied twice, making the timed drain too small.
- (E) 300960/179: The second fractional drain was subtracted from the starting amount instead of from the amount left after the first drain.

**`gmat-quant-gen-g_xgma_3bdbfa_b3-2026-0006`**

A reserve tank held some liquid at the start of a shift. First, 1/11 of the liquid then in the container was drained. Next, 1/15 of what remained was drained. Finally, an outlet drained liquid at a constant rate of 192 gallons per hour for 10 minutes. If 3468 gallons remained, how many gallons were in the container at the start of the shift?

- (A) 577500/139
- (B) 4125
- (C) 3500
- (D) 44451/7
- (E) 143077/35

Stated key: **(B) 4125**

Worked solution:

1. Timed drain = 192*10/60 = 32 gallons
2. Amount before the timed drain = 3468 + 32 = 3500
3. After the first fractional drain, the remaining factor is (11-1)/11
4. After the second fractional drain, the remaining factor is (15-1)/15
5. Combined remaining fraction = ((11-1)*(15-1))/(11*15)
6. ((11-1)*(15-1)/(11*15))*u = 3500
7. u = 3500*11*15/((11-1)*(15-1)) = 4125
8. Answer: B

Faster method: Work backward: add the hour-rate drain converted to minutes, then divide by the two remaining fractional factors.

Wrong options:

- (A) 577500/139: The second fractional drain was subtracted from the starting amount instead of from the amount left after the first drain.
- (C) 3500: This finds the amount just before the timed outlet drain, then stops before undoing the two fractional drains.
- (D) 44451/7: The 10 minutes were treated as 10 hours in the constant-rate drain.
- (E) 143077/35: The minutes-to-hours conversion was applied twice, making the timed drain too small.

**`gmat-quant-gen-g_xgma_3bdbfa_b3-2026-0010`**

A reserve tank held some liquid at the start of a shift. First, 1/17 of the liquid then in the container was drained. Next, 1/6 of what remained was drained. Finally, an outlet drained liquid at a constant rate of 720 gallons per hour for 6 minutes. If 1688 gallons remained, how many gallons were in the container at the start of the shift?

- (A) 2244
- (B) 179520/79
- (C) 7660.2
- (D) 2153.73
- (E) 1760

Stated key: **(A) 2244**

Worked solution:

1. Timed drain = 720*6/60 = 72 gallons
2. Amount before the timed drain = 1688 + 72 = 1760
3. After the first fractional drain, the remaining factor is (17-1)/17
4. After the second fractional drain, the remaining factor is (6-1)/6
5. Combined remaining fraction = ((17-1)*(6-1))/(17*6)
6. ((17-1)*(6-1)/(17*6))*u = 1760
7. u = 1760*17*6/((17-1)*(6-1)) = 2244
8. Answer: A

Faster method: Work backward: add the hour-rate drain converted to minutes, then divide by the two remaining fractional factors.

Wrong options:

- (B) 179520/79: The second fractional drain was subtracted from the starting amount instead of from the amount left after the first drain.
- (C) 7660.2: The 6 minutes were treated as 6 hours in the constant-rate drain.
- (D) 2153.73: The minutes-to-hours conversion was applied twice, making the timed drain too small.
- (E) 1760: This finds the amount just before the timed outlet drain, then stops before undoing the two fractional drains.

Family sign-off: reviewer ____________  verdict (accept / rewrite / reject family) ________  notes ______________________


### 5. `g_xgma_75b417_b3`: ratios_rates (Arithmetic), 10 items, all labelled hard

Wrong-option rules in this family (the error each distractor models):

- concept: The square-root rule was extended into the interval after the setting changed.
- misread: The final height 1386, rather than the asked-for height 414, was used as the target.
- concept: The full time from the start to 98 was used as the denominator for the linear rate.
- strategy: The linear rate was reported instead of the time when the height reaches 414.

**`gmat-quant-gen-g_xgma_75b417_b3-2026-0001`**

In a test reservoir, the height h centimeters of a dye solution changes with elapsed time t minutes. During the first 49 minutes, h is proportional to the square root of t, and h = 9 when t = 1. After 49 minutes, the setting changes so that h increases linearly until t = 98, when h = 1386. At what time, in minutes after the start, is h = 414?

- (A) 98
- (B) 2116
- (C) 27
- (D) 75
- (E) 62

Stated key: **(E) 62**

Worked solution:

1. h = c*sqrt(t), and 9 = c*sqrt(1), so c = 9
2. At t = 49 = 7^2, h = 9*7 = 63
3. The linear interval has length 98 - 49 = 49
4. The linear gain is 1386 - 63 = 27*49, so the linear rate is 27
5. The remaining height to 414 is 414 - 63 = 27*13
6. Time after the setting changes is (27*13)/27 = 13
7. u = 49 + 13 = 62
8. Answer: E

Faster method: Use the square-root rule only to find the height at the change point; then interpolate linearly from 49 to 98.

Wrong options:

- (A) 98: The final height 1386, rather than the asked-for height 414, was used as the target.
- (B) 2116: The square-root rule was extended into the interval after the setting changed.
- (C) 27: The linear rate was reported instead of the time when the height reaches 414.
- (D) 75: The full time from the start to 98 was used as the denominator for the linear rate.

**`gmat-quant-gen-g_xgma_75b417_b3-2026-0006`**

In a test reservoir, the height h centimeters of a rinse water changes with elapsed time t minutes. During the first 144 minutes, h is proportional to the square root of t, and h = 2 when t = 1. After 144 minutes, the setting changes so that h increases linearly until t = 288, when h = 312. At what time, in minutes after the start, is h = 36?

- (A) 150
- (B) 324
- (C) 2
- (D) 288
- (E) 156

Stated key: **(A) 150**

Worked solution:

1. h = c*sqrt(t), and 2 = c*sqrt(1), so c = 2
2. At t = 144 = 12^2, h = 2*12 = 24
3. The linear interval has length 288 - 144 = 144
4. The linear gain is 312 - 24 = 2*144, so the linear rate is 2
5. The remaining height to 36 is 36 - 24 = 2*6
6. Time after the setting changes is (2*6)/2 = 6
7. u = 144 + 6 = 150
8. Answer: A

Faster method: Use the square-root rule only to find the height at the change point; then interpolate linearly from 144 to 288.

Wrong options:

- (B) 324: The square-root rule was extended into the interval after the setting changed.
- (C) 2: The linear rate was reported instead of the time when the height reaches 36.
- (D) 288: The final height 312, rather than the asked-for height 36, was used as the target.
- (E) 156: The full time from the start to 288 was used as the denominator for the linear rate.

**`gmat-quant-gen-g_xgma_75b417_b3-2026-0010`**

In a test reservoir, the height h centimeters of a cooling fluid changes with elapsed time t minutes. During the first 144 minutes, h is proportional to the square root of t, and h = 2 when t = 1. After 144 minutes, the setting changes so that h increases linearly until t = 288, when h = 1176. At what time, in minutes after the start, is h = 184?

- (A) 8464
- (B) 288
- (C) 8
- (D) 164
- (E) 184

Stated key: **(D) 164**

Worked solution:

1. h = c*sqrt(t), and 2 = c*sqrt(1), so c = 2
2. At t = 144 = 12^2, h = 2*12 = 24
3. The linear interval has length 288 - 144 = 144
4. The linear gain is 1176 - 24 = 8*144, so the linear rate is 8
5. The remaining height to 184 is 184 - 24 = 8*20
6. Time after the setting changes is (8*20)/8 = 20
7. u = 144 + 20 = 164
8. Answer: D

Faster method: Use the square-root rule only to find the height at the change point; then interpolate linearly from 144 to 288.

Wrong options:

- (A) 8464: The square-root rule was extended into the interval after the setting changed.
- (B) 288: The final height 1176, rather than the asked-for height 184, was used as the target.
- (C) 8: The linear rate was reported instead of the time when the height reaches 184.
- (E) 184: The full time from the start to 288 was used as the denominator for the linear rate.

Family sign-off: reviewer ____________  verdict (accept / rewrite / reject family) ________  notes ______________________


### 6. `g_xgma_523fd9_b3`: statistics (Arithmetic), 10 items, all labelled hard

Wrong-option rules in this family (the error each distractor models):

- concept: This uses the weighted mean position 58 instead of the weighted median position.
- concept: This adds one distance from each workstation and ignores how many trips each workstation makes.
- concept: This minimizes or computes squared distances, but the question asks for ordinary total distance.
- concept: This gives the weighted average location rather than the least possible total trip distance.

**`gmat-quant-gen-g_xgma_523fd9_b3-2026-0001`**

Along a straight production hallway, four workstations are located 22, 50, 80, and 98 yards from the west door. In one day, the workstations require 6, 9, 4, and 5 trips, respectively, to a single supply cabinet that can be installed anywhere along the corridor. Each trip starts at its workstation and goes directly to the supply cabinet. What is the least possible total distance, in yards, for all the trips that day?

- (A) 18288
- (B) 106
- (C) 576
- (D) 58
- (E) 528

Stated key: **(E) 528**

Worked solution:

1. Total trips = 6 + 9 + 4 + 5 = 24.
2. Half of the trips is 24/2; after the first workstation the cumulative count is 6, and after the second it is 6 + 9.
3. Since 6 < 24/2 and 24/2 <= 6 + 9, a weighted median location is 50 yards from the west door.
4. Minimum total distance = 6(50 - 22) + 9(50 - 50) + 4(80 - 50) + 5(98 - 50).
5. u = 6*28 + 4*30 + 5*(30 + 18) = 528.
6. Answer: E

Faster method: For total absolute distance on a line, use a weighted median, not the average position. The trip count first reaches half the total at 50, so add only the weighted distances from 50.

Wrong options:

- (A) 18288: This minimizes or computes squared distances, but the question asks for ordinary total distance.
- (B) 106: This adds one distance from each workstation and ignores how many trips each workstation makes.
- (C) 576: This uses the weighted mean position 58 instead of the weighted median position.
- (D) 58: This gives the weighted average location rather than the least possible total trip distance.

**`gmat-quant-gen-g_xgma_523fd9_b3-2026-0006`**

Along a straight service corridor, four workstations are located 24, 48, 74, and 94 yards from the west door. In one day, the workstations require 6, 12, 6, and 2 trips, respectively, to a single tool cabinet that can be installed anywhere along the corridor. Each trip starts at its workstation and goes directly to the tool cabinet. What is the least possible total distance, in yards, for all the trips that day?

- (A) 392
- (B) 432
- (C) 96
- (D) 52
- (E) 11328

Stated key: **(A) 392**

Worked solution:

1. Total trips = 6 + 12 + 6 + 2 = 26.
2. Half of the trips is 26/2; after the first workstation the cumulative count is 6, and after the second it is 6 + 12.
3. Since 6 < 26/2 and 26/2 <= 6 + 12, a weighted median location is 48 yards from the west door.
4. Minimum total distance = 6(48 - 24) + 12(48 - 48) + 6(74 - 48) + 2(94 - 48).
5. u = 6*24 + 6*26 + 2*(26 + 20) = 392.
6. Answer: A

Faster method: For total absolute distance on a line, use a weighted median, not the average position. The trip count first reaches half the total at 48, so add only the weighted distances from 48.

Wrong options:

- (B) 432: This uses the weighted mean position 52 instead of the weighted median position.
- (C) 96: This adds one distance from each workstation and ignores how many trips each workstation makes.
- (D) 52: This gives the weighted average location rather than the least possible total trip distance.
- (E) 11328: This minimizes or computes squared distances, but the question asks for ordinary total distance.

**`gmat-quant-gen-g_xgma_523fd9_b3-2026-0010`**

Along a straight production hallway, four workstations are located 14, 46, 68, and 86 yards from the west door. In one day, the workstations require 6, 9, 4, and 5 trips, respectively, to a single supply cabinet that can be installed anywhere along the corridor. Each trip starts at its workstation and goes directly to the supply cabinet. What is the least possible total distance, in yards, for all the trips that day?

- (A) 50
- (B) 504
- (C) 94
- (D) 15696
- (E) 480

Stated key: **(E) 480**

Worked solution:

1. Total trips = 6 + 9 + 4 + 5 = 24.
2. Half of the trips is 24/2; after the first workstation the cumulative count is 6, and after the second it is 6 + 9.
3. Since 6 < 24/2 and 24/2 <= 6 + 9, a weighted median location is 46 yards from the west door.
4. Minimum total distance = 6(46 - 14) + 9(46 - 46) + 4(68 - 46) + 5(86 - 46).
5. u = 6*32 + 4*22 + 5*(22 + 18) = 480.
6. Answer: E

Faster method: For total absolute distance on a line, use a weighted median, not the average position. The trip count first reaches half the total at 46, so add only the weighted distances from 46.

Wrong options:

- (A) 50: This gives the weighted average location rather than the least possible total trip distance.
- (B) 504: This uses the weighted mean position 50 instead of the weighted median position.
- (C) 94: This adds one distance from each workstation and ignores how many trips each workstation makes.
- (D) 15696: This minimizes or computes squared distances, but the question asks for ordinary total distance.

Family sign-off: reviewer ____________  verdict (accept / rewrite / reject family) ________  notes ______________________


### 7. `g_xgma_9fad65_b3`: statistics (Arithmetic), 10 items, all labelled hard

Wrong-option rules in this family (the error each distractor models):

- concept: The three readings below the median were treated as 1, 1, and 1, ignoring that all seven readings are distinct.
- strategy: The remaining total of the two middle-high readings was found, but it was not divided by 2.
- concept: The mean was multiplied by 6 instead of by the total number of readings, 7.
- concept: The three readings below the median were chosen as the closest possible values below the median instead of the smallest possible positive distinct values.

**`gmat-quant-gen-g_xgma_9fad65_b3-2026-0001`**

Seven distinct positive integer readings from a gauge are listed in increasing order. Their average is 10 points, their median is 10 points, and the greatest reading is 24 points. If the three readings below the median are as small as possible, what is the average, in points, of the two readings that are greater than the median but less than the greatest reading?

- (A) 16.5
- (B) 15
- (C) 30
- (D) 6
- (E) 10

Stated key: **(B) 15**

Worked solution:

1. Since the three readings below the median are the least possible distinct positive integers, they are 1, 2, and 3.
2. The total of all 7 readings is 7*10 = 70.
3. The median and greatest reading sum to 10 + 24.
4. So the two remaining readings have sum 70 - (1 + 2 + 3) - 10 - 24 = 30.
5. Their average is u = 30/2.
6. Answer: B

Faster method: Use total sum minus the forced small readings, the median, and the greatest; then divide the remaining sum by 2.

Wrong options:

- (A) 16.5: The three readings below the median were treated as 1, 1, and 1, ignoring that all seven readings are distinct.
- (C) 30: The remaining total of the two middle-high readings was found, but it was not divided by 2.
- (D) 6: The three readings below the median were chosen as the closest possible values below the median instead of the smallest possible positive distinct values.
- (E) 10: The mean was multiplied by 6 instead of by the total number of readings, 7.

**`gmat-quant-gen-g_xgma_9fad65_b3-2026-0006`**

Seven distinct positive integer readings from a meter are listed in increasing order. Their average is 10 points, their median is 10 points, and the greatest reading is 22 points. If the three readings below the median are as small as possible, what is the average, in points, of the two readings that are greater than the median but less than the greatest reading?

- (A) 17.5
- (B) 11
- (C) 7
- (D) 16
- (E) 32

Stated key: **(D) 16**

Worked solution:

1. Since the three readings below the median are the least possible distinct positive integers, they are 1, 2, and 3.
2. The total of all 7 readings is 7*10 = 70.
3. The median and greatest reading sum to 10 + 22.
4. So the two remaining readings have sum 70 - (1 + 2 + 3) - 10 - 22 = 32.
5. Their average is u = 32/2.
6. Answer: D

Faster method: Use total sum minus the forced small readings, the median, and the greatest; then divide the remaining sum by 2.

Wrong options:

- (A) 17.5: The three readings below the median were treated as 1, 1, and 1, ignoring that all seven readings are distinct.
- (B) 11: The mean was multiplied by 6 instead of by the total number of readings, 7.
- (C) 7: The three readings below the median were chosen as the closest possible values below the median instead of the smallest possible positive distinct values.
- (E) 32: The remaining total of the two middle-high readings was found, but it was not divided by 2.

**`gmat-quant-gen-g_xgma_9fad65_b3-2026-0010`**

Seven distinct positive integer readings from a meter are listed in increasing order. Their average is 11 units, their median is 10 units, and the greatest reading is 27 units. If the three readings below the median are as small as possible, what is the average, in units, of the two readings that are greater than the median but less than the greatest reading?

- (A) 18.5
- (B) 34
- (C) 8
- (D) 11.5
- (E) 17

Stated key: **(E) 17**

Worked solution:

1. Since the three readings below the median are the least possible distinct positive integers, they are 1, 2, and 3.
2. The total of all 7 readings is 7*11 = 77.
3. The median and greatest reading sum to 10 + 27.
4. So the two remaining readings have sum 77 - (1 + 2 + 3) - 10 - 27 = 34.
5. Their average is u = 34/2.
6. Answer: E

Faster method: Use total sum minus the forced small readings, the median, and the greatest; then divide the remaining sum by 2.

Wrong options:

- (A) 18.5: The three readings below the median were treated as 1, 1, and 1, ignoring that all seven readings are distinct.
- (B) 34: The remaining total of the two middle-high readings was found, but it was not divided by 2.
- (C) 8: The three readings below the median were chosen as the closest possible values below the median instead of the smallest possible positive distinct values.
- (D) 11.5: The mean was multiplied by 6 instead of by the total number of readings, 7.

Family sign-off: reviewer ____________  verdict (accept / rewrite / reject family) ________  notes ______________________


### 8. `g_xgma_a0e218_b3`: statistics (Arithmetic), 10 items, all labelled hard

Wrong-option rules in this family (the error each distractor models):

- concept: This treats 13 as the median before checking where x belongs in the ordered list.
- strategy: This finds only the solution from the case x >= 24 and stops before checking the other valid cases.
- concept: This counts the same middle root once for each middle interval, even though it is outside one of those intervals.

**`gmat-quant-gen-g_xgma_a0e218_b3-2026-0001`**

A set of four inspection ratings consists of 5, 13, 24, and x. The average of the four numbers is equal to the median of the four numbers. What is the sum of all possible values of x?

- (A) 10
- (B) 16
- (C) 42
- (D) 32
- (E) 58

Stated key: **(C) 42**

Worked solution:

1. The average is (x + 42)/4.
2. If x <= 5, the median is (5 + 13)/2, so (x + 42)/4 = (5 + 13)/2 and x = -6.
3. If 5 <= x <= 13, the median is (x + 13)/2, so (x + 42)/4 = (x + 13)/2 and x = 16, which is not in that interval.
4. If 13 <= x <= 24, the median is (13 + x)/2, so (x + 42)/4 = (13 + x)/2 and x = 16.
5. If x >= 24, the median is (13 + 24)/2, so (x + 42)/4 = (13 + 24)/2 and x = 32.
6. Thus u = -6 + 16 + 32 = 42.
7. Answer: C

Faster method: Break the possible positions of x into the four ordered intervals. The two middle intervals give the same algebraic root, but it is valid only in the interval that actually contains it.

Wrong options:

- (A) 10: This treats 13 as the median before checking where x belongs in the ordered list.
- (B) 16: This gives the central-case solution but does not include the other valid positions of x.
- (D) 32: This finds only the solution from the case x >= 24 and stops before checking the other valid cases.
- (E) 58: This counts the same middle root once for each middle interval, even though it is outside one of those intervals.

**`gmat-quant-gen-g_xgma_a0e218_b3-2026-0006`**

A set of four quality scores consists of 8, 14, 24, and x. The average of the four numbers is equal to the median of the four numbers. What is the sum of all possible values of x?

- (A) 46
- (B) 30
- (C) 10
- (D) 64
- (E) 18

Stated key: **(A) 46**

Worked solution:

1. The average is (x + 46)/4.
2. If x <= 8, the median is (8 + 14)/2, so (x + 46)/4 = (8 + 14)/2 and x = -2.
3. If 8 <= x <= 14, the median is (x + 14)/2, so (x + 46)/4 = (x + 14)/2 and x = 18, which is not in that interval.
4. If 14 <= x <= 24, the median is (14 + x)/2, so (x + 46)/4 = (14 + x)/2 and x = 18.
5. If x >= 24, the median is (14 + 24)/2, so (x + 46)/4 = (14 + 24)/2 and x = 30.
6. Thus u = -2 + 18 + 30 = 46.
7. Answer: A

Faster method: Break the possible positions of x into the four ordered intervals. The two middle intervals give the same algebraic root, but it is valid only in the interval that actually contains it.

Wrong options:

- (B) 30: This finds only the solution from the case x >= 24 and stops before checking the other valid cases.
- (C) 10: This treats 14 as the median before checking where x belongs in the ordered list.
- (D) 64: This counts the same middle root once for each middle interval, even though it is outside one of those intervals.
- (E) 18: This gives the central-case solution but does not include the other valid positions of x.

**`gmat-quant-gen-g_xgma_a0e218_b3-2026-0010`**

A set of four test scores consists of 12, 18, 32, and x. The average of the four numbers is equal to the median of the four numbers. What is the sum of all possible values of x?

- (A) 62
- (B) 10
- (C) 38
- (D) 88
- (E) 26

Stated key: **(A) 62**

Worked solution:

1. The average is (x + 62)/4.
2. If x <= 12, the median is (12 + 18)/2, so (x + 62)/4 = (12 + 18)/2 and x = -2.
3. If 12 <= x <= 18, the median is (x + 18)/2, so (x + 62)/4 = (x + 18)/2 and x = 26, which is not in that interval.
4. If 18 <= x <= 32, the median is (18 + x)/2, so (x + 62)/4 = (18 + x)/2 and x = 26.
5. If x >= 32, the median is (18 + 32)/2, so (x + 62)/4 = (18 + 32)/2 and x = 38.
6. Thus u = -2 + 26 + 38 = 62.
7. Answer: A

Faster method: Break the possible positions of x into the four ordered intervals. The two middle intervals give the same algebraic root, but it is valid only in the interval that actually contains it.

Wrong options:

- (B) 10: This treats 18 as the median before checking where x belongs in the ordered list.
- (C) 38: This finds only the solution from the case x >= 32 and stops before checking the other valid cases.
- (D) 88: This counts the same middle root once for each middle interval, even though it is outside one of those intervals.
- (E) 26: This gives the central-case solution but does not include the other valid positions of x.

Family sign-off: reviewer ____________  verdict (accept / rewrite / reject family) ________  notes ______________________


### 9. `g_xgma_0aebbe_b3`: word_problems (Algebra), 10 items, all labelled hard

Wrong-option rules in this family (the error each distractor models):

- strategy: This omits the valid case in which exactly 7 foil swatches are chosen.
- concept: This counts arrangements of the same chosen 9 swatches as different display cards.

**`gmat-quant-gen-g_xgma_0aebbe_b3-2026-0001`**

A design catalog has 10 foil swatches, 13 matte swatches, 10 linen swatches, and 8 speckled swatches. A display card is made by choosing exactly 9 different swatches, including at least 7 foil swatches. How many different display cards can be made?

- (A) 1405
- (B) 57195
- (C) 20758550400
- (D) 55810
- (E) 57205

Stated key: **(E) 57205**

Worked solution:

1. Non-foil swatches: m = 13 + 10 + 8 = 31.
2. If 7 foil swatches are chosen, the count is C(10,7)C(31,2) = 120*465 = 55800.
3. If 8 foil swatches are chosen, the count is C(10,8)C(31,1) = 45*31 = 1395.
4. If 9 foil swatches are chosen, the count is C(10,9)C(31,0) = 10*1 = 10.
5. These cases are disjoint and cover all ways to choose at least 7 foil swatches among 9 swatches.
6. w = 55800 + 1395 + 10 = 57205.
7. w = 57205.
8. Answer: E

Faster method: Pool the non-foil swatches as 31 choices, then split only by whether the display card has 7, 8, or 9 foil swatches.

Wrong options:

- (A) 1405: This omits the valid case in which exactly 7 foil swatches are chosen.
- (B) 57195: This omits the valid case in which all 9 chosen swatches are foil swatches.
- (C) 20758550400: This counts arrangements of the same chosen 9 swatches as different display cards.
- (D) 55810: This omits the valid case in which exactly 8 foil swatches are chosen.

**`gmat-quant-gen-g_xgma_0aebbe_b3-2026-0006`**

A design catalog has 12 foil swatches, 9 matte swatches, 14 linen swatches, and 9 speckled swatches. A display card is made by choosing exactly 9 different swatches, including at least 7 foil swatches. How many different display cards can be made?

- (A) 408892
- (B) 148378728960
- (C) 408672
- (D) 393052
- (E) 16060

Stated key: **(A) 408892**

Worked solution:

1. Non-foil swatches: m = 9 + 14 + 9 = 32.
2. If 7 foil swatches are chosen, the count is C(12,7)C(32,2) = 792*496 = 392832.
3. If 8 foil swatches are chosen, the count is C(12,8)C(32,1) = 495*32 = 15840.
4. If 9 foil swatches are chosen, the count is C(12,9)C(32,0) = 220*1 = 220.
5. These cases are disjoint and cover all ways to choose at least 7 foil swatches among 9 swatches.
6. w = 392832 + 15840 + 220 = 408892.
7. w = 408892.
8. Answer: A

Faster method: Pool the non-foil swatches as 32 choices, then split only by whether the display card has 7, 8, or 9 foil swatches.

Wrong options:

- (B) 148378728960: This counts arrangements of the same chosen 9 swatches as different display cards.
- (C) 408672: This omits the valid case in which all 9 chosen swatches are foil swatches.
- (D) 393052: This omits the valid case in which exactly 8 foil swatches are chosen.
- (E) 16060: This omits the valid case in which exactly 7 foil swatches are chosen.

**`gmat-quant-gen-g_xgma_0aebbe_b3-2026-0010`**

A design catalog has 9 foil swatches, 13 matte swatches, 10 linen swatches, and 11 speckled swatches. A display card is made by choosing exactly 9 different swatches, including at least 7 foil swatches. How many different display cards can be made?

- (A) 20503
- (B) 20197
- (C) 7440128640
- (D) 20502
- (E) 307

Stated key: **(A) 20503**

Worked solution:

1. Non-foil swatches: m = 13 + 10 + 11 = 34.
2. If 7 foil swatches are chosen, the count is C(9,7)C(34,2) = 36*561 = 20196.
3. If 8 foil swatches are chosen, the count is C(9,8)C(34,1) = 9*34 = 306.
4. If 9 foil swatches are chosen, the count is C(9,9)C(34,0) = 1*1 = 1.
5. These cases are disjoint and cover all ways to choose at least 7 foil swatches among 9 swatches.
6. w = 20196 + 306 + 1 = 20503.
7. w = 20503.
8. Answer: A

Faster method: Pool the non-foil swatches as 34 choices, then split only by whether the display card has 7, 8, or 9 foil swatches.

Wrong options:

- (B) 20197: This omits the valid case in which exactly 8 foil swatches are chosen.
- (C) 7440128640: This counts arrangements of the same chosen 9 swatches as different display cards.
- (D) 20502: This omits the valid case in which all 9 chosen swatches are foil swatches.
- (E) 307: This omits the valid case in which exactly 7 foil swatches are chosen.

Family sign-off: reviewer ____________  verdict (accept / rewrite / reject family) ________  notes ______________________


## Where the items live

`cartridges/gmat_quant/generated/exam2026.jsonl` (ids `gmat-quant-gen-<family>-2026-NNNN`), added in commit `742563d`. Family
specs: `src/prepzy_check/families/bank/gmat_quant.json`; provenance: `provenance_gmat.json` in the same folder.

## What happens with the result

1. The reviewer returns the filled CSV and a one-paragraph note (who they are, their qualification, date; the owner decides how
   to record independence).
2. Rejected items or families are retired through the normal retirement tool, then regenerated if wanted; accepted-after-rewording
   items are regenerated from a corrected spec, not hand-edited.
3. Only after step 1 may the owner approve wording such as "reviewed by a GMAT subject-matter expert" and then only for the
   accepted items. Do not describe the reviewer's name, employer or score range in public copy without their written consent.
4. A reviewer is also needed for GRE Quant and SAT Math items (`docs/70` owner decision 4); this packet covers GMAT only.

