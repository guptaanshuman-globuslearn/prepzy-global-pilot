"""LaTeX from a photo reader, rewritten as the plain maths a student types (for the editable review step).

A reader such as Mathpix returns lines like ``3 x+5=20`` or ``\\frac{25}{3}``. Before a check runs, the student
reviews and corrects every line, so the lines are shown the way a student would write them on a keyboard:
``25/3``, ``x^2``, ``sqrt(x)``, ``2 × 3``. Words in a question (prose) are left alone. This never decides
anything: the checker still reads whatever the student confirms.
"""

from __future__ import annotations

import re

_SIMPLE = [
    # what a reader wraps round maths, never maths itself: display delimiters, stack environments, alignment
    (r"\\begin\s*\{[a-z*]+\}(\s*\{[lcr|]*\})?|\\end\s*\{[a-z*]+\}", " "),
    (r"\\\[|\\\]|\\\(|\\\)|(?<!\\)\$\$?", " "), (r"\\\\", " "), (r"(?<!\\)&", " "), (r"\\&", "&"),
    (r"\\leqslant", "≤"), (r"\\geqslant", "≥"), (r"\\neq(?![a-z])", "≠"),
    (r"\\left|\\right|\\displaystyle|\\!|\\,|\\;|\\:|\\quad|\\qquad", " "),
    (r"\\times", "×"), (r"\\cdot", "×"), (r"\\div", "÷"), (r"\\pm", "±"),
    (r"\\leq?(?![a-z])", "≤"), (r"\\geq?(?![a-z])", "≥"), (r"\\neq?(?![a-z])", "≠"),
    (r"\\approx", "≈"), (r"\\pi", "π"), (r"\\theta", "θ"), (r"\\infty", "∞"), (r"\\circ", "°"),
    (r"\\%", "%"), (r"\\\$", "$"), (r"\\{", "{"), (r"\\}", "}"),
    (r"\\(?:text|mathrm|mathbf|operatorname)\s*\{([^{}]*)\}", r"\1"),
    (r"\\(sin|cos|tan|log|ln)(?![a-z])", r"\1"),
]


def _group(s: str, i: int) -> tuple[str, int]:
    """The brace group starting at s[i] == '{' (or a single character), and the index after it."""
    if i >= len(s):
        return "", i
    if s[i] != "{":
        return s[i], i + 1
    depth, j = 0, i
    while j < len(s):
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return s[i + 1:], len(s)


def _wrap(x: str) -> str:
    x = x.strip()
    return x if re.fullmatch(r"[A-Za-z0-9.π]+", x) else f"({x})"


def _structures(s: str) -> str:
    out, i = [], 0
    while i < len(s):
        if s.startswith("\\frac", i) or s.startswith("\\dfrac", i) or s.startswith("\\tfrac", i):
            i += 5 if s.startswith("\\frac", i) else 6
            while i < len(s) and s[i] == " ":
                i += 1
            num, i = _group(s, i)
            while i < len(s) and s[i] == " ":
                i += 1
            den, i = _group(s, i)
            out.append(f"{_wrap(_structures(num))}/{_wrap(_structures(den))}")
        elif s.startswith("\\sqrt", i):
            i += 5
            root = None
            if i < len(s) and s[i] == "[":
                j = s.find("]", i)
                root, i = s[i + 1:j], j + 1
            body, i = _group(s, i)
            body = _structures(body).strip()
            out.append(f"sqrt({body})" if root is None else f"({body})^(1/{root.strip()})")
        elif s[i] in "^_" and i + 1 < len(s) and s[i + 1] == "{":
            mark = s[i]
            body, i = _group(s, i + 1)
            body = _structures(body).strip()
            out.append(mark + (body if re.fullmatch(r"[A-Za-z0-9.]+", body) else f"({body})"))
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def plain_maths(text: str) -> str:
    """One line of reader LaTeX as typed maths. In prose (a question), only the LaTeX inside is rewritten."""
    s = str(text or "")
    prose = len(re.findall(r"\b[A-Za-z]{3,}\b", re.sub(r"\\[A-Za-z]+", " ", s))) >= 3
    for pat, rep in _SIMPLE:
        s = re.sub(pat, rep, s)
    s = _structures(s)
    s = re.sub(r"\\([A-Za-z]+)", r"\1", s)          # any command left: keep its name, never a backslash
    if not prose:
        s = s.replace("{", "(").replace("}", ")")
        s = re.sub(r"(?<=\d)\s+[xX]\s+(?=\d)", " × ", s)          # "5 x 18": a handwritten times sign
        s = re.sub(r"\s*([=<>≤≥≠+×÷])\s*", r" \1 ", s)
        s = re.sub(r"\(\s+", "(", s)
        s = re.sub(r"\s+\)", ")", s)
        s = re.sub(r"(?<=[(\s])- ", "-", s)
        s = re.sub(r"(?<=\d) (?=[A-Za-z(])", "", s)                # "3 x" -> "3x" (a reader's spacing)
        if not re.search(r"[A-Za-z]{2,}", s.replace("sqrt", "")):
            s = re.sub(r"(?<=[A-Za-z]) (?=[A-Za-z(])", "", s)       # "4 a c" -> "4ac"
    return " ".join(s.split())

