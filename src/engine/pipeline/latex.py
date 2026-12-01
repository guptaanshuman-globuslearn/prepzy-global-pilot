"""LaTeX (from OCR or a vision model) to the plain maths text the verifier checks.

OCR engines such as Mathpix, and vision models, return LaTeX: \\frac{a}{b}, \\sqrt{x}, x^{2}.
The verifier needs plain text (a/b, sqrt(x), x^2). This converter is deliberately literal: it
keeps the student's working exactly as written, including their mistakes. SymPy's own
parse_latex simplifies while it parses (it can turn a wrong line "2 + 3 = 6" into False), so it
is used only as a guarded fallback.

The output still goes through the verifier's whitelist parser; nothing here is evaluated.
"""

from __future__ import annotations

import re

from engine.pipeline.notation import _LABEL_ONLY, _PROSE_WORDS

_COMMANDS = {
    r"\cdot": "*", r"\times": "*", r"\div": "/", r"\pm": "+-", r"\mp": "-+",
    r"\le": "<=", r"\leq": "<=", r"\ge": ">=", r"\geq": ">=", r"\lt": "<", r"\gt": ">",
    r"\pi": "pi", r"\theta": "theta", r"\alpha": "alpha", r"\beta": "beta",
    r"\lambda": "lambda_", r"\mu": "mu", r"\omega": "omega", r"\rho": "rho",
    r"\sigma": "sigma", r"\Delta": "Delta", r"\infty": "oo",
    r"\sin": "sin", r"\cos": "cos", r"\tan": "tan", r"\cot": "cot", r"\sec": "sec",
    r"\csc": "csc", r"\cosec": "csc", r"\log": "log", r"\ln": "ln", r"\exp": "exp",
    r"\arcsin": "asin", r"\arccos": "acos", r"\arctan": "atan",
}
_FUNCTIONS = {r"\sin", r"\cos", r"\tan", r"\cot", r"\sec", r"\csc", r"\cosec", r"\log",
              r"\ln", r"\exp", r"\arcsin", r"\arccos", r"\arctan"}
# \tan^{-1} x is the inverse function (arctan), not 1/tan x. Read as a power it turned
# "-1/3 tan^{-1} x" into -1/3 cot x (FERMAT integration solutions).
_INVERSE = {"sin": "asin", "cos": "acos", "tan": "atan"}
_SPACING = re.compile(r"\\[,;:! ]|\\quad|\\qquad|~")
_WRAPPERS = re.compile(r"\\(?:left|right|big|Big|bigg|Bigg)(?=[()\[\]|.])")
_WORDS = re.compile(r"\\(?:text|textrm|textit)\s*\{([^{}]*)\}")       # words: dropped
_TEXT = re.compile(r"\\(?:mathrm|operatorname|mathbf|boldsymbol)\s*\{([^{}]*)\}")  # kept
_DELIMITERS = re.compile(r"^\s*(?:\\\(|\\\[|\$\$|\$)\s*|\s*(?:\\\)|\\\]|\$\$|\$)\s*$")
_ENVIRONMENT = re.compile(
    r"\\(?:begin|end)\{(?:aligned|align\*?|gathered|array|cases|eqnarray\*?)\}(?:\{[^}]*\})?")


def _is_unit(words: str) -> bool:
    from engine.pipeline.notation import UNITS

    tokens = re.findall(r"[A-Za-zΩ°]+", words)
    return bool(tokens) and all(token in UNITS for token in tokens)


class LatexError(ValueError):
    pass


def _group(text: str, start: int) -> tuple[str, int]:
    """Content of the {...} group (or a single token) starting at `start`, and the index after."""
    while start < len(text) and text[start] == " ":
        start += 1
    if start >= len(text):
        raise LatexError("missing argument")
    if text[start] != "{":
        if text[start] == "\\":
            match = re.match(r"\\[A-Za-z]+", text[start:])
            if match:
                return match.group(0), start + len(match.group(0))
        return text[start], start + 1
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i + 1
    raise LatexError("unbalanced braces")


def _argument(text: str, i: int) -> tuple[str, int]:
    """A function argument: (…) with nested brackets, a {…} group, or one token."""
    while i < len(text) and text[i] == " ":
        i += 1
    if text[i:i + 1] == "(":
        depth, j = 0, i
        while j < len(text):
            depth += {"(": 1, ")": -1}.get(text[j], 0)
            if depth == 0:
                return text[i + 1:j], j + 1
            j += 1
        raise LatexError("unbalanced brackets")
    if text[i:i + 1] == "{" or text[i:i + 1] == "\\":
        return _group(text, i)
    match = re.match(r"[A-Za-z0-9.]+", text[i:])  # sin x, log 100, sin 2x
    if match:
        return match.group(0), i + len(match.group(0))
    return _group(text, i)


def _convert(text: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(text):
        frac = re.match(r"\\[dt]?frac", text[i:])
        if frac:
            i += len(frac.group(0))
            numerator, i = _group(text, i)
            denominator, i = _group(text, i)
            top, bottom = numerator.replace(" ", ""), denominator.replace(" ", "")
            if top == "dy" and bottom == "dx":
                out.append(" dy/dx ")
            elif (re.fullmatch(r"d\^\{?\d\}?[a-z]", top)
                  and re.fullmatch(r"d[a-z]\^\{?\d\}?", bottom)):
                # \frac{d^2y}{dx^2}: kept as written; notation reads it as a second derivative
                out.append(f" {top}/{bottom} ")
            elif top == "d" and re.fullmatch(r"d[a-z]", bottom):
                body, i = _argument(text, i)
                out.append(f"Derivative(({_convert(body)}), {bottom[1]})")
            elif re.fullmatch(r"d\^\{?\d\}?", top) and re.fullmatch(r"d[a-z]\^\{?\d\}?", bottom):
                body, i = _argument(text, i)
                out.append(f" {top}/{bottom}({_convert(body)}) ")
            else:
                out.append(f"(({_convert(numerator)})/({_convert(denominator)}))")
        elif text.startswith(r"\sqrt", i):
            i += 5
            root = None
            if i < len(text) and text[i] == "[":
                end = text.index("]", i)
                root, i = text[i + 1:end], end + 1
            body, i = _group(text, i)
            out.append(f"(({_convert(body)})^(1/({_convert(root)})))" if root
                       else f"sqrt({_convert(body)})")
        elif text[i] in "^_" and i + 1 < len(text):
            marker = text[i]
            body, i = _group(text, i + 1)
            converted = _convert(body)
            if marker == "^":
                out.append(f"^({converted})" if len(converted) > 1 else f"^{converted}")
            else:  # subscripts become part of a name: a_n, x_1
                out.append(f"_{re.sub(r'[^A-Za-z0-9]', '', converted)}")
        elif text[i] == "\\":
            match = re.match(r"\\[A-Za-z]+", text[i:])
            if not match:
                out.append(" ")
                i += 2
                continue
            command = match.group(0)
            i += len(command)
            if command in _FUNCTIONS:
                power = base = None
                for _ in range(2):  # \sin^{2}x, \log_{10}x, in either order
                    if text[i:i + 1] == "^":
                        power, i = _group(text, i + 1)
                    elif text[i:i + 1] == "_":
                        base, i = _group(text, i + 1)
                argument, i = _argument(text, i)
                name = _COMMANDS[command].strip()
                if power is not None and re.fullmatch(r"\s*-\s*1\s*", power):
                    if name not in _INVERSE:
                        raise LatexError(f"inverse {name} is not supported")
                    name, power = _INVERSE[name], None
                inner = _convert(argument).strip()
                call = f"log({inner}, {_convert(base)})" if base and name == "log" \
                    else f"{name}({inner})"
                out.append(f"({call})^({_convert(power)})" if power else call)
            elif command in _COMMANDS:
                replacement = _COMMANDS[command]
                needs_space = replacement[0].isalpha() and out and out[-1][-1:].isalnum()
                out.append((" " if needs_space else "") + replacement + " ")
            else:
                raise LatexError(f"unsupported command {command}")
        elif text[i] in "{}":
            out.append("(" if text[i] == "{" else ")")
            i += 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


# 45\frac{5}{11} is a mixed number (45 5/11), not 45 × 5/11 (FERMAT img_314). Only a whole
# number directly followed by a proper fraction of whole numbers is treated as one.
_MIXED_NUMBER = re.compile(r"(?<![\w.)])(\d+)\(\((\d+)\)/\((\d+)\)\)")


def _mixed_numbers(text: str) -> str:
    return _MIXED_NUMBER.sub(
        lambda m: f"({m.group(1)}+({m.group(2)})/({m.group(3)}))"
        if int(m.group(2)) < int(m.group(3)) else m.group(0), text)


def latex_to_text(latex: str) -> str:
    """'\\frac{x^{2}-5x+6}{2}=0' -> '((x^2-5x+6)/(2))=0'. Raises LatexError when unsure."""
    text = latex.strip()
    # {{25}} is {25}: doubled braces (common in exported LaTeX) hid mixed numbers such as
    # 1\frac{2}{{25}}, which became 1 × 2/25 (ScratchMath).
    while (collapsed := re.sub(r"\{\{([^{}]*)\}\}", r"{\1}", text)) != text:
        text = collapsed
    text = _DELIMITERS.sub("", text)
    text = _ENVIRONMENT.sub("", text).replace("&", "")
    text = _WORDS.sub(lambda m: f" {m.group(1)} " if _is_unit(m.group(1)) else " ", text)
    text = _TEXT.sub(lambda m: f" {m.group(1)} ", text)
    text = _WRAPPERS.sub("", text)
    text = _SPACING.sub(" ", text)
    text = text.replace(r"\{", "(").replace(r"\}", ")").replace(r"\|", "|")
    # 100\% is 1, not 100: dropping the sign made "1/3 = 1/3 × 100%" false (FERMAT img_210).
    # Bracketed, so "200 \div 40\%" is 200 ÷ (40/100), not (200 ÷ 40)/100 (1.0.14 bug).
    text = re.sub(r"(\d+(?:\.\d+)?)\s*\\%", r" (\1/100) ", text)
    if "\\%" in text:
        raise LatexError("a percent sign not directly after a number")
    if not text.strip():
        raise LatexError("empty")
    converted = _mixed_numbers(_convert(text))
    converted = re.sub(r"\s+", " ", converted).strip()
    converted = re.sub(r"\^\(([A-Za-z0-9])\)", r"^\1", converted)
    return converted


def split_latex_lines(latex: str) -> list[str]:
    """A block of OCR output (aligned environments, \\\\ line breaks, newlines) to lines."""
    body = _ENVIRONMENT.sub("", latex)
    parts = re.split(r"\\\\|\n", body)
    return [p.strip().strip("$").strip() for p in parts if p.strip().strip("$").strip()]


_CONNECTIVES = re.compile(
    r"^\s*(?:therefore|hence|thus|so|since|because|now|then|given|let|we\s+get|or|and|"
    r"i\.?e\.?|∴|∵)\b[\s,:]*|[\s,.]*\b(?:hence\s+proved|proved|ans(?:wer)?|q\.?e\.?d\.?)"
    r"\s*[.!]*\s*$", re.IGNORECASE)
_MATH_WORDS = {"sin", "cos", "tan", "cot", "sec", "csc", "cosec", "log", "ln", "exp", "sqrt",
               "pi", "theta", "alpha", "beta", "lambda", "mu", "omega", "rho", "sigma", "Delta",
               "Derivative", "Integral", "dy", "dx", "or", "and"}


def strip_connectives(text: str) -> str:
    """'Therefore x = 2' -> 'x = 2'; 'Hence proved' -> ''."""
    previous = None
    while previous != text:
        previous, text = text, _CONNECTIVES.sub("", text).strip()
    return text


def looks_like_prose(text: str) -> bool:
    """Real words (not maths names) mean a sentence, not an equation."""
    words = [w for w in re.findall(r"[A-Za-z]{3,}", text) if w not in _MATH_WORDS]
    return len(words) >= 1 and not re.search(r"[=<>]", text) or len(words) >= 2


_RELATION_TOKENS = r"(?:=|<|>|\\le(?:q)?|\\ge(?:q)?|\\approx|\\ne(?:q)?)"


def _is_table_row(latex: str) -> bool:
    """'(i) & 4x - 3y & 4' is a table row: its cells are not one expression. Merging them made
    '3y 4' and compared it with the row above (FERMAT tables). An alignment '&' sits next to a
    relation ('x &= 2', '&= 5') and is not a column."""
    for match in re.finditer(r"&", latex):
        before, after = latex[:match.start()].rstrip(), latex[match.end():].lstrip()
        if not (re.match(_RELATION_TOKENS, after) or re.search(_RELATION_TOKENS + r"$", before)):
            return True
    return False


_MEASURE_WORDS = frozenset(("units", "unit", "sq", "square", "cubic", "cu"))


def _is_descriptive(words: str) -> bool:
    tokens = re.findall(r"[A-Za-z]+", words)
    if not tokens or _is_unit(words):
        return False
    return any(t.lower() not in _PROSE_WORDS and t.lower() not in _MEASURE_WORDS for t in tokens)


def _has_descriptive_text(latex: str) -> bool:
    """'M_{12} = \\text{Minor of } a_{12} = 4' or '\\text{S.P. of 6 toffees} = ...': words that
    name a quantity are dropped by the converter, leaving different maths ('M_12 = a_12 = 4').
    Units ('\\text{ cm}', '\\text{ sq units}') and connectives ('\\text{so }') are not
    descriptive. A label opening the line is handled by `_name_leading_label` first."""
    return any(_is_descriptive(words) for words in _WORDS.findall(latex))


_LEADING_LABEL = re.compile(
    r"^\s*(?:\\\(\s*)?\\(?:text|textrm|textit)\s*\{([^{}]*)\}\s*&?\s*(?==(?!=))")
_LABEL_LETTERS = "JKVWZ"


def _name_leading_label(latex: str) -> str:
    """'\\text{Principal} = \\frac{100 × 4016.25}{45}' names a quantity, then computes it. The
    name becomes a stand-in (Q_JK, a subscripted name the parser accepts), so the line keeps
    its maths: it is not compared with the line before (a new quantity), but the next '= ...'
    line is compared with it. Different
    names get different symbols, so 'Increase = 1000' then 'Population = 21000' are not
    compared with each other. Dropping the whole line (or keeping only '= ...', which read as a
    continuation of the line before) lost or misjudged these lines."""
    match = _LEADING_LABEL.match(latex)
    if not match or not _is_descriptive(match.group(1)):
        return latex
    code = sum(ord(ch) * (i + 1) for i, ch in enumerate(match.group(1).strip().lower()))
    name = "Q_" + _LABEL_LETTERS[code % 5] + _LABEL_LETTERS[(code // 5) % 5]
    return f"{name} " + latex[match.end():].lstrip("& ")


_FUNCTION_VALUE = re.compile(r"^\s*([a-zA-Z])\s*\(\s*(-?[\d.]+(?:/\d+)?)\s*\)\s*(?==)")


def _name_function_value(latex: str) -> str:
    """'p(2) = 2^2 + 2 × 2 = 8': the value of p at 2, a quantity of its own (1.0.18; the parser
    refused "p(2)"). Only when the rest is numbers, so 'f(x) = …' definitions are unchanged."""
    match = _FUNCTION_VALUE.match(latex)
    if not match or re.search(r"[a-zA-Z]", re.sub(r"\\[a-zA-Z]+", "", latex[match.end():])):
        return latex
    label = f"{match.group(1)}({match.group(2)})"
    code = sum(ord(ch) * (i + 3) for i, ch in enumerate(label))
    name = "Q_" + _LABEL_LETTERS[code % 5] + _LABEL_LETTERS[(code // 7) % 5]
    return f"{name} " + latex[match.end():]


_LEAD = re.compile(
    r"^\s*(?:\\item\b|\\(?:Rightarrow|Longrightarrow|implies|therefore|because|Leftrightarrow|iff)\b|"
    r"\\\(\s*\\(?:therefore|because|Rightarrow|implies)\s*\\\)|"
    r"(?:Rightarrow|Longrightarrow|implies|therefore)\b|[⇒∴∵→]|=>)[\s,:]*")
_TAG = re.compile(r"\\tag\s*\{[^{}]*\}|\\q?quad\s*(?:\\[cl]dots|\.\.\.|…)?\s*\(\s*\d+\s*\)\s*$|"
                  r"\\[cl]dots\s*\(\s*\d+\s*\)\s*$")
_LOG_POWER = re.compile(r"\\(log|ln)\s*(\((?:[^()]|\([^()]*\))*\))\s*\^\s*\{([^{}]*)\}")
def _log_of_power(match: re.Match[str]) -> str:
    return (f"\\{match.group(1)} {{\\left({match.group(2)}^{{{match.group(3)}}}"
            f"\\right)}}")


_INLINE = re.compile(r"\\\((.+?)\\\)|\$(.+?)\$")


def _plus_minus(text: str) -> str | None:
    """'x = +- 5' -> 'x = 5 or x = -(5)'. Anything else with ± is left undecided."""
    match = re.fullmatch(r"\s*([^=]+?)\s*=\s*(?:\+-|±)\s*([^=±]+?)\s*", text)
    if not match or "+-" in match.group(2):
        return None
    left, right = match.group(1), match.group(2)
    return f"{left} = {right} or {left} = -({right})"


_MONEY = re.compile(r"₹|\\text\s*\{\s*Rs\.?\s*\}|\bRs\.?(?=\s*[\d(\\])"
                    r"|\\text\s*\{\s*Rs\.?\s*(?=\d)")
_UNIT_WORDS = (r"(?:m/sec|m/s|km/hr|km/h|cm|mm|km|m|kg|g|L|ml|mL|sec|s|min|hr|h|hours?|"
               r"minutes?|seconds?|metres?|meters?|rupees?|units?)")
_PROBABILITY = re.compile(r"^\s*(P\s*\((?:[^()=]|\([^()]*\))*\))\s*(?==)")


def _join_inline_chain(text: str) -> str | None:
    segments = [a or b for a, b in _INLINE.findall(text)]
    if len(segments) < 2:
        return None
    outside = [part.strip(" .,") for part in _INLINE.split(text)[::3]]
    # every gap between pieces is "=" with optional units; the start may be a label "Speed ="
    gaps = outside[1:-1]
    # Each gap is "=" (with an optional unit), and the first piece follows "=": in "read in
    # \\( 2\\frac{1}{5} \\) hours = \\( … \\)" the first piece is part of the sentence (1.0.19)
    if not all(re.fullmatch(rf"(?:{_UNIT_WORDS}\s*)?=", g or "") for g in gaps):
        return None
    if outside[0] and not outside[0].rstrip().endswith("="):
        # Keep the maths after the sentence's "=": "… in 2⅕ hours = 2⅕ × ⅓" -> "2⅕ × ⅓"
        after = [seg.strip() for seg, gap in zip(segments[1:], gaps, strict=False)
                 if gap.endswith("=")]
        return after[-1] if len(after) == 1 and len(segments) == 2 else None
    if outside[-1] and not re.fullmatch(_UNIT_WORDS, outside[-1]):
        return None
    pieces = [seg.strip().lstrip("=").strip() for seg in segments]
    pieces = [piece for piece in pieces if piece]
    return " = ".join(pieces)


def _name_probability(text: str) -> str:
    match = _PROBABILITY.match(text)
    if not match:
        return text
    key = re.sub(r"\s+", "", match.group(1))
    code = sum(ord(ch) * (i + 5) for i, ch in enumerate(key))
    return f"Q_{_LABEL_LETTERS[code % 5]}{(code // 5) % 100:02d} " + text[match.end():]


_STATEMENT_SPLIT = re.compile(
    r"\\q?quad|\\(?:implies|Rightarrow|Longrightarrow|iff|Leftrightarrow)\b|"
    r"\\text\s*\{\s*(?:or|and|i\.e\.,?|so|gives|hence|then|which gives)\s*\}|"
    r"(?<=[\d)}])\s*,\s*(?=\\?[A-Za-z(]?[A-Za-z_0-9{}^]*\s*=)")


def latex_statements(latex: str) -> list[str]:
    """Several statements on one written line ("x = … = 8, \\quad y = … = 3", "A \\implies B"),
    each converted on its own; lines that are one statement give []. Used to check each
    statement's own arithmetic, without guessing how the statements relate (1.0.19)."""
    pieces = [p.strip(" ,;") for p in _STATEMENT_SPLIT.split(tidy_line(latex))]
    pieces = [p for p in pieces if p and "=" in p]
    if len(pieces) < 2:
        return []
    converted = [latex_to_checkable(p) for p in pieces]
    return [c for c in converted if c]


def tidy_line(latex: str) -> str:
    """Remove what surrounds the maths on a written line (1.0.18; FERMAT's largest miss cause):
    leading "⇒", "∴", "\\item" (with or without the backslash), equation tags ("\\tag{1}",
    "\\quad \\cdots (1)") and a closing full stop. Maths inside a sentence is taken out when the
    line has one maths segment ("Total runs = \\( 36 + 35 = 71 \\)." -> "36 + 35 = 71")."""
    text = latex.strip()
    previous = None
    while previous != text:
        previous = text
        text = _LEAD.sub("", text).strip()
        text = strip_connectives(text) if text else text
    text = _TAG.sub("", text).strip()
    # Vectors in î, ĵ, k̂ form: each unit vector is its own symbol, so sums and scalar multiples
    # are checked; dot and cross products are not ordinary multiplication: refused (1.0.20)
    if re.search(r"\\(?:hat|vec)\b", text):
        if re.search(r"\\(?:cdot|times)\b", text) or "×" in text:
            return ""
        text = re.sub(r"\\hat\s*\{?\s*([ijk])\s*\}?", r" \1_h ", text)
        text = re.sub(r"\\vec\s*\{\s*([a-z])\s*\}|\\vec\s+([a-z])",
                      lambda m: f" {(m.group(1) or m.group(2))}_v ", text)
    # Money: "₹ 27", "\\text{Rs.} 4400" (1.0.19; the typed path already did this)
    text = _MONEY.sub(" ", text)
    # "Speed = \\( 45 × 5/18 \\) m/sec = \\( 12.5 \\) m/sec": maths split into pieces joined only
    # by "=" and units; the pieces are one chain
    joined = _join_inline_chain(text)
    if joined is not None:
        text = joined
    # "P(E_2|A) = …", "P(A ∩ B) = …": a probability names a value (the "|" broke the parser)
    text = _name_probability(text)
    # "\\log (\\sin x)^{\\sin x}" is the log of the power, by convention: read as
    # (log sin x)^(sin x) it made a correct "take logs" step look wrong (1.0.18, FERMAT)
    text = _LOG_POWER.sub(_log_of_power, text)
    segments = [a or b for a, b in _INLINE.findall(text)]
    if segments:
        outside = _INLINE.sub(" ", text)
        outside_words = re.findall(r"[A-Za-z]{2,}", re.sub(r"\\[A-Za-z]+", " ", outside))
        maths = [seg for seg in segments if not re.fullmatch(r"\s*\\[A-Za-z]+\s*", seg)]
        if len(maths) == 1 and outside_words:
            text = maths[0].strip()
            # "Length \\( = 480 \\) m": a label and a value, not a calculation
            if text.startswith("="):
                return ""
        elif len(maths) == 1 and not outside_words:
            text = _INLINE.sub(lambda m: f" {(m.group(1) or m.group(2)).strip()} ", text).strip()
    # A closing full stop or comma (a number never ends with one)
    text = re.sub(r"\s*(?:\\\)|\$)?\s*[.,;]\s*(?:\\\)|\$)?\s*$", "", text).strip()
    return text


def latex_to_checkable(latex: str) -> str | None:
    """Plain text the verifier can parse, or None if this line cannot be converted safely."""
    latex = tidy_line(latex)
    if not latex:
        return None
    # Prose and joined equations are not one checkable line (FERMAT img_571, img_201):
    # "is" alone became i·s; "n - 10 = 0 \quad \text{or} \quad n + 3 = 0" lost its "or" and
    # became one chain. Both are left undecided rather than checked as something else.
    plain = re.sub(r"\\[a-zA-Z]+|[{}$\\]", " ", latex)
    words = re.findall(r"[A-Za-z]+", plain)
    if words and all(w.lower() in _PROSE_WORDS for w in words) and not re.search(r"[\d=]", plain):
        return None
    # "(ii)" alone is a heading. The LaTeX path turned it into i**2 before the label rule in
    # notation.normalise could see it (1.0.12 fixed only typed input).
    if _LABEL_ONLY.match(re.sub(r"^\s*(?:\\\(|\$)|(?:\\\)|\$)\s*$", "", latex)):
        return None
    latex = _name_function_value(_name_leading_label(latex))
    # Only when two equations share the line: "\text{so } x = 2" is one equation and still reads.
    # A \quad used as indentation ("\quad = 900 + 270 = 1170") separates nothing: only a
    # separator with an equation on both sides makes two statements.
    if latex.count("=") >= 2 and (re.search(
            r"\\(?:text|mathrm|textrm)\s*\{\s*(?:or|and|so|hence|therefore|i\.e\.)\s*\}", latex)
            or sum("=" in part for part in re.split(r"\\q?quad", latex)) >= 2):
        return None
    if _is_table_row(latex) or _has_descriptive_text(latex):
        return None
    from engine.pipeline.verifier import UnsafeExpressionError, parse_line

    plain = strip_connectives(_WORDS.sub(lambda m: f" {m.group(1)} ", latex)
                              .replace("\\(", "").replace("\\)", ""))
    if not plain or looks_like_prose(re.sub(r"\\[A-Za-z]+", "", plain)):
        return None
    latex = strip_connectives(latex)
    bare = re.sub(r"\\[A-Za-z]+", " ", re.sub(r"\\(?:text|textrm|mathrm)\s*\{[^{}]*\}", " ", latex))
    if any(w not in _MATH_WORDS and w.lower() not in _MATH_WORDS
           for w in re.findall(r"[A-Za-z]{5,}", bare)):
        return None
    try:
        candidate = latex_to_text(latex)
        if "+-" in candidate or "±" in candidate or "-+" in candidate:
            # "cos x = ± 4/5" is two cases; read as one value it lost the ± (1.0.18)
            cases = _plus_minus(candidate)
            if cases is None:
                return None
            candidate = cases
        parse_line(candidate)
        return candidate
    except (LatexError, UnsafeExpressionError, ValueError, IndexError):
        pass
    try:  # guarded fallback: SymPy's own LaTeX parser
        import sympy as sp
        from sympy.parsing.latex import parse_latex

        from engine.pipeline.verifier import _guard_magnitude

        # SymPy's LaTeX parser can evaluate too: refuse enormous powers and factorials first.
        _guard_magnitude(latex.replace("{", "(").replace("}", ")"))
        if re.search(r"\d{4,}\s*!", latex):
            return None
        relation = re.search(r"(<=|>=|=|<|>|\\le|\\ge)", latex)
        parsed = parse_latex(_DELIMITERS.sub("", latex), backend="lark")
        if isinstance(parsed, sp.logic.boolalg.BooleanAtom):
            return None  # SymPy evaluated a relation to True/False: the student's line is lost
        if relation and not isinstance(parsed, sp.core.relational.Relational):
            return None
        if isinstance(parsed, sp.core.relational.Relational):
            text = f"{parsed.lhs} {parsed.rel_op} {parsed.rhs}".replace("==", "=")
        else:
            text = str(parsed)
        parse_line(text)
        return text
    except Exception:  # noqa: BLE001 - any failure means "not machine-checkable"
        return None


# 1.0.27 (FERMAT's largest miss cause): a line the converter refuses as a whole because of a
# word ("= 2474 \text{ which is a perfect cube.}", "\text{Time} = (\frac{9}{54} × 60) \text{ min}
# = 01 \text{ min}") still states number = number claims. Each "=" part is converted on its own;
# a part is used only when every word in it is a unit, or a remark after its value that starts
# like a sentence ("which", "that", ...). Any other word, and the part is not used, so a word
# that changes the value ("5 \text{ thousand}") never becomes a wrong claim.
_CLAIM_BREAK = re.compile(
    r"\\q?quad\b|\\(?:implies|Rightarrow|Longrightarrow|iff|Leftrightarrow|approx|simeq|sim|"
    r"neq?|therefore|because)\b|[≈≠⇒∴]|,\s+(?=\\text|[A-Za-z]|\\q?quad)")
_REMARK_STARTS = {"which", "that", "is", "are", "as", "so", "hence", "therefore", "where",
                  "since", "because", "and", "i.e.", "ie", "when", "for", "approximately",
                  "approx", "nearly", "ans", "answer", "required"}
_TEXT_GROUP = re.compile(r"\\(?:text|textrm|textit|mbox)\s*\{([^{}]*)\}")
_MONEY_VALUE = re.compile(r"\\text\s*\{\s*Rs\.?\s*([\d,]*\d(?:\.\d+)?)\.?\s*\}")


def _claim_part(part: str) -> str | None:
    part = re.sub(r"\s*[.,;:]\s*$", "", part.strip()).strip()
    if not part or not re.search(r"\d", part):
        return None
    groups = list(_TEXT_GROUP.finditer(part))
    for index, group in enumerate(groups):
        words = group.group(1).strip()
        if not words or _is_unit(words.rstrip(".")):
            continue
        first = re.split(r"[\s,]+", words.lower())[0]
        last = index == len(groups) - 1
        if last and first in _REMARK_STARTS and not part[group.end():].strip(" .,;"):
            part = part[:group.start()].strip()
            continue
        return None
    if re.search(r"\\(?:mathbb|in|cup|cap|subset|vec|hat|overline|begin|lim|int|sum|"
                 r"textsuperscript)\b", part):
        return None
    try:
        text = latex_to_text(part)
    except (LatexError, ValueError, IndexError):
        return None
    text = re.sub(r"\s*[.,;:]\s*$", "", text).strip()
    return text or None


def number_claims(latex: str) -> list[str]:
    """'a = b' for each pair of neighbouring '=' parts of a written line that could both be
    read, in the line's own order, for the arithmetic audit (which checks only parts that are
    numbers). Statements joined by \\quad, ⇒, ≈, <, ... are never chained together."""
    text = latex.strip()
    text = _MONEY_VALUE.sub(lambda m: " " + m.group(1).replace(",", "") + " ", text)
    text = _MONEY.sub(" ", text)
    inline = [a or b for a, b in _INLINE.findall(text)]
    # Maths set inside a sentence: only the maths. Otherwise a statement with a plain word
    # outside \text ("Odd days in 300 years = (5 × 3) = 1") is not arithmetic as written.
    pieces = inline or [text]
    claims = []
    for statement in (s for piece in pieces for s in _CLAIM_BREAK.split(_WRAPPERS.sub("", piece))):
        statement = _LEAD.sub("", statement.strip()).strip()
        if (statement.count("=") < 1 or statement.count("{") != statement.count("}")
                or re.search(r"[<>≤≥]|\\(?:le|ge|leq|geq|lt|gt)\b", statement)):
            continue                     # an inequality, or a stray < > (e.g. a root index)
        outside = re.sub(r"\\[A-Za-z]+", " ", _TEXT_GROUP.sub(" ", statement))
        if any(w not in _MATH_WORDS and w.lower() not in _MATH_WORDS
               for w in re.findall(r"[A-Za-z]{3,}", outside)):
            continue
        parts = [_claim_part(p) for p in statement.split("=")]
        for left, right in zip(parts, parts[1:], strict=False):
            if left and right and "=" not in left + right:
                claims.append(f"{left} = {right}")
    return claims
