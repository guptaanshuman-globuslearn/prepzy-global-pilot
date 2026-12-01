"""Error taxonomy: the shared vocabulary of the mistake atlas.

Every detected mistake is labelled with exactly one ErrorType. Keep this list short and
stable; analysts can add finer concept tags without changing the enum.
"""

import re
from dataclasses import dataclass
from enum import StrEnum


class ErrorType(StrEnum):
    SIGN = "sign"                    # a sign flipped, e.g. moving a term across '='
    ARITHMETIC = "arithmetic"        # a numerical slip, e.g. 7 + 3 = 9
    ALGEBRAIC = "algebraic"          # invalid manipulation, e.g. (a+b)^2 = a^2 + b^2
    DROPPED_TERM = "dropped_term"    # a term or factor disappears
    WRONG_FORMULA = "wrong_formula"  # a formula or identity misremembered
    CONCEPTUAL = "conceptual"        # wrong method or misunderstanding of the idea
    UNITS = "units"                  # missing or wrong units
    INCOMPLETE = "incomplete"        # stops before the required answer
    COPYING = "copying"              # misread or miscopied the question or a previous line
    UNBALANCED = "unbalanced"        # a chemical equation with unequal atoms or charge
    OTHER = "other"


STUDENT_LABELS: dict[ErrorType, str] = {
    ErrorType.SIGN: "Sign error",
    ErrorType.ARITHMETIC: "Calculation slip",
    ErrorType.ALGEBRAIC: "Algebra step not allowed",
    ErrorType.DROPPED_TERM: "A term went missing",
    ErrorType.WRONG_FORMULA: "Formula not quite right",
    ErrorType.CONCEPTUAL: "Method needs another look",
    ErrorType.UNITS: "Units missing or wrong",
    ErrorType.INCOMPLETE: "Answer not finished",
    ErrorType.COPYING: "Copied incorrectly",
    ErrorType.UNBALANCED: "Equation not balanced",
    ErrorType.OTHER: "Something is off here",
}


def parse_error_type(value: str | None) -> ErrorType:
    """Map free text from a model to the taxonomy, falling back to OTHER."""
    if not value:
        return ErrorType.OTHER
    normalised = value.strip().lower().replace(" ", "_").replace("-", "_")
    try:
        return ErrorType(normalised)
    except ValueError:
        return ErrorType.OTHER


# Subcategories (taxonomy-2, 1.0.17): what the mistake was about, beside its type. A sign error
# can be in fractions or in an inequality; analytics and remediation need both. Each maps to the
# skill a student practises to stop making it. Derived only from facts the engine established
# (the proof's wording, the mistake pattern, the topic); "unclassified" when none applies.
SUBCATEGORIES: dict[str, str] = {
    "fraction": "fractions",
    "exponent": "exponents",
    "root": "square-roots",
    "inequality": "linear-inequalities",
    "bracket": "integers-and-brackets",
    "identity": "algebraic-identities",
    "cancellation": "algebraic-expressions",
    "trigonometry": "trigonometry",
    "differentiation": "differentiation",
    "integration": "integration",
    "limit": "limits",
    "substitution": "integration",
    "domain": "domain-and-conditions",
    "rounding": "decimals",
    "units": "units",
    "missing_case": "square-roots",
    "unclassified": "",
}
_RULES: list[tuple[str, str]] = [
    (r"missing case|keeps only|remember ±|square root", "missing_case"),
    (r"not allowed in the original|undefined|does not satisfy the original", "domain"),
    (r"inequality", "inequality"),
    (r"cancel", "cancellation"),
    (r"derivative|differentiat", "differentiation"),
    (r"integra|antiderivative|constant of integration", "integration"),
    (r"limit|tends to", "limit"),
    (r"substitut|\bdu\b|du/d", "substitution"),
    (r"middle term|squaring a bracket|expands to", "identity"),
    (r"common denominator|fraction|\d+/\d+ \+ \d+/\d+", "fraction"),
    (r"\bsin|\bcos|\btan", "trigonometry"),
    (r"round", "rounding"),
]
_PATTERN_SUBCATEGORY = {
    "fractions": "fraction", "negative-into-bracket": "bracket", "square-roots": "root",
    "inequality-flip": "inequality", "expanding-square": "identity", "chain-rule":
    "differentiation", "rounding": "rounding", "units": "units",
}


def subcategory(error_type: ErrorType, explanation: str, pattern_tags: list[str],
                topic: str | None = None) -> str:
    for tag in pattern_tags:
        if tag in _PATTERN_SUBCATEGORY:
            return _PATTERN_SUBCATEGORY[tag]
    lowered = explanation.lower()
    for pattern, name in _RULES:
        if re.search(pattern, lowered):
            return name
    if error_type == ErrorType.UNITS:
        return "units"
    if topic in ("differentiation", "integration", "trigonometry", "exponents"):
        return {"exponents": "exponent"}.get(topic, topic)
    return "unclassified"




# 1.0.19: the misconception behind each mistake, in a sentence a student can act on.
# 1.0.27: every explanation now comes with a four-rung hint ladder (app/learning/hints.py):
#   1 direction  where to look on the wrong line (per error type: DIRECTIONS)
#   2 concept    the rule that applies (Guide.concept)
#   3 question   a guided question the student answers about their own line (Guide.question)
#   4 example    one worked transformation on DIFFERENT numbers; never the student's answer
# Guides are keyed "sub:<subcategory>" (what the mistake was about), "<subject>:<error type>"
# (science, statistics, economics, biology) or "type:<error type>" (the fallback for every
# subject). Fixed text, never generated, so it cannot disagree with the verdict. Hindi versions
# with the same keys: app/learning/i18n.py GUIDES_HI.
@dataclass(frozen=True)
class Guide:
    why: str       # "Why this happens" on the result page
    concept: str
    question: str
    example: str
    label: str = ""  # short name of the subcategory ("Fractions"); empty for type guides


DIRECTIONS: dict[ErrorType, str] = {
    ErrorType.SIGN: "Look closely at the + and − signs on this line.",
    ErrorType.ARITHMETIC: "Look at the numbers on this line: one calculation has slipped.",
    ErrorType.ALGEBRAIC: "Compare this line with the one before: the step between them is the "
                         "problem.",
    ErrorType.DROPPED_TERM: "Count the terms on this line and on the line before.",
    ErrorType.WRONG_FORMULA: "Look at the formula used on this line.",
    ErrorType.CONCEPTUAL: "The method used around this line needs another look.",
    ErrorType.UNITS: "Look at the units on this line, and in your final answer.",
    ErrorType.INCOMPLETE: "The working stops here, before the answer is complete.",
    ErrorType.COPYING: "Compare this line with the question, or with the line before it.",
    ErrorType.UNBALANCED: "Count the atoms of each element on both sides of this equation.",
    ErrorType.OTHER: "Compare this line with the line before, one symbol at a time.",
}

_T = ErrorType
GUIDES: dict[str, Guide] = {
    # ---- error types: the fallback for every subject ----
    "type:sign": Guide(
        why="When a term moves to the other side of =, its sign changes; when a negative "
            "multiplies a bracket, every sign inside changes.",
        concept="A term that moves across = changes its sign, and a minus in front of a "
                "bracket changes the sign of every term inside it.",
        question="Pick each term on this line: did it cross the = sign, or come out of a "
                 "bracket with a minus in front? What should its sign be now?",
        example="Example with different numbers: x + 5 = 12 becomes x = 12 − 5, and "
                "−2(y − 3) becomes −2y + 6. Do the same to your line, one term at a time."),
    "type:arithmetic": Guide(
        why="The method is right; the calculation slipped. Check it by working backwards.",
        concept="Your method can be right while one sum, product or division is wrong. Every "
                "result can be checked with the opposite operation.",
        question="Which calculation on this line gives the new number? Do it again on its own, "
                 "then check it the other way round.",
        example="Example: if you wrote 48 ÷ 6 = 9, check 9 × 6 = 54, not 48, so the division "
                "slipped (48 ÷ 6 = 8). Check your line the same way."),
    "type:algebraic": Guide(
        why="A step is allowed only if both lines are equal for every value. Shortcuts such "
            "as dividing just one term by a number change the value.",
        concept="Each new line must equal the line before for every value of the letter. Name "
                "the rule you used; if you cannot, the step is probably not allowed.",
        question="Put a small number, such as 2, in place of the letter in both lines. Do they "
                 "give the same value?",
        example="Example: (x + 6)/2 is x/2 + 3, not x + 3: dividing by 2 must reach every "
                "term. With x = 2, (2 + 6)/2 and 2/2 + 3 both give 4, but 2 + 3 gives 5. Test "
                "your step the same way."),
    "type:dropped_term": Guide(
        why="Every term must be carried to the next line; count them before and after.",
        concept="Rewriting a line must keep every term and factor. A term disappears only when "
                "it cancels with a matching term or becomes zero.",
        question="Which term from the line before is not on this line? What happened to it?",
        example="Example: 3x + 2x − 4 + 7 becomes 5x + 3: the x terms combine, the numbers "
                "combine, and nothing is lost. Tick off each term of your line before as you "
                "carry it across."),
    "type:wrong_formula": Guide(
        why="The formula used is not the one that fits; write the standard formula first, "
            "then rearrange it.",
        concept="Write the standard formula exactly as in your textbook before putting in any "
                "numbers.",
        question="Which formula did you use here? Write it from your notes and compare it with "
                 "yours, letter by letter.",
        example="Example: the area of a circle is πr², not 2πr (that is the circumference). "
                "With r = 3, the area is π × 3² = 9π. Write your formula in full, then "
                "substitute."),
    "type:conceptual": Guide(
        why="The method used does not fit this question, so even correct steps cannot reach "
            "the answer it asks for.",
        concept="First decide what the question asks for and which method gives it; only then "
                "start the working.",
        question="What is the question asking you to find, and which chapter's method gives "
                 "that? Does the method on this line do that?",
        example="Example: to find where y = x² − 4x + 3 crosses the x-axis, put y = 0 and solve "
                "x² − 4x + 3 = 0; differentiating would find the turning point instead. Match "
                "your method to what is asked."),
    "type:units": Guide(
        why="A measured quantity needs its unit, and quantities in different units cannot be "
            "combined until they are converted.",
        concept="Convert to the same unit before calculating, and write the unit with the "
                "answer.",
        question="What unit should this quantity have? Are all the numbers you combined in the "
                 "same unit?",
        example="Example: 2 km + 300 m = 2000 m + 300 m = 2300 m. Convert first, then add, and "
                "write the unit."),
    "type:incomplete": Guide(
        why="The working stops before the answer the question asks for: often one step early, "
            "or with one of the cases left out.",
        concept="An answer is finished only when it states exactly what the question asks "
                "for, in that form and with units.",
        question="Read the last part of the question again. Have you written that quantity, in "
                 "that form?",
        example="Example: if the question asks for the perimeter of a square and you found its "
                "side, 6 cm, one step remains: 4 × 6 = 24 cm. Finish your working the same "
                "way."),
    "type:copying": Guide(
        why="A number or sign changed between the question (or the line before) and this "
            "line, so the rest of the working solves a different problem.",
        concept="Every number and sign must be carried across exactly as it was written.",
        question="Point at each number and sign in the question and find it on this line. "
                 "Which one is different?",
        example="Example: the question says 3x − 7 = 11 but the first line reads 3x − 1 = 11: "
                "the 7 became 1. Copy the question again, symbol by symbol."),
    "type:unbalanced": Guide(
        why="Atoms are not created or destroyed in a reaction, so each element, and the total "
            "charge, must be the same on both sides.",
        concept="Balance by changing the numbers in front of formulas (coefficients), never the "
                "small numbers inside a formula.",
        question="Make a table: for each element, how many atoms are on the left and how many "
                 "on the right? Which element does not match?",
        example="Example: Mg + O₂ → MgO has 2 O atoms on the left and 1 on the right. A 2 in "
                "front of MgO gives 2 O on each side; then Mg needs balancing. Balance your "
                "equation the same way, one element at a time."),
    "type:other": Guide(
        why="Something on this line does not follow from the line before it.",
        concept="Each line must follow from the one before by a step you can name.",
        question="What did you do to get from the line before to this one? Say the step in "
                 "words.",
        example="Example: from 4x = 20, the line x = 5 follows by dividing both sides by 4. "
                "Write the step you used beside your line, then check it."),

    # ---- subcategories (mostly maths): what the mistake was about ----
    "sub:fraction": Guide(
        label="Fractions",
        why="Fractions can only be added or subtracted once they share a denominator; adding "
            "tops and bottoms separately is a common shortcut that does not work.",
        concept="To add or subtract fractions, first rewrite them over a common denominator; "
                "then add only the numerators.",
        question="Do the fractions on this line have the same denominator before they are "
                 "added or subtracted? What is their lowest common denominator?",
        example="Example: 1/3 + 1/4 = 4/12 + 3/12 = 7/12, not 2/7. Rewrite your fractions over "
                "a common denominator first."),
    "sub:exponent": Guide(
        label="Powers",
        why="Powers combine by their own rules: when multiplying, add the exponents; for a "
            "power of a power, multiply them. Mixing these up is the usual slip.",
        concept="aᵐ × aⁿ = aᵐ⁺ⁿ, aᵐ ÷ aⁿ = aᵐ⁻ⁿ, (aᵐ)ⁿ = aᵐⁿ, and a⁰ = 1.",
        question="Which rule of exponents does this step use: multiplying powers, dividing "
                 "powers, or a power of a power?",
        example="Example: 2³ × 2⁴ = 2⁷ (add 3 + 4), but (2³)⁴ = 2¹² (multiply 3 × 4). Decide "
                "which case your line is."),
    "sub:root": Guide(
        label="Square roots",
        why="A square root of a positive number has two values, + and −, unless the question "
            "rules one out; and √(a + b) is not √a + √b.",
        concept="When you take the square root of both sides, write ±. A root splits over × "
                "and ÷, never over + or −.",
        question="When you took the square root on this line, did you keep both the + and the "
                 "− value? Did you split a root over a + sign?",
        example="Example: y² = 25 gives y = 5 or y = −5; and √(9 + 16) = √25 = 5, not "
                "3 + 4 = 7. Check your root the same way."),
    "sub:missing_case": Guide(
        label="A solution left out",
        why="An equation like x² = 9 or (x − 2)(x − 3) = 0 has more than one solution; "
            "stopping at the first one loses marks.",
        concept="If a product is zero, each factor can be zero; if x² equals a positive "
                "number, x can be positive or negative. List every case.",
        question="How many solutions can this equation have? Have you found each one?",
        example="Example: (y + 1)(y − 4) = 0 means y + 1 = 0 or y − 4 = 0, so there are two "
                "values to find. Write out each case for your equation."),
    "sub:inequality": Guide(
        label="Inequalities",
        why="Multiplying or dividing an inequality by a negative number turns the sign round; "
            "adding or subtracting never does.",
        concept="Multiplying or dividing both sides by a negative number reverses the "
                "inequality: < becomes >, and ≤ becomes ≥.",
        question="On this line, did you multiply or divide both sides by a negative number? If "
                 "so, which way should the sign point now?",
        example="Example: −2y < 8. Dividing both sides by −2 gives y > −4: the sign turns "
                "round. Check your line the same way."),
    "sub:bracket": Guide(
        label="Brackets and negatives",
        why="A number outside a bracket multiplies every term inside, sign included: "
            "−3(x − 4) is −3x + 12.",
        concept="Multiply the number outside a bracket by every term inside, and take its sign "
                "with it.",
        question="Multiply the number in front of the bracket by each term inside, one at a "
                 "time. What sign does each product get?",
        example="Example: −5(y − 2) = −5y + 10, because −5 × −2 = +10. Expand your bracket term "
                "by term the same way."),
    "sub:identity": Guide(
        label="Algebraic identities",
        why="(a + b)² is not a² + b²: there is always a middle term, 2ab.",
        concept="(a + b)² = a² + 2ab + b², (a − b)² = a² − 2ab + b², and "
                "(a + b)(a − b) = a² − b².",
        question="Which identity fits this bracket? Write it with a and b first, then decide "
                 "what a and b are here.",
        example="Example: (y + 3)² = y² + 2 × y × 3 + 3² = y² + 6y + 9. Check that your "
                "expansion has the middle term."),
    "sub:cancellation": Guide(
        label="Cancelling",
        why="Only a factor that multiplies the whole top and the whole bottom can be "
            "cancelled; a term that is added cannot.",
        concept="You may cancel a common factor of the whole numerator and the whole "
                "denominator, never a term that is added or subtracted.",
        question="Is what you cancelled multiplied by everything on top and everything "
                 "below? Try factorising first.",
        example="Example: (2y + 6)/2 = 2(y + 3)/2 = y + 3, but in (y + 6)/y the y on top is "
                "added, not a factor, so it cannot cancel. Factorise your fraction before "
                "cancelling."),
    "sub:trigonometry": Guide(
        label="Trigonometry",
        why="Standard values and identities are easy to swap (sin 30° = 1/2 but "
            "cos 30° = √3/2), so check each one against the table before using it.",
        concept="Use the standard values table, and the identities sin²θ + cos²θ = 1 and "
                "tan θ = sin θ / cos θ.",
        question="Which trigonometric value or identity is used on this line? Check it against "
                 "the standard table.",
        example="Example: sin 60° = √3/2 and cos 60° = 1/2, so tan 60° = (√3/2) ÷ (1/2) = √3. "
                "Check each value on your line the same way."),
    "sub:differentiation": Guide(
        label="Differentiation",
        why="Differentiate each part by its own rule; a function inside a function needs the "
            "chain rule (multiply by the inside's derivative).",
        concept="Power rule: d/dx(xⁿ) = nxⁿ⁻¹. Chain rule: differentiate the outside, keep the "
                "inside, then multiply by the inside's derivative. Note d/dx(cos x) = −sin x.",
        question="Which rule does each term need: power, product, quotient or chain? If there "
                 "is a function inside a function, did you multiply by the inside's derivative?",
        example="Example: d/dt (3t² + 1)⁴ = 4(3t² + 1)³ × 6t. The last factor, 6t, is the "
                "derivative of the inside. Check each term of your line the same way."),
    "sub:integration": Guide(
        label="Integration",
        why="Check an integral by differentiating your answer: you must get back what you "
            "integrated. Indefinite integrals need + C.",
        concept="∫xⁿ dx = xⁿ⁺¹/(n + 1) + C when n ≠ −1, and ∫(1/x) dx = ln|x| + C.",
        question="Differentiate your answer for this line. Do you get back exactly what was "
                 "inside the integral?",
        example="Example: ∫ 4t³ dt = t⁴ + C; check: d/dt (t⁴) = 4t³. Check your integral the "
                "same way."),
    "sub:substitution": Guide(
        label="Substitution",
        why="After a substitution (u = …), every x-part, including dx, must be written in u, "
            "and the answer changed back to x.",
        concept="If u = g(x), then du = g′(x) dx: replace every x and dx, and for a definite "
                "integral change the limits too.",
        question="After your substitution, is anything still written in x, including dx or the "
                 "limits?",
        example="Example: in ∫ 2t(t² + 1)⁵ dt, put u = t² + 1, so du = 2t dt and the integral "
                "becomes ∫ u⁵ du. Rewrite every part of yours in u the same way."),
    "sub:limit": Guide(
        label="Limits",
        why="Simplify first; only put in the limit value once the expression is defined there.",
        concept="If putting the value in gives 0/0, simplify first (factorise and cancel), then "
                "substitute.",
        question="What do you get if you put the limit value straight in? If it is 0/0, what "
                 "can you factorise?",
        example="Example: (t² − 4)/(t − 2) = t + 2 once (t − 2) is cancelled, so the limit as "
                "t → 2 can now be found by substituting. Simplify your limit the same way."),
    "sub:domain": Guide(
        label="Checking solutions",
        why="Squaring, logs and dividing by a variable can bring in values that do not work: "
            "check each answer in the original equation.",
        concept="After squaring, taking logs or dividing by an expression, put each answer back "
                "into the original equation and reject any that fail.",
        question="Put your answer back into the original equation. Is everything defined, and "
                 "are both sides equal?",
        example="Example: squaring √(y + 7) = y − 5 gives a quadratic with two roots; each root "
                "must be tested in the original equation, and one that fails is rejected. Test "
                "yours the same way."),
    "sub:rounding": Guide(
        label="Rounding",
        why="Round only at the end, and to the places the question asks for.",
        concept="Keep full values while you work; round once, at the end, to the decimal places "
                "or significant figures asked for.",
        question="Did you round in the middle of the working? How many decimal places does the "
                 "question ask for?",
        example="Example: 2.346 to 2 decimal places is 2.35, because the next digit, 6, rounds "
                "up. Round only your final value, the same way."),
    "sub:units": Guide(
        label="Units",
        why="Convert to the same unit before calculating, and write the unit with the answer.",
        concept="Convert every quantity to one system of units (for example m, kg, s) before "
                "calculating.",
        question="Are all the numbers on this line in the same units? What unit should the "
                 "answer have?",
        example="Example: 1.5 km in 5 min is 1500 m ÷ 300 s = 5 m/s. Convert yours first."),

    # ---- physics ----
    "physics:units": Guide(
        why="Physics quantities are numbers with units; mixing cm with m, or g with kg, gives "
            "answers that are off by a power of ten.",
        concept="Convert everything to SI units (m, kg, s, A, K) before you substitute, and "
                "carry the unit to the answer.",
        question="Write the unit beside each number you substituted. Are they all SI units?",
        example="Example: a 250 g mass moving at 4 m/s has m = 0.25 kg, so its momentum is "
                "0.25 × 4 = 1 kg m/s. Convert yours before substituting."),
    "physics:wrong_formula": Guide(
        why="Physics formulas look alike (v = u + at, s = ut + ½at², v² = u² + 2as); a "
            "misremembered one, or one that needs a quantity you were not given, sends the "
            "working off track.",
        concept="List the quantities given and the one asked for, then choose the equation "
                "that links exactly those.",
        question="Which quantities are given, and which is asked for? Which formula links "
                 "exactly those?",
        example="Example: given u = 0, a = 2 m/s² and t = 3 s, and asked for s, use "
                "s = ut + ½at² = 0 + ½ × 2 × 3² = 9 m. Choose yours the same way."),
    "physics:sign": Guide(
        why="In physics a sign shows direction: once you choose which way is positive, every "
            "velocity, acceleration or force the other way is negative.",
        concept="Choose a positive direction, write it down, and give each vector quantity its "
                "sign before substituting.",
        question="Which direction did you take as positive? Does each quantity on this line "
                 "have the right sign for its direction?",
        example="Example: for a ball thrown up at 10 m/s, with up as positive, u = +10 m/s and "
                "a = −9.8 m/s². Check the signs of your quantities the same way."),
    "physics:arithmetic": Guide(
        why="The physics is right; a calculation slipped, often with powers of ten or a "
            "square.",
        concept="Write numbers in standard form and handle the powers of ten separately: "
                "10ᵃ × 10ᵇ = 10ᵃ⁺ᵇ.",
        question="Redo the calculation on this line. Is the power of ten right, and did you "
                 "square what needed squaring?",
        example="Example: (3 × 10⁴) × (2 × 10⁻²) = 6 × 10² = 600. Do the numbers and the "
                "powers of ten separately, as here."),
    "physics:conceptual": Guide(
        why="The physics idea used does not fit this situation, for example treating "
            "resistors in series as if they were in parallel.",
        concept="Draw a diagram, mark the forces or the circuit, and decide which law applies "
                "before calculating.",
        question="Which physical law or arrangement does this situation have? Does your working "
                 "use it?",
        example="Example: two 6 Ω resistors in series give 6 + 6 = 12 Ω, but in parallel "
                "1/R = 1/6 + 1/6, so R = 3 Ω. Check which case yours is."),

    # ---- chemistry ----
    "chemistry:units": Guide(
        why="Moles, grams, litres and mol/L are not interchangeable, and a volume in mL must "
            "be changed to L before working out molarity.",
        concept="Moles = mass ÷ molar mass; molarity = moles ÷ volume in litres.",
        question="What unit does each number on this line have? Is the volume in litres?",
        example="Example: 0.2 mol in 500 mL is 0.2 ÷ 0.5 L = 0.4 mol/L. Convert yours first."),
    "chemistry:wrong_formula": Guide(
        why="A relation or molar mass was misremembered, for example using one atom's mass "
            "where the whole compound's molar mass is needed.",
        concept="Moles = mass ÷ molar mass; the molar mass adds the atomic masses of every atom "
                "in the formula.",
        question="Which relation did you use on this line? Does the molar mass count every "
                 "atom in the formula?",
        example="Example: the molar mass of CO₂ is 12 + 2 × 16 = 44 g/mol, so 88 g of CO₂ is "
                "88 ÷ 44 = 2 mol. Check yours the same way."),
    "chemistry:arithmetic": Guide(
        why="The chemistry is right; a calculation slipped, often in a mole ratio or a molar "
            "mass.",
        concept="Use the mole ratio from the balanced equation, and check each calculation by "
                "working backwards.",
        question="Redo the calculation on this line. Did you use the mole ratio from the "
                 "balanced equation?",
        example="Example: in 2H₂ + O₂ → 2H₂O, 3 mol of O₂ makes 2 × 3 = 6 mol of H₂O. Use the "
                "ratio in your equation the same way."),
    "chemistry:conceptual": Guide(
        why="The chemical idea used does not fit, for example comparing masses where the "
            "equation compares moles.",
        concept="Work in moles: convert masses to moles, use the equation's mole ratio, then "
                "convert back.",
        question="Is this line working in grams or in moles? Which should it be at this step?",
        example="Example: in 2Mg + O₂ → 2MgO, 0.5 mol of Mg makes 0.5 mol of MgO, which is "
                "0.5 × 40 = 20 g. Follow the same route: mass → moles → ratio → mass."),

    # ---- statistics ----
    "statistics:wrong_formula": Guide(
        why="Statistics formulas are easy to mix up, for example the mean of a frequency table "
            "is Σfx ÷ Σf, not Σx ÷ n.",
        concept="Write the formula with every symbol named (n, Σf, cf, h) before putting in "
                "numbers.",
        question="Which formula fits this data: grouped or ungrouped? What does each symbol "
                 "stand for here?",
        example="Example: for x = 2, 4, 6 with f = 1, 3, 1, the mean is Σfx ÷ Σf = "
                "(2 + 12 + 6) ÷ 5 = 4. Set up yours the same way."),
    "statistics:arithmetic": Guide(
        why="The method is right; a sum or product in the table slipped, and one wrong fx or "
            "cf changes the answer.",
        concept="Check the table: the last cumulative frequency must equal Σf, and column "
                "totals must agree when added again.",
        question="Add the columns on this line again. Do Σf and Σfx come out the same the "
                 "second time?",
        example="Example: f = 3, 5, 2 gives Σf = 10, and the cumulative frequencies 3, 8, 10 "
                "end at Σf. Check your table the same way."),
    "statistics:conceptual": Guide(
        why="The measure used does not fit the question, for example the mean where the "
            "median is asked for, or the variance where the standard deviation is asked for.",
        concept="Mean, median and mode answer different questions; the standard deviation is "
                "the square root of the variance.",
        question="Which measure does the question ask for? Is that the one this line "
                 "calculates?",
        example="Example: if the variance is 16, the standard deviation is √16 = 4, not 16. "
                "Check which one your question wants."),
    "statistics:incomplete": Guide(
        why="The working stops before the measure asked for, for example at the variance when "
            "the standard deviation is asked for.",
        concept="Finish with the exact quantity asked for, simplified, and interpret it if the "
                "question says so.",
        question="What does the last part of the question ask for? Is it your final line?",
        example="Example: P(two heads in two tosses) = 1/2 × 1/2 = 1/4, stated as one "
                "simplified fraction. Finish yours the same way."),

    # ---- biology (generic) ----
    "biology:conceptual": Guide(
        why="The biological idea used does not fit the situation, for example mixing up "
            "genotype and phenotype, or mitosis and meiosis.",
        concept="Name the process or law involved first, then apply it step by step.",
        question="Which process or law does this question test? Does this line use it "
                 "correctly?",
        example="Example: in a food chain about 10% of the energy passes to the next level, so "
                "10 000 J in plants gives about 1000 J to herbivores. Apply your process step "
                "by step the same way."),
    "biology:arithmetic": Guide(
        why="The biology is right; a calculation slipped, often in a ratio or a percentage.",
        concept="Check a ratio by adding its parts, and a percentage by working backwards.",
        question="Redo the calculation on this line: do the parts of your ratio add up to the "
                 "total?",
        example="Example: 300 tall and 100 short plants make 400 in all, a ratio of "
                "300 : 100 = 3 : 1. Check yours the same way."),

    # ---- economics (generic) ----
    "economics:wrong_formula": Guide(
        why="Economics formulas are easy to swap, for example elasticity uses percentage "
            "changes, not absolute changes, and the multiplier is 1 ÷ (1 − MPC).",
        concept="Write the definition in words first, then as a formula: elasticity = "
                "% change in quantity ÷ % change in price.",
        question="Which formula does this line need? Does it use percentage or absolute "
                 "changes?",
        example="Example: if MPC = 0.75, the multiplier is 1 ÷ (1 − 0.75) = 4. Write yours "
                "from the definition the same way."),
    "economics:conceptual": Guide(
        why="The economic idea used does not fit, for example mixing up GDP and NDP, or "
            "nominal and real values.",
        concept="Name the concept and its definition before calculating, and check what must "
                "be added or removed (depreciation, net factor income, price changes).",
        question="Which concept does the question ask for, and what must be added or removed "
                 "to get it?",
        example="Example: NDP = GDP − depreciation, so a GDP of 500 crore with depreciation of "
                "50 crore gives an NDP of 450 crore. Check which adjustments yours needs."),
    "economics:arithmetic": Guide(
        why="The method is right; a calculation slipped, often in a percentage change.",
        concept="A percentage change divides by the starting value; check it by working "
                "backwards.",
        question="Redo the calculation on this line, then check it the other way round.",
        example="Example: a rise from 80 to 100 is a change of 20, which is 20 ÷ 80 = 25%, not "
                "20%. Always divide by the starting value."),
}

# The error types a subcategory's explanation fits. A sign slip that happens to involve a
# fraction is still a sign slip: "adding tops and bottoms" would not explain it.
_METHOD = frozenset({_T.ALGEBRAIC, _T.CONCEPTUAL, _T.WRONG_FORMULA, _T.OTHER})
SUBCATEGORY_FITS: dict[str, frozenset[ErrorType]] = {
    "fraction": _METHOD | {_T.ARITHMETIC},
    "exponent": _METHOD | {_T.ARITHMETIC},
    "root": _METHOD | {_T.SIGN, _T.INCOMPLETE},
    "missing_case": _METHOD | {_T.SIGN, _T.INCOMPLETE, _T.DROPPED_TERM},
    "inequality": _METHOD | {_T.SIGN},
    "bracket": _METHOD | {_T.SIGN, _T.ARITHMETIC, _T.DROPPED_TERM},
    "identity": _METHOD | {_T.SIGN, _T.DROPPED_TERM},
    "cancellation": _METHOD | {_T.DROPPED_TERM},
    "trigonometry": _METHOD | {_T.ARITHMETIC},
    "differentiation": _METHOD | {_T.SIGN, _T.ARITHMETIC, _T.DROPPED_TERM},
    "integration": _METHOD | {_T.SIGN, _T.ARITHMETIC, _T.DROPPED_TERM, _T.INCOMPLETE},
    "substitution": _METHOD | {_T.DROPPED_TERM, _T.INCOMPLETE},
    "limit": _METHOD | {_T.INCOMPLETE},
    "domain": _METHOD | {_T.INCOMPLETE},
    "rounding": frozenset({_T.ARITHMETIC, _T.INCOMPLETE, _T.OTHER}),
    "units": frozenset({_T.UNITS, _T.ARITHMETIC, _T.CONCEPTUAL, _T.INCOMPLETE, _T.OTHER}),
}

# Kept for callers that read the sentences directly.
MISCONCEPTIONS: dict[str, str] = {
    key.removeprefix("sub:"): g.why for key, g in GUIDES.items() if key.startswith("sub:")}
ERROR_TYPE_MISCONCEPTIONS: dict[ErrorType, str] = {t: GUIDES[f"type:{t.value}"].why
                                                   for t in ErrorType}


def guide_key(error_type: ErrorType, subcategory_name: str | None,
              subject: str | None = None) -> str:
    """The guide that explains this mistake: its subcategory when that fits the error type,
    else the subject's version of the error type, else the error type itself."""
    sub = subcategory_name if subcategory_name in SUBCATEGORY_FITS else None
    fits = sub is not None and error_type in SUBCATEGORY_FITS[sub]
    subject_key = f"{subject}:{error_type.value}"
    if fits and sub != "units":
        return f"sub:{sub}"
    if subject_key in GUIDES:
        return subject_key
    if fits:
        return f"sub:{sub}"
    return f"type:{error_type.value}"


def misconception(error_type: ErrorType, subcategory_name: str | None,
                  subject: str | None = None, language: str = "en") -> str | None:
    key = guide_key(parse_error_type(str(error_type)), subcategory_name, subject)
    return GUIDES[key].why
