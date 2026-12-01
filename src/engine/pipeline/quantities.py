"""Measured quantities: unit conversions and mixed units ("12 kg = 12000 g", "9 h 20 min").

Before 1.0.15 units were stripped and the bare numbers compared, so every correct conversion
was a false alarm ("12 kg = 12, not 12000 g"), as was any mixed time ("9 h 20 min - 35 min =
8 h 45 min"). On ScratchMath's correct solutions this was about half of all false alarms; the
same lines are everyday CBSE Class 6-8 measurement work.

`align_units` rewrites the quantities in one or more texts into a common unit, so the existing
checks compare like with like. The common unit is the FIRST unit written, not an SI base: in
"2 × (80 + 60) = 280 cm = 28 dm" the plain 2 × (80 + 60) is in cm, so cm must be the reference.

Deliberately narrow:
- length, area, volume/capacity, mass and time only (the units of school measurement);
- a one-letter unit (m, g, s, h, L, t) needs a space after the number and must not be used as a
  variable elsewhere: "2m + 3 = 7" is algebra, "12 m = 1200 cm" is a conversion;
- a unit followed by "/" ("20 m/s") is a compound unit and is left alone;
- quantities of different kinds in the same texts (m² and cm, kg and s) are not converted.
When it cannot be sure, it returns None and the texts are checked as before.
"""

from __future__ import annotations

import re
from fractions import Fraction

# (dimension, size in that dimension's reference unit). t is the tonne (mass).
_LENGTH = {"km": Fraction(1000), "m": Fraction(1), "dm": Fraction(1, 10),
           "cm": Fraction(1, 100), "mm": Fraction(1, 1000)}
_MASS = {"t": Fraction(1_000_000), "kg": Fraction(1000), "g": Fraction(1),
         "mg": Fraction(1, 1000)}
_TIME = {"h": Fraction(3600), "hr": Fraction(3600), "min": Fraction(60), "s": Fraction(1)}
_CAPACITY = {"L": Fraction(1, 1000), "mL": Fraction(1, 1_000_000)}   # in m³: 1 L = 1 dm³

_ONE_LETTER = {"m", "g", "s", "h", "L", "t"}
_UNIT_NAMES = sorted({*_LENGTH, *_MASS, *_TIME, *_CAPACITY}, key=len, reverse=True)
_POWERS = {"²": 2, "³": 3}

_QUANTITY = re.compile(
    r"(?<![\w.])(\d+(?:\.\d+)?)(\s*)(" + "|".join(_UNIT_NAMES) + r")"
    r"(?:\s*\^\s*\(?([23])\)?|([²³])|([23])(?!\d))?(?![A-Za-z_/(])")
# "8 m75 cm", "9 h20 min": the parts of a mixed quantity written without a space
_UNITS_ALT = "|".join(_UNIT_NAMES)
_JOINED_PARTS = re.compile(r"(\d\s*(?:" + _UNITS_ALT + r"))(?=\d+(?:\.\d+)?\s*(?:" + _UNITS_ALT
                           + r")(?![A-Za-z]))")
# "4(m)", "30.3(L)": a unit written in brackets after the value
_BRACKETED_UNIT = re.compile(r"(\d)\s*\(\s*(" + "|".join(_UNIT_NAMES) + r")\s*\)")
# "= (1 + 3/5)(km)": a unit label after a bracketed value, at the end of the line
_TRAILING_UNIT_LABEL = re.compile(r"(?<=\))\s*\(\s*(?:" + "|".join(_UNIT_NAMES) + r")\s*\)\s*$")


def _unit_of(name: str, power: int) -> tuple[str, Fraction] | None:
    if name in _LENGTH:
        return f"length^{power}", _LENGTH[name] ** power
    if power != 1:
        return None
    if name in _CAPACITY:
        return "length^3", _CAPACITY[name]
    if name in _MASS:
        return "mass", _MASS[name]
    if name in _TIME:
        return "time", _TIME[name]
    return None


def _matches(text: str, glued: bool = False) -> list[tuple[re.Match, str, Fraction]]:
    found = []
    for match in _QUANTITY.finditer(text):
        name, space = match.group(3), match.group(2)
        if name in _ONE_LETTER and not space and not glued:
            continue                                   # "2m": the variable m
        # m^2, m², or "m2" as students write it (a digit run after the unit is the next value:
        # "8 m 75 cm" written "8 m75 cm")
        power = int(match.group(4) or match.group(6) or _POWERS.get(match.group(5) or "", 1))
        unit = _unit_of(name, power)
        if unit is not None:
            found.append((match, *unit))
    return found


def _letters_outside(texts: list[str], spans: list[list[tuple[int, int]]]) -> set[str]:
    letters: set[str] = set()
    for text, taken in zip(texts, spans, strict=True):
        keep = list(text)
        for start, end in taken:
            keep[start:end] = " " * (end - start)
        letters |= set(re.findall(r"(?<![A-Za-z])[A-Za-z](?![A-Za-z])", "".join(keep)))
    return letters


def align_units(texts: list[str]) -> list[str] | None:
    """The texts with every quantity written in the first unit used, or None when there is no
    quantity, or when converting would not be safe."""
    original = tuple(texts)
    labelled = [_TRAILING_UNIT_LABEL.sub("", t) for t in texts]
    texts = [_JOINED_PARTS.sub(r"\1 ", _BRACKETED_UNIT.sub(r"\1 \2", t)) for t in labelled]
    if not any(_matches(t) for t in texts):
        return labelled if labelled != list(original) else None
    # With a clear quantity present ("500cm"), "5m" beside it is a unit too: students write
    # "5m=500cm" and "1L250mL". On its own, "2m" stays the variable m.
    per_text = [_matches(t, glued=True) for t in texts]
    every = [m for ms in per_text for m in ms]
    if len({dimension for _, dimension, _ in every}) != 1:
        return None
    spans = [[m.span() for m, _, _ in ms] for ms in per_text]
    used = {m.group(3) for m, _, _ in every}
    if used & _ONE_LETTER & _letters_outside(texts, spans):
        return None                                    # "m" is also a variable here
    reference = every[0][2]
    out = []
    for text, matches in zip(texts, per_text, strict=True):
        # Group quantities separated only by spaces: "9 h 20 min" is ONE value, so it must be
        # bracketed as one ("12 h - 7 h 50 min" subtracts all of 7 h 50 min).
        groups: list[list[tuple[re.Match, Fraction]]] = []
        for match, _, size in matches:
            if groups and not text[groups[-1][-1][0].end():match.start()].strip():
                groups[-1].append((match, size))
            else:
                groups.append([(match, size)])
        pieces, last = [], 0
        for group in groups:
            terms = []
            for match, size in group:
                factor = size / reference
                value = match.group(1)
                terms.append(value if factor == 1
                             else f"{value}*({factor.numerator}/{factor.denominator})")
            pieces.append(text[last:group[0][0].start()])
            single = len(terms) == 1 and "*" not in terms[0]
            pieces.append(terms[0] if single else "(" + " + ".join(terms) + ")")
            last = group[-1][0].end()
        pieces.append(text[last:])
        out.append("".join(pieces))
    return out


def has_quantity(text: str) -> bool:
    return bool(_matches(_JOINED_PARTS.sub(r"\1 ", _BRACKETED_UNIT.sub(r"\1 \2", text))))
