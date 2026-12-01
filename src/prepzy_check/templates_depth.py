"""Exam-depth template families (20 Nov 2026): GRE Quant and GMAT Focus Quant, written after an independent blind
review rated whole template families (GRE averages, quantitative comparison, triangles, quadratics; GMAT remainders,
exponents, work rates) as drills below the real exam.

Every family here asks for two or more ideas in one question (a weighted mean with a corrected member, a mean with a
median constraint, a remainder that needs two conditions, an exponent equation whose bases must be unified, a work
problem with a pause or a late joiner, a mixture with a twist). Code computes the key and every wrong option from the
parameters; each wrong option is the answer of ONE named misconception with its own explanation; `givens` and
`key_values` carry the equations that hold at the key, so the serve gate (`serve_gate.key_is_proved`) proves the key by
code; where a family answers an optimisation ("the greatest possible ..."), the builder also proves optimality by
exhaustive search. Nothing is drafted by a model.

These families are DEPTH_ONLY: the bank top-up (scripts/build_math_coverage.py) does not use them; the items are
materialised by scripts/build_depth_quant.py into cartridges/<exam>/generated/depth2026.jsonl.
"""
from __future__ import annotations

import math
from fractions import Fraction

from prepzy_check import misconceptions as mc
from prepzy_check.templates import LETTERS_GRE, LETTERS_SAT, TEMPLATES, Template, num
from prepzy_check.templates_v22_transfer import _build

M = mc.Misconception
GRE, SAT = LETTERS_GRE, LETTERS_SAT
F = Fraction


def _m(mid, skill, etype, name, why, step, drill):
    return M(mid, skill, etype, name, why, step, (drill,))


NEW = [
    # ---- averages (GRE)
    _m("dq.avg.divided_by_old_count", "averages", "slip", "Divided the new total by the old count",
       "After a value is added there is one more value, so the divisor must be the new count.",
       "Divide by the new count of values.", "How many values are there after one is added?"),
    _m("dq.avg.kept_replaced_value", "averages", "concept", "Kept the replaced value in the total",
       "A replaced value leaves the data: its old amount must be subtracted before the new one is added.",
       "Subtract the old value, then add the new one.", "When a value is replaced, what happens to the old amount?"),
    _m("dq.avg.replacement_sign", "averages", "slip", "Applied the replacement the wrong way round",
       "The total changes by (new − old), not by (old − new).", "New total = old total − old value + new value.",
       "If a value of 40 is replaced by 50, does the total go up or down?"),
    _m("dq.avg.mean_of_two_means", "averages", "concept", "Averaged two means without weights",
       "A mean of means is correct only when the groups have the same size; weight each mean by its count.",
       "Add the group totals, then divide by the total count.", "When can two group means be averaged directly?"),
    _m("dq.avg.skipped_correction", "averages", "misread", "Ignored the corrected score",
       "The question asks for the corrected mean, so the change in one score must change the total.",
       "Total after correction = old total − wrong score + right score.", "What changes in the total when one score is fixed?"),
    _m("dq.avg.correction_direction", "averages", "slip", "Applied the correction in the wrong direction",
       "The total changes by (right − wrong), not (wrong − right).", "Total after correction = old total − wrong + right.",
       "A score of 60 is corrected to 70: does the class total go up or down?"),
    _m("dq.avg.correction_on_mean", "averages", "concept", "Added the correction to the mean instead of the total",
       "One score changes the total; the mean moves by the change divided by the count.",
       "Change the total first, then divide by the count.", "How far does one score of +10 move the mean of 20 scores?"),
    _m("dq.avg.count_after_removal", "averages", "slip", "Forgot the added number in the new count",
       "After removing some numbers and adding one, the count is (old count − removed + 1).",
       "Count the numbers that are left, then the one that was added.", "How many numbers are left after removing 2 of 8 and adding 1?"),
    _m("dq.avg.removed_mean_as_total", "averages", "concept", "Subtracted the removed group's mean, not its total",
       "The removed numbers contribute their total (count × mean) to the original total.",
       "Subtract (count × mean) of the removed group.", "Two numbers with mean 20 are removed: how much total leaves?"),
    _m("dq.avg.removal_as_addition", "averages", "slip", "Added the removed numbers",
       "Removed numbers leave the total; they are subtracted.", "Remaining total = original total − removed total.",
       "Does removing numbers raise or lower a total?"),
    _m("dq.avg.assumed_distinct", "averages", "misread", "Assumed the integers were distinct",
       "Only 'distinct' forces the other values apart; otherwise they may repeat the smaller value.",
       "Reread: may the integers repeat?", "When may two integers in a list be equal?"),
    _m("dq.avg.ignored_distinct", "averages", "misread", "Ignored that the integers are distinct",
       "Distinct integers cannot repeat, so each of the other values must be at least one more than the one below.",
       "Raise each repeated value by one step.", "What is the smallest integer above 7 that is not 7?"),
    _m("dq.avg.all_others_smallest", "averages", "concept", "Set every other value to the smallest",
       "Values above the median cannot be smaller than the median.", "Minimise each value subject to its position in order.",
       "In an ordered list of 5, which values are at least the median?"),
    _m("dq.avg.median_counted_once", "averages", "slip", "Counted the median only once",
       "In a list of five, the value just above the median is also at least the median.", "Two values are at least the median.",
       "How many of the five values sit at or above the median?"),
    _m("dq.avg.dropped_two_values", "averages", "slip", "Left two values out of the total",
       "All five values add to five times the mean, including the two that are as small as allowed.",
       "Use every value in the total.", "How many values go into the total of five integers?"),
    _m("dq.avg.rounded_up", "averages", "concept", "Rounded up where the total allows only rounding down",
       "The smallest value can only be as large as the total allows; a larger value would push the total above the mean.",
       "Round down, then confirm the total can be reached.", "If 2a ≤ 15 for an integer a, what is the greatest a?"),
    _m("dq.avg.forgot_upper_bound", "averages", "concept", "Ignored that the value above the median is at least the median",
       "Treating that value as equal to the smallest breaks the order of the list.", "Order the list before choosing values.",
       "Can the fourth of five ordered values be below the third?"),
    _m("dq.avg.others_at_median", "averages", "concept", "Set the values around the median to the median",
       "To make the smallest value as large as possible the value below the median should be as small as allowed: it can equal the smallest.",
       "Make each other value only as large as its position needs.", "To make a as large as possible, how small may b be?"),
    _m("dq.avg.range_as_largest", "averages", "misread", "Used the range as the largest value",
       "The range is largest − smallest, so the largest value is smallest + range.", "Largest = smallest + range.",
       "If the smallest is 12 and the range is 9, what is the largest?"),
    _m("dq.avg.forgot_smallest", "averages", "slip", "Left the smallest value out of the total",
       "The smallest value is one of the five and is part of the total.", "Include every value in the total.",
       "How many values are in the total?"),
    _m("dq.avg.wrong_count", "averages", "slip", "Divided the remainder among the wrong number of values",
       "After taking out two values, three values remain.", "Count the values that are left.", "How many values remain after removing two of five?"),
    _m("dq.avg.removed_once", "averages", "slip", "Removed one value instead of all the leavers",
       "Each leaver takes their amount out of the total, so subtract count × amount.",
       "Subtract (leavers × amount).", "If 3 people earning 40 leave, how much does the total fall?"),
    _m("dq.avg.skipped_removal", "averages", "misread", "Ignored the people who left",
       "The question asks for the mean after the change, so the leavers must come out of the total and the count.",
       "Remove them from both the total and the count.", "Do the leavers change the count?"),
    # ---- triangles and quadratics (GRE)
    _m("dq.tri.altitude_as_median", "triangles", "concept", "Used half the hypotenuse for the altitude",
       "Half the hypotenuse is the median to the hypotenuse, not the altitude from the right angle.",
       "Use area = (1/2) × leg × leg = (1/2) × hypotenuse × altitude.", "Do the median and altitude to the hypotenuse coincide?"),
    _m("dq.tri.area_as_altitude", "triangles", "slip", "Gave the area instead of the altitude",
       "The area uses a factor 1/2 and a base; the altitude is found from it.", "Altitude = 2 × area ÷ hypotenuse.",
       "What do you divide area by to get an altitude?"),
    _m("dq.tri.harmonic_slip", "triangles", "concept", "Divided the product of the legs by their sum",
       "The altitude uses the hypotenuse, not the sum of the legs.", "Altitude = (leg × leg) ÷ hypotenuse.",
       "Which side is the altitude drawn to?"),
    _m("dq.tri.forgot_half", "triangles", "slip", "Forgot the 1/2 in the triangle area",
       "The area of a triangle is (1/2) × base × height.", "Area = (1/2) × base × height.", "How many triangles make a rectangle?"),
    _m("dq.tri.leg_as_height", "triangles", "concept", "Used an equal side as the height",
       "In an isosceles triangle the height to the base is not a side; it is found with the Pythagorean theorem.",
       "Height = √(side² − half-base²).", "Is a slanted side perpendicular to the base?"),
    _m("dq.tri.half_base_as_base", "triangles", "slip", "Used half of the base as the base",
       "The perimeter gives the whole base; half of it is only used inside the right triangle.", "Area = (1/2) × whole base × height.",
       "Which length is the base of the whole triangle?"),
    _m("dq.tri.exterior_as_interior", "triangles", "concept", "Gave the interior angle for the exterior angle",
       "The exterior angle is supplementary to the interior angle at that vertex.", "Exterior = 180 − interior.",
       "What do an interior angle and its exterior angle add to?"),
    _m("dq.tri.exterior_largest_only", "triangles", "concept", "Used one remote angle for the exterior angle",
       "The exterior angle equals the SUM of the two remote interior angles.", "Exterior = sum of both remote angles.",
       "Which two angles add up to an exterior angle?"),
    _m("dq.tri.ratio_parts_as_degrees", "triangles", "slip", "Treated the ratio parts as degrees",
       "Ratio parts are shares of 180°, not degrees.", "Each part = 180 ÷ (sum of parts).", "What do the three parts of the ratio add to?"),
    _m("dq.tri.complement_used", "triangles", "slip", "Used 90° instead of 180°",
       "An exterior angle is supplementary (180°), not complementary (90°).", "Exterior = 180 − interior.", "How many degrees in a straight line?"),
    _m("dq.tri.area_ratio_as_length", "triangles", "concept", "Used the ratio of areas as the ratio of sides",
       "Areas of similar figures scale with the SQUARE of the side ratio.", "Side ratio = √(area ratio).",
       "If sides double, by what factor does area grow?"),
    _m("dq.tri.ratio_inverted", "triangles", "slip", "Inverted the scale factor",
       "The larger triangle has the larger perimeter, so multiply by the factor greater than one.", "Perimeter scales by the side ratio.",
       "Is the bigger triangle's perimeter larger or smaller?"),
    _m("dq.tri.area_difference_added", "triangles", "concept", "Added the area difference to the perimeter",
       "Different quantities scale in different ways: perimeter by the side ratio, area by its square.", "Scale the perimeter by the side ratio.",
       "Can an area be added to a length?"),
    _m("dq.quad.added_squares", "quadratics", "slip", "Added the squares where the difference of squares was needed",
       "For roots r and s: (r+s)² − (r−s)² = 4rs, so the product is (sum² − difference²)/4.", "Product = (b² − d²)/4.",
       "Expand (r+s)² − (r−s)²."),
    _m("dq.quad.forgot_quarter", "quadratics", "slip", "Forgot to divide by 4",
       "(b² − d²) is four times the product of the roots.", "Divide b² − d² by 4.", "What is (r+s)² − (r−s)² in terms of rs?"),
    _m("dq.quad.gave_root", "quadratics", "misread", "Gave a root instead of the product",
       "The question asks for the constant term, which is the product of the roots.", "c = r × s.", "What does c stand for in x² − bx + c?"),
    _m("dq.quad.square_without_cross", "quadratics", "concept", "Dropped the cross term of the square",
       "(x + y)² = x² + 2xy + y², so x² + y² = (x + y)² − 2xy.", "Subtract 2xy.", "Expand (x + y)²."),
    _m("dq.quad.cross_once", "quadratics", "slip", "Subtracted xy once, not twice",
       "The cross term in (x + y)² is 2xy.", "Subtract 2xy.", "What is the middle term of (x + y)²?"),
    _m("dq.quad.wrong_identity", "quadratics", "concept", "Used the wrong identity for the expression",
       "Check which sum, difference or cube identity gives the expression asked.", "Write the identity before substituting.",
       "How is x³ + y³ written with x + y and xy?"),
    _m("dq.quad.root_sign", "quadratics", "slip", "Gave the root with the wrong sign",
       "The double root is x = −b/(2a); with b positive, it is negative.", "x = −b/(2a).", "What is the sign of −b/(2a) when a, b > 0?"),
    _m("dq.quad.forgot_two", "quadratics", "slip", "Used −b/a for the root",
       "The double root is −b/(2a): the denominator is 2a.", "x = −b/(2a).", "What is the vertex formula?"),
    _m("dq.quad.b_as_root", "quadratics", "misread", "Gave the coefficient b instead of the solution",
       "The question asks for x, not for the coefficient found on the way.", "Substitute b back, then solve for x.", "What does the question ask for?"),
    _m("dq.quad.discriminant_forgot_four", "quadratics", "slip", "Dropped the 4 in the discriminant",
       "One solution means b² − 4ac = 0, so k is b² divided by 4c (or 4a).", "Set b² − 4ac = 0.", "What is the discriminant?"),
    _m("dq.quad.discriminant_two", "quadratics", "slip", "Used 2ac in the discriminant",
       "The discriminant is b² − 4ac.", "Set b² − 4ac = 0.", "What is the discriminant?"),
    # ---- number properties and exponents (GMAT)
    _m("dq.rem.product_of_remainders", "number_properties", "concept", "Multiplied the remainders",
       "A remainder for a combined divisor needs a number that satisfies both conditions, not the product of the remainders.",
       "Find a number that leaves both remainders, then divide by the product.", "Is 3 × 4 a number that leaves 3 and 4?"),
    _m("dq.rem.sum_of_remainders", "number_properties", "concept", "Added the remainders",
       "The sum of two remainders need not be a number that leaves both remainders.", "List numbers that satisfy both.",
       "Does 3 + 4 leave remainder 3 when divided by 5?"),
    _m("dq.rem.swapped_remainders", "number_properties", "slip", "Swapped the remainders between the divisors",
       "Each remainder belongs to its own divisor.", "Match each remainder to its divisor.", "Which divisor goes with which remainder?"),
    _m("dq.rem.not_reduced", "number_properties", "slip", "Did not reduce below the divisor",
       "A remainder is always smaller than the divisor.", "Subtract the divisor until the result is smaller.", "What is the largest remainder for division by 35?"),
    _m("dq.units.cycle_off_by_one", "number_properties", "slip", "Read the units-digit cycle one place off",
       "Exponent 1 is the first digit of the cycle, so the digit is at position (exponent − 1) mod cycle length.",
       "Position = (exponent − 1) mod cycle length.", "What is the units digit of 7¹?"),
    _m("dq.units.ignored_term", "number_properties", "misread", "Left out the last term",
       "Every term of the expression changes the units digit.", "Combine all terms.", "How many terms does the expression have?"),
    _m("dq.units.product_not_sum", "number_properties", "slip", "Multiplied where the expression adds",
       "Follow the operations in the expression.", "Multiply the first two units digits; then add the third.", "Which operations does the expression use?"),
    _m("dq.units.sum_not_product", "number_properties", "slip", "Added where the expression multiplies",
       "Follow the operations in the expression.", "Multiply the first two units digits; then add the third.", "Which operations does the expression use?"),
    _m("dq.factors.forgot_plus_one", "number_properties", "slip", "Counted exponents instead of exponent + 1",
       "A prime with exponent e contributes e + 1 choices (0 through e).", "Multiply (choices per prime).", "How many powers of 2 divide 2³?"),
    _m("dq.factors.counted_all", "number_properties", "misread", "Counted all factors",
       "Only the factors that meet the condition are counted.", "Restrict the exponent choices before multiplying.",
       "Is every factor of n a multiple of 6?"),
    _m("dq.factors.condition_not_removed", "number_properties", "concept", "Did not take the required factor out first",
       "A multiple of d needs at least d's exponents; the remaining choices start there.", "Choices per prime = e − (required) + 1.",
       "How many powers of 2 from 2¹ to 2⁵?"),
    _m("dq.factors.square_floor", "number_properties", "slip", "Used the exponent instead of its half for squares",
       "A perfect-square factor needs even exponents: 0, 2, 4, ...", "Choices per prime = ⌊e/2⌋ + 1.", "Which exponents of 2 give a perfect square?"),
    _m("dq.exp.multiplier_not_distributed", "exponents_roots", "slip", "Did not multiply the whole exponent when changing bases",
       "4^(x+1) = (2²)^(x+1) = 2^(2(x+1)): the 2 multiplies BOTH terms.", "Distribute the multiplier over the exponent.",
       "Write 4^(x+1) as a power of 2."),
    _m("dq.exp.right_base_not_converted", "exponents_roots", "concept", "Did not convert the base on the right",
       "Both sides must be powers of the SAME base before exponents are compared.", "Convert every base to the common base.",
       "Why can 8^x = 2^6 not be compared directly?"),
    _m("dq.exp.sign_slip_collecting", "exponents_roots", "slip", "Made a sign error collecting x-terms",
       "Move a term across the equal sign with the opposite sign.", "Collect x-terms on one side.", "What sign does 3x take on the other side?"),
    _m("dq.exp.shift_ignored", "exponents_roots", "concept", "Ignored the smaller power when factoring",
       "Factoring B^x leaves B^p − B^q only after B^q is taken out too.", "Factor out the lowest power.", "Factor 2^(x+3) − 2^(x+1)."),
    _m("dq.exp.used_larger_shift", "exponents_roots", "slip", "Subtracted the larger shift",
       "After factoring, the common power is x plus the SMALLER shift.", "x + (smaller shift) = m.", "Which power is factored out?"),
    _m("dq.exp.shift_added", "exponents_roots", "slip", "Added the shift instead of subtracting",
       "x + q = m gives x = m − q.", "x = m − q.", "Solve x + 2 = 9."),
    _m("dq.exp.dropped_cross_term", "exponents_roots", "concept", "Dropped the cross term of the square",
       "(√A + √B)² = A + B + 2√(AB).", "Add 2√(AB).", "Expand (a + b)²."),
    _m("dq.exp.root_count_lost", "exponents_roots", "slip", "Lost the radicand's multiplier",
       "√(s·p²) = p√s; the s does not disappear when the sum is squared.", "Square (p+q)√s to get s(p+q)².", "What is (7√3)²?"),
    _m("dq.exp.cross_term_half", "exponents_roots", "slip", "Took the cross term as √(AB), not 2√(AB)",
       "The middle term of a square is twice the product.", "Add 2√(AB).", "What is the middle term of (a + b)²?"),
    _m("dq.exp.minus_as_plus", "exponents_roots", "slip", "Used a plus sign for a difference of roots",
       "(√A − √B)² = A + B − 2√(AB).", "Subtract the cross term.", "Expand (a − b)²."),
    # ---- work rates and mixtures (GMAT)
    _m("dq.work.ignored_head_start", "word_problems", "misread", "Ignored the work done before the second worker joined",
       "The first worker completes part of the job alone, so less is left for the pair.", "Remaining job = 1 − (head start × rate).",
       "How much of a job does A finish alone in 3 days if A takes 12?"),
    _m("dq.work.together_only", "word_problems", "misread", "Gave the time after the joiner arrived",
       "The question asks for the total elapsed time, including the head start.", "Add the head start to the time together.",
       "Does the clock start when the second worker joins?"),
    _m("dq.work.full_pair_time", "word_problems", "concept", "Assumed both worked from the start",
       "The head start is done by one worker alone.", "Use the work already done.", "Did both start together?"),
    _m("dq.work.solo_remaining", "word_problems", "concept", "Finished the job with the first worker alone",
       "The second worker joins and speeds up the rest.", "Use the combined rate for the remainder.", "Does the joiner work?"),
    _m("dq.work.pause_ignored", "word_problems", "misread", "Ignored the pause",
       "While one machine pauses, the other still works, and the total time includes it.", "Count the paused hours with the single rate.",
       "How much does Y do alone in 2 hours?"),
    _m("dq.work.pause_adds_idle_time", "word_problems", "concept", "Treated the pause as lost time for both",
       "The other machine keeps working during the pause.", "Credit the working machine for those hours.", "Does the job stop during the pause?"),
    _m("dq.work.pause_wrong_rate", "word_problems", "slip", "Used the combined rate during the pause",
       "During the pause only one machine works.", "Use the single rate for those hours.", "How many machines work while one pauses?"),
    _m("dq.work.average_of_times", "word_problems", "concept", "Averaged the individual times",
       "Rates add; times do not average.", "Add the rates, then take the reciprocal.", "Is working together slower or faster than alone?"),
    _m("dq.work.forgot_halving", "word_problems", "slip", "Forgot that each worker is counted twice in the pair sums",
       "Adding the three pair rates counts every worker twice, so halve the total.", "All-three rate = (sum of pair rates)/2.",
       "How many times is each worker included in the three pairs?"),
    _m("dq.work.doubled", "word_problems", "slip", "Doubled instead of halved",
       "The three pair rates contain every worker twice, so divide by 2.", "Divide the sum of pair rates by 2.", "How many pairs contain worker A?"),
    _m("dq.work.pair_time_averaged", "word_problems", "concept", "Averaged the three pair times",
       "Time for all three together comes from the sum of the rates.", "Add the rates, take the reciprocal.", "Is the answer an average of times?"),
    _m("dq.work.drain_ignored", "word_problems", "misread", "Ignored the drain",
       "Once the drain opens, the tank fills at the net rate.", "Net rate = fill rate − drain rate.", "Does an open drain slow the filling?"),
    _m("dq.work.drain_added", "word_problems", "concept", "Added the drain rate to the fill rate",
       "A drain works against the pipe: subtract its rate.", "Net rate = fill rate − drain rate.", "Does a drain add or remove water?"),
    _m("dq.work.net_time_only", "word_problems", "misread", "Gave only the time after the drain opened",
       "The question asks for total elapsed time from the start.", "Add the hours before the drain opened.", "When does the clock start?"),
    _m("dq.work.rate_gap_as_time", "word_problems", "concept", "Used the gap between the times",
       "Rates subtract, not times.", "Net rate = 1/a − 1/c.", "Is the difference of times the time with a drain?"),
    _m("dq.mix.forgot_replacement", "ratios_rates", "slip", "Forgot the water that replaced the removed mixture",
       "The removed liters are replaced by water, which adds to the water in the container.", "Add the replacement water.",
       "What goes in after the mixture is removed?"),
    _m("dq.mix.removed_only_milk", "ratios_rates", "concept", "Removed the liters from the milk alone",
       "Removing mixture takes milk and water in the mixture's ratio.", "Remove the same fraction of each part.", "What fraction of the mixture is milk?"),
    _m("dq.mix.ratio_inverted", "ratios_rates", "slip", "Inverted the target ratio",
       "The target is milk : water, so milk is the first term.", "Match each part to its place in the ratio.", "Which term is milk?"),
    _m("dq.mix.removal_ignored", "ratios_rates", "misread", "Ignored the removal of mixture",
       "Removing mixture also removes some milk.", "Subtract the milk that leaves.", "Does the milk change when mixture is removed?"),
    _m("dq.ratio.multiplier_as_total", "ratios_rates", "misread", "Gave the multiplier instead of the total",
       "The ratio parts multiply the unit to give the total number of students.", "Total = (sum of parts) × multiplier.",
       "What does the question ask for?"),
    _m("dq.ratio.girls_not_added", "ratios_rates", "slip", "Left out the students who joined",
       "The new ratio includes those who joined.", "Apply both changes.", "Who joined?"),
    _m("dq.ratio.boys_only", "ratios_rates", "misread", "Gave the number of boys",
       "The question asks for all students originally.", "Total = boys + girls.", "What does the question ask for?"),
    _m("dq.ratio.change_reversed", "ratios_rates", "slip", "Reversed who left and who joined",
       "Read which group loses members and which gains.", "Apply each change to the right group.", "Which group is smaller after the change?"),
    _m("dq.mix.pure_as_zero", "ratios_rates", "concept", "Treated the pure additive as water",
       "Pure alcohol is 100% alcohol, not 0%.", "Add 100% × (liters) to the alcohol.", "How much alcohol is in 10 liters of pure alcohol?"),
    _m("dq.mix.volume_excluded", "ratios_rates", "slip", "Left the pure additive out of the final volume",
       "The added liters increase the volume the percent is taken of.", "Include every liter in the final volume.", "What is the final volume?"),
    _m("dq.mix.weights_swapped", "ratios_rates", "slip", "Swapped the concentrations between the solutions",
       "Each concentration goes with its own volume.", "Match each concentration to its volume.", "Which solution has which concentration?"),
    _m("dq.mix.simple_average", "ratios_rates", "concept", "Averaged the concentrations",
       "The mean concentration is weighted by volume.", "Weight each concentration by its volume.", "When can two percentages be averaged directly?"),
    # ---- SAT twins of misconceptions diagnosed on figure items
    _m("dq.circle.area_for_circumference", "circles", "concept", "Used the area formula for a circumference",
       "A circumference is a length: 2πr, not πr².", "C = 2πr.", "Is a circumference a length or an area?"),
    _m("dq.angles.sum_360", "lines_angles", "concept", "Used 360° for a triangle",
       "The angles of a triangle add to 180°.", "Set the angle sum to 180.", "How many degrees in a triangle?"),
    _m("dq.angles.interior_for_exterior", "lines_angles", "slip", "Used 180 − E as the sum of the remote angles",
       "The two remote angles add to the exterior angle itself.", "Remote angles sum = exterior angle.", "What equals the exterior angle?"),
]
for _x in NEW:
    mc.LIBRARY.setdefault(_x.id, _x)


# --------------------------------------------------------------------------- helpers
def _ok(*vals) -> bool:
    """Every value is a positive number written without a fraction bar, and all are different."""
    vals = [F(v) for v in vals]
    texts = [num(v) for v in vals]
    return all(v > 0 for v in vals) and all("/" not in t for t in texts) and len(set(texts)) == len(texts)


def _sgn(q: int) -> str:
    return f"+ {q}" if q >= 0 else f"- {-q}"


def _lin(p: int, q: int) -> str:
    """A readable p·x + q."""
    head = "x" if p == 1 else f"{p}x"
    return head if q == 0 else f"{head} {_sgn(q)}"


def _linf(p: int, q: int) -> str:
    return f"{p}*x + ({q})"


def _guard(i: int, name: str) -> None:
    if i > 20000:
        raise RuntimeError(f"{name}: no parameters found")


def _t(m, v, why, cor):
    return (m, num(v), why, cor)


# =========================================================================== GRE averages
OPENERS = ["The mean of {n} quiz scores is {A}.", "A lab recorded {n} sample masses, in grams, with a mean of {A} grams.",
           "Over {n} days a kiosk's mean number of customers was {A}.", "The {n} members of a relay squad have a mean time of {A} seconds."]


def avg_swap(letters):
    """A weighted total with a changed member: replace one value, then add one, and ask for the new mean."""
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "avgswap")
            n, A = rng.randint(6, 14), rng.randint(20, 90)
            v, w = rng.randint(A - 18, A + 18), rng.randint(A - 18, A + 18)
            m = A + rng.randint(-6, 6)
            z = m * (n + 1) - (n * A - v + w)
            if m == A or v == w or v < 1 or w < 1 or not 1 <= z <= 160 or z in (v, w):
                continue
            T0 = n * A
            vals = [m, F(T0 - v + w + z, n), F(T0 + w + z, n + 1), F(T0 + v - w + z, n + 1), F(A + z, 2)]
            if _ok(*vals) and vals[4] != A:
                break
        T1, T2 = T0 - v + w, T0 - v + w + z
        opener = rng.choice(OPENERS).format(n=n, A=A)
        q = (f"{opener} One of the values, {v}, is found to be a recording error and is replaced by {w}; then one more "
             f"value, {z}, is added to the data. What is the mean of the resulting {n + 1} values?")
        traps = [_t("dq.avg.divided_by_old_count", vals[1], f"The new total {T2} was divided by the old count {n}; there are {n + 1} values now.",
                    f"{T2}/{n + 1} = {m}"),
                 _t("dq.avg.kept_replaced_value", vals[2], f"The replaced value {v} was never taken out of the total: {T0} + {w} + {z} = {T0 + w + z}.",
                    f"{T0} − {v} + {w} + {z} = {T2}"),
                 _t("dq.avg.replacement_sign", vals[3], f"The replacement was applied backwards ({T0} + {v} − {w}) instead of {T0} − {v} + {w}.",
                    f"{T0} − {v} + {w} = {T1}"),
                 _t("dq.avg.mean_of_two_means", vals[4], f"The old mean {A} and the new value {z} were averaged; the old mean stands for {n} values.",
                    f"({T2})/{n + 1} = {m}")]
        sol = [f"Original total = {n} × {A} = {T0}", f"Replace {v} by {w}: {T0} − {v} + {w} = {T1}",
               f"Add {z}: {T1} + {z} = {T2}", f"New count = {n} + 1 = {n + 1}", f"New mean = {T2} / {n + 1} = {m}"]
        return _build(rng, letters, q, num(m), traps, [num(m + 1), num(m - 1), num(m + 2)], sol,
                      [f"({n}*{A} - {v} + {w} + {z})/{n + 1} = x"], {"x": m},
                      "Track the change in the total only: it moves by (new − old) and then by the added value.")
    return build


def avg_weighted(letters):
    """Two group means with a corrected score in one group: weighted mean of everyone."""
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "avgweighted")
            m_, n_ = rng.randint(8, 24), rng.randint(8, 24)
            a, b = rng.randint(55, 90), rng.randint(55, 90)
            c = rng.randint(40, 95)
            d = rng.randint(40, 100)
            N = m_ + n_
            tot = m_ * a + n_ * b - c + d
            if m_ == n_ or a == b or c == d or tot % N:
                continue
            mean = tot // N
            before = F(m_ * a + n_ * b, N)
            vals = [mean, F(a + b, 2), before, F(m_ * a + n_ * b + c - d, N), before + (d - c)]
            if _ok(*vals):
                break
        who = rng.choice([("Section P", "Section Q", "students", "score"), ("Plant X", "Plant Y", "technicians", "rating")])
        q = (f"{who[0]} has {m_} {who[2]} with a mean {who[3]} of {a}, and {who[1]} has {n_} {who[2]} with a mean {who[3]} of {b}. A "
             f"reviewer finds that one {who[1]} {who[3]} was entered as {c} but should have been {d}. What is the corrected mean "
             f"{who[3]} of all {N} {who[2]}?")
        T = m_ * a + n_ * b
        traps = [_t("dq.avg.mean_of_two_means", vals[1], f"The two means {a} and {b} were averaged, but the groups have {m_} and {n_} members.",
                    f"({m_}×{a} + {n_}×{b} − {c} + {d})/{N} = {mean}"),
                 _t("dq.avg.skipped_correction", vals[2], f"The total {T} was divided by {N} without correcting the score {c} to {d}.",
                    f"({T} − {c} + {d})/{N} = {mean}"),
                 _t("dq.avg.correction_direction", vals[3], f"The correction was applied as {c} − {d} added, instead of − {c} + {d}.",
                    f"{T} − {c} + {d} = {T - c + d}"),
                 _t("dq.avg.correction_on_mean", vals[4], f"The full change {d - c} was added to the mean; one score moves the mean only by {d - c}/{N}.",
                    f"({T - c + d})/{N} = {mean}")]
        sol = [f"Total of the first group = {m_} × {a} = {m_ * a}", f"Total of the second group = {n_} × {b} = {n_ * b}",
               f"Corrected combined total = {m_ * a} + {n_ * b} − {c} + {d} = {T - c + d}", f"Count = {m_} + {n_} = {N}",
               f"Corrected mean = {T - c + d} / {N} = {mean}"]
        return _build(rng, letters, q, num(mean), traps, [num(mean + 1), num(mean - 1), num(mean + 2)], sol,
                      [f"({m_}*{a} + {n_}*{b} - {c} + {d})/{N} = x"], {"x": mean},
                      "Weight each mean by its group size, then let the single corrected score change the total.")
    return build


def avg_removed(letters):
    """Remove k numbers with a given mean, add a new number, find the added number from the new mean."""
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "avgremoved")
            n, A = rng.randint(7, 14), rng.randint(15, 60)
            k, B = rng.choice([2, 3]), rng.randint(A - 12, A + 20)
            Mn = rng.randint(A - 8, A + 8)
            t = (n - k + 1) * Mn - (n * A - k * B)
            vals = [t, (n - k) * Mn - (n * A - k * B), (n - k + 1) * Mn - (n * A - B), (n - k + 1) * Mn - (n * A + k * B)]
            if B != A and 1 <= t <= 200 and all(v > 0 for v in vals) and len({num(v) for v in vals}) == 4:
                break
        q = (f"The mean of {n} numbers is {A}. {['', '', 'Two', 'Three'][k]} of the numbers, whose mean is {B}, are removed, and a new number is "
             f"added; the mean of the resulting {n - k + 1} numbers is {Mn}. What number was added?")
        T0, R, N1 = n * A, n * A - k * B, (n - k + 1)
        traps = [_t("dq.avg.count_after_removal", vals[1], f"The new total was taken as {n - k} × {Mn}, forgetting that the added number counts: there are {N1} numbers.",
                    f"{N1} × {Mn} − {R} = {t}"),
                 _t("dq.avg.removed_mean_as_total", vals[2], f"Only {B} was subtracted for the removed numbers; {k} numbers with mean {B} total {k * B}.",
                    f"{T0} − {k} × {B} = {R}"),
                 _t("dq.avg.removal_as_addition", vals[3], f"The removed total {k * B} was added to {T0} instead of subtracted.",
                    f"{T0} − {k * B} = {R}")]
        sol = [f"Original total = {n} × {A} = {T0}", f"Removed total = {k} × {B} = {k * B}", f"Remaining total = {T0} − {k * B} = {R}",
               f"New count = {n} − {k} + 1 = {N1}", f"New total = {N1} × {Mn} = {N1 * Mn}", f"Added number = {N1 * Mn} − {R} = {t}"]
        return _build(rng, letters, q, num(t), traps, [num(t + 1), num(t - 1), num(Mn)], sol,
                      [f"{n}*{A} - {k}*{B} + t = {N1}*{Mn}"], {"t": t},
                      "Compare the totals: what the new group totals minus what is left of the old group.")
    return build


def avg_max_largest(letters):
    """Five positive integers with a given mean, median and smallest: the greatest possible largest value (proved by search)."""
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "avgmaxlarge")
            distinct = rng.random() < 0.5
            a, c = rng.randint(2, 20), 0
            c = a + rng.randint(3, 18)
            mu = rng.randint(c + 3, c + 25)
            s = 1 if distinct else 0
            e = 5 * mu - 2 * a - 2 * c - 2 * s
            if e < c + 1 + s:
                continue
            wrong_assume = e + 2 if distinct else e - 2
            vals = [e, wrong_assume, 5 * mu - 4 * a, 5 * mu - 2 * a - c, 5 * mu - a - c]
            if len({*vals}) == 5 and all(v > 0 for v in vals):
                break
        # proof by exhaustive search over the two free middle values
        best = max(5 * mu - a - b - c - d for b in range(a + s, c - s + 1) for d in range(c + s, 5 * mu)
                   if 5 * mu - a - b - c - d >= d + s)
        assert best == e, (best, e)
        word = "five distinct positive integers" if distinct else "five positive integers (not necessarily distinct)"
        q = (f"The mean of {word} is {mu}. The median is {c} and the smallest of them is {a}. What is the greatest possible value of the "
             f"largest integer?")
        b_, d_ = a + s, c + s
        traps = [_t("dq.avg.ignored_distinct" if distinct else "dq.avg.assumed_distinct", vals[1],
                    ("The values were allowed to repeat; distinct integers force the second and fourth values up by one." if distinct else
                     "The values were forced apart; the question lets the second value equal the smallest and the fourth equal the median."),
                    f"{a} + {b_} + {c} + {d_} + e = {5 * mu}"),
                 _t("dq.avg.all_others_smallest", vals[2], f"Every other value was set to the smallest {a}, but the median {c} and the fourth value are both at least {c}.",
                    f"e = {5 * mu} − {a} − {b_} − {c} − {d_} = {e}"),
                 _t("dq.avg.median_counted_once", vals[3], f"The median {c} was used once; the fourth value must also be at least {c}.",
                    f"e = {5 * mu} − {a} − {b_} − {c} − {d_} = {e}"),
                 _t("dq.avg.dropped_two_values", vals[4], "Only the smallest and the median were taken out of the total; the second and fourth values also count.",
                    f"e = {5 * mu} − {a} − {b_} − {c} − {d_} = {e}")]
        sol = [f"Total = 5 × {mu} = {5 * mu}", f"Make the other values as small as allowed: second = {b_}, fourth = {d_}",
               f"Known sum = {a} + {b_} + {c} + {d_} = {a + b_ + c + d_}", f"Largest = {5 * mu} − {a + b_ + c + d_} = {e}"]
        return _build(rng, letters, q, num(e), traps, [num(e + 1), num(e - 1), num(e + 3)], sol,
                      [f"{a} + {b_} + {c} + {d_} + e = {5 * mu}"], {"e": e},
                      "To make one value as large as possible, make the others as small as the order allows.")
    return build


def avg_max_smallest(letters):
    """Five integers with a given mean, median and largest: the greatest possible smallest value (proved by search)."""
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "avgmaxsmall")
            c = rng.randint(12, 40)
            e = c + rng.randint(6, 30)
            mu = rng.randint(c - 6, c + 6)
            tot = 5 * mu
            top = tot - 2 * c - e                              # 2a <= top
            if top < 5 or top % 2 == 0:
                continue
            a = top // 2
            if a > c - 1:
                continue
            vals = [a, a + 1, (tot - c - e) // 3, tot - 3 * c - e, c]
            if len(set(vals)) == 5 and all(v > 0 for v in vals):
                break
        best = max(a2 for a2 in range(1, c + 1) for b2 in range(a2, c + 1) for d2 in range(c, e + 1)
                   if a2 + b2 + c + d2 + e == tot)
        assert best == a, (best, a)
        q = (f"The mean of five positive integers is {mu}. The median is {c} and the largest is {e}. The integers are not necessarily distinct. "
             f"What is the greatest possible value of the smallest integer?")
        traps = [_t("dq.avg.rounded_up", vals[1], f"2a + {2 * c + e} cannot exceed {tot}, so a is at most {top / 2:g}; the value was rounded up instead of down.",
                    f"a ≤ {top}/2 = {top / 2:g}, so a = {a}"),
                 _t("dq.avg.forgot_upper_bound", vals[2], f"Every value except the median and the largest was set equal to a, but the fourth value is at least the median {c}.",
                    f"2a + {2 * c + e} ≤ {tot}"),
                 _t("dq.avg.others_at_median", vals[3], f"The second and fourth values were both set to the median {c}; the second can be as small as a itself.",
                    f"2a + {2 * c + e} ≤ {tot}"),
                 _t("dq.avg.gave_median", vals[4], f"{c} is the median; the smallest value is also limited by the total, and here it must be less than {c}.",
                    f"a ≤ {top}/2 = {top / 2:g}, so a = {a}")]
        sol = [f"Total = 5 × {mu} = {tot}", f"Make b and d as small as allowed: b = a, d = {c}", f"a + a + {c} + {c} + {e} ≤ {tot}",
               f"2a ≤ {tot} − {2 * c + e} = {top}", f"a ≤ {top / 2:g}, so the greatest integer is {a}"]
        slack = tot - (2 * a + 2 * c + e)
        b_wit, d_wit = a + slack, c
        assert a + b_wit + c + d_wit + e == tot and a <= b_wit <= c <= d_wit <= e
        return _build(rng, letters, q, num(a), traps, [num(a + 2), num(a - 2), num(a - 1)], sol,
                      [f"a + {b_wit} + {c} + {d_wit} + {e} = {tot}"], {"a": a},
                      "Make the other values as small as the order allows, then round the smallest down.")
    return build


def avg_percent_weights(letters):
    """Percent weights, then some members leave: a weighted mean after a change."""
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "avgpct")
            p = rng.choice([20, 25, 40, 60, 75])
            N = 20 * rng.randint(2, 8)
            S, R = rng.randint(40, 95), rng.randint(20, 80)
            ns = N * p // 100
            k = rng.randint(2, max(2, ns - 1))
            s = rng.randint(S - 12, S + 12)
            tot = ns * S + (N - ns) * R - k * s
            if S == R or k >= ns or tot % (N - k):
                continue
            mean = tot // (N - k)
            before = F(ns * S + (N - ns) * R, N)
            vals = [mean, F(tot, N), F(S + R, 2), before, F(ns * S + (N - ns) * R - s, N - k)]
            if _ok(*vals):
                break
        nr = N - ns
        q = (f"In a company of {N} employees, {p}% work in sales with a mean salary of ${S} thousand, and the rest have a mean salary of "
             f"${R} thousand. Then {k} of the sales employees, each earning ${s} thousand, leave the company. What is the mean salary, in thousands of "
             f"dollars, of the remaining employees?")
        traps = [_t("dq.avg.divided_by_old_count", vals[1], f"The new total {tot} was divided by the old head count {N}; {N - k} people remain.",
                    f"{tot}/{N - k} = {mean}"),
                 _t("dq.avg.mean_of_two_means", vals[2], f"The two means {S} and {R} were averaged, ignoring that {ns} and {nr} people are in the groups.",
                    f"({ns}×{S} + {nr}×{R} − {k}×{s})/{N - k} = {mean}"),
                 _t("dq.avg.skipped_removal", vals[3], f"The mean before anyone left ({num(before)}) was given; the {k} leavers change the total and the count.",
                    f"({ns * S + nr * R} − {k * s})/{N - k} = {mean}"),
                 _t("dq.avg.removed_once", vals[4], f"Only one leaver's {s} was taken from the total; {k} people each earning {s} left.",
                    f"{ns * S + nr * R} − {k} × {s} = {tot}")]
        sol = [f"Sales: {p}% of {N} = {ns} employees, other: {N} − {ns} = {nr}",
               f"Total before = {ns} × {S} + {nr} × {R} = {ns * S + nr * R}", f"Leavers' total = {k} × {s} = {k * s}",
               f"New total = {ns * S + nr * R} − {k * s} = {tot}", f"Remaining people = {N} − {k} = {N - k}",
               f"Mean = {tot} / {N - k} = {mean}"]
        return _build(rng, letters, q, num(mean), traps, [num(mean + 1), num(mean - 1), num(mean + 2)], sol,
                      [f"({p}/100*{N}*{S} + (1 - {p}/100)*{N}*{R} - {k}*{s})/({N} - {k}) = x"], {"x": mean},
                      "Turn the percent into head counts, take the leavers out of the total and the count, then divide.")
    return build


def avg_triple(letters):
    """Mean, smallest and range of five numbers; the other three are equal."""
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "avgtriple")
            a, r = rng.randint(4, 40), rng.randint(8, 40)
            x = rng.randint(a + 1, a + r - 1)
            mu_tot = a + (a + r) + 3 * x
            if mu_tot % 5:
                continue
            mu = mu_tot // 5
            vals = [x, F(5 * mu - a - r, 3), F(5 * mu - 2 * a - r, 4), F(5 * mu - (a + r), 3), F(5 * mu - 2 * a - r, 2)]
            if _ok(*vals) and len({num(v) for v in vals}) == 5:
                break
        q = (f"The mean of five numbers is {mu}. The smallest of them is {a} and the range is {r}. If the other three numbers are equal to one "
             f"another, what is the value of each of them?")
        traps = [_t("dq.avg.range_as_largest", vals[1], f"The range {r} was used as the largest number; the largest is {a} + {r} = {a + r}.",
                    f"{5 * mu} − {a} − {a + r} = {5 * mu - 2 * a - r}"),
                 _t("dq.avg.wrong_count", vals[2], f"The remaining total {5 * mu - 2 * a - r} was divided by 4, but it is shared by only three numbers.",
                    f"{5 * mu - 2 * a - r}/3 = {x}"),
                 _t("dq.avg.forgot_smallest", vals[3], f"The smallest value {a} was not taken out of the total before dividing.",
                    f"{5 * mu} − {a} − {a + r} = {5 * mu - 2 * a - r}"),
                 _t("dq.avg.dropped_two_values", vals[4], f"The remaining total {5 * mu - 2 * a - r} was divided by 2, but three numbers share it.",
                    f"{5 * mu - 2 * a - r}/3 = {x}")]
        sol = [f"Total = 5 × {mu} = {5 * mu}", f"Largest = {a} + {r} = {a + r}", f"Total of the other three = {5 * mu} − {a} − {a + r} = {5 * mu - 2 * a - r}",
               f"Each = {5 * mu - 2 * a - r} / 3 = {x}"]
        return _build(rng, letters, q, num(x), traps, [num(x + 1), num(x - 1), num(x + 2)], sol,
                      [f"{a} + {a + r} + 3*x = {5 * mu}"], {"x": x},
                      "Smallest plus range gives the largest; the rest of the total is shared equally.")
    return build


# =========================================================================== GRE triangles
TRIPLES = [(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29), (9, 40, 41), (12, 35, 37), (11, 60, 61)]


def tri_altitude(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "trialt")
            a0, b0, c0 = rng.choice(TRIPLES)
            k = rng.randint(1, 6)
            a, b, c = a0 * k, b0 * k, c0 * k
            if a > 90 or b > 120:
                continue
            h = F(a * b, c)
            if rng.random() < 0.5:
                a, b = b, a
            vals = [h, F(c, 2), F(a * b, 2), F(a * b, a + b)]
            if len({num(v) for v in vals}) == 4 and all("/" not in num(v) for v in vals):
                break
        q = (f"In right triangle PQR, the legs have lengths {a} and {b}. What is the length of the altitude drawn from the right-angle vertex "
             f"to the hypotenuse?")
        traps = [_t("dq.tri.altitude_as_median", vals[1], f"Half the hypotenuse ({c}/2) is the median to the hypotenuse, not the altitude.",
                    f"(1/2)({a})({b}) = (1/2)({c})h, so h = {num(h)}"),
                 _t("dq.tri.area_as_altitude", vals[2], f"{num(vals[2])} is the area of the triangle, not the altitude to the hypotenuse.",
                    f"h = 2 × {num(vals[2])} / {c} = {num(h)}"),
                 _t("dq.tri.harmonic_slip", vals[3], f"The altitude was found as {a}×{b}/({a}+{b}); the altitude is drawn to the hypotenuse {c}.",
                    f"h = {a} × {b} / {c} = {num(h)}")]
        sol = [f"Hypotenuse c² = {a}² + {b}² = {a * a + b * b}, so c = {c}", f"Area = (1/2) × {a} × {b} = {a * b // 2 if a * b % 2 == 0 else num(F(a * b, 2))}",
               f"Area = (1/2) × {c} × h, so h = {a} × {b} / {c}", f"h = {num(h)}"]
        return _build(rng, letters, q, num(h), traps, [num(h + 1), num(h * 2), num(h - 1)], sol,
                      [f"c**2 = {a}**2 + {b}**2", f"h*c = {a}*{b}"], {"c": c, "h": float(h) if h.denominator != 1 else int(h)},
                      "Write the area two ways: with the legs and with the hypotenuse as base.")
    return build


def _pyth_triples(limit):
    out = []
    for s in range(5, limit + 1):
        for m_ in range(3, s):
            h = math.isqrt(s * s - m_ * m_)
            if h * h + m_ * m_ == s * s and h > 0:
                out.append((s, m_, h))
    return out


ISO = _pyth_triples(60)


def tri_isosceles(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "triiso")
            s, m_, h = rng.choice(ISO)
            if m_ >= s or math.gcd(math.gcd(s, m_), h) > 4:
                continue
            P = 2 * s + 2 * m_
            area = m_ * h
            vals = [area, 2 * m_ * h, m_ * s, F(m_ * h, 2)]
            if len({num(v) for v in vals}) == 4 and all("/" not in num(v) for v in vals):
                break
        q = (f"An isosceles triangle has two sides of length {s} and a perimeter of {P}. What is the area of the triangle?")
        base = 2 * m_
        traps = [_t("dq.tri.forgot_half", vals[1], f"The area was taken as base × height = {base} × {h}; a triangle's area is half of that.",
                    f"(1/2)({base})({h}) = {area}"),
                 _t("dq.tri.leg_as_height", vals[2], f"The equal side {s} was used as the height; it is slanted, so the height is found from {m_}² + h² = {s}².",
                    f"h = √({s}² − {m_}²) = {h}"),
                 _t("dq.tri.half_base_as_base", vals[3], f"The area used half the base ({m_}) as the whole base: (1/2)({m_})({h}).",
                    f"(1/2)({base})({h}) = {area}")]
        sol = [f"Base = {P} − 2 × {s} = {base}", f"Half base = {base} / 2 = {m_}", f"Height² = {s}² − {m_}² = {s * s - m_ * m_}, so height = {h}",
               f"Area = (1/2) × {base} × {h} = {area}"]
        return _build(rng, letters, q, num(area), traps, [num(area + m_), num(area - m_), num(h * s)], sol,
                      [f"h**2 = {s}**2 - {m_}**2", f"A = {m_}*h"], {"h": h, "A": area},
                      "Drop the altitude: it splits the base in half and forms a right triangle with the equal side.")
    return build


def tri_exterior(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "triext")
            parts = sorted(rng.sample(range(1, 10), 3))
            tot = sum(parts)
            if 180 % tot:
                continue
            u = 180 // tot
            small, big = parts[0] * u, parts[2] * u
            ans = 180 - small
            vals = [ans, small, big, parts[1] + parts[2], 90 - small]
            if len(set(vals)) == 5 and all(v > 0 for v in vals):
                break
        q = (f"The interior angles of a triangle are in the ratio {parts[0]}:{parts[1]}:{parts[2]}. What is the measure, in degrees, of the exterior "
             f"angle at the vertex of the smallest interior angle?")
        traps = [_t("dq.tri.exterior_as_interior", small, f"{small}° is the smallest interior angle itself; the exterior angle is supplementary to it.",
                    f"180 − {small} = {ans}"),
                 _t("dq.tri.exterior_largest_only", big, f"{big}° is one remote angle (the largest interior angle); the exterior angle equals both remote angles added.",
                    f"{parts[1] * u} + {big} = {ans}"),
                 _t("dq.tri.ratio_parts_as_degrees", vals[3], f"The ratio parts {parts[1]} and {parts[2]} were treated as degrees; each part is {u}°.",
                    f"{parts[1]}×{u} + {parts[2]}×{u} = {ans}"),
                 _t("dq.tri.complement_used", vals[4], "The angle was subtracted from 90° instead of 180°.", f"180 − {small} = {ans}")]
        sol = [f"Sum of the parts = {parts[0]} + {parts[1]} + {parts[2]} = {tot}", f"One part = 180 / {tot} = {u} degrees",
               f"Smallest angle = {parts[0]} × {u} = {small}", f"Exterior angle = 180 − {small} = {ans}"]
        return _build(rng, letters, q, num(ans), traps, [num(ans - 10), num(ans + 10), num(ans - 20)], sol,
                      [f"{tot}*u = 180", f"E = 180 - {parts[0]}*u"], {"u": u, "E": ans},
                      "The exterior angle equals the sum of the two remote interior angles.")
    return build


def tri_similar(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "trisim")
            s1, s2 = rng.sample(range(2, 12), 2)
            if s1 > s2 or math.gcd(s1, s2) > 1:
                continue
            u = rng.choice([2, 3, 5, 6, 8, 10, 12])
            A1, A2 = u * s1 * s1, u * s2 * s2
            p1 = rng.randint(2, 9) * s1
            ans = p1 // s1 * s2
            vals = [ans, F(p1 * A2, A1), F(p1 * s1, s2), p1 + (A2 - A1)]
            if _ok(*vals) and p1 * s2 % s1 == 0:
                break
        q = (f"Triangle ABC is similar to triangle DEF. The area of triangle ABC is {A1}, the area of triangle DEF is {A2}, and the perimeter of "
             f"triangle ABC is {p1}. What is the perimeter of triangle DEF?")
        traps = [_t("dq.tri.area_ratio_as_length", vals[1], f"The area ratio {A2}/{A1} was used as the scale factor; the side ratio is its square root, {s2}/{s1}.",
                    f"{p1} × {s2}/{s1} = {ans}"),
                 _t("dq.tri.ratio_inverted", vals[2], f"The scale factor was inverted: DEF is the larger triangle, so its perimeter is {p1} × {s2}/{s1}.",
                    f"{p1} × {s2}/{s1} = {ans}"),
                 _t("dq.tri.area_difference_added", vals[3], f"The area difference {A2 - A1} was added to the perimeter; areas and lengths scale differently.",
                    f"{p1} × {s2}/{s1} = {ans}")]
        sol = [f"Area ratio = {A2}/{A1} = {s2 * s2}/{s1 * s1}", f"Side ratio = √({s2 * s2}/{s1 * s1}) = {s2}/{s1}",
               f"Perimeter of DEF = {p1} × {s2}/{s1} = {ans}"]
        return _build(rng, letters, q, num(ans), traps, [num(ans + s2), num(ans - s1), num(ans + 2 * s2)], sol,
                      [f"({s2}/{s1})**2 = {A2}/{A1}", f"P = {p1}*{s2}/{s1}"], {"P": ans},
                      "Areas scale with the square of the sides, perimeters with the sides themselves.")
    return build


# =========================================================================== GRE quadratics
def quad_roots(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "quadroots")
            r, s = rng.randint(3, 20), rng.randint(1, 14)
            if r <= s:
                continue
            b, d, c = r + s, r - s, r * s
            vals = [c, F(b * b + d * d, 4), b * b - d * d, r]
            if _ok(*vals):
                break
        q = (f"The equation x² − {b}x + c = 0 has two real solutions whose positive difference is {d}. What is the value of c?")
        traps = [_t("dq.quad.added_squares", vals[1], f"The squares were added ({b}² + {d}²)/4; the difference of squares ({b}² − {d}²) gives four times the product.",
                    f"c = ({b}² − {d}²)/4 = {c}"),
                 _t("dq.quad.forgot_quarter", vals[2], f"{b}² − {d}² = {b * b - d * d} is four times the product of the roots, so it must be divided by 4.",
                    f"c = {b * b - d * d}/4 = {c}"),
                 _t("dq.quad.gave_root", vals[3], f"{r} is the larger solution; c is the product of both solutions.", f"c = {r} × {s} = {c}")]
        sol = [f"Roots r and s satisfy r + s = {b} and r − s = {d}", f"2r = {b} + {d} = {b + d}, so r = {r}", f"s = {b} − {r} = {s}",
               f"c = r × s = {r} × {s} = {c}"]
        return _build(rng, letters, q, num(c), traps, [num(c + b), num(c - d), num(c + 2)], sol,
                      [f"r + s = {b}", f"r - s = {d}", "c = r*s"], {"r": r, "s": s, "c": c},
                      "Add and subtract the two equations for the roots, or use (sum² − difference²)/4 = product.")
    return build


def quad_symmetric(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "quadsym")
            x, y = rng.randint(-9, 12), rng.randint(-9, 12)
            S, P = x + y, x * y
            kind = rng.choice(["sq", "dif", "cube"])
            if x == y or S == 0 or P == 0 or x == 0 or y == 0:
                continue
            if kind == "sq":
                ans, expr = S * S - 2 * P, "x² + y²"
                wrong = [("dq.quad.square_without_cross", S * S), ("dq.quad.cross_once", S * S - P), ("dq.quad.wrong_identity", S * S + 2 * P)]
                ge, ident = "E = x**2 + y**2", f"x² + y² = (x + y)² − 2xy = {S}² − 2({P})"
            elif kind == "dif":
                ans, expr = S * S - 4 * P, "(x − y)²"
                wrong = [("dq.quad.square_without_cross", S * S), ("dq.quad.cross_once", S * S - 2 * P), ("dq.quad.wrong_identity", S * S + 4 * P)]
                ge, ident = "E = (x - y)**2", f"(x − y)² = (x + y)² − 4xy = {S}² − 4({P})"
            else:
                ans, expr = S ** 3 - 3 * P * S, "x³ + y³"
                wrong = [("dq.quad.square_without_cross", S ** 3), ("dq.quad.cross_once", S ** 3 - 3 * P), ("dq.quad.wrong_identity", S ** 3 - P * S)]
                ge, ident = "E = x**3 + y**3", f"x³ + y³ = (x + y)³ − 3xy(x + y) = {S}³ − 3({P})({S})"
            vals = [ans] + [w[1] for w in wrong]
            if len(set(vals)) == 4 and ans != 0 and abs(ans) < 3000 and 0 not in vals:
                break
        q = f"If x + y = {S} and xy = {P}, what is the value of {expr}?"
        why = {"dq.quad.square_without_cross": f"The cross term was dropped: {expr} is not simply the square of x + y.",
               "dq.quad.cross_once": f"The middle term of the expansion has a coefficient that was used incorrectly.",
               "dq.quad.wrong_identity": f"The wrong identity was used: the sign or coefficient of the xy term does not match {expr}."}
        traps = [(m, num(v), why[m], f"{ident} = {ans}") for m, v in wrong]
        sol = [f"Use the identity: {ident}", f"= {ans}"]
        return _build(rng, letters, q, num(ans), traps, [num(ans + S), num(ans - P), num(ans + 2)], sol,
                      [f"x + y = {S}", f"x*y = {P}", ge], {"x": x, "y": y, "E": ans},
                      "Rewrite the target in terms of x + y and xy; you need not find x and y.")
    return build


def quad_one_solution(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "quadone")
            al, ga = rng.randint(1, 9), rng.randint(1, 12)
            if math.gcd(al, ga) != 1 or (al == 1 and ga == 1):
                continue
            a, c, b = al * al, ga * ga, 2 * al * ga
            kind = rng.choice(["root", "k"])
            if kind == "root":
                ans = F(-ga, al)
                vals = [ans, F(ga, al), F(-b, al), b]
                if len({num(v) for v in vals}) == 4:
                    break
            else:
                ans = a
                vals = [a, b * b // (2 * c) if b * b % (2 * c) == 0 else a + 2, b * b // c if b * b % c == 0 else a + 4, c]
                if len({num(v) for v in vals}) == 4:
                    break
        if kind == "root":
            q = (f"The equation {a}x² + bx + {c} = 0, where b is a positive constant, has exactly one real solution. What is that solution?")
            traps = [_t("dq.quad.root_sign", vals[1], f"The solution is −b/(2a) = −{b}/{2 * a}; b is positive, so the solution is negative.", f"x = −{b}/{2 * a} = {num(ans)}"),
                     _t("dq.quad.forgot_two", vals[2], f"The root was taken as −b/a = −{b}/{a}; the formula divides by 2a = {2 * a}.", f"x = −{b}/{2 * a} = {num(ans)}"),
                     _t("dq.quad.b_as_root", vals[3], f"{b} is the coefficient b found from the discriminant, not the solution.", f"x = −{b}/{2 * a} = {num(ans)}")]
            sol = [f"One solution means b² − 4({a})({c}) = 0", f"b² = {4 * a * c}, so b = {b} (b > 0)", f"x = −b/(2a) = −{b}/{2 * a}", f"x = {num(ans)}"]
            res = _build(rng, letters, q, num(ans), traps, [num(ans + 1), num(-ans - 1), num(2 * ans)], sol,
                         [f"b**2 = 4*{a}*{c}", f"{a}*x**2 + b*x + {c} = 0"], {"b": b, "x": float(ans) if ans.denominator != 1 else int(ans)},
                         "A double root sits at x = −b/(2a); the discriminant fixes b.")
            return res
        q = (f"The equation kx² − {b}x + {c} = 0, where k is a positive constant, has exactly one real solution. What is the value of k?")
        traps = [_t("dq.quad.discriminant_two", vals[1], f"The discriminant was written b² − 2kc, but it is b² − 4kc: {b}² = 4k({c}).", f"k = {b}²/(4 × {c}) = {a}"),
                 _t("dq.quad.discriminant_forgot_four", vals[2], f"The 4 was dropped: {b}² = k({c}) gives {b * b // c if b * b % c == 0 else vals[2]}; it should be 4k({c}).", f"k = {b}²/(4 × {c}) = {a}"),
                 _t("dq.quad.b_as_root", vals[3], f"{c} is the constant term; k comes from the discriminant.", f"k = {b}²/(4 × {c}) = {a}")]
        sol = [f"One solution means the discriminant is 0: {b}² − 4k({c}) = 0", f"{b * b} = {4 * c}k", f"k = {b * b} / {4 * c} = {a}"]
        return _build(rng, letters, q, num(a), traps, [num(a + 1), num(a - 1), num(2 * a)], sol,
                      [f"{b}**2 - 4*k*{c} = 0"], {"k": a}, "Exactly one solution means the discriminant is zero.")
    return build


# =========================================================================== GMAT number properties
def rem_crt(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "remcrt")
            a, b = rng.choice([(4, 5), (5, 7), (3, 7), (4, 7), (5, 8), (7, 8), (5, 9), (4, 9), (6, 7), (7, 9), (3, 8), (8, 9), (5, 6), (7, 10), (9, 10)])
            if rng.random() < 0.5:
                a, b = b, a
            r1, r2 = rng.randint(1, a - 1), rng.randint(1, b - 1)
            L = a * b
            sol_ = [n for n in range(L) if n % a == r1 and n % b == r2]
            assert len(sol_) == 1
            x = sol_[0]
            sw = [n for n in range(L) if n % a == r2 % a and n % b == r1 % b][0] if r1 < b and r2 < a else None
            if sw is None:
                continue
            vals = [x, r1 * r2, r1 + r2, sw, x + L]
            if len(set(vals)) == 5 and x > 3 and all(v > 0 for v in vals) and sw != x:
                break
        q = (f"When the positive integer n is divided by {a}, the remainder is {r1}. When n is divided by {b}, the remainder is {r2}. What is the "
             f"remainder when n is divided by {L}?")
        q1 = (x - r1) // a
        q2 = (x - r2) // b
        traps = [_t("dq.rem.product_of_remainders", r1 * r2, f"{r1} × {r2} = {r1 * r2} is not a number that leaves remainder {r1} with {a} and {r2} with {b}.",
                    f"The number {x} leaves {r1} (÷{a}) and {r2} (÷{b})"),
                 _t("dq.rem.sum_of_remainders", r1 + r2, f"{r1} + {r2} = {r1 + r2} does not leave both remainders.", f"The number {x} leaves {r1} (÷{a}) and {r2} (÷{b})"),
                 _t("dq.rem.swapped_remainders", sw, f"The remainders were matched to the wrong divisors ({r2} to {a} and {r1} to {b}).",
                    f"{r1} goes with {a} and {r2} with {b}: n ≡ {x} (mod {L})"),
                 _t("dq.rem.not_reduced", x + L, f"A remainder on division by {L} must be less than {L}; {x + L} − {L} = {x}.", f"{x + L} mod {L} = {x}")]
        cand = [r1 + a * t for t in range(b)]
        sol = [f"n = {a}t + {r1}", f"Values of n leaving {r1} on division by {a}: " + ", ".join(map(str, cand[:b])) + " (up to the lcm pattern)",
               f"Only n = {x} leaves remainder {r2} on division by {b} ({x} = {b} × {q2} + {r2})",
               f"All solutions are n = {x} + {L}k", f"Remainder on division by {L} is {x}"]
        return _build(rng, letters, q, num(x), traps, [num(x - 1), num(x + 1), num(x + 2)], sol,
                      [f"n = {a}*q1 + {r1}", f"n = {b}*q2 + {r2}", f"r = n - {L}*q3"], {"n": x, "q1": q1, "q2": q2, "q3": 0, "r": x},
                      "Because the divisors have no common factor, the remainder mod their product is unique: list n = a·t + r until it fits.")
    return build


_CYC = {2: [2, 4, 8, 6], 3: [3, 9, 7, 1], 4: [4, 6], 7: [7, 9, 3, 1], 8: [8, 4, 2, 6], 9: [9, 1]}


def _ud(base: int, e: int, shift: int = 0) -> int:
    cyc = _CYC[base]
    return cyc[(e - 1 + shift) % len(cyc)]


def rem_units(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "remunits")
            A, B, C = rng.choice(list(_CYC)), rng.choice(list(_CYC)), rng.choice(list(_CYC))
            m_, n_, p_ = rng.randint(6, 17), rng.randint(6, 17), rng.randint(6, 17)
            if len({A, B}) < 2 or (A, m_) == (B, n_):
                continue
            t1, t2, t3 = _ud(A, m_), _ud(B, n_), _ud(C, p_)
            u = (t1 * t2 + t3) % 10
            o = (_ud(A, m_, 1) * _ud(B, n_, 1) + _ud(C, p_, 1)) % 10
            vals = [u, (t1 * t2) % 10, (t1 * t2 * t3) % 10, (t1 + t2 + t3) % 10, o]
            if len(set(vals)) == 5:
                break
        value = A ** m_ * B ** n_ + C ** p_
        q = f"What is the units digit of {A}^{m_} × {B}^{n_} + {C}^{p_}?"
        qq = (value - u) // 10
        traps = [_t("dq.units.cycle_off_by_one", o, "The units-digit cycles were read one place off (exponent 1 is the first digit of the cycle).",
                    f"units digits {t1}, {t2}, {t3}: ({t1} × {t2} + {t3}) mod 10 = {u}"),
                 _t("dq.units.ignored_term", vals[1], f"The last term {C}^{p_} was left out; it adds units digit {t3}.", f"({t1} × {t2}) → {(t1 * t2) % 10}; + {t3} → {u}"),
                 _t("dq.units.product_not_sum", vals[2], "All three units digits were multiplied, but the last term is added.", f"({t1} × {t2}) + {t3} → {u}"),
                 _t("dq.units.sum_not_product", vals[3], "The three units digits were added, but the first two terms are multiplied.", f"({t1} × {t2}) + {t3} → {u}")]
        cA, cB, cC = _CYC[A], _CYC[B], _CYC[C]
        sol = [f"Units digits of powers of {A} repeat: {', '.join(map(str, cA))}; position {(m_ - 1) % len(cA) + 1} gives {t1}",
               f"Units digits of powers of {B} repeat: {', '.join(map(str, cB))}; position {(n_ - 1) % len(cB) + 1} gives {t2}",
               f"Units digits of powers of {C} repeat: {', '.join(map(str, cC))}; position {(p_ - 1) % len(cC) + 1} gives {t3}",
               f"Product of the first two units digits: {t1} × {t2} = {t1 * t2}, units digit {(t1 * t2) % 10}",
               f"Add {t3}: {(t1 * t2) % 10} + {t3}, units digit {u}"]
        return _build(rng, letters, q, num(u), traps, [num((u + 1) % 10), num((u + 2) % 10), num((u + 3) % 10)], sol,
                      [f"{A}**{m_} * {B}**{n_} + {C}**{p_} - 10*q = r"], {"q": qq, "r": u},
                      "Only units digits matter: find each cycle, then combine with the operations.")
    return build


def _divisors_count(exps, pred):
    primes = (2, 3, 5, 7)[:len(exps)]
    cnt = 0
    import itertools
    for combo in itertools.product(*[range(e + 1) for e in exps]):
        if pred(dict(zip(primes, combo))):
            cnt += 1
    return cnt


def rem_factors(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "remfactors")
            ps = sorted(rng.sample([2, 3, 5, 7], 3))
            es = [rng.randint(2, 7) for _ in ps]
            e = dict(zip(ps, es))
            kind = rng.choice(["mult", "sq", "odd"])
            if kind == "mult":
                req = {p: rng.randint(0, 2) for p in ps}
                req = {p: min(v, e[p]) for p, v in req.items()}
                if sum(req.values()) < 2:
                    continue
                d = math.prod(p ** v for p, v in req.items())
                ans = math.prod(e[p] - req[p] + 1 for p in ps)
                wrong = [("dq.factors.forgot_plus_one", math.prod(e[p] - req[p] for p in ps)),
                         ("dq.factors.counted_all", math.prod(e[p] + 1 for p in ps)),
                         ("dq.factors.condition_not_removed", math.prod(e[p] - req[p] + 1 if req[p] == 0 else e[p] + 1 - 0 for p in ps) + 0)]
                ask = f"How many positive factors of n are multiples of {d}?"
                prod_line = " × ".join(f"({e[p]} − {req[p]} + 1)" for p in ps)
                pred = lambda x: all(x[p] >= req[p] for p in ps)  # noqa: E731
                given = f"cnt = {' * '.join(f'({e[p]} - {req[p]} + 1)' for p in ps)}"
            elif kind == "sq":
                ans = math.prod(e[p] // 2 + 1 for p in ps)
                wrong = [("dq.factors.square_floor", math.prod(e[p] + 1 for p in ps)), ("dq.factors.forgot_plus_one", math.prod(e[p] // 2 for p in ps)),
                         ("dq.factors.counted_all", math.prod(e[p] for p in ps))]
                ask = "How many of the positive factors of n are perfect squares?"
                prod_line = " × ".join(f"({e[p]}//2 + 1)" for p in ps).replace("//", "÷")
                pred = lambda x: all(x[p] % 2 == 0 for p in ps)  # noqa: E731
                given = f"cnt = {' * '.join(f'({e[p] // 2} + 1)' for p in ps)}"
            else:
                odd = [p for p in ps if p != 2]
                if 2 not in ps:
                    continue
                ans = math.prod(e[p] + 1 for p in odd)
                wrong = [("dq.factors.counted_all", math.prod(e[p] + 1 for p in ps)), ("dq.factors.forgot_plus_one", math.prod(e[p] for p in odd)),
                         ("dq.factors.condition_not_removed", math.prod(e[p] + 1 for p in odd) * e[2])]
                ask = "How many of the positive factors of n are odd?"
                prod_line = " × ".join(f"({e[p]} + 1)" for p in odd)
                pred = lambda x: x[2] == 0  # noqa: E731
                given = f"cnt = {' * '.join(f'({e[p]} + 1)' for p in odd)}"
            vals = [ans] + [v for _, v in wrong]
            if len(set(vals)) == 4 and all(v > 0 for v in vals) and ans > 3:
                break
        assert _divisors_count(es, pred) == ans, (ans, es, kind)
        nform = " × ".join(f"{p}^{e[p]}" for p in ps)
        q = f"If n = {nform}, {ask[0].lower() + ask[1:]}"
        why = {"dq.factors.forgot_plus_one": "A prime with exponent e allows e + 1 choices (0 through e): the count was one short in each prime.",
               "dq.factors.counted_all": "Every factor of n was counted; the condition restricts the exponent choices.",
               "dq.factors.condition_not_removed": "The exponent choices were not restricted correctly for the condition.",
               "dq.factors.square_floor": "The exponent choices for a perfect square are 0, 2, 4, ...; every exponent was allowed."}
        traps = [(m, num(v), why[m], f"count = {prod_line} = {ans}") for m, v in wrong]
        sol = [f"Write each factor as {' × '.join(f'{p}^a{k + 1}' for k, p in enumerate(ps))} with 0 ≤ a ≤ exponent",
               f"Restrict each exponent for the condition ({kind})", f"Count = {prod_line}", f"= {ans}"]
        return _build(rng, letters, q, num(ans), traps, [num(ans + 1), num(ans - 1), num(ans + 2)], sol, [given], {"cnt": ans},
                      "Count exponent choices prime by prime, then multiply.")
    return build


# =========================================================================== GMAT exponents
CBASE = {2: [(4, 2), (8, 3), (16, 4), (32, 5), (2, 1)], 3: [(9, 2), (27, 3), (81, 4), (3, 1)], 5: [(25, 2), (125, 3), (5, 1)]}


def exp_unify(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "expunify")
            c = rng.choice([2, 3, 5])
            (A, s), (B, t), (C, u) = rng.choice(CBASE[c]), rng.choice(CBASE[c]), rng.choice(CBASE[c])
            if A == B or (s == 1 and t == 1):
                continue
            x = rng.randint(2, 9)
            p1, p2, p3 = rng.randint(1, 3), rng.randint(1, 3), rng.randint(1, 3)
            q1, q2 = rng.randint(-3, 4), rng.randint(-3, 4)
            den = s * p1 + t * p2 - u * p3
            if den == 0:
                continue
            tot = s * (p1 * x + q1) + t * (p2 * x + q2)
            if tot % u:
                continue
            q3 = tot // u - p3 * x
            if not -9 <= q3 <= 9 or (q1, q2, q3) == (0, 0, 0):
                continue

            def solve(c1, c2, c3, k1, k2, k3):
                d = c1 + c2 - c3
                return F(k3 - k1 - k2, d) if d else None
            key = solve(s * p1, t * p2, u * p3, s * q1, t * q2, u * q3)
            assert key == x
            w1 = solve(s * p1, t * p2, u * p3, q1, t * q2, u * q3)                 # first multiplier not distributed
            w2 = solve(s * p1, t * p2, u * p3, s * q1, q2, u * q3)                  # second not distributed
            w3 = solve(s * p1, t * p2, p3, s * q1, t * q2, q3)                      # right base not converted
            w4 = solve(s * p1, t * p2, u * p3, s * q1, t * q2, -u * q3) if False else solve(s * p1, t * p2, u * p3, s * q1, t * q2, u * q3 + 2 * s * q1 * 0) + 0
            w4 = solve(s * p1, t * p2, u * p3, -s * q1, t * q2, u * q3)             # sign slip on the first constant
            vals = [F(x), w1, w2, w3, w4]
            if all(v is not None and v.denominator == 1 and v > 0 for v in vals) and len({v for v in vals}) == 5:
                break
        vals = [int(v) for v in vals]
        L1 = f"{A}^({_lin(p1, q1)})" if (p1, q1) != (1, 0) else f"{A}^x"
        L2 = f"{B}^({_lin(p2, q2)})"
        R = f"{C}^({_lin(p3, q3)})"
        q = f"If {L1} × {L2} = {R}, what is the value of x?"
        traps = [_t("dq.exp.multiplier_not_distributed", vals[1], f"{A}^({_lin(p1, q1)}) was rewritten as {c}^({s * p1}x {_sgn(q1)}): the multiplier {s} was not applied to the whole exponent.",
                    f"{A}^({_lin(p1, q1)}) = {c}^({_lin(s * p1, s * q1)})"),
                 _t("dq.exp.multiplier_not_distributed", vals[2], f"{B}^({_lin(p2, q2)}) was rewritten with the multiplier {t} applied only to x, not to the constant {q2}.",
                    f"{B}^({_lin(p2, q2)}) = {c}^({_lin(t * p2, t * q2)})"),
                 _t("dq.exp.right_base_not_converted", vals[3], f"The right side's exponent was compared directly, but {C} = {c}^{u} must also be written with base {c}.",
                    f"{C}^({_lin(p3, q3)}) = {c}^({_lin(u * p3, u * q3)})"),
                 _t("dq.exp.sign_slip_collecting", vals[4], f"A sign was reversed on the constant {s * q1} when the exponents were collected.",
                    f"{_lin(s * p1 + t * p2, s * q1 + t * q2)} = {_lin(u * p3, u * q3)}")]
        e1, e2, e3 = _lin(s * p1, s * q1), _lin(t * p2, t * q2), _lin(u * p3, u * q3)
        sol = [f"Write every base as a power of {c}: {A} = {c}^{s}, {B} = {c}^{t}, {C} = {c}^{u}",
               f"Left side exponent: {s}({_lin(p1, q1)}) + {t}({_lin(p2, q2)}) = {_lin(s * p1 + t * p2, s * q1 + t * q2)}",
               f"Right side exponent: {u}({_lin(p3, q3)}) = {e3}",
               f"Set exponents equal: {_lin(s * p1 + t * p2, s * q1 + t * q2)} = {e3}", f"x = {x}"]
        return _build(rng, letters, q, num(x), traps, [num(x + 1), num(x - 1), num(x + 2)], sol,
                      [f"{A}**({_linf(p1, q1)}) * {B}**({_linf(p2, q2)}) = {C}**({_linf(p3, q3)})"], {"x": x},
                      "Convert to one base, then equate exponents (distribute each multiplier over the whole exponent).")
    return build


def exp_difference(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "expdiff")
            Bs = rng.choice([2, 3, 5])
            qq, dd = rng.choice([0, 1, 2]), rng.choice([2, 3] if Bs != 5 else [2])
            pp = qq + dd
            m_ = rng.randint(6, 13)
            x = m_ - qq
            K = Bs ** dd - 1
            vals = [x, m_, m_ - pp, m_ + qq]
            if x > 0 and qq > 0 and len(set(vals)) == 4 and m_ - pp > 0:
                break
        q = f"If {Bs}^(x + {pp}) − {Bs}^(x + {qq}) = {K} × {Bs}^{m_ + 0}, what is the value of x?"
        traps = [_t("dq.exp.shift_ignored", m_, f"{Bs}^{qq} was not taken out with {Bs}^x, so x was set equal to the exponent {m_} directly.",
                    f"{Bs}^(x+{qq})({Bs}^{dd} − 1) = {K} × {Bs}^{m_}, so x + {qq} = {m_}"),
                 _t("dq.exp.used_larger_shift", m_ - pp, f"The larger shift {pp} was used: after factoring {Bs}^(x+{qq}) the exponent is x + {qq}, not x + {pp}.",
                    f"x + {qq} = {m_}, x = {x}"),
                 _t("dq.exp.shift_added", m_ + qq, f"x + {qq} = {m_} was solved as x = {m_} + {qq}.", f"x = {m_} − {qq} = {x}")]
        sol = [f"Factor {Bs}^(x+{qq}): {Bs}^(x+{qq}) × ({Bs}^{dd} − 1)", f"{Bs}^{dd} − 1 = {K}", f"{K} × {Bs}^(x+{qq}) = {K} × {Bs}^{m_}",
               f"x + {qq} = {m_}", f"x = {x}"]
        return _build(rng, letters, q, num(x), traps, [num(x + 1), num(x - 1), num(x + 2)], sol,
                      [f"{Bs}**(x + {pp}) - {Bs}**(x + {qq}) = {K}*{Bs}**{m_}"], {"x": x},
                      "Factor out the smaller power; the bracket is a number you can compute.")
    return build


def exp_radicals(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "exprad")
            s_ = rng.choice([2, 3, 5, 6, 7, 10])
            p, q_ = rng.randint(2, 7), rng.randint(2, 7)
            minus = rng.random() < 0.5
            if p == q_ or (minus and p < q_):
                continue
            A, B = s_ * p * p, s_ * q_ * q_
            if minus:
                ans = s_ * (p - q_) ** 2
                vals = [ans, A + B, s_ * (p + q_) ** 2, A + B - s_ * p * q_, (p - q_) ** 2]
            else:
                ans = s_ * (p + q_) ** 2
                vals = [ans, A + B, (p + q_) ** 2, A + B + s_ * p * q_, s_ * (p - q_) ** 2]
            if len(set(vals)) == 5 and all(v > 0 for v in vals):
                break
        sign = "−" if minus else "+"
        q = f"What is the value of (√{A} {sign} √{B})²?"
        cross = 2 * s_ * p * q_
        traps = [_t("dq.exp.dropped_cross_term", vals[1], f"Only {A} + {B} was found; the square of a {'difference' if minus else 'sum'} also has the cross term {sign}2√({A}×{B}) = {sign}{cross}.",
                    f"{A} + {B} {sign} {cross} = {ans}"),
                 _t("dq.exp.minus_as_plus" if minus else "dq.exp.root_count_lost", vals[2],
                    ("The cross term was added instead of subtracted." if minus else f"After √{A} + √{B} = {p + q_}√{s_}, the factor {s_} was lost when squaring."),
                    f"({p + q_ if not minus else p - q_}√{s_})² = {ans}"),
                 _t("dq.exp.cross_term_half", vals[3], f"The cross term was taken as √({A}×{B}) = {s_ * p * q_}, but it is twice that.",
                    f"{A} + {B} {sign} {cross} = {ans}"),
                 _t("dq.exp.root_count_lost", vals[4], f"√{A} {sign} √{B} = {abs(p - q_) if minus else p + q_}√{s_}, and squaring leaves {s_} × {(p - q_) ** 2 if minus else (p + q_) ** 2}; the {s_} was lost.",
                    f"({abs(p - q_) if minus else p + q_}√{s_})² = {ans}")]
        sol = [f"√{A} = {p}√{s_} and √{B} = {q_}√{s_}", f"Sum/difference = ({p} {sign} {q_})√{s_} = {abs(p - q_) if minus else p + q_}√{s_}",
               f"Square it: {(p - q_) ** 2 if minus else (p + q_) ** 2} × {s_} = {ans}"]
        return _build(rng, letters, q, num(ans), traps, [num(ans + 1), num(ans - 1), num(2 * ans)], sol,
                      [f"(sqrt({A}) {'-' if minus else '+'} sqrt({B}))**2 = E"], {"E": ans},
                      "Simplify each root to the same radical, combine, then square.")
    return build


# =========================================================================== GMAT work rates and mixtures
def work_joiner(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "workjoin")
            a, b = rng.sample([6, 8, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60], 2)
            t1 = rng.randint(2, 9)
            rem = 1 - F(t1, a)
            if rem <= 0:
                continue
            tog = rem / (F(1, a) + F(1, b))
            T = t1 + tog
            vals = [T, tog, F(a * b, a + b), t1 + F(a * b, a + b), a - t1]
            if T.denominator == 1 and tog.denominator == 1 and all(v.denominator == 1 and v > 0 for v in vals) and len({*vals}) == 5:
                break
        T = int(T)
        who = rng.choice([("Maria", "Jon", "wall"), ("Pump A", "Pump B", "pool")])
        if who[2] == "wall":
            q = (f"Maria can paint a wall in {a} hours and Jon can paint the same wall in {b} hours. Maria starts alone, and after {t1} hours Jon joins her. "
                 f"They work together until the wall is finished. How many hours after Maria started is the wall finished?")
        else:
            q = (f"Pump A alone fills a pool in {a} hours and Pump B alone fills it in {b} hours. Pump A runs alone for {t1} hours, and then Pump B starts as well. "
                 f"Both run until the pool is full. How many hours after Pump A started is the pool full?")
        tg = int(tog)
        traps = [_t("dq.work.full_pair_time", int(vals[2]), f"The time {a * b}/{a + b} assumes both started together; the first worker alone has already done {t1}/{a} of the job.",
                    f"{t1} + ({a - t1}/{a})/(1/{a} + 1/{b}) = {T}"),
                 _t("dq.work.together_only", tg, f"{tg} hours is the time after the second worker joined; the question counts from the start ({t1} hours earlier).",
                    f"{t1} + {tg} = {T}"),
                 _t("dq.work.ignored_head_start", int(vals[3]), f"The head start {t1} was added to the full pair time; the head start also reduces the work left.",
                    f"{t1} + {tg} = {T}"),
                 _t("dq.work.solo_remaining", int(vals[4]), f"The first worker was assumed to finish alone: {a} − {t1} = {a - t1} hours, ignoring the helper.",
                    f"{t1} + {tg} = {T}")]
        sol = [f"Rates: 1/{a} and 1/{b} of the job per hour", f"Head start: {t1}/{a} of the job done, so {1 - F(t1, a)} remains",
               f"Combined rate = 1/{a} + 1/{b} = {F(1, a) + F(1, b)}", f"Time together = {1 - F(t1, a)} ÷ {F(1, a) + F(1, b)} = {tg} hours", f"Total = {t1} + {tg} = {T} hours"]
        return _build(rng, letters, q, num(T), traps, [num(T + 1), num(T - 1), num(T + 2)], sol,
                      [f"{t1}/{a} + (T - {t1})*(1/{a} + 1/{b}) = 1"], {"T": T},
                      "Credit the head start first; only the remainder is worked at the combined rate.")
    return build


def work_pause(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "workpause")
            a, b = rng.sample([6, 8, 10, 12, 15, 18, 20, 24, 30, 36, 40, 60], 2)
            t, d = rng.randint(1, 6), rng.randint(1, 5)
            r = F(1, a) + F(1, b)
            done = t * r + F(d, b)
            if done >= 1:
                continue
            T = t + d + (1 - done) / r
            vals = [T, 1 / r, 1 / r + d, t + d + (1 - t * r) / r - 0 if False else t + (1 - t * r) / r + d, T - d]
            vals = [T, 1 / r, 1 / r + d, (1 - F(d, b)) / r + d, T - d]
            if all(v.denominator == 1 and v > 0 for v in vals) and len({*vals}) == 5:
                break
        T = int(T)
        q = (f"Machine X alone completes a job in {a} hours and Machine Y alone completes it in {b} hours. Both machines start the job together, but after "
             f"{t} hours Machine X is shut down for {d} hours for maintenance, while Machine Y keeps working. Then X resumes and both finish the job together. "
             f"How many hours after the start is the job finished?")
        pair = int(1 / r)
        traps = [_t("dq.work.pause_ignored", pair, f"The pause was ignored: {a}×{b}/({a}+{b}) = {pair} hours holds only if both machines work throughout.",
                    f"{t}/{a} + {t}/{b} + {d}/{b} + (T − {t + d})(1/{a} + 1/{b}) = 1"),
                 _t("dq.work.pause_adds_idle_time", pair + d, f"The pause was added to the no-pause time ({pair} + {d}); Y worked during those {d} hours.",
                    f"{t + d} + remaining/rate = {T}"),
                 _t("dq.work.pause_wrong_rate", int(vals[3]), f"The combined rate was used during the pause; only Y ({d}/{b}) was working then.",
                    f"{t + d} + remaining/rate = {T}"),
                 _t("dq.work.together_only", T - d, f"The {d} pause hours were left out of the elapsed time.", f"{t} + {d} + {T - t - d} = {T}")]
        sol = [f"Combined rate = 1/{a} + 1/{b} = {r}", f"First {t} hours together: {t} × {r} = {t * r}", f"Next {d} hours Y alone: {d}/{b} = {F(d, b)}",
               f"Left = 1 − {t * r} − {F(d, b)} = {1 - done}", f"Time together to finish = {1 - done} ÷ {r} = {T - t - d} hours", f"Total = {t} + {d} + {T - t - d} = {T} hours"]
        return _build(rng, letters, q, num(T), traps, [num(T + 1), num(T - 1), num(T + 2)], sol,
                      [f"{t}*(1/{a} + 1/{b}) + {d}/{b} + (T - {t} - {d})*(1/{a} + 1/{b}) = 1"], {"T": T},
                      "Track the job fraction in three phases: both, one machine, both again.")
    return build


def work_three(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "workthree")
            p, q_, r = sorted(rng.sample(range(6, 61), 3))
            tot = F(1, p) + F(1, q_) + F(1, r)
            T = 2 / tot
            vals = [T, T / 2, F(p + q_ + r, 3), 2 * T, F(2 * p * q_, p + q_)]
            if all(v.denominator == 1 and v > 0 for v in vals) and len({*vals}) == 5:
                break
        T = int(T)
        q = (f"Workers A, B and C complete a job. A and B together would take {p} days, B and C together would take {q_} days, and A and C together would "
             f"take {r} days. How many days would the three of them take working together?")
        traps = [_t("dq.work.forgot_halving", int(vals[1]), f"1/{p} + 1/{q_} + 1/{r} counts every worker twice; its reciprocal {T // 2} is half of the true time {T}.",
                    f"2/(1/{p} + 1/{q_} + 1/{r}) = {T}"),
                 _t("dq.work.pair_time_averaged", int(vals[2]), f"The three pair times were averaged; rates add, times do not.", f"2/(1/{p} + 1/{q_} + 1/{r}) = {T}"),
                 _t("dq.work.doubled", int(vals[3]), f"The sum of pair rates was divided by 2 on the wrong side: the three-person rate is half the sum, so the time is double the reciprocal.",
                    f"rate = (1/{p} + 1/{q_} + 1/{r})/2 = 1/{T}"),
                 _t("dq.work.average_of_times", int(vals[4]), f"{2 * p * q_}/({p}+{q_}) treats A+B and B+C as single workers; the pair rates share B.",
                    f"2/(1/{p} + 1/{q_} + 1/{r}) = {T}")]
        sol = [f"Pair rates: 1/{p}, 1/{q_}, 1/{r}", f"Sum of pair rates = 1/{p} + 1/{q_} + 1/{r} = {tot}", f"Each worker is counted twice, so A + B + C rate = {tot} ÷ 2 = {tot / 2}",
               f"Time = 1 ÷ {tot / 2} = {T} days"]
        return _build(rng, letters, q, num(T), traps, [num(T + 1), num(T - 1), num(T + 2)], sol,
                      [f"(1/{p} + 1/{q_} + 1/{r})/2 = 1/T"], {"T": T},
                      "Add the three pair rates (every worker appears twice) and halve.")
    return build


def work_fill_drain(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "workfill")
            a, c = rng.sample([6, 8, 10, 12, 15, 18, 20, 24, 30, 36, 40, 60], 2)
            if c <= a:
                continue
            t = rng.randint(1, 5)
            rem = 1 - F(t, a)
            net = F(1, a) - F(1, c)
            if rem <= 0:
                continue
            tail = rem / net
            T = t + tail
            vals = [T, F(a), t + rem / (F(1, a) + F(1, c)), tail, F(c - a)]
            if all(v.denominator == 1 and v > 0 for v in vals) and len({*vals}) == 5:
                break
        T = int(T)
        q = (f"A tank is filled by Pipe P alone in {a} hours. A drain, when open, empties the full tank in {c} hours. Initially the drain is closed and Pipe P "
             f"runs for {t} hours; then the drain is opened while Pipe P keeps running. How many hours after Pipe P started is the tank full?")
        traps = [_t("dq.work.drain_ignored", a, f"The drain was ignored: {a} hours is the time with the drain closed throughout.", f"{t} + {1 - F(t, a)} ÷ (1/{a} − 1/{c}) = {T}"),
                 _t("dq.work.drain_added", int(vals[2]), f"The drain rate was added to the fill rate (1/{a} + 1/{c}); an open drain subtracts.", f"net rate = 1/{a} − 1/{c} = {net}"),
                 _t("dq.work.net_time_only", int(vals[3]), f"{int(vals[3])} hours is the time after the drain opened; the question counts from the start ({t} hours earlier).",
                    f"{t} + {int(vals[3])} = {T}"),
                 _t("dq.work.rate_gap_as_time", int(vals[4]), f"The gap between the times ({c} − {a}) was used; rates subtract, not times.", f"net rate = 1/{a} − 1/{c} = {net}")]
        sol = [f"Pipe P fills {t}/{a} of the tank in {t} hours, so {rem} is left", f"Net rate with the drain open = 1/{a} − 1/{c} = {net}", f"Time to fill the rest = {rem} ÷ {net} = {int(tail)} hours",
               f"Total = {t} + {int(tail)} = {T} hours"]
        return _build(rng, letters, q, num(T), traps, [num(T + 1), num(T - 1), num(T + 2)], sol,
                      [f"{t}/{a} + (T - {t})*(1/{a} - 1/{c}) = 1"], {"T": T},
                      "Fill part of the tank first; the rest fills at the net rate fill − drain.")
    return build


def mix_replace(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "mixreplace")
            a, b = rng.choice([(3, 2), (5, 3), (7, 3), (3, 1), (4, 1), (2, 1), (5, 2), (4, 3), (3, 5), (5, 4)])
            T = rng.randrange(40, 241, 10)
            r = rng.randrange(5, T // 2, 5)
            pq = rng.choice([(1, 1), (2, 1), (3, 2), (1, 2), (3, 1), (4, 3)])
            p_, q_ = pq
            if (T - r) % (a + b):
                continue
            M1 = (T - r) * a // (a + b)
            W1 = (T - r) * b // (a + b)
            W2 = W1 + r
            M0 = T * a / (a + b)
            tgt = F(M1 * q_, p_)
            add = tgt - W2
            alt = [F(M1 * q_, p_) - W1, F(M0 - r) * q_ / p_ - W2, F(M1 * p_, q_) - W2, F(M0 * q_, p_) - W2]
            vals = [add] + alt
            if all(v.denominator == 1 and v > 0 for v in vals) and len({*vals}) == 5:
                break
        add = int(add)
        q = (f"A {T}-liter container holds a mixture of milk and water in the ratio {a}:{b}. {r} liters of the mixture are removed and replaced with {r} liters "
             f"of water. How many additional liters of water must then be added so that the ratio of milk to water is {p_}:{q_}?")
        traps = [_t("dq.mix.forgot_replacement", int(alt[0]), f"The {r} liters of replacement water were not counted: the container then holds {W2} liters of water, not {W1}.",
                    f"{M1} milk needs {int(tgt)} water; {int(tgt)} − {W2} = {add}"),
                 _t("dq.mix.removed_only_milk", int(alt[1]), f"The {r} liters removed were taken from the milk alone; milk and water leave together in the ratio {a}:{b}.",
                    f"milk left = {M1}"),
                 _t("dq.mix.ratio_inverted", int(alt[2]), f"The target ratio milk:water = {p_}:{q_} was inverted.", f"water needed = {M1} × {q_}/{p_} = {int(tgt)}"),
                 _t("dq.mix.removal_ignored", int(alt[3]), f"The milk was kept at {int(M0)}; the removal of {r} liters takes some milk with it.", f"milk left = {M1}")]
        sol = [f"Milk in the container = {a}/{a + b} × {T} = {int(M0) if M0 == int(M0) else M0}", f"After removing {r} liters, {T - r} liters remain: milk = {M1}, water = {W1}",
               f"Replace with {r} liters of water: water = {W1} + {r} = {W2}", f"For milk:water = {p_}:{q_}, water must be {M1} × {q_}/{p_} = {int(tgt)}",
               f"Add {int(tgt)} − {W2} = {add} liters"]
        return _build(rng, letters, q, num(add), traps, [num(add + 2), num(add - 2), num(add + 5)], sol,
                      [f"{M1}/({W2} + w) = {p_}/{q_}"], {"w": add},
                      "Milk changes only when mixture is removed; the target ratio then fixes how much water is needed.")
    return build


def ratio_change(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "ratiochange")
            a, b = rng.choice([(3, 2), (5, 4), (4, 3), (5, 3), (7, 5), (2, 3), (3, 4), (4, 5), (5, 6), (7, 4)])
            n = rng.randint(4, 20)
            k, m_ = rng.randint(2, 4 * n // 2 if a * n > 10 else 4), rng.randint(2, 20)
            if a * n - k <= 0:
                continue
            g = math.gcd(a * n - k, b * n + m_)
            c, d = (a * n - k) // g, (b * n + m_) // g
            if max(c, d) > 15 or (c, d) == (a, b):
                continue

            def tot(num_, den_, kk, mm, sg=1):
                # (a n - sg*kk)/(b n + sg*mm) = c/d  ->  n = (sg*kk*d + sg*mm*c) / (a d - b c)
                dd = a * den_ - b * num_
                return F(sg * (kk * den_ + mm * num_), dd) if dd else None
            nn = tot(c, d, k, m_)
            if nn != n:
                continue
            w1 = tot(c, d, k, 0)           # girls joining ignored
            w2 = tot(c, d, k, m_, -1)      # change reversed
            vals = [F((a + b) * n), n, a * n, (F((a + b) * w1) if w1 else None), (F((a + b) * w2) if w2 else None)]
            if any(v is None for v in vals) or w1 <= 0 or w2 <= 0:
                continue
            if all(v.denominator == 1 and v > 0 for v in vals) and len({*vals}) == 5:
                break
        N = (a + b) * n
        vals = [int(v) for v in vals]
        q = (f"The ratio of boys to girls in a club is {a}:{b}. After {k} boys leave and {m_} girls join, the ratio of boys to girls is {c}:{d}. "
             f"How many members did the club have originally?")
        traps = [_t("dq.ratio.multiplier_as_total", n, f"{n} is the value of one ratio part; the club has {a + b} parts, {a + b} × {n} = {N} members.", f"total = ({a} + {b}) × {n} = {N}"),
                 _t("dq.ratio.boys_only", a * n, f"{a * n} is the original number of boys; the question asks for all members.", f"{a * n} + {b * n} = {N}"),
                 _t("dq.ratio.girls_not_added", vals[3], f"The {m_} girls who joined were left out of the new ratio, so the equation ({a}n − {k})/({b}n) = {c}/{d} gives the wrong n.",
                    f"({a}n − {k})/({b}n + {m_}) = {c}/{d} gives n = {n}"),
                 _t("dq.ratio.change_reversed", vals[4], f"The changes were reversed (boys joined, girls left): ({a}n + {k})/({b}n − {m_}).", f"({a}n − {k})/({b}n + {m_}) = {c}/{d} gives n = {n}")]
        sol = [f"Let the boys be {a}n and the girls {b}n", f"After the change: ({a}n − {k}) / ({b}n + {m_}) = {c}/{d}", f"{d}({a}n − {k}) = {c}({b}n + {m_})",
               f"{a * d}n − {k * d} = {b * c}n + {c * m_}", f"{a * d - b * c}n = {k * d + c * m_}, so n = {n}", f"Members = ({a} + {b}) × {n} = {N}"]
        return _build(rng, letters, q, num(N), traps, [num(N + a + b), num(N - a - b), num(N + 2)], sol,
                      [f"({a}*n - {k})*{d} = {c}*({b}*n + {m_})", f"N = {a + b}*n"], {"n": n, "N": N},
                      "Write the club as an and bn, apply both changes, then cross-multiply.")
    return build


def mix_percent(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "mixpercent")
            p, q_ = rng.sample([10, 15, 20, 25, 30, 35, 40, 45, 50, 60], 2)
            if p > q_:
                p, q_ = q_, p
            s, w = rng.randrange(10, 61, 5), rng.randrange(5, 31, 5)
            x = rng.randrange(10, 61, 5)
            tot = p * x + q_ * s + 100 * w
            vol = x + s + w
            if tot % vol:
                continue
            r = tot // vol
            if not q_ < r < 100:
                continue

            def solve(P, Q, W100, V_extra):
                # P*x + Q*s + W100*w = r (x + s + V_extra)
                dd = P - r
                return F(r * (s + V_extra) - Q * s - W100 * w, dd) if dd else None
            key = solve(p, q_, 100, w)
            assert key == x
            alt = [solve(p, q_, 0, w), solve(p, q_, 100, 0), solve(q_, p, 100, w), None]
            avgc = F(p + q_, 2)
            # simple average of concentrations, then solve for x with total concentration avgc on x and s only
            dd = avgc - r
            alt[3] = F(r * (s + w) - avgc * s - 100 * w + 0, 1) / dd if False else solve(p, q_, 100, w) + 0
            alt[3] = F(r * (s + w) - q_ * s - 100 * w, 1) / (F(p + q_, 2) - r) if (F(p + q_, 2) - r) else None
            vals = [F(x)] + alt
            if all(v is not None and v.denominator == 1 and v > 0 for v in vals) and len({*vals}) == 5:
                break
        vals = [int(v) for v in vals]
        q = (f"A chemist mixes x liters of a {p}% alcohol solution with {s} liters of a {q_}% alcohol solution, and then adds {w} liters of pure alcohol. The "
             f"final mixture is {r}% alcohol. What is the value of x?")
        traps = [_t("dq.mix.pure_as_zero", vals[1], f"The {w} liters of pure alcohol were counted as 0% alcohol; pure alcohol is 100% alcohol.", f"{p}x + {q_}({s}) + 100({w}) = {r}(x + {s} + {w})"),
                 _t("dq.mix.volume_excluded", vals[2], f"The {w} liters of pure alcohol were left out of the final volume: it is x + {s} + {w}.", f"{p}x + {q_}({s}) + 100({w}) = {r}(x + {s} + {w})"),
                 _t("dq.mix.weights_swapped", vals[3], f"The concentrations were swapped ({q_}% with x and {p}% with {s}).", f"{p}x + {q_}({s}) + 100({w}) = {r}(x + {s} + {w})"),
                 _t("dq.mix.simple_average", vals[4], f"The two concentrations {p}% and {q_}% were averaged instead of weighting them by liters.", f"{p}x + {q_}({s}) + 100({w}) = {r}(x + {s} + {w})")]
        sol = [f"Alcohol: {p}% of x + {q_}% of {s} + {w} (pure) = {r}% of (x + {s} + {w})", f"{p}x + {q_ * s} + {100 * w} = {r}x + {r * (s + w)}",
               f"{p}x + {q_ * s + 100 * w} = {r}x + {r * (s + w)}", f"{r * (s + w) - q_ * s - 100 * w} = {r - p}x", f"x = {r * (s + w) - q_ * s - 100 * w} / {r - p} = {x}"]
        return _build(rng, letters, q, num(x), traps, [num(x + 5), num(x - 5), num(x + 10)], sol,
                      [f"{p}*x + {q_}*{s} + 100*{w} = {r}*(x + {s} + {w})"], {"x": x},
                      "Count liters of pure alcohol on both sides: each solution contributes (percent × liters).")
    return build


# =========================================================================== SAT twins of figure-item misconceptions
def sat_circumference(letters):
    def build(rng):
        r = rng.randint(3, 15)
        laps = rng.randint(2, 6)
        key = 2 * r * laps
        vals = [key, r * laps, r * r * laps, 4 * r * laps]
        while len(set(vals)) < 4:
            r += 1
            key = 2 * r * laps
            vals = [key, r * laps, r * r * laps, 4 * r * laps]
        q = (f"A circular track has a radius of {r} meters. A runner jogs {laps} complete laps around the track. In terms of π, how many meters does the runner "
             f"jog?")
        traps = [("gen.circle.used_pi_r_for_circumference", f"{r * laps}π", f"The circumference was taken as πr = {r}π instead of 2πr = {2 * r}π, then multiplied by {laps}.",
                  f"C = 2π({r}) = {2 * r}π; {laps} laps = {key}π"),
                 ("dq.circle.area_for_circumference", f"{r * r * laps}π", f"The area formula πr² was used for the length of one lap: {r}² = {r * r}.",
                  f"C = 2π({r}) = {2 * r}π; {laps} laps = {key}π")]
        return _build(rng, letters, q, f"{key}π", traps, [f"{key + r}π", f"{2 * key}π", f"{key // 2 + 1}π"],
                      [f"One lap = 2π({r}) = {2 * r}π", f"{laps} laps = {laps} × {2 * r}π = {key}π"], [f"{laps}*2*{r} = k"], {"k": key})
    return build


def sat_sector(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "satsector")
            r, L = rng.randint(4, 20), rng.randint(3, 16)
            if (r * L) % 2:
                continue
            key = r * L // 2
            vals = [key, r * L, r * L * 2, key + r]
            if len(set(vals)) == 4:
                break
        q = f"A sector of a circle has a radius of {r} centimeters and an arc length of {L} centimeters. What is the area of the sector, in square centimeters?"
        traps = [("gen.circles.sector_area_missing_half", str(r * L), f"The area was found as radius × arc length = {r}({L}); the sector area is half of that.",
                  f"Area = (1/2)({r})({L}) = {key}"),
                 ("dq.tri.forgot_half", str(2 * r * L), f"The product {r * L} was doubled instead of halved.", f"Area = (1/2)({r})({L}) = {key}")]
        return _build(rng, letters, q, str(key), traps, [str(key + r), str(key + L), str(key - 2)],
                      [f"A = (1/2) × radius × arc length = (1/2)({r})({L})", f"A = {key}"], [f"(1/2)*{r}*{L} = A"], {"A": key})
    return build


def sat_tri_third(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "sattri")
            a, k = rng.randint(30, 70), rng.randint(2, 4)
            b, c = rng.randint(2, 12), rng.randint(-8, 10)
            rest = 180 - a - b - c
            if rest <= 0 or rest % (k + 1):
                continue
            x = rest // (k + 1)
            om = F(180 - b - c, k + 1)
            vals = [x, om, F(360 - a - b - c, k + 1)]
            if om.denominator == 1 and vals[2].denominator == 1 and len({*vals}) == 3 and x > 5:
                break
        q = (f"In triangle ABC, angle A measures {a}°, angle B measures ({_lin(k, b)})°, and angle C measures ({_lin(1, c)})°. What is the value of x?")
        traps = [("gen.triangles.omitted_known_angle", str(int(om)), f"The known {a}° angle was left out of the angle-sum equation.",
                  f"{a} + ({_lin(k, b)}) + ({_lin(1, c)}) = 180"),
                 ("dq.angles.sum_360", str(int(vals[2])), "The angles of a triangle were set to add to 360°, but a triangle's sum is 180°.", f"{a} + ({_lin(k, b)}) + ({_lin(1, c)}) = 180")]
        return _build(rng, letters, q, str(x), traps, [str(x + 1), str(x - 1), str(x + 3)],
                      [f"{a} + ({_lin(k, b)}) + ({_lin(1, c)}) = 180", f"{k + 1}x + {a + b + c} = 180", f"x = {x}"],
                      [f"{a} + ({k}*x + ({b})) + (x + ({c})) = 180"], {"x": x})
    return build


def sat_exterior(letters):
    def build(rng):
        i = 0
        while True:
            i += 1
            _guard(i, "satext")
            k, b, c = rng.randint(2, 4), rng.randint(2, 15), rng.randint(2, 15)
            x = rng.randint(5, 25)
            E = (k * x + b) + (x + c)
            if E >= 175 or (E - b) % k:
                continue
            one = (E - b) // k
            vals = [x, one, (180 - E - b - c) // (k + 1) if (180 - E - b - c) % (k + 1) == 0 else x + 4, x + 2]
            if len(set(vals)) == 4 and one > 0 and one != x and vals[2] > 0:
                break
        q = (f"In triangle PQR, the exterior angle at vertex R measures {E}°. The two remote interior angles, at P and Q, measure ({_lin(k, b)})° and "
             f"({_lin(1, c)})°. What is the value of x?")
        traps = [("gen.triangles.exterior_equals_one_remote", str(one), f"The exterior angle was set equal to only one remote angle: {E} = {_lin(k, b)}.",
                  f"{E} = ({_lin(k, b)}) + ({_lin(1, c)})"),
                 ("dq.angles.interior_for_exterior", str(vals[2]), f"The sum of the remote angles was set to 180 − {E} instead of {E}.", f"{E} = ({_lin(k, b)}) + ({_lin(1, c)})")]
        return _build(rng, letters, q, str(x), traps, [str(x + 1), str(x - 1), str(x + 3)],
                      [f"Exterior angle = sum of the remote angles: {E} = ({_lin(k, b)}) + ({_lin(1, c)})", f"{k + 1}x + {b + c} = {E}", f"x = {x}"],
                      [f"({k}*x + ({b})) + (x + ({c})) = {E}"], {"x": x})
    return build


# --------------------------------------------------------------------------- registration
_REG = [
    # GRE averages (150+ items across 7 families; 4 numeric entry, 3 multiple choice)
    ("dq_avgswap", "gre_quant", "averages", "Data Analysis", "numeric_entry", avg_swap(None),
     ("dq.avg.divided_by_old_count", "dq.avg.kept_replaced_value", "dq.avg.replacement_sign", "dq.avg.mean_of_two_means")),
    ("dq_avgweighted", "gre_quant", "averages", "Data Analysis", "multiple_choice_one", avg_weighted(GRE),
     ("dq.avg.mean_of_two_means", "dq.avg.skipped_correction", "dq.avg.correction_direction", "dq.avg.correction_on_mean")),
    ("dq_avgremoved", "gre_quant", "averages", "Data Analysis", "numeric_entry", avg_removed(None),
     ("dq.avg.count_after_removal", "dq.avg.removed_mean_as_total", "dq.avg.removal_as_addition")),
    ("dq_avgmaxlarge", "gre_quant", "averages", "Data Analysis", "numeric_entry", avg_max_largest(None),
     ("dq.avg.ignored_distinct", "dq.avg.assumed_distinct", "dq.avg.all_others_smallest", "dq.avg.median_counted_once", "dq.avg.dropped_two_values")),
    ("dq_avgmaxsmall", "gre_quant", "averages", "Data Analysis", "multiple_choice_one", avg_max_smallest(GRE),
     ("dq.avg.rounded_up", "dq.avg.forgot_upper_bound", "dq.avg.others_at_median", "dq.avg.dropped_two_values")),
    ("dq_avgpct", "gre_quant", "averages", "Data Analysis", "multiple_choice_one", avg_percent_weights(GRE),
     ("dq.avg.divided_by_old_count", "dq.avg.mean_of_two_means", "dq.avg.skipped_removal", "dq.avg.removed_once")),
    ("dq_avgtriple", "gre_quant", "averages", "Data Analysis", "numeric_entry", avg_triple(None),
     ("dq.avg.range_as_largest", "dq.avg.wrong_count", "dq.avg.forgot_smallest", "dq.avg.dropped_two_values")),
    # GRE triangles and quadratics
    ("dq_trialt", "gre_quant", "triangles", "Geometry", "numeric_entry", tri_altitude(None),
     ("dq.tri.altitude_as_median", "dq.tri.area_as_altitude", "dq.tri.harmonic_slip")),
    ("dq_triiso", "gre_quant", "triangles", "Geometry", "multiple_choice_one", tri_isosceles(GRE),
     ("dq.tri.forgot_half", "dq.tri.leg_as_height", "dq.tri.half_base_as_base")),
    ("dq_triext", "gre_quant", "triangles", "Geometry", "numeric_entry", tri_exterior(None),
     ("dq.tri.exterior_as_interior", "dq.tri.exterior_largest_only", "dq.tri.ratio_parts_as_degrees", "dq.tri.complement_used")),
    ("dq_trisim", "gre_quant", "triangles", "Geometry", "multiple_choice_one", tri_similar(GRE),
     ("dq.tri.area_ratio_as_length", "dq.tri.ratio_inverted", "dq.tri.area_difference_added")),
    ("dq_quadroots", "gre_quant", "quadratic_equations", "Algebra", "numeric_entry", quad_roots(None),
     ("dq.quad.added_squares", "dq.quad.forgot_quarter", "dq.quad.gave_root")),
    ("dq_quadsym", "gre_quant", "quadratic_equations", "Algebra", "multiple_choice_one", quad_symmetric(GRE),
     ("dq.quad.square_without_cross", "dq.quad.cross_once", "dq.quad.wrong_identity")),
    ("dq_quadone", "gre_quant", "quadratic_equations", "Algebra", "numeric_entry", quad_one_solution(None),
     ("dq.quad.root_sign", "dq.quad.forgot_two", "dq.quad.b_as_root", "dq.quad.discriminant_two", "dq.quad.discriminant_forgot_four")),
    # GMAT Focus Quant
    ("dq_remcrt", "gmat_quant", "number_properties", "Arithmetic", "multiple_choice_one", rem_crt(GRE),
     ("dq.rem.product_of_remainders", "dq.rem.sum_of_remainders", "dq.rem.swapped_remainders", "dq.rem.not_reduced")),
    ("dq_remunits", "gmat_quant", "number_properties", "Arithmetic", "multiple_choice_one", rem_units(GRE),
     ("dq.units.cycle_off_by_one", "dq.units.ignored_term", "dq.units.product_not_sum", "dq.units.sum_not_product")),
    ("dq_remfactors", "gmat_quant", "number_properties", "Arithmetic", "multiple_choice_one", rem_factors(GRE),
     ("dq.factors.forgot_plus_one", "dq.factors.counted_all", "dq.factors.condition_not_removed", "dq.factors.square_floor")),
    ("dq_expunify", "gmat_quant", "exponents_roots", "Algebra", "multiple_choice_one", exp_unify(GRE),
     ("dq.exp.multiplier_not_distributed", "dq.exp.right_base_not_converted", "dq.exp.sign_slip_collecting")),
    ("dq_expdiff", "gmat_quant", "exponents_roots", "Algebra", "multiple_choice_one", exp_difference(GRE),
     ("dq.exp.shift_ignored", "dq.exp.used_larger_shift", "dq.exp.shift_added")),
    ("dq_exprad", "gmat_quant", "exponents_roots", "Algebra", "multiple_choice_one", exp_radicals(GRE),
     ("dq.exp.dropped_cross_term", "dq.exp.minus_as_plus", "dq.exp.root_count_lost", "dq.exp.cross_term_half")),
    ("dq_workjoin", "gmat_quant", "word_problems", "Algebra", "multiple_choice_one", work_joiner(GRE),
     ("dq.work.full_pair_time", "dq.work.together_only", "dq.work.ignored_head_start", "dq.work.solo_remaining")),
    ("dq_workpause", "gmat_quant", "word_problems", "Algebra", "multiple_choice_one", work_pause(GRE),
     ("dq.work.pause_ignored", "dq.work.pause_adds_idle_time", "dq.work.pause_wrong_rate", "dq.work.together_only")),
    ("dq_workthree", "gmat_quant", "word_problems", "Algebra", "multiple_choice_one", work_three(GRE),
     ("dq.work.forgot_halving", "dq.work.pair_time_averaged", "dq.work.doubled", "dq.work.average_of_times")),
    ("dq_workfill", "gmat_quant", "word_problems", "Algebra", "multiple_choice_one", work_fill_drain(GRE),
     ("dq.work.drain_ignored", "dq.work.drain_added", "dq.work.net_time_only", "dq.work.rate_gap_as_time")),
    ("dq_mixreplace", "gmat_quant", "ratios_rates", "Arithmetic", "multiple_choice_one", mix_replace(GRE),
     ("dq.mix.forgot_replacement", "dq.mix.removed_only_milk", "dq.mix.ratio_inverted", "dq.mix.removal_ignored")),
    ("dq_ratiochange", "gmat_quant", "ratios_rates", "Arithmetic", "multiple_choice_one", ratio_change(GRE),
     ("dq.ratio.multiplier_as_total", "dq.ratio.boys_only", "dq.ratio.girls_not_added", "dq.ratio.change_reversed")),
    ("dq_mixpercent", "gmat_quant", "ratios_rates", "Arithmetic", "multiple_choice_one", mix_percent(GRE),
     ("dq.mix.pure_as_zero", "dq.mix.volume_excluded", "dq.mix.weights_swapped", "dq.mix.simple_average")),
    # SAT: twins of the misconceptions the figure items diagnose (no served twin family existed)
    ("dqcirc", "sat_math", "circles", "Geometry and Trigonometry", "multiple_choice", sat_circumference(SAT),
     ("gen.circle.used_pi_r_for_circumference", "dq.circle.area_for_circumference")),
    ("dqsector", "sat_math", "circles", "Geometry and Trigonometry", "multiple_choice", sat_sector(SAT),
     ("gen.circles.sector_area_missing_half", "dq.tri.forgot_half")),
    ("dqtrithird", "sat_math", "lines_angles", "Geometry and Trigonometry", "multiple_choice", sat_tri_third(SAT),
     ("gen.triangles.omitted_known_angle", "dq.angles.sum_360")),
    ("dqexterior", "sat_math", "lines_angles", "Geometry and Trigonometry", "multiple_choice", sat_exterior(SAT),
     ("gen.triangles.exterior_equals_one_remote", "dq.angles.interior_for_exterior")),
]

DEPTH_ONLY = frozenset(n for n, *_ in _REG)
TEMPLATES.extend(Template(n, c, s, a, f, b, m) for n, c, s, a, f, b, m in _REG)
