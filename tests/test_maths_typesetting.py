"""mx() in web/app.html typesets the bank's plain-text maths (x^2, 3^(2x), sqrt(x), a_1) and the few LaTeX items.
It must stay as safe as esc() (escape first, then add only <sup>/<sub>/<span>) and must leave currency and words alone.
The test runs the app's own function under Node, so the page and the test cannot drift apart."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent.parent / "web" / "app.html"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _run(cases: list[str]) -> list[str]:
    html = APP.read_text(encoding="utf-8")
    esc = re.search(r"const esc=\(t\)=>[^\n]*", html).group(0)
    i = html.index("function mx(t){")
    j = html.index('/* "Talk it through"', i)
    k = html.index("function mxE(x){")                     # S4: the rules moved into the MD block (shared with md())
    rules = html[k:html.index("function mdInline(", k)]
    js = esc + "\n" + rules + "\n" + html[i:j] + "\nconsole.log(JSON.stringify(" + json.dumps(cases) + ".map(mx)));"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


def test_exponents_subscripts_roots_and_symbols():
    got = _run(["x^2 - 5x - 14 = 0", "3^(2x) = 81", "(x - 7)^2", "m^2x^2", "a_1 + a_{12}", "sqrt(16)", "x <= 5 and y >= 2",
                "25\\pi and 30^\\circ", "$\\dfrac{3}{4}$", "3*3^((h - 2)/3)"])
    assert got[0] == "x<sup>2</sup> - 5x - 14 = 0"
    assert got[1] == "3<sup>2x</sup> = 81"
    assert got[2] == "(x - 7)<sup>2</sup>"
    assert got[3] == "m<sup>2</sup>x<sup>2</sup>"
    assert got[4] == "a<sub>1</sub> + a<sub>12</sub>"
    assert got[5] == '√<span class="mroot">16</span>'
    assert got[6] == "x ≤ 5 and y ≥ 2"
    assert got[7] == "25π and 30°"
    assert got[8] == '<span class="mfrac"><span>3</span><span>4</span></span>'
    assert got[9] == "3 × 3<sup>(h - 2)/3</sup>" or got[9].startswith("3·3<sup>") or "<sup>(h - 2)/3</sup>" in got[9]


def test_currency_and_plain_words_are_left_alone():
    plain = ["A jacket costs $40 after a 20% discount.", "It rose from $30 to $60 (a $30 rise).", "Select the best answer.",
             "$5 and $6", "adds \\$5"]
    got = _run(plain)
    assert got[:4] == plain[:4]
    assert got[4] == "adds $5"


def test_it_is_as_safe_as_esc():
    got = _run(["<script>alert(1)</script> x^2", '"><img src=x onerror=alert(1)>^2', "x^2<b>"])
    for g in got:
        assert "<script" not in g and "<img" not in g and "<b>" not in g       # nothing but our own tags survives
        assert set(re.findall(r"<(/?[a-z]+)", g)) <= {"sup", "/sup", "sub", "/sub", "span", "/span"}
