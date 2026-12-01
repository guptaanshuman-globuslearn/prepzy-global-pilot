"""T5: "Speak a line" turns spoken maths into written maths with spokenMaths() in web/app.html. The test runs the
page's own function under Node. Faithfulness rule: the converter never adds or drops a number or a variable; every
number and letter in the output came from the input, and ambiguous phrases keep their words."""
from __future__ import annotations

import functools
import json
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent.parent / "web" / "app.html"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _run(cases: list[str]) -> list[str]:
    html = APP.read_text(encoding="utf-8")
    a, b = html.index("/*SPOKENMATHS:BEGIN*/"), html.index("/*SPOKENMATHS:END*/")
    js = html[a:b] + "\nconsole.log(JSON.stringify(" + json.dumps(cases) + ".map(spokenMaths)));"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


TABLE = [
    ("x squared", "x^2"),
    ("x is between one hundred and two hundred", "x is between 100 and 200"),   # review 1 Dec
    ("one hundred and five", "105"),
    ("negative two squared", "(-2)^2"),
    ("2 x 3 equals 6", "2 * 3 = 6"),
    ("three x equals six", "3x = 6"),
    ("x cubed", "x^3"),
    ("x to the power of n", "x^n"),
    ("two to the power of five", "2^5"),
    ("square root of x", "sqrt(x)"),
    ("the square root of sixteen", "sqrt(16)"),
    ("x over two", "x / 2"),
    ("y divided by three", "y / 3"),
    ("a times b", "a * b"),
    ("a multiplied by b", "a * b"),
    ("x plus one minus y equals z", "x + 1 - y = z"),
    ("x squared plus three x equals ten", "x^2 + 3x = 10"),
    ("3x plus 5 equals 20", "3x + 5 = 20"),
    ("three x equals fifteen", "3x = 15"),
    ("two x cubed minus four", "2x^3 - 4"),
    ("x to the power of n plus one", "x^n + 1"),
    ("x to the power of open bracket n plus one close bracket", "x^(n + 1)"),
    ("square root of open bracket x plus one close bracket", "sqrt(x + 1)"),
    ("open bracket x plus one close bracket squared", "(x + 1)^2"),
    ("open bracket x minus seven close bracket open bracket x plus two close bracket equals zero", "(x - 7) (x + 2) = 0"),
    ("twenty-five", "25"),
    ("twenty five x", "25x"),
    ("one hundred and five", "105"),
    ("three thousand two hundred and twelve", "3212"),
    ("two point five", "2.5"),
    ("negative three x equals six", "-3x = 6"),
    ("x is equal to four", "x = 4"),
    ("X equals 4.", "X = 4"),
    ("y equals m x plus c", "y = m x + c"),
    # ambiguous: keep the words rather than guess
    ("squared plus x", "squared + x"),
    ("x to the power of", "x to the power of"),
    ("close bracket x", "close bracket x"),
    ("open bracket x plus one", "open bracket x + 1"),
    ("square root of", "square root of"),
    ("two three", "2 3"),
    ("x equals two point", "x = 2 point"),
    ("bracket x", "bracket x"),
    ("ex squared", "ex squared"),                 # "ex" may be x, but that is a guess
]


def test_spoken_phrases_become_written_maths():
    got = _run([s for s, _ in TABLE])
    bad = [(s, want, g) for (s, want), g in zip(TABLE, got) if g != want]
    assert not bad, bad


# ---- faithfulness: an independent reading of the numbers and letters the speaker said ----
ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                   "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}


def _said_numbers(text: str) -> list[str]:
    """Numbers in a spoken phrase, read independently of the page: digits as written, number words grouped by the
    usual English grammar (units, tens, 'hundred', optional 'and', 'thousand', 'point' digits)."""
    words = []
    for t in text.strip().rstrip(".!?").split():
        p = t.lower().split("-")
        words += p if len(p) == 2 and p[0] in TENS and 0 < ONES.get(p[1], 0) < 10 else [t.lower()]
    out, i = [], 0
    while i < len(words):
        t = words[i]
        if re.fullmatch(r"\d+(\.\d+)?", t):
            out.append(t); i += 1; continue
        out += re.findall(r"\d+(?:\.\d+)?", t) if re.search(r"\d", t) else []
        if t in ("squared", "cubed"):                  # the spoken exponent: may become ^2 / ^3, or stay a word
            out.append(("2" if t == "squared" else "3", t)); i += 1; continue
        if t not in ONES and t not in TENS:
            i += 1; continue
        total, cur, last, j = 0, 0, None, i
        and_at, before_and = -1, 0
        while j < len(words):
            w = words[j]
            if w == "hundred" and and_at >= 0 and last != "hundred":
                j, cur, last = and_at, before_and, "hundred"
                break
            if w in ONES and (last in (None, "hundred", "thousand") or (last == "tens" and 0 < ONES[w] < 10)):
                if w == "zero" and last is not None:
                    break
                cur += ONES[w]; last = "unit"
            elif w in TENS and last in (None, "hundred", "thousand"):
                cur += TENS[w]; last = "tens"
            elif w == "hundred" and last == "unit" and 0 < cur < 10:
                cur *= 100; last = "hundred"
            elif (w == "and" and last == "hundred" and j + 1 < len(words)
                  and (ONES.get(words[j + 1], 0) > 0 or words[j + 1] in TENS)):
                and_at, before_and = j, cur
            elif w == "thousand" and last not in (None, "thousand") and cur > 0 and total == 0:
                total, cur, last = cur * 1000, 0, "thousand"
            else:
                break
            j += 1
        v = str(total + cur)
        if j + 1 < len(words) and words[j] == "point" and ONES.get(words[j + 1], 99) < 10:
            j += 1; d = ""
            while j < len(words) and ONES.get(words[j], 99) < 10:
                d += str(ONES[words[j]]); j += 1
            v += "." + d
        out.append(v); i = j
    return out


def _letters(text: str) -> list[str]:
    """Single letters (variables) in order: a lone letter, or a letter beside digits or symbols (3x, x^2)."""
    return [m for tok in re.split(r"\s+", text.strip().rstrip(".!?")) for m in re.findall(r"(?<![A-Za-z])[A-Za-z](?![A-Za-z])", tok)]


def _words(text: str) -> set[str]:
    return {w.lower() for w in re.findall(r"[A-Za-z]{2,}", text)}


def _numbers_match(said: list, got: list[str], kept: dict[str, int]) -> bool:
    """got is said in order, where a 'squared'/'cubed' entry is either its exponent or (when the word was kept)
    absent; exactly as many are absent as the written line still has the word."""
    @functools.lru_cache(maxsize=None)
    def go(i: int, j: int, sq: int, cu: int) -> bool:
        if i == len(said):
            return j == len(got) and sq == kept["squared"] and cu == kept["cubed"]
        e = said[i]
        if isinstance(e, tuple):
            skip = go(i + 1, j, sq + (e[1] == "squared"), cu + (e[1] == "cubed"))
            return skip or (j < len(got) and got[j] == e[0] and go(i + 1, j + 1, sq, cu))
        return j < len(got) and got[j] == e and go(i + 1, j + 1, sq, cu)
    return go(0, 0, 0, 0)


def _faithful(spoken: str, written: str) -> None:
    kept = {w: len(re.findall(rf"\b{w}\b", written.lower())) for w in ("squared", "cubed")}
    got = re.findall(r"\d+(?:\.\d+)?", written)
    assert _numbers_match(_said_numbers(spoken), got, kept), (spoken, written)
    times = re.sub(r"(?<=\d) [xX] (?=\d)", " * ", spoken)     # spoken "2 x 3": a lone x between digits means "times"
    assert _letters(written) == _letters(times), (spoken, written)
    extra = _words(written) - _words(spoken) - {"sqrt"}
    assert not extra, (spoken, written, extra)                     # no invented words
    if "sqrt" in written.lower():
        assert "root" in spoken.lower(), (spoken, written)


def test_the_table_is_faithful():
    got = _run([s for s, _ in TABLE])
    for (spoken, _), written in zip(TABLE, got):
        _faithful(spoken, written)


VOCAB = (["x", "y", "a", "n", "X", "3x", "7", "2.5"] + list(ONES)[:13] + ["twenty", "thirty", "hundred", "thousand",
         "and", "point", "plus", "minus", "times", "over", "equals", "squared", "cubed", "negative", "multiplied by",
         "divided by", "is equal to", "to the power of", "square root of", "the square root of", "open bracket",
         "close bracket", "bracket", "the", "of", "power", "ex", "why", "um", "then"])


def test_random_phrases_never_gain_or_lose_a_number_or_letter():
    rng = random.Random(20261201)
    phrases = [" ".join(rng.choice(VOCAB) for _ in range(rng.randint(1, 12))) for _ in range(1500)]
    for spoken, written in zip(phrases, _run(phrases)):
        _faithful(spoken, written)
