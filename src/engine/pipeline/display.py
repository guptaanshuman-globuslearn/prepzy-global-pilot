"""How maths is written for a student (shared by evidence, goal and explanations).

x**2 -> x², 2*x -> 2x, x**2*sin(x) -> x²×sin(x), (x + 1)**(-2) -> 1/(x + 1)², sqrt -> √,
minus signs as −. Decimals stay as the student wrote them.
"""

from __future__ import annotations

import re

import sympy as sp

_SUPERSCRIPT = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def readable(value: sp.Basic) -> sp.Basic | str:
    """A familiar form: expanded polynomials, one fraction for a rational expression."""
    if not isinstance(value, sp.Expr) or value.is_number or not value.free_symbols:
        return value
    try:
        top, bottom = sp.fraction(sp.together(value))
        if bottom != 1:
            top_text = show(sp.expand(top))
            bottom_text = show(bottom)
            def wrap(t: str) -> str:
                bracketed = re.fullmatch(r"\([^()]*\)[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]*", t) is not None
                return f"({t})" if any(c in t for c in "+−") and not bracketed else t

            return f"{wrap(top_text)}/{wrap(bottom_text)}"
        return sp.expand(value)
    except Exception:  # noqa: BLE001
        return value


def show(value: object) -> str:
    if isinstance(value, sp.Float):
        text = f"{float(value):.4g}"
    else:
        text = value if isinstance(value, str) else sp.sstr(value)
    text = re.sub(r"\*\*(?:\((-?\d+)\)|(\d+))",
                  lambda m: (m.group(1) or m.group(2)).translate(_SUPERSCRIPT), text)
    text = text.replace("**", "^")
    # 3x, 2(x + 1); between letters keep ×: "x×cos(x)" reads better than "xcos(x)"
    text = re.sub(r"(?<=\d)\*(?=[a-zA-Z(√])", "", text)
    text = text.replace("*", "×").replace("sqrt", "√").replace("pi", "π")
    return text.replace("-", "−")


def stand_in_names(texts: list[str]) -> dict[str, str]:
    """Stand-in symbol -> the student's own words, for every worded name in these lines
    ('Q_Z20' -> 'mean'), so nothing internal is shown to a student (1.0.18)."""
    import re as _re

    from engine.pipeline.latex import _name_function_value, _name_leading_label
    from engine.pipeline.notation import name_worded_quantity

    names: dict[str, str] = {}
    for text in texts:
        if not text:
            continue
        for converted in (name_worded_quantity(text.strip()),
                          _name_function_value(_name_leading_label(text.strip()))):
            match = _re.match(r"\s*(Q_[A-Z][A-Z0-9]{1,2})\b", converted)
            if match and match.group(1) not in names:
                label = _re.split(r"(?<![<>=!])=(?!=)", text, maxsplit=1)[0]
                label = _re.sub(r"\\text\s*\{([^{}]*)\}", r"\1", label)
                label = _re.sub(r"\\\(|\\\)|\$|\\[a-zA-Z]+", " ", label)
                label = " ".join(label.split()).strip(" &:")
                if label:
                    names[match.group(1)] = label
    return names


def restore_names(text: str | None, names: dict[str, str]) -> str | None:
    if not text or not names:
        return text
    import re as _re

    return _re.sub(r"\bQ_[A-Z][A-Z0-9]{1,2}\b", lambda m: names.get(m.group(0), "this quantity"),
                   text)
