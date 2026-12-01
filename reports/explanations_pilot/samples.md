# Explanation rewrite: samples (30 Nov 2026)

Model `gpt-5.4-mini-2026-03-17`. 27 of 30 rewrites passed the code check; spent US$0.0477.
A rewrite that adds a number not in the question, choices or verified solution is rejected by code.
Nothing here is in the bank yet: approving the style comes first.

## sat_math · `sat-math-gen-g_xsat_s003_b2-2026-0005` · medium

**Question.** A portable test instrument maps a dial setting x to an output according to 3(x + 6)/2 - 1(x - 4)/2. During one run, the output was 16. What dial setting produced that output?

Choices: A) 5 · B) 9 · C) 27 · D) 20

**Before (verified solution)**

1. 3(x+6)/2 - 1(x-4)/2 = 16
2. Multiply by 2*2: 3*2(x+6) - 1*2(x-4) = 16*2*2
3. (3*2-1*2)x + 3*2*6 + 1*2*4 = 16*2*2
4. 4x + 44 = 64
5. 4x = 64 - 44 = 4*5
6. x = 5
7. Answer: A

**After (rewrite)**

1. Start with 3(x+6)/2 - 1(x-4)/2 = 16 because the output is 16.
2. Multiply by 2*2 to clear the fractions: 3*2(x+6) - 1*2(x-4) = 16*2*2.
3. Expand and collect x terms and constants: 4x + 44 = 64.
4. Subtract 44 from both sides, then divide by 4: x = 5.
5. Answer: A

**Wrong options: before → after**

- **B**: The negative coefficient was incorrectly distributed as a negative to both terms in (x - 4).  
  → If you treat the negative sign in -1(x-4) as if it only changes one part, you can end up with the wrong constant. Instead, distribute the -1 to both x and -4 so the equation stays balanced.
- **C**: The constant 44 was kept positive when moved from the left side of the equation.  
  → If you stop at 4x+44=64 and leave 44 on the left, you get the wrong value. Instead, move 44 to the other side first so you can isolate 4x.
- **D**: After isolating the term 4x, the coefficient 4 was not divided out.  
  → If you find 4x but do not divide by 4, you will keep the coefficient and get the wrong dial setting. Instead, finish by dividing both sides by 4 to get x.

Code check: PASS

## sat_math · `sat-math-fig-parallel-014` · easy

**Question.** In the figure shown, line m is parallel to line n. What is the value of x?

Choices: A) 145 · B) 55 · C) 35 · D) 45

**Before (verified solution)**

1. Line m is parallel to line n, so the marked angles are equal.
2. x = 35
3. Answer: C

**After (rewrite)**

1. Line m is parallel to line n, so the marked angles are equal.
2. x = 35
3. Answer: C

**Wrong options: before → after**

- **A**: The angles were treated as supplementary when they are equal.  
  → If you treat the two angles as supplementary, you get 145. Instead, check whether parallel lines make the angles equal or add to 180°.
- **B**: The angle was subtracted from 90°.  
  → If you subtract 35 from 90, you get 55. Instead, use the parallel-lines rule: the marked angles are equal or supplementary, not related to 90.
- **D**: A slip in the arithmetic.  
  → If you make an arithmetic slip, you may get 45. Instead, the angle marked x is the same as 35 because the lines are parallel.

Code check: PASS

## sat_math · `sat-math-gen-g_xsat_8d3916_b2-2026-0004` · medium

**Question.** A bacteria sample contains 4 cells when it is started. The number of cells is multiplied by 2 each hour. A sensor begins recording 4 hours after the sample is started. At x hours after the sensor begins recording, the sample contains 512 cells. What is the value of x?

Choices: A) 5 · B) 3 · C) 7 · D) 11

**Before (verified solution)**

1. The total time since the sample started is x + 4 hours.
2. 4*2^(x + 4) = 512
3. 2^(x + 4) = 512/4 = 2^7
4. x + 4 = 7
5. x = 7 - 4 = 3
6. Answer: B

**After (rewrite)**

1. The sample started with 4 cells and doubles every hour, so use 4*2^(x + 4).
2. The sensor starts 4 hours later, so the total growth time is x + 4 hours.
3. Set this equal to 512: 4*2^(x + 4) = 512.
4. Divide by 4 first, so 2^(x + 4) = 512/4 = 2^7.
5. So x + 4 = 7, which gives x = 3.
6. Answer: B

**Wrong options: before → after**

- **D**: The 4 hours before recording began were subtracted from x instead of added to x, which makes the final value too large.  
  → If you subtract the 4 hours from x instead of adding them, you make the time too large and get 11. Instead, use x + 4 for the total growth time.
- **C**: This matches the total growth time as x but ignores the 4 hours that passed before recording began.  
  → If you use x as the total growth time and ignore the 4 hours before the sensor started, you get 7. Instead, the total time is x + 4.
- **A**: The starting amount 4 was not divided out before matching powers of 2.  
  → If you forget to divide out the starting 4, you can get the wrong power of 2 and end up at 5. Instead, first write 2^(x + 4) = 512/4.

Code check: PASS

## sat_math · `sat-math-gen-g_xsat_s083_b3-2026-0007` · hard

**Question.** Let k be an integer. For the function f defined by f(x) = ((x - 5)^3 - 3(x - 5))/2 + 8, the equation f(x) = k has exactly 3 distinct real solutions. What is the value of k?

Choices: A) 8 · B) 9 · C) 10 · D) 7

**Before (verified solution)**

1. Let y = x - 5, so f(x) = (y^3 - 3y)/2 + 8.
2. f'(x) = (3y^2 - 3)/2.
3. f'(x) = 0 when 3y^2 = 3, so y = -1 or y = 1.
4. At y = -1, f(x) = ((-1)^3 - 3(-1))/2 + 8 = 9.
5. At y = 1, f(x) = (1^3 - 3(1))/2 + 8 = 7.
6. A horizontal line y = k intersects the cubic in 3 distinct real points only when 7 < k < 9.
7. The only integer in this interval is 8, so k = 8.
8. Answer: A

**After (rewrite)**

1. Let y = x - 5, so f(x) = (y^3 - 3y)/2 + 8.
2. We look for where the cubic turns, so set f'(x) = 0.
3. f'(x) = (3y^2 - 3)/2, so 3y^2 = 3 and y = -1 or y = 1.
4. At y = -1, f(x) = ((-1)^3 - 3(-1))/2 + 8 = 9, and at y = 1, f(x) = (1^3 - 3(1))/2 + 8 = 7.
5. A horizontal line y = k gives exactly 3 distinct real solutions only when 7 < k < 9.
6. The only integer in that interval is 8. Answer: A

**Wrong options: before → after**

- **B**: The local maximum level was treated as allowed, but at that level the graph is tangent and gives only 2 distinct real solutions.  
  → If you use the top turning point as allowed, you get 9. But at that level the line just touches the graph, so you only get 2 distinct real solutions. Use 7 < k < 9, not an endpoint.
- **D**: The local minimum level was treated as allowed, but at that level the graph is tangent and gives only 2 distinct real solutions.  
  → If you use the bottom turning point as allowed, you get 7. But at that level the line just touches the graph, so you only get 2 distinct real solutions. Use 7 < k < 9, not an endpoint.
- **C**: A value above the local maximum was selected, but a horizontal line above the local maximum intersects this cubic only once.  
  → If you pick a value above the local maximum, you get 10. But a line above the highest turning point meets the cubic only once. Keep k strictly between 7 and 9.

Code check: PASS

## sat_math · `sat-math-fig-exterior-006` · medium

**Question.** In triangle PQR shown, side PQ is extended past Q. What is the value of x?

Choices: A) 255 · B) 70 · C) 105 · D) 75

**Before (verified solution)**

1. The exterior angle equals the sum of the two remote interior angles: x = 70 + 35 = 105.
2. Check: angle Q = 180 − 70 − 35 = 75, and x = 180 − 75 = 105.
3. Answer: C

**After (rewrite)**

1. The exterior angle equals the sum of the two remote interior angles. This is why we add 70 and 35.
2. So x = 70 + 35 = 105.
3. Answer: C

**Wrong options: before → after**

- **A**: 360° was used instead of 180°.  
  → If you use 360° instead of the triangle angle rule, you get 255. Instead, use the exterior angle rule for triangles.
- **B**: Only one remote interior angle was used.  
  → If you only use one remote interior angle, you get 70. Instead, add both remote interior angles.
- **D**: The interior angle at Q was found; x is the exterior angle.  
  → If you find the interior angle at Q, you get 75. That is not x, because x is the exterior angle.

Code check: PASS

## sat_math · `sat-math-gen-g_xsat_0280cc_b3-2026-0006` · hard

**Question.** The quadratic function f is defined by f(x) = x^2 - 24x + 149, and the linear function g is defined by g(x) = 2x + k. If f(g(2)) = 5, what is the value of k?

Choices: A) -205 · B) 8 · C) 16 · D) 1

**Before (verified solution)**

1. f(x) = x^2 - 24x + 149 = (x - 12)^2 + 5
2. g(2) = 2(2) + k = 4 + k
3. f(g(2)) = (4 + k - 12)^2 + 5
4. (4 + k - 12)^2 + 5 = 5
5. 4 + k - 12 = 0
6. k = 12 - 4 = 8
7. Answer: B

**After (rewrite)**

1. Rewrite f(x) as (x - 12)^2 + 5. This shows when f equals 5.
2. Find g(2): g(2) = 2(2) + k = 4 + k.
3. Now put 4 + k into f. Since f(g(2)) = 5, we get (4 + k - 12)^2 + 5 = 5.
4. So 4 + k - 12 = 0, which gives k = 12 - 4.
5. Answer: B

**Wrong options: before → after**

- **A**: This evaluates g(f(2)) instead of f(g(2)).  
  → You may have used the functions in the wrong order. If you do g(f(2)) instead of f(g(2)), you get a different result; instead, find g(2) first and then substitute into f.
- **D**: This uses the minimum value of f as the input value that gives the minimum.  
  → You may have used the minimum value of f without using the input that makes it happen. If you only say the minimum is 5, you miss that the input must be 12; instead, set 4 + k equal to 12.
- **C**: This changes the sign of the 4 term while isolating k.  
  → You may have made a sign mistake when isolating k. If you change 4 + k = 12 into the wrong subtraction, you get the wrong value; instead, subtract 4 from both sides to get k = 12 - 4.

Code check: PASS

## sat_math · `sat-math-gen-g_xsat_s034_b2-2026-0007` · medium

**Question.** A controller uses the calibration formula (x + 3)(x + 4) + qx + 37. For every real value of x, this formula must be equivalent to (x + 7)^2. What value of q is required?

Choices: A) 11 · B) 14 · C) -21 · D) 7

**Before (verified solution)**

1. (x + 3)(x + 4) + qx + 37 = x^2 + (3 + 4 + q)x + 3*4 + 37
2. 3*4 + 37 = 7^2
3. (x + 7)^2 = x^2 + 2*7x + 7^2
4. 3 + 4 + q = 2*7
5. q = 2*7 - 3 - 4 = 3 + 4
6. Answer: D

**After (rewrite)**

1. Expand the product first, because both brackets contribute to the x-term and the constant term.
2. (x + 3)(x + 4) + qx + 37 = x^2 + (3 + 4 + q)x + 3*4 + 37
3. Since the formula must match (x + 7)^2, the x-coefficient must be 2*7.
4. So 3 + 4 + q = 2*7, which gives q = 2*7 - 3 - 4 = 3 + 4.
5. Answer: D

**Wrong options: before → after**

- **B**: The student drops both cross terms when expanding the product, so q is made to supply the entire target x-coefficient.  
  → If you drop the cross terms completely, you make q do all the work and get 14. Instead, remember the product already gives 3 + 4 in the x-coefficient.
- **C**: The student matches the x-coefficient to the negative middle term of (x - 7)^2 instead of the specified positive middle term.  
  → If you match the square to a negative middle term, you are thinking of (x - 7)^2, not (x + 7)^2. Instead, the given square has x-coefficient 2*7.
- **A**: The student includes only one of the two cross terms when expanding the product.  
  → If you include only one cross term from (x + 3)(x + 4), you miss part of the x-coefficient and can get 11. Instead, use both cross terms, so the x-term is 3 + 4 + q.

Code check: PASS

## sat_math · `sat-math-gen-g_xsat_149e83_b3-2026-0003` · hard

**Question.** A support panel is in the shape of a right triangle. Its area is 210 square inches, and its longest side is 37 inches long. Let θ be the acute angle opposite the shorter leg of the triangle. What is sin θ?

Choices: A) 37/12 · B) 12/35 · C) 35/37 · D) 12/37

**Before (verified solution)**

1. Let the leg lengths be a and b, with a <= b.
2. ab = 2(210) = 420.
3. a^2 + b^2 = 37^2, so (a + b)^2 = 37^2 + 2(420) = 47^2.
4. a + b = 47.
5. (b - a)^2 = 37^2 - 2(420) = 23^2, so b - a = 23.
6. a = (47 - 23)/2 = 12.
7. x = sin θ = 12/37.
8. Answer: D

**After (rewrite)**

1. Let the leg lengths be a and b, with a <= b.
2. ab = 2(210) = 420.
3. a^2 + b^2 = 37^2, so (a + b)^2 = 37^2 + 2(420) = 47^2.
4. a + b = 47.
5. (b - a)^2 = 37^2 - 2(420) = 23^2, so b - a = 23.
6. a = (47 - 23)/2 = 12.
7. sin θ = 12/37.
8. Answer: D

**Wrong options: before → after**

- **C**: This uses the leg adjacent to θ over the hypotenuse, which is cos θ.  
  → You may have used adjacent over hypotenuse, which is cos θ. To avoid that, use the side opposite θ for sine, not the side next to θ.
- **B**: This uses the opposite leg over the adjacent leg, which is tan θ.  
  → You may have used opposite over adjacent, which is tan θ. To avoid that, for sine you must divide by the hypotenuse, not the other leg.
- **A**: This inverts the sine ratio by putting the hypotenuse over the opposite side.  
  → You may have flipped the sine ratio and used hypotenuse over opposite side. To avoid that, remember sin θ = opposite/hypotenuse, not the other way round.

Code check: PASS

## sat_math · `sat-math-fig-vertex_x-012` · medium

**Question.** The graph of the quadratic function f is shown in the xy-plane. What is the x-coordinate of the vertex of the graph?

Choices: A) 8 · B) 4 · C) 2 · D) -1

**Before (verified solution)**

1. A parabola is symmetric about the vertical line through its vertex.
2. The x-intercepts are 3 and 5, so the vertex is halfway between them.
3. x = (3 + 5)/2 = 4
4. Answer: B

**After (rewrite)**

1. A parabola is symmetric about the vertical line through its vertex.
2. The x-intercepts are 3 and 5, so the vertex is halfway between them.
3. x = (3 + 5)/2 = 4
4. Answer: B

**Wrong options: before → after**

- **A**: The intercepts were added without halving.  
  → If you add 3 and 5 and stop there, you get 8. Instead, you need the midpoint because the vertex is halfway between the x-intercepts.
- **C**: The distance between the intercepts was found.  
  → If you find the distance between 3 and 5, you get 2. Instead, use the midpoint, not the difference.
- **D**: The y-coordinate (minimum value) was given instead of the x-coordinate.  
  → If you think of the vertex as the lowest point, you may give the y-value or a position other than the x-coordinate. Instead, use the axis of symmetry halfway between the x-intercepts.

Code check: PASS

## sat_math · `sat-math-fig-line_eq-008` · medium

**Question.** Which of the following is an equation of the line shown in the xy-plane?

Choices: A) y = x - 3 · B) y = -x + 3 · C) y = x + 3 · D) y = 3x + 1

**Before (verified solution)**

1. The slope is 1 and the line crosses the y-axis at 3.
2. y = x + 3
3. Answer: C

**After (rewrite)**

1. The line goes up as you move left to right, so the slope is positive.
2. Using the graph, the line crosses the y-axis at 3.
3. So the equation is y = x + 3.
4. Answer: C

**Wrong options: before → after**

- **A**: The sign of the y-intercept was reversed.  
  → If you reverse the sign of the y-intercept, you get y = x - 3. Instead, read where the line crosses the y-axis.
- **B**: The sign of the slope was reversed.  
  → If you reverse the sign of the slope, you get a line that falls left to right. Instead, check whether the line rises or falls.
- **D**: The slope and the y-intercept were swapped.  
  → If you swap the slope and y-intercept, you get y = 3x + 1. Instead, remember y = mx + b, where m is the slope and b is the y-intercept.

Code check: PASS

## gre_quant · `gre-quant-gen-g_xgre_3b10f9_b2-2026-0007` · medium

**Question.** A warehouse combines two lots of event tickets before placing them in one inventory. Lot A has 11 red tickets, 7 purple tickets, and 10 tickets of other colors. Lot B has 6 red tickets, 10 purple tickets, and 4 tickets of other colors. If one ticket is selected at random from the combined inventory, what is the probability that it is neither red nor purple?

Choices: A) 39/140 · B) 0.625 · C) 7/24 · D) 5/14 · E) 17/24

**Before (verified solution)**

1. Lot A contains 11+7+10 = 28 tickets.
2. Lot B contains 6+10+4 = 20 tickets.
3. The combined inventory contains 28+20 = 48 tickets.
4. The number of red or purple tickets is 11+7+6+10 = 34.
5. The number of tickets that are neither red nor purple is 48-34 = 14.
6. Therefore, h = 14/48 = 7/24.
7. Answer: C

**After (rewrite)**

1. Lot A has 11+7+10 = 28 tickets, and Lot B has 6+10+4 = 20 tickets. We do this first to find the whole inventory size.
2. The combined inventory has 28+20 = 48 tickets.
3. Red or purple tickets are 11+7+6+10 = 34, so neither red nor purple means 48-34 = 14 tickets.
4. The probability is 14/48 = 7/24.
5. Answer: C

**Wrong options: before → after**

- **E**: This gives the probability of selecting a red or purple ticket instead of its complement.  
  → You may have found the chance of red or purple tickets rather than the chance of neither. To avoid that, subtract the red and purple tickets from the total first.
- **B**: This subtracts the red and purple tickets from Lot A but omits those from Lot B.  
  → You may have left out Lot B when counting red and purple tickets. If you only use Lot A, you get a smaller total; instead, subtract red and purple from both lots.
- **D**: This uses Lot A's rate of other-color tickets as if it were the rate for the combined inventory.  
  → You may have used only Lot A's other-color fraction. That ignores Lot B, so the result is not for the combined inventory; instead, use 14 out of 48.
- **A**: This averages the two lot rates equally instead of weighting them by their lot sizes.  
  → You may have averaged the two lot probabilities instead of using the combined totals. That treats both lots as if they had the same size; instead, count all tickets together.

Code check: PASS

## gre_quant · `gre-quant-gen-g_xgre_91c362_b3-2026-0003` · hard

**Question.** A solid is made by attaching one hemisphere to each circular end of a right circular cylinder. The cylinder and the hemispheres all have radius 9. If the total volume of the solid is 1458 pi cubic units, what is the height of the cylindrical part?

Choices: A) 54 · B) 12 · C) 63 · D) 18 · E) 6

**Before (verified solution)**

1. The two hemispheres together have the volume of one sphere.
2. V_hemispheres = (4/3)*pi*9^3 = 972pi
3. V_cylinder = pi*9^2*x = 81pi*x
4. 81pi*x + 972pi = 1458pi
5. 81x = 1458 - 972 = 486
6. x = 486/81 = 6
7. Answer: E

**After (rewrite)**

1. The two hemispheres together make one sphere. That is why we use the sphere volume first.
2. Sphere volume = (4/3)*pi*9^3 = 972pi.
3. The cylinder volume is pi*9^2*x = 81pi*x, where x is the height.
4. Add the two parts to get the total volume: 81pi*x + 972pi = 1458pi.
5. So 81x = 1458 - 972 = 486, and x = 486/81 = 6.
6. Answer: E

**Wrong options: before → after**

- **D**: This uses the total volume as if the solid were only the cylinder, ignoring both hemispheres.  
  → If you ignore the hemispheres and use the total volume as if it were only the cylinder, you get too large a height. Instead, subtract the two-hemisphere volume first.
- **C**: This matches a surface-area expression to the volume coefficient.  
  → If you match the volume problem to a surface-area formula, you get a wrong value. Instead, use volume for both the sphere part and the cylinder part.
- **A**: The cylinder's base area was treated as pi times the radius instead of pi times the radius squared.  
  → If you use pi times 9 instead of pi times 9^2 for the cylinder base, you get the wrong cylinder volume. Instead, the base area uses radius squared, so the cylinder term is 81pi*x.
- **B**: This counts the two hemispheres as only one hemisphere.  
  → If you treat the two hemispheres as only one hemisphere, you only count half of their volume. Instead, two hemispheres make one sphere, so their combined volume is 972pi.

Code check: PASS

## gre_quant · `gre-quant-gen-g_xgre_003ce7_b3-2026-0002` · hard

**Question.** A set of 8 measurements has a mean of 52. When the smallest and largest measurements are removed, the mean of the remaining measurements is 50. If the largest measurement is 76 greater than the smallest measurement, what is the largest measurement?

Choices: A) 20 · B) 46 · C) 192 · D) 96 · E) 58

**Before (verified solution)**

1. Total of all 8 measurements = 8*52 = 416
2. Total of the remaining 6 measurements = (8 - 2)*50 = 300
3. Sum of the smallest and largest measurements = 416 - 300 = 116
4. Let x be the largest measurement, so the smallest measurement is x - 76.
5. x + (x - 76) = 116
6. 2x = 116 + 76 = 192
7. x = 96
8. Answer: D

**After (rewrite)**

1. Total of all 8 measurements = 8*52 = 416
2. Total of the remaining 6 measurements = (8 - 2)*50 = 300
3. Sum of the smallest and largest measurements = 416 - 300 = 116
4. Let x be the largest measurement, so the smallest measurement is x - 76.
5. x + (x - 76) = 116
6. 2x = 116 + 76 = 192
7. x = 96
8. Answer: D

**Wrong options: before → after**

- **B**: The mean 50 after the removal was multiplied by 8 instead of by 8 - 2.  
  → If you use 8 instead of 8 - 2 for the remaining measurements, you get the wrong total. Instead, the remaining 6 measurements have mean 50.
- **E**: This uses the sum of the smallest and largest measurements but ignores that the largest is 76 greater than the smallest.  
  → If you ignore the fact that the largest is 76 greater than the smallest, you may pick 58. Instead, use both the sum 116 and the difference 76.
- **C**: The difference was added to the sum without dividing by 2.  
  → If you add 76 to 116 without dividing by 2, you get 192. Instead, set up x + (x - 76) = 116 and solve for x.
- **A**: This treats x as the smaller measurement while answering for the larger measurement.  
  → If you treat x as the smaller measurement, you can end up with 20. Instead, x is the largest measurement, so the smaller one is x - 76.

Code check: PASS

## gre_quant · `gre-quant-gen-g_xgre_40fa22_b1-2026-0005` · easy

**Question.** Of the 46 respondents in a recreation survey, 25 said they use the pool, 27 said they use the indoor track, and 10 said they use both the pool and the indoor track. How many respondents use exactly one of these two facilities?

Choices: A) 4 · B) 10 · C) 32 · D) 42 · E) 52

**Before (verified solution)**

1. 25 + 27 = 52
2. 2*10 = 20
3. x = 25 + 27 - 2*10
4. x = 52 - 20
5. x = 32
6. Answer: C

**After (rewrite)**

1. 25 + 27 = 52
2. 2*10 = 20
3. x = 25 + 27 - 2*10
4. x = 52 - 20
5. x = 32
6. Answer: C

**Wrong options: before → after**

- **E**: The respondents who use both facilities were counted once in each facility total, but they should not be included in exactly one.  
  → If you add the two group totals and do not remove the double-counted overlap, you can get 52. Instead, subtract the 10 who were counted twice.
- **D**: This finds the number who use at least one of the two facilities, not the number who use exactly one.  
  → If you count everyone who uses at least one facility, you can get 42. But the question wants only the people who use one facility, not both.
- **B**: The overlap was selected even though exactly one excludes respondents who use both facilities.  
  → If you count only the overlap part, you get 10. That is not exactly one facility, because those people use both pool and track.
- **A**: This computes the number who use neither facility instead of the number who use exactly one.  
  → If you find the people who are not in either group, you can end up with 4. But the question asks for exactly one facility, so you must subtract the overlap from the two totals.

Code check: PASS

## gre_quant · `gre-quant-gen-g_xgre_2bd9a7_b1-2026-0002` · easy

**Question.** During six shifts, a loading dock recorded the following numbers of bins processed: 12, 21, 6, 18, 25, and 14. If x is the sum of the median and the range of these six numbers, what is x?

Choices: A) 18 · B) 35 · C) 33 · D) 41 · E) 31

**Before (verified solution)**

1. Ordered values: 6, 12, 14, 18, 21, 25
2. Median = (14 + 18)/2 = 16
3. Range = 25 - 6 = 19
4. x = median + range = 16 + 19
5. x = 35
6. Answer: B

**After (rewrite)**

1. Order the numbers from least to greatest: 6, 12, 14, 18, 21, 25. This helps you find the median and the range correctly.
2. There are 6 numbers, so the median is the average of the 3rd and 4th numbers: (14 + 18)/2 = 16.
3. The range is the greatest minus the least: 25 - 6 = 19.
4. Add the median and the range: 16 + 19 = 35.
5. Answer: B

**Wrong options: before → after**

- **C**: The lower of the two middle ordered values, 14, was used as the median instead of averaging 14 and 18.  
  → If you take only the lower middle value, 14, you miss that there are two middle numbers. Instead, average 14 and 18 to get the median.
- **E**: The 3rd and 4th values in the original list, 6 and 18, were averaged without first sorting the list.  
  → If you average the 3rd and 4th numbers before sorting, you use the wrong middle values. Instead, sort the list first, then use 14 and 18.
- **A**: The first and last values as listed, 12 and 14, were used to find the range.  
  → If you use the first and last numbers in the list as the range, you get 14, not the range. Instead, use the greatest and least ordered values: 25 - 6 = 19.
- **D**: The greatest value, 25, was used in place of the range.  
  → If you use 25 by itself, you are using the greatest value instead of the range. Instead, find greatest minus least first.

Code check: PASS

## gre_quant · `gre-quant-gen-g_xgre_509daf_b2-2026-0004` · medium

**Question.** A workshop's per-unit service charge is $254. The charge is increased by 20% and then a 10% discount is applied to the increased charge. A customer orders 3 units. What is the total charge, rounded to the nearest dollar?

Choices: A) $824 · B) $91 · C) $823 · D) $838 · E) $991

**Before (verified solution)**

1. Per-unit charge after the increase = 254(100+20)/100 = 304.8
2. Order total after the increase = 3*304.8
3. Order total after the discount = 3*304.8*(100-10)/100 = 822.96
4. Rounded total = floor(822.96+0.5) = 823
5. h = 823
6. Answer: C

**After (rewrite)**

1. Start with the per-unit charge 254.
2. Increase it by 20%, so the new per-unit charge is 254(100+20)/100 = 304.8.
3. For 3 units, multiply: 3*304.8.
4. Then apply the 10% discount to that total: 3*304.8*(100-10)/100 = 822.96.
5. Round 822.96 to the nearest dollar: 823.
6. Answer: C

**Wrong options: before → after**

- **D**: The increase and discount rates are combined as one net rate on the original charge.  
  → You may have combined the 20% increase and 10% discount as one step on the original charge. Instead, increase first, then apply the discount.
- **B**: The discount rate is treated as the fraction of the increased charge that remains.  
  → You may have used only the discount part and ignored the 20% increase. The discount is taken from the increased charge, not from 254.
- **E**: The discount magnitude is added to the increase instead of reducing the increased charge.  
  → You may have added the 10% discount to the 20% increase instead of reducing the increased charge. A discount means you multiply by (100-10)/100.
- **A**: The increased per-unit charge is rounded before the discount and total are calculated.  
  → You may have rounded the increased per-unit charge too early, before applying the discount. Keep 304.8 unrounded until the final step.

Code check: PASS

## gre_quant · `gre-quant-gen-g_xgre_b4f6c0_b2-2026-0004` · medium

**Question.** A camp storage room packed sample packets at a rate of 27 per hour for 2 hours and then at a rate of 45 per hour for 4 hours. If the same total number of sample packets had been packed at a constant rate for the entire 6 hours, what would that constant rate have been, in sample packets per hour?

Choices: A) 33 · B) 39 · C) 117 · D) 36 · E) 72

**Before (verified solution)**

1. Total sample packets packed: 27*2 + 45*4 = 234.
2. Total time: 2 + 4 = 6 hours.
3. At a constant rate of x, the total would be x*6.
4. x*6 = 234.
5. x = 234/6.
6. x = 39.
7. Answer: B

**After (rewrite)**

1. First find the total number of sample packets packed: 27*2 + 45*4 = 234.
2. Then find the total time: 2 + 4 = 6 hours.
3. If the rate was constant, then rate * 6 = 234.
4. So the constant rate is 234/6 = 39.
5. Answer: B

**Wrong options: before → after**

- **D**: The two hourly rates were averaged as if they lasted for the same amount of time.  
  → If you average 27 and 45, you ignore that 45 lasted longer. Instead, use the total packed over the total time.
- **A**: The number of hours for each rate was assigned to the other rate.  
  → If you swap the times for the two rates, you match the wrong rate to the wrong number of hours. Instead, use 27*2 and 45*4 with their own times.
- **C**: The total output was divided by only the first time period instead of by all the hours.  
  → If you divide the total by only 2, you are using just the first time period. Instead, divide by all 6 hours.
- **E**: The two rates were added instead of being combined over the total time.  
  → If you add 27 and 45, you are combining rates without using the hours. Instead, first find the total number packed, then divide by 6.

Code check: PASS

## gre_quant · `gre-quant-gen-g_xgre_bb91a4_b3-2026-0010` · hard

**Question.** A rectangular storage bin contains 34 cubic feet of plastic beads, which is 60% of its capacity. A redesigned rectangular storage bin has length, width, and height each 33% greater than the corresponding dimension of the original. If the redesigned storage bin is filled to 60% of its capacity with the same material, by what percent is the amount of plastic beads greater than the original amount?

Choices: A) 65657/809 · B) 76.89 · C) 1352637/10000 · D) 5232/91 · E) 99

**Before (verified solution)**

1. Original capacity = 100*34/60.
2. New capacity = (100*34/60)*((100+33)/100)^3.
3. New amount = (60/100)*(100*34/60)*((100+33)/100)^3 = 34*((100+33)/100)^3.
4. New amount/original amount = ((100+33)/100)^3.
5. 1 + p/100 = ((100+33)/100)^3.
6. p = 1352637/10000.
7. Answer: C

**After (rewrite)**

1. Original capacity = 100*34/60.
2. The new bin scales each side by (100+33)/100, so its capacity scales by ((100+33)/100)^3.
3. New amount = (60/100)*(100*34/60)*((100+33)/100)^3 = 34*((100+33)/100)^3.
4. So the ratio new amount/original amount is ((100+33)/100)^3.
5. Set 1 + p/100 = ((100+33)/100)^3, so p = 1352637/10000.
6. Answer: C

**Wrong options: before → after**

- **E**: The three linear percent increases were added instead of multiplying the three scale factors.  
  → If you add the 33% changes instead of multiplying the three scale factors, you undercount the growth. Instead, use the same scale factor three times because all three dimensions change.
- **B**: Only two of the three dimensions were included in the volume scale factor.  
  → If you only use two dimensions, you miss one factor in the volume change. Instead, volume depends on length, width, and height, so you need the cube.
- **D**: The increase was divided by the redesigned amount instead of by the original amount.  
  → If you divide by the redesigned amount, you get the wrong kind of percent change. Instead, compare the increase to the original amount.
- **A**: The common fill percentage was incorrectly applied to the percent increase itself.  
  → If you use the 60% fill rate in the percent-increase step itself, you get the wrong ratio. Instead, the 60% cancels because both bins are filled to the same fraction.

Code check: PASS

## gre_quant · `gre-quant-gen-g_xgre_722808_b3-2026-0005` · hard

**Question.** A storage tank was 40% full. Then 8025 gallons were pumped in and 150 gallons were drained out, leaving the tank 65% full. What is the capacity of the tank, in gallons?

Choices: A) 7500 · B) -31500 · C) 32100 · D) 31500 · E) 315

**Before (verified solution)**

1. 8025 - 150 = 7875
2. (40x)/100 + 7875 = (65x)/100
3. 7875 = ((65 - 40)x)/100
4. 7875 = (25x)/100
5. x = 100(7875)/25
6. x = 31500
7. Answer: D

**After (rewrite)**

1. 8025 - 150 = 7875 because the drained amount reduces the amount added.
2. Let x be the tank capacity. The tank starts with (40x)/100 and ends with (65x)/100.
3. So (40x)/100 + 7875 = (65x)/100.
4. That means 7875 = ((65 - 40)x)/100, so 7875 = (25x)/100.
5. Solving gives x = 31500.
6. Answer: D

**Wrong options: before → after**

- **E**: The percents 40% and 65% were used as 40 and 65 instead of as fractions of the capacity.  
  → If you treat 40% and 65% as 40 and 65, you miss the percent meaning. Instead, write them as fractions of x: (40x)/100 and (65x)/100.
- **B**: The initial and final percent-full amounts were reversed when setting up the equation.  
  → If you swap the starting and ending amounts, you make the change negative. Instead, the tank starts at (40x)/100 and ends at (65x)/100.
- **A**: The x-terms were combined by adding the percent coefficients instead of subtracting them.  
  → If you add the percent parts instead of subtracting them, you get the wrong equation. Instead, use the change from 40% to 65%, so the difference is 25% of x.
- **C**: The drained-out amount was ignored, so the gross amount pumped in was treated as the net increase.  
  → If you ignore the 150 drained out, you use 8025 as the net increase. Instead, use 8025 - 150 because both actions affect the amount in the tank.

Code check: PASS

## gre_quant · `gre-quant-gen-g_xgre_21dd1b_b2-2026-0006` · medium

**Question.** A right circular storage tank has a base circumference of 6π inches and a height of 9 inches. If the volume of the storage tank is kπ cubic inches, what is k?

Choices: A) 72 · B) 81 · C) 9 · D) 27 · E) 324

**Before (verified solution)**

1. 2πr = 6π
2. 2r = 6
3. r = 3
4. kπ = πr^2h = π(3)^2(9)
5. k = 81
6. Answer: B

**After (rewrite)**

1. Use the circumference formula for a circle: 2πr = 6π. This is done to find the radius.
2. Divide by 2π: 2r = 6, so r = 3.
3. Now use the cylinder volume formula: V = πr^2h. Substitute the given radius and height: kπ = π(3)^2(9).
4. So k = 81.
5. Answer: B

**Wrong options: before → after**

- **E**: The base diameter 6 was used as the radius in the cylinder volume formula.  
  → If you use 6 as the radius instead of using 6/2 = 3, you get a much larger value. Instead, first find the radius from the circumference.
- **D**: The radius was multiplied by the height without being squared.  
  → If you multiply the radius by the height without squaring the radius, you miss the r^2 part. Instead, use πr^2h, not πrh.
- **C**: Only the coefficient of the circular base area was found, and the height was omitted.  
  → If you stop after finding the base area coefficient and do not multiply by the height, you get 9. Instead, include the height 9 in the volume formula.
- **A**: The surface-area formula for a closed cylinder was used instead of the volume formula.  
  → If you use the surface-area formula for a closed cylinder instead of the volume formula, you get the wrong coefficient. Instead, use V = πr^2h.

Code check: PASS

## gmat_quant · `gmat-quant-gen-g_xgma_f61924_b2-2026-0008` · medium

**Question.** For 12 shifts, a counter showed an average of 46 items processed per shift. In a review, 4 of the shift counts must each be increased by the same number x, while each of the remaining shift counts must be decreased by 6. After these corrections, the average is 53 items per shift. What is x?

Choices: A) 9 · B) 11 · C) 125 · D) 33 · E) 7

**Before (verified solution)**

1. 12*46 = 552
2. 12*53 = 636
3. 636 - 552 = 84
4. 4x - (12 - 4)*6 = 84
5. 4x = 84 + (12 - 4)*6
6. x = 33
7. Answer: D

**After (rewrite)**

1. 12*46 = 552, because the average times the 12 shifts gives the original total.
2. 12*53 = 636, because the new average times the same 12 shifts gives the corrected total.
3. 636 - 552 = 84, so the corrections change the total by 84.
4. 4x - (12 - 4)*6 = 84, because 4 shifts go up by x and the other 12 - 4 shifts go down by 6.
5. x = 33.
6. Answer: D

**Wrong options: before → after**

- **E**: This treats the increase in the average as the increase made to each raised shift.  
  → You may have thought the rise in the average is the same as x. The average increase gives the total change 84, not the individual shift increase.
- **A**: This counts the shifts decreased by 6 as if they increased the total.  
  → You may have treated the 8 decreased shifts as if they add to the total. They actually lower it, so use 4x - (12 - 4)*6.
- **C**: This rebuilds the original total using only the 4 shifts that were increased.  
  → You may have used only the 4 corrected shifts to find the original total. The average 46 is for all 12 shifts, so start with 12*46.
- **B**: This spreads the upward correction across all 12 shifts instead of only the 4 raised shifts.  
  → You spread the increase across all 12 shifts instead of only the 4 raised shifts. That gives the wrong total change; instead use 4x for the 4 increased shifts.

Code check: REJECTED: new numbers not in the material: 8

## gmat_quant · `gmat-quant-gen-g_xgma_ea6875_b2-2026-0002` · medium

**Question.** A clerk has a positive integer x of shipping labels. When the shipping labels are arranged in stacks of 4, 2 are left over. When the same shipping labels are arranged in stacks of 6, 2 are left over. If x is greater than 14 and less than 38, what is x?

Choices: A) 22 · B) 50 · C) 24 · D) 6 · E) 26

**Before (verified solution)**

1. gcd(4,6) = 2
2. lcm(4,6) = 4*6/2 = 12
3. x = 12n + 2 for some integer n
4. 14 < 12n + 2 < 38
5. 1 < n < 3, so n = 2
6. x = 12*2 + 2 = 26
7. Answer: E

**After (rewrite)**

1. The number must leave 2 left over in both cases, so x - 2 is divisible by 4 and by 6.
2. That means x - 2 must be a common multiple of 4 and 6, so we use lcm(4,6) = 12.
3. So x = 12n + 2 for some integer n.
4. Now use the condition 14 < x < 38: 14 < 12n + 2 < 38.
5. This gives 1 < n < 3, so n = 2, and x = 12*2 + 2 = 26.
6. Answer: E

**Wrong options: before → after**

- **B**: This treats 4*6 as the common repeat distance instead of finding the least common multiple.  
  → If you treat 4*6 as the repeat distance, you get the wrong value. Instead, use the least common multiple, which is 12.
- **D**: This uses the greatest common factor 2 as the repeat distance, but satisfying both remainder conditions requires a common multiple.  
  → If you use 2 as the repeat distance, you are using the wrong idea. You need a common multiple of 4 and 6, so use 12, not 2.
- **A**: This adds the two stack sizes and treats that sum as the repeat distance.  
  → If you add 4 and 6, you may think the repeat distance is 10. Instead, the repeat distance comes from lcm(4,6) = 12.
- **C**: This finds the common multiple part but forgets that 2 items are left over.  
  → If you forget the 2 left over, you get a value of the form 12n. Instead, the remainder must be included, so x = 12n + 2.

Code check: REJECTED: new numbers not in the material: 10

## gmat_quant · `gmat-quant-gen-g_xgma_f43a71_b2-2026-0009` · medium

**Question.** For the first 7 days of a project, a clerk checked an average of 12 samples per day. For the next 14 days, the clerk had an average of r samples per day. If the clerk averaged 20 samples per day over all 21 days, what was the average number of samples checked per day during the next 14 days?

Choices: A) 36 · B) 14 · C) 24 · D) 20 · E) 28

**Before (verified solution)**

1. 7*12 = 84
2. 21*20 = 420
3. 14*r = 420 - 84
4. 14*r = 336
5. r = 24
6. Answer: C

**After (rewrite)**

1. First find the total number of samples in the first 7 days: 7*12 = 84.
2. Then find the total number of samples in all 21 days: 21*20 = 420.
3. The next 14 days must account for the rest, so 14*r = 420 - 84.
4. That gives 14*r = 336, so r = 24.
5. Answer: C

**Wrong options: before → after**

- **E**: The two period averages were averaged equally, ignoring that the next period has 14 days and the first has 7 days.  
  → You may have treated the two averages as if they counted the same number of days. They do not: the first part has 7 days and the next part has 14 days, so you must use the weighted total.
- **A**: The day counts were attached to the wrong period averages.  
  → You may have matched the 7 days with r and the 14 days with 12 by mistake. Keep the periods in order: first 7 days go with 12, and the next 14 days go with r.
- **B**: The overall mean was multiplied by only the number of days in the next period, not by all 21 days.  
  → You may have used only the 14-day period when finding the total number of samples. The overall total must use all 21 days, so start with 21*20.
- **D**: The overall average was given as the answer instead of solving for the next period's average.  
  → You may have stopped at the overall average of 20 instead of solving for the next 14-day average. The question asks for r, so use the totals to isolate r.

Code check: PASS

## gmat_quant · `gmat-quant-gen-mean-2026-0012` · easy

**Question.** The mean of 5 numbers is 13. 4 of the numbers are 7, 7, 11 and 14. What is the remaining number?

Choices: A) 52 · B) 26 · C) 27 · D) 28 · E) 13

**Before (verified solution)**

1. Total = 5 × 13 = 65
2. Sum of the 4 = 39
3. x = 65 - 39 = 26
4. Answer: B

**After (rewrite)**

1. Total = 5 × 13 = 65, because the mean times the number of values gives the total.
2. Sum of the 4 numbers = 7 + 7 + 11 + 14 = 39.
3. The remaining number is 65 - 39 = 26, because the 5 numbers must add to 65.
4. Answer: B

**Wrong options: before → after**

- **E**: The total of all 5 numbers is 5 × 13; the working used 4 × 13.  
  → You may have used 4 × 13 instead of 5 × 13. That gives the sum of only 4 numbers, not all 5. Use 5 × 13 first, then subtract the 4 known numbers.

Code check: PASS

## gmat_quant · `gmat-quant-gen-g_xgma_02edf1_b3-2026-0001` · hard

**Question.** A file originally contained 7 quality ratings. Their average was 71, their median was 80, and their range was 50. One additional score, lower than every original score, was then inserted. After the insertion, the average was 65, the median was 75, and the range was 66. What is the sum of the original smallest score and the original score immediately below the original median?

Choices: A) 109 · B) 145 · C) 119 · D) 44 · E) 80

**Before (verified solution)**

1. Original total = 7*71.
2. New total = 8*65.
3. Inserted score = 8*65 - 7*71 = 23.
4. New range = original largest - inserted score, so original largest = 66 + 23 = 89.
5. Original range = original largest - original smallest, so original smallest = 89 - 50 = 39.
6. After a new lowest score is inserted, the new median is the average of the original median and the original score immediately below it.
7. Thus the score immediately below the original median = 2*75 - 80 = 70.
8. u = 39 + 70 = 109.
9. Answer: A

**After (rewrite)**

1. Original total = 7*71 and new total = 8*65, so the inserted score is 8*65 - 7*71 = 23.
2. Because the inserted score is lower than every original score, the new range is original largest - 23 = 66, so original largest = 66 + 23 = 89.
3. The original range is 50, so original smallest = 89 - 50 = 39.
4. With one new lowest score inserted, the new median is the average of the original median and the original score immediately below it. So 75 is the average of 80 and that score, giving 2*75 - 80 = 70.
5. Now add the original smallest score and the original score immediately below the original median: 39 + 70 = 109.
6. Answer: A

**Wrong options: before → after**

- **C**: This treats the original median as if it were also the score immediately below it after the new lowest score shifts the median position.  
  → You may be treating the original median as the score below it after the insertion. The new median is the average of those two middle scores, so use 2*75 - 80 to find the lower middle score.
- **E**: This treats the change in average as though it were the inserted score itself.  
  → You may be thinking the inserted score is found directly from the average change. It comes from the totals, not from subtracting averages, so use 8*65 - 7*71.
- **D**: This rebuilds the new total using the old count instead of the new count after the insertion.  
  → You may be using 7 scores instead of 8 when you find the inserted score. The average after insertion is based on 8 scores, so use 8*65 - 7*71.
- **B**: This assumes the new average is the simple average of the old average and the inserted score, ignoring that the old average represents 7 scores.  
  → You may be averaging the old average and the inserted score as if they had equal weight. The original average comes from 7 scores, so you must compare totals with 7*71 and 8*65 instead.

Code check: PASS

## gmat_quant · `gmat-quant-gen-g_xgma_0aebbe_b3-2026-0009` · hard

**Question.** A design catalog has 12 foil swatches, 7 matte swatches, 8 linen swatches, and 10 speckled swatches. A display card is made by choosing exactly 9 different swatches, including at least 7 foil swatches. How many different display cards can be made?

Choices: A) 237820 · B) 90790761600 · C) 249975 · D) 250195 · E) 12595

**Before (verified solution)**

1. Non-foil swatches: m = 7 + 8 + 10 = 25.
2. If 7 foil swatches are chosen, the count is C(12,7)C(25,2) = 792*300 = 237600.
3. If 8 foil swatches are chosen, the count is C(12,8)C(25,1) = 495*25 = 12375.
4. If 9 foil swatches are chosen, the count is C(12,9)C(25,0) = 220*1 = 220.
5. These cases are disjoint and cover all ways to choose at least 7 foil swatches among 9 swatches.
6. w = 237600 + 12375 + 220 = 250195.
7. w = 250195.
8. Answer: D

**After (rewrite)**

1. Non-foil swatches: 7 + 8 + 10 = 25, because the 9 swatches must come from foil and non-foil groups.
2. Count the cases with exactly 7 foil swatches: C(12,7)C(25,2) = 792*300 = 237600.
3. Count the cases with exactly 8 foil swatches: C(12,8)C(25,1) = 495*25 = 12375.
4. Count the cases with exactly 9 foil swatches: C(12,9)C(25,0) = 220*1 = 220.
5. Add the disjoint cases: 237600 + 12375 + 220 = 250195.
6. Answer: D

**Wrong options: before → after**

- **E**: This omits the valid case in which exactly 7 foil swatches are chosen.  
  → If you leave out the case with exactly 7 foil swatches, you only count part of the valid cards. Instead, include 237600 + 12375 + 220.
- **A**: This omits the valid case in which exactly 8 foil swatches are chosen.  
  → If you leave out the case with exactly 8 foil swatches, you miss one valid group of cards. Instead, include 237600 + 12375 + 220.
- **C**: This omits the valid case in which all 9 chosen swatches are foil swatches.  
  → If you leave out the case with all 9 swatches foil, you miss a valid end case. Instead, include 237600 + 12375 + 220.
- **B**: This counts arrangements of the same chosen 9 swatches as different display cards.  
  → If you count different orders of the same 9 swatches, you make extra cards that do not exist. Instead, use combinations, because order does not matter.

Code check: PASS

## gmat_quant · `gmat-quant-gen-g_xgma_4a8b20_b2-2026-0010` · medium

**Question.** Machine A can complete one order in 40 hours, and machine B can complete one order in 80 hours. They work together for 12 hours. Then machine A is reassigned, and machine B works alone until the order is complete. For how many more hours does machine B work alone?

Choices: A) 64 · B) 22 · C) 44 · D) 62 · E) 72

**Before (verified solution)**

1. 12/40 + 12/80 + h/80 = 1
2. h/80 = 1 - 12/40 - 12/80
3. h/80 = 1 - (12*1)/(4*10) - (12*1)/(8*10)
4. h/80 = 1 - (3*1)/10 - (3*1)/(2*10)
5. h/80 = 1 - (9*1)/(2*10)
6. h = 80(1 - (9*1)/(2*10)) = 8*10 - 36*1
7. h = 44
8. Answer: C

**After (rewrite)**

1. Let h be the number of extra hours machine B works alone.
2. In 12 hours, machine A does 12/40 of the order and machine B does 12/80 of the order.
3. The whole order is 1, so 12/40 + 12/80 + h/80 = 1.
4. Solving gives h = 44.
5. Answer: C

**Wrong options: before → after**

- **A**: The two solo completion times were averaged and used as the combined-machine completion time.  
  → If you average 40 and 80 first, you miss that work rates add when machines work together. Use 12/40 + 12/80 for the 12 shared hours.
- **E**: The two solo times were added and treated as the time for the machines working together.  
  → If you add 40 and 80 as if they were times working together, you are mixing up time and rate. Use the rates 1/40 and 1/80, then multiply by 12.
- **D**: The average of the two rates was used instead of the sum of the two rates while both machines worked.  
  → If you use an average rate during the first 12 hours, you undercount the work done together. Both machines work at the same time, so add their rates.
- **B**: The final solo period was assigned to machine A instead of machine B.  
  → If you keep machine A in the final part, you use the wrong rate. After machine A leaves, only machine B works, so the last term is h/80.

Code check: PASS

## gmat_quant · `gmat-quant-gen-g_xgma_99d440_b2-2026-0010` · medium

**Question.** A department used 40% of its starting budget for facility costs. It then used 50% of the remaining budget for materials. After paying a fixed $33 service fee, it had $39 left. What was the starting budget?

Choices: A) $163 · B) $720 · C) $130 · D) $240 · E) $20

**Before (verified solution)**

1. After facility costs, the fraction left was 60/100.
2. After materials, the fraction left was (60/100)(50/100) = 3000/10000.
3. 3000/10000*b - 33 = 39
4. 3000/10000*b = 39 + 33
5. b = 10000(39 + 33)/3000
6. b = 240
7. Answer: D

**After (rewrite)**

1. After facility costs, 60/100 of the budget was left.
2. Then 50/100 of that remaining amount was left, so the budget after both expenses was (60/100)(50/100)b.
3. After the fixed 33 service fee, 39 was left, so (60/100)(50/100)b - 33 = 39.
4. So (60/100)(50/100)b = 39 + 33, which gives b = 240.
5. Answer: D

**Wrong options: before → after**

- **B**: This treats the 50% materials cost as a percent of the original budget instead of a percent of the amount remaining.  
  → If you use 50% of the original budget instead of 50% of the remaining budget, you overcount the materials cost. Instead, use 60/100 first, then 50/100 of what is left.
- **A**: This subtracts the fixed service fee before applying the percentage expenses.  
  → If you subtract the 33 service fee before the percentage expenses, you get the wrong setup. The fee came after both percentages, so keep it at the end of the equation.
- **C**: This ignores the fixed service fee and treats the final amount left as the amount after only the percentage expenses.  
  → If you forget the 33 service fee, you stop too early. The amount before the fee was 39 + 33, not 39.
- **E**: This adds the service fee to the amount left instead of subtracting it from the budget.  
  → If you add the fee to the 39 left in the wrong place, you mix up what was paid and what remained. The fee reduces the budget, so it must be subtracted in the equation.

Code check: PASS

## gmat_quant · `gmat-quant-gen-g_xgma_7f6011_b2-2026-0010` · medium

**Question.** A service desk tracked online orders for several days. During the first 2 days, the desk averaged 16 online orders per day. During the next 2 days, it averaged 32 online orders per day. After one more day, the average over all the days was 31 online orders per day. How many online orders were handled on the final day?

Choices: A) 107 · B) 28 · C) 59 · D) 45 · E) 31

**Before (verified solution)**

1. First period total: 2*16 = 32.
2. Second period total: 2*32 = 64.
3. Total before the final day: 32 + 64 = 96.
4. All 5 days together: 31*5 = 155.
5. x = 155 - 96 = 59.
6. Answer: C

**After (rewrite)**

1. First find the total for the first 2 days: 2*16 = 32. This is needed because 16 is an average, not a total.
2. Then find the total for the next 2 days: 2*32 = 64.
3. So before the final day, the total is 32 + 64 = 96.
4. There are 5 days altogether, so the total for all 5 days is 31*5 = 155.
5. Subtract the first 4 days from the 5-day total: 155 - 96 = 59.
6. Answer: C

**Wrong options: before → after**

- **B**: The final day was included in the total but not in the number of days.  
  → If you mix up the average per day with the total for all days, you can end up with 28. Instead, multiply each average by how many days it covers first.
- **E**: The overall average per day was given instead of the number handled on the final day.  
  → If you use the overall average 31 as if it were the final day's count, you get 31. Instead, the final day is the total for 5 days minus the total for the first 4 days.
- **D**: The two multi-day averages were treated as if each represented one day.  
  → If you treat 16 and 32 as totals for just 1 day each, you miss the fact that each is an average over 2 days. Instead, use 2*16 and 2*32.
- **A**: The averages 16 and 32 were used as totals without multiplying by the numbers of days.  
  → If you forget to multiply the averages by 2, you only count the averages themselves and get 107. Instead, turn each multi-day average into a total first.

Code check: REJECTED: new numbers not in the material: 4

## gmat_quant · `gmat-quant-gen-g_xgma_5112d6_b1-2026-0001` · easy

**Question.** A shipping log for 5 crates showed an average weight of 50 pounds per crate. Later, one crate that had been entered as 20 pounds was found to actually weigh 40 pounds. What is the correct average weight, in pounds, of the 5 crates?

Choices: A) 46 · B) 48 · C) 70 · D) 54 · E) 55

**Before (verified solution)**

1. 5m = 5(50) - 20 + 40
2. 5m = 5(50) + (40 - 20)
3. 40 - 20 = 20
4. 5m = 5(50) + 20
5. m = 50 + 20/5 = 54
6. Answer: D

**After (rewrite)**

1. The average of 5 crates was 50, so the total weight was 5(50).
2. One crate was changed from 20 to 40, so the total must increase by 40 - 20.
3. So the corrected total is 5(50) + 20.
4. Now divide by 5 to get the correct average: 50 + 20/5 = 54.
5. Answer: D

**Wrong options: before → after**

- **B**: The listed average was treated as if it described only the other 5 - 1 crates.  
  → If you treat 50 as the average for only the other crates, you miss that it already describes all 5 crates. Instead, start with the total 5(50) and then fix the wrong crate.
- **E**: The correction was divided by the number of crates not being corrected instead of by the total number of crates.  
  → If you divide the correction by a number other than 5, you are not finding the average of all 5 crates. Instead, the change in the average is (40 - 20)/5.
- **A**: The old entry was added back and the true weight was subtracted, reversing the correction.  
  → If you subtract 40 and add 20, you reverse the correction and make the total too small. Instead, the crate really changed from 20 to 40, so use 5(50) - 20 + 40.
- **C**: The full change in one crate's weight was added to the average instead of to the total.  
  → If you add the whole change 40 - 20 to the average, you forget there are 5 crates sharing that change. Instead, add the change to the total, then divide by 5.

Code check: PASS

