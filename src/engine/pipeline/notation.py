"""Turns the way students write maths into something the verifier can parse.

Students (and the photo reader) write −, ×, ÷, x², √x, π, ±, "x = 2 or 3", "dy/dx" and units such
as "12 N" or "3 m/s²". This module normalises notation, separates units from values, and pulls
the equation or expression out of a question's wording.
"""

from __future__ import annotations

import hashlib
import re

_SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
_GREEK_LETTERS = {"π": " pi ", "θ": " theta ", "α": " alpha ", "β": " beta ", "λ": " lambda_ ",
                  "μ": " mu ", "ω": " omega ", "Δ": " Delta ", "ρ": " rho ", "σ": " sigma "}

# Units that may follow a numeric value. Only stripped after a number, never on their own,
# so "a = F/m" (m for mass) is untouched while "a = 3 m/s^2" loses its unit.
UNITS = {
    "m", "cm", "mm", "km", "nm", "s", "ms", "min", "h", "hr", "kg", "g", "mg", "N", "J", "kJ", "W",
    "kW", "V", "A", "mA", "C", "K", "Pa", "kPa", "atm", "Hz", "mol", "L", "mL", "ohm", "Ω", "T",
    "eV", "rad", "degC", "°C", "°", "cal", "kcal", "M", "dm",
}
_UNIT_TOKEN = re.compile(r"[A-Za-zΩ°]+")
_VALUE_THEN_UNITS = re.compile(
    r"(-?\d+(?:\.\d+)?(?:\s*\*?\s*10\s*\^\s*-?\d+)?)"   # a number, optionally x 10^n
    r"\s+([A-Za-zΩ°][A-Za-zΩ°0-9/\^\-\s.*]*)$")             # followed by unit-like text
_DECIMAL = re.compile(r"\d+\.(\d+)")
_FUNCTION_WORDS = {"sin", "cos", "tan", "cot", "sec", "csc", "log", "ln", "exp", "sqrt", "pi",
                   "theta", "alpha", "beta", "Abs", "abs", "Derivative", "Integral", "y", "x"}


# The order of a derivative as students write it after d or dx: ^2, ^{2}, ^(2), or a bare 2
# ("d2y/dx2"). Superscripts (d²y/dx²) are already ^2 by the time this runs.
_ORDER = r"(\s*\^\s*(?:\{\s*\d\s*\}|\(\s*\d\s*\)|\d)|\d)?"
_ORDER_NC = _ORDER.replace("(\\s*\\^", "(?:\\s*\\^", 1)
_D_OPERATOR = re.compile(r"\bd" + _ORDER + r"\s*/\s*d\s*([a-z])" + _ORDER + r"\s*")
# dy/dx, d^2y/dx^2, d2y/dx2, 3dy/dx (a coefficient may touch the d), ds/dt ...
_D_FRACTION = re.compile(r"(?<![A-Za-z_])d" + _ORDER + r"\s*([a-z])\s*/\s*d\s*([a-z])" + _ORDER
                         + r"(?![A-Za-z0-9_])")
# "(d^2y)/(dx^2)" (also what the LaTeX reader makes of \frac{d^2y}{dx^2}) -> d^2y/dx^2
_BRACKETED_FRACTION = re.compile(
    r"(?<![A-Za-z_])\(\s*(d" + _ORDER_NC + r"\s*[a-z])\s*\)\s*/\s*\(\s*(d\s*[a-z]" + _ORDER_NC
    + r")\s*\)")
_MAX_ORDER = 4


def _order(written: str | None) -> int:
    digit = re.search(r"\d", written or "")
    return int(digit.group(0)) if digit else 1


def _derivative_fractions(t: str) -> tuple[str, bool]:
    """'dy/dx' -> 'Derivative(y(x), x)', 'd²y/dx²', 'd^2y/dx^2', 'd2y/dx2' ->
    'Derivative(y(x), x, 2)'. Returns the text and whether y became a function of x.

    Before 1.0.29 only dy/dx was recognised: d^2y/dx^2 was read as the product d·x²·y and
    "3dy/dx" as 3·x·y, so correct calculus working was checked as algebra the student never
    wrote. A derivative form must become a Derivative or be left undecided, never a product:
    orders that disagree (d²y/dx), an order above 4, and other letter pairs (ds/dt, for which
    there is no y(x) rewrite here) are made unparseable ("?"), so the line goes to the judge."""
    t = _BRACKETED_FRACTION.sub(r"\1/\2", t)
    of_y = False

    def replace(match: re.Match[str]) -> str:
        nonlocal of_y
        top, bottom = _order(match.group(1)), _order(match.group(4))
        dependent, variable = match.group(2), match.group(3)
        if top != bottom or not 1 <= top <= _MAX_ORDER or (dependent, variable) != ("y", "x"):
            return f" ?d{dependent}/d{variable}? "
        of_y = True
        return "Derivative(y(x), x)" if top == 1 else f"Derivative(y(x), x, {top})"

    return _D_FRACTION.sub(replace, t), of_y


def _derivative_operators(t: str) -> str:
    """'d/dx (x^3 sin x)' and 'd/dx[...]' -> 'Derivative((x^3 sin x), x)'; 'd²/dx²(...)' ->
    'Derivative((...), x, 2)'.

    Without this, the parser reads d/dx as d ÷ d × x: the line silently becomes the expression
    times x and gets checked as something the student never wrote. An operator whose argument
    is not bracketed, or whose orders disagree (d²/dx), is made unparseable instead ("?" is
    rejected by the safe parser), so the line is left to the judge rather than misread."""
    out, position = [], 0
    for match in _D_OPERATOR.finditer(t):
        out.append(t[position:match.start()])
        start = match.end()
        top, bottom = _order(match.group(1)), _order(match.group(3))
        if top != bottom or not 1 <= top <= _MAX_ORDER:
            out.append(" ?d/d" + match.group(2) + "? ")
            position = match.end()
            continue
        opener = t[start:start + 1]
        closer = {"(": ")", "[": "]", "{": "}"}.get(opener)
        end, depth = None, 0
        if closer:
            for i in range(start, len(t)):
                if t[i] == opener:
                    depth += 1
                elif t[i] == closer:
                    depth -= 1
                    if depth == 0:
                        end = i
                        break
        if end is None:
            out.append(" ?d/d" + match.group(2) + "? ")
            position = match.end()
            continue
        order = "" if top == 1 else f", {top}"
        out.append(f"Derivative(({t[start + 1:end]}), {match.group(2)}{order})")
        position = end + 1
    out.append(t[position:])
    return "".join(out)


# "(i) 4x - 3y = 4", "(b) x = 2", "ii) ...", "Q3. ..." : question-part labels, not maths.
# Read as maths, "(ii)" became i·i = -1 (the imaginary unit), a false alarm (FERMAT img_558).
# "(x)" is never a label: x is the commonest variable. Roman numerals stop at viii (no lone x),
# and nothing is stripped when an operator or "=" follows ("(v) = u + at" keeps its v).
_PART_LABEL = re.compile(
    r"^\s*(?:\((?:i{1,3}|iv|vi{0,3}|ix|[a-h])\)|(?:i{1,3}|iv|vi{0,3}|ix|[a-h])\)|"
    r"Q\.?\s*\d+[.:)]?)\s+(?![=+\-*/^<>])",
    re.IGNORECASE)
# f(2), g(-1), (f + g)(0), f(x + 1): function application, not multiplication. Read as a
# product, "(f + g)(0) = 1" became "0 = 1". Made unparseable ("?"), so left to the judge.
_FUNCTION_OF_VALUE = re.compile(r"(?<![A-Za-z])[fg]\s*\(\s*(?![a-zA-Z]\s*\))[^()]*\)|"
                                r"\(\s*[fg](?:\s*[-+*/]\s*[fg])+\s*\)\s*\(")


# A line of only connecting words ("is", "or", "so", "hence") is prose. Read as maths, "is"
# became i·s and was compared with the line before (FERMAT img_571).
_PROSE_WORDS = frozenset((
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "get", "gives", "hence", "if",
    "implies", "in", "is", "it", "let", "means", "now", "of", "on", "or", "so", "that", "the",
    "then", "therefore", "thus", "to", "we", "where", "which", "with"))


# A line that is only a part label ("(ii)", "b)", "Q3.") is a heading. Read as maths, "(ii)"
# alone was still i·i = -1: the 1.0.12 label rule needed text after the label.
_LABEL_ONLY = re.compile(
    r"^\s*(?:\((?:i{1,3}|iv|vi{0,3}|ix|[a-h])\)|(?:i{1,3}|iv|vi{0,3}|ix|[a-h])\)|"
    r"Q\.?\s*\d+[.:)]?|\(\d{1,2}\)|[\u2460-\u2473])\s*$", re.IGNORECASE)
# "(1) 9 h 30 min + ...", "(2)63 ÷ 7 = 9", "①": numbered parts. Read as maths, "(2)63 ÷ 7"
# was 2 × 63 ÷ 7 (ScratchMath). A number in brackets followed by an operator is maths
# ("(3)^2 = 9"); followed directly by a bracket or letter ("(2)(x + 1)") it could be either.
_NUMBERED_PART = re.compile(r"^\s*(?:\((\d{1,2})\)|[\u2460-\u2473])(\s*)")
# Two numbers side by side, or a lone letter opening a line or bracket then a number. Not
# "2 x 3" (x as a times sign on a phone keyboard): there the letter follows a number.
_SIDE_BY_SIDE = re.compile(r"(?<![\w.^/])\d+(?:\.\d+)?\s+\d|(?:^|[(=,])\s*[A-Za-z]\s+\d")
_MIXED_NUMBER_TEXT = re.compile(r"(?<![A-Za-z0-9_.])\d+\s+\d+\s*/\s*\d+")


def without_line_label(text: str) -> str:
    """A written line without its part label ("(ii) ", "Q3. ", "(2)"), "? ..." when the line is
    only a heading or the label cannot be told from maths ("(2)(x + 1)"). Callers that split a
    line at "=" must call this on the whole line first: the label belongs to the line."""
    if _LABEL_ONLY.match(text):
        return "? " + text.strip()
    t = _PART_LABEL.sub("", text.strip(), count=1)
    numbered = _NUMBERED_PART.match(t)
    if numbered:
        rest = t[numbered.end():]
        if rest[:1].isdigit() or (numbered.group(2) and rest[:1] and rest[:1] not in "=+-*/^×÷<>"):
            t = rest                                   # a label: "(2)63 ÷ 7", "(1) (a + b)"
        elif rest[:1] == "(" or rest[:1].isalpha():
            return "? " + t                            # "(2)(x + 1)": label or product?
    return t


_WIDE_SIGNS = str.maketrans({"﹣": "-", "－": "-", "﹢": "+", "＋": "+", "﹦": "=", "＝": "=",
                             "（": "(", "）": ")", "﹙": "(", "﹚": ")",
                             # full-width digits and letters (not general NFKC: it turns x² into x2)
                             **{chr(0xFF10 + i): str(i) for i in range(10)},
                             **{chr(0xFF21 + i): chr(0x41 + i) for i in range(26)},
                             **{chr(0xFF41 + i): chr(0x61 + i) for i in range(26)}})


_MATHS_NAMES = {"sin", "cos", "tan", "cot", "sec", "csc", "cosec", "log", "ln", "exp", "sqrt",
                "pi", "alpha", "beta", "gamma", "delta", "theta", "lambda", "mu", "sigma",
                "omega", "phi", "rho", "tau", "Delta", "Integral", "Derivative", "Abs"}
_SHORT_WORDS = {"sum", "age", "net", "avg", "tax", "gst", "emi", "pay", "fee", "sp", "cp",
                "mrp", "si", "ci", "lcm", "hcf", "gcd", "max", "min", "ans"}
_LABEL_CHARS = "JKVWZ"


def _is_worded_name(label: str) -> bool:
    """'beats', 'GDP', 'KE', '% C', 'P(even)', 'change in Y', '5C2': a name for a quantity,
    not maths. 'xy', 'abc', '2*x + 3', 'f(x)' and single letters are maths."""
    label = label.strip()
    if not label or label.startswith("Q_") or label.startswith("?"):
        return False
    if re.fullmatch(r"\d+\s*[CP]\s*\d+", label):
        return True                                    # 5C2, 6P3
    if re.search(r"[,;]", label) or re.search(r"\d", re.sub(r"\([^()]*\)", "", label)):
        return False                                   # a list, a point, R1: not one name
    if "%" in label and re.search(r"[A-Za-z]", label):
        return True                                    # "% C", "% increase"
    call = re.fullmatch(r"[A-Za-z]\s*\(([A-Za-z0-9 ',']+)\)", label)
    if call:
        inner = call.group(1).strip()
        # f(x), y(t) define functions; P(A), P(even), n(CO2), P(A and B) name a value.
        # Only words or capitals inside: "x(x - 2) - 3(x + 2)" is maths, not a name.
        return not re.fullmatch(r"[a-z]", inner)
    outside = re.sub(r"\([^()]*\)", " ", label)
    if re.search(r"[-+*/^=<>−×÷·]", outside) or re.search(r"\d\s*[a-z]\b", outside):
        return False                                   # it has operations or terms: maths
    if re.match(r"\s*(?:solve|find|simplify|evaluate|prove|show|calculate|work out|"
                r"factori[sz]e|expand|differentiate|integrate|if|given|let)\b", label, re.I):
        return False                                   # an instruction, not a name
    for token in re.findall(r"[A-Za-z]+", label):
        if token in _MATHS_NAMES or token.lower() in _MATHS_NAMES:
            continue
        if len(token) >= 4 or token.lower() in _SHORT_WORDS:
            return True                                # beats, gamete, variance, sum
        if 2 <= len(token) <= 4 and token[0].isupper():
            return True                                # GDP, TR, KE, SD, AB, Ed
    # "change in Y", "round yellow": two or more real words (not "(x - 2)(x - 3)", whose
    # letters are single variables; 1.0.18 regression found on HumynMathNotes page 12)
    words = [w for w in re.findall(r"[A-Za-z]{2,}", outside)
             if w not in _MATHS_NAMES and w.lower() not in _MATHS_NAMES]
    return len(words) >= 2 or (len(words) == 1 and len(re.findall(r"[A-Za-z]+", outside)) >= 2
                               and " " in outside.strip())


def name_worded_quantity(text: str) -> str:
    """A worded name before the first '=' becomes one stand-in symbol (1.0.18). 'beats' read as
    b·e·a·t·s, so 'beats = 4220' after 'beats = 72 × 60' was never caught, and 'GDP', 'KE',
    'P(even)' and '% C' broke physics, chemistry, statistics, economics and biology working.
    The same name always gives the same symbol; different names (almost always) differ."""
    match = re.search(r"(?<![<>=!])=(?!=)", text)
    if not match:
        return text
    label = text[:match.start()]
    if not _is_worded_name(label):
        return text
    key = re.sub(r"\s+", "", label.lower())
    code = int.from_bytes(hashlib.md5(key.encode()).digest()[:4], "big")  # noqa: S324
    name = f"Q_{_LABEL_CHARS[code % 5]}{(code // 5) % 100:02d}"
    return f"{name} {text[match.start():]}"


def normalise(text: str, *, line: bool = True) -> str:
    """Unicode and phone-keyboard maths to ASCII SymPy-friendly text.

    `line=False` for a part of a line (one side of "="): part labels and headings only exist
    at the start of a written line, and "(12)" on its own side of "=" is the number 12."""
    t = without_line_label(text) if line else text.strip()
    if t.startswith("? "):
        return t
    if line:
        t = name_worded_quantity(t)
        # "= 1080." ends a sentence: the full stop is not a decimal point (1.0.18; it made
        # every value a decimal, so the roots 2 and 14 no longer matched "x = 2")
        t = re.sub(r"(?<=\d)\.\s*$", "", t)
    # "12 40", "x 2500" (table cells) and "120 1" (a dropped "% of Re."): nobody writes a
    # product as two numbers, or a letter then a number, side by side. Reading them as one
    # product compared made-up values with the line before. Mixed numbers ("3 1/4") and
    # functions ("sin 30") are not affected.
    if _SIDE_BY_SIDE.search(t) and not _MIXED_NUMBER_TEXT.search(t):
        return "? " + t
    # 50% is (50/100), bracketed: "5% ÷ 105%" must not become 5/100/105/100 (1.0.14 wrote
    # "*(1/100)", which a neighbouring ÷ split). "(a + b)%" has no safe reading: undecided.
    if re.search(r"\)\s*%", t):
        return "? " + t
    t = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", t)
    words = re.findall(r"[A-Za-z]+", t)
    if words and all(w.lower() in _PROSE_WORDS for w in words) and not re.search(r"[\d=]", t):
        return "? " + t
    if _FUNCTION_OF_VALUE.search(t):
        return "? " + t
    for symbol, name in _GREEK_LETTERS.items():
        t = t.replace(symbol, name)
    # Full-width and small-form signs a reader may return for Chinese or East Asian text
    t = t.translate(_WIDE_SIGNS)
    # "= 7830 (MB)", "= 75 (crore)": a bracketed unit label after the last number, not a
    # product with a variable called MB (1.0.18). Two or more letters only: (x) stays.
    t = re.sub(r"(?<=\d)\s*\(\s*[A-Za-z]{2,}\s*\)\s*$", "", t)
    t = (t.replace("−", "-").replace("–", "-").replace("—", "-")
         .replace("×", "*").replace("·", "*").replace("÷", "/")
         .replace("≤", "<=").replace("≥", ">=").replace("：", ":"))
    # superscripts: x² -> x^2, 10⁻³ -> 10^-3
    t = re.sub(r"([⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+)", lambda m: "^" + m.group(1).translate(_SUPERSCRIPTS), t)
    # √(x+1) -> sqrt(x+1); √x -> sqrt(x); √25 -> sqrt(25)
    t = re.sub(r"√\s*\(", "sqrt(", t)
    t = re.sub(r"√\s*([A-Za-z0-9.]+)", r"sqrt(\1)", t)
    t = _derivative_operators(t)
    # dy/dx, d²y/dx² (1.0.29: was d·x²·y), d2y/dx2; y is then a function of x throughout
    t, of_y = _derivative_fractions(t)
    if of_y:
        t = re.sub(r"(?<![A-Za-z(?])y(?![A-Za-z(])", "y(x)", t)
    t = t.replace("**", "^")
    # A spaced integer followed by a proper fraction is a mixed number, not implicit
    # multiplication: 3 1/4 -> (3 + 1/4). Keep this deliberately narrow so ordinary
    # multiplication such as 3 x 1/4 is untouched.
    t = re.sub(r"(?<![A-Za-z0-9_.])(\d+)\s*\\frac\s*\{(\d+)\}\s*\{(\d+)\}",
               r"(\1+\2/\3)", t)
    t = re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}",
               r"((\1)/(\2))", t)
    t = re.sub(r"(?<![A-Za-z0-9_.])(\d+)\s+(\d+)\s*/\s*(\d+)(?![A-Za-z0-9_.])",
               r"(\1+\2/\3)", t)
    # Explicit log10 notation is base ten. Bare `log` remains natural log unless the
    # question/subject supplies a base-10 convention (handled in orchestrator context).
    t = re.sub(r"\blog10\s*\(([^()]*)\)", r"log(\1,10)", t, flags=re.I)
    # Counting notation: 5! -> factorial(5); 10C3, ^10C_3, C(10,3) -> binomial; 5P2 -> ff
    t = re.sub(r"\(([^()]+)\)\s*!", r"factorial(\1)", t)
    t = re.sub(r"(\b\d+|\b[a-z])\s*!", r"factorial(\1)", t)
    t = re.sub(r"\^?\s*(\d+|[nr])\s*C\s*_?\s*\{?(\d+|[nr])\}?", r"binomial(\1,\2)", t)
    t = re.sub(r"\^?\s*(\d+|[nr])\s*P\s*_?\s*\{?(\d+|[nr])\}?", r"ff(\1,\2)", t)
    t = re.sub(r"\bC\s*\(\s*(\w+)\s*,\s*(\w+)\s*\)", r"binomial(\1,\2)", t)
    t = re.sub(r"\bP\s*\(\s*(\w+)\s*,\s*(\w+)\s*\)", r"ff(\1,\2)", t)
    # Degrees: 30° -> (30*pi/180)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*(?:°|\^\s*o\b|\bdeg(?:rees?)?\b)", r"(\1*pi/180)", t)
    # |x - 2| -> Abs(x - 2) (innermost first)
    for _ in range(3):
        t = re.sub(r"\|([^|]+)\|", r"Abs(\1)", t)
    t = re.sub(r"(?<![A-Za-z])e\s*\^", "E^", t)  # Euler's number written as e^x
    return re.sub(r"\s+", " ", t).strip()


def split_units(text: str) -> tuple[str, str | None]:
    """'a = 3 m/s^2' -> ('a = 3', 'm/s^2'). Only strips units that directly follow a number
    at the end of the line."""
    match = _VALUE_THEN_UNITS.search(text)
    if not match:
        return text, None
    unit_part = match.group(2).strip()
    tokens = _UNIT_TOKEN.findall(unit_part)
    if not tokens or any(token not in UNITS for token in tokens):
        return text, None
    return text[: match.start(2)].rstrip(), unit_part


def decimals_in(text: str) -> int:
    """Most decimal places written in a line: 0.33 -> 2. Used for rounding tolerance."""
    places = [len(m.group(1)) for m in _DECIMAL.finditer(text)]
    return max(places, default=0)


def question_maths(question: str | None) -> str | None:
    """The equation (or, after simplify/expand/factorise, the expression) in a question.

    'Solve x² − 5x + 6 = 0 by splitting the middle term' -> 'x^2 - 5x + 6 = 0'.
    Returns None when nothing reliable can be extracted; the check then skips this step.
    """
    if not question:
        return None
    text = normalise(question)
    if "Derivative" in text or "Integral" in text:
        return None  # calculus questions are left to the judge
    tokens = re.findall(r"[A-Za-z_]+|\d+(?:\.\d+)?|<=|>=|[=+\-*/^().<>]|\S", text)

    def mathy(token: str) -> bool:
        if re.fullmatch(r"\d+(?:\.\d+)?|<=|>=|[=+\-*/^().<>]", token):
            return True
        return token.isalpha() and (len(token) == 1 or token in _FUNCTION_WORDS)

    runs: list[list[str]] = []
    current: list[str] = []
    for token in tokens:
        if mathy(token):
            current.append(token)
        else:
            if current:
                runs.append(current)
            current = []
    if current:
        runs.append(current)

    def render(run: list[str]) -> str:
        out = ""
        for piece in run:
            joins = (out[-1].isalnum() or out[-1] == ")") if out else False
            if joins and (piece[0].isalnum() or piece == "("):
                out += " "
            out += piece
        return out.strip()

    with_relation = [r for r in runs if any(t in ("=", "<", ">", "<=", ">=") for t in r)]
    if with_relation:
        best = max(with_relation, key=len)
        if best[0] in "=<>" or best[-1] in "=<>+-*/^":
            return None
        return render(best).rstrip(".")
    if re.match(r"\s*(simplify|expand|factori[sz]e|evaluate)\b", question, re.IGNORECASE):
        candidates = [r for r in runs if len(r) >= 3]
        return render(max(candidates, key=len)).rstrip(".") if candidates else None
    return None
