"""Backlog 2.1: the SAT practice graphing panel. The parser, root finder and intersection finder in web/app.html
(/*GRAPH:BEGIN*/ ... /*GRAPH:END*/) run here under Node. The parser builds a tree and never runs typed text as code."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from prepzy_check.mocks import CALCULATOR_NOTE, GRAPHING_PANEL

APP = Path(__file__).resolve().parent.parent / "web" / "app.html"
node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _block() -> str:
    html = APP.read_text(encoding="utf-8")
    a, b = html.index("/*GRAPH:BEGIN*/"), html.index("/*GRAPH:END*/")
    return html[a:b]


def _js(body: str):
    js = _block() + "\nconst P={};\n" + body
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


def _evals(cases: list[tuple[str, float]]):
    return _js("console.log(JSON.stringify(" + json.dumps(cases) + ".map(([s,x])=>{const r=graphParse(s);"
               "return r.error?{error:r.error}:{v:r.f(x)}})));")


@node
def test_parser_evaluates_school_notation():
    table = [
        ("2x + 1", 3, 7), ("x^2 - 4", 3, 5), ("-x^2", 3, -9), ("(-x)^2", 3, 9), ("2^3^2", 0, 512),
        ("3(x+1)", 2, 9), ("(x-1)(x+2)", 2, 4), ("x/2/2", 8, 2), ("10 - 4 - 3", 0, 3), ("sqrt(x)", 16, 4),
        ("√x", 9, 3), ("abs(x - 5)", 2, 3), ("2abs(x)", -3, 6), ("x²", 5, 25), ("y = 3x", 2, 6),
        ("f(x) = x + 1", 1, 2), ("pi x", 1, 3.141592653589793), ("2^-1", 0, 0.5), ("x^(1/3)", -8, -2),
        (".5x", 4, 2), ("4 − x", 1, 3), ("2 × x ÷ 4", 2, 1), ("1/x", 4, 0.25),
    ]
    got = _evals([(s, x) for s, x, _ in table])
    bad = [(s, want, g) for (s, _, want), g in zip(table, got) if "v" not in g or abs(g["v"] - want) > 1e-9]
    assert not bad, bad


@node
def test_parser_rejects_bad_input_with_a_message():
    bad = ["", "   ", "x +", "(x + 1", "x + 1)", "2 ** x", "sin(x)", "y", "x^", "a + b", "x" * 81, "1,5", "x = 2 = 3"]
    got = _evals([(s, 1) for s in bad])
    assert all("error" in g and g["error"] for g in got), list(zip(bad, got))


@node
def test_parser_never_executes_code():
    # attempts to reach JavaScript: none may run, all must be refused as not maths
    attacks = [
        "constructor.constructor('globalThis.PWNED=1')()", "globalThis.PWNED=1", "x;globalThis.PWNED=1",
        "eval('1')", "Function('return 1')()", "process.exit(3)", "require('fs')", "this", "x.constructor",
        "`${1}`", "[]", "x=>x", "__proto__", "sqrt.constructor", "abs['constructor']", "toString()",
    ]
    out = _js("const r=" + json.dumps(attacks) + ".map((s)=>{const p=graphParse(s);return p.error?'refused':'parsed'});"
              "console.log(JSON.stringify({r,pwned:typeof globalThis.PWNED}));")
    assert out["pwned"] == "undefined"
    assert out["r"] == ["refused"] * len(attacks), list(zip(attacks, out["r"]))
    src = _block()
    assert not re.search(r"\beval\s*\(|new\s+Function|\bFunction\s*\(|setTimeout\s*\(\s*[\"'`]", src)


@node
def test_x_intercepts_by_bisection():
    out = _js("""const R=(s,a,b)=>graphRoots(graphParse(s).f,a,b);
console.log(JSON.stringify({
 quad:R("x^2 - 4",-10,10), lin:R("2x - 3",-10,10), none:R("x^2 + 1",-10,10), asym:R("1/x",-10,10),
 asym2:R("1/(x-1) ",-10,10), cubic:R("(x+3)(x-1)(x-2.5)",-10,10), touch:R("x^2",-10,10), sq:R("sqrt(x) - 2",-10,10),
 flat:R("0",-1,1)}));""")
    near = lambda got, want: len(got) == len(want) and all(abs(g - w) < 1e-7 for g, w in zip(got, want))
    assert near(out["quad"]["roots"], [-2, 2])
    assert near(out["lin"]["roots"], [1.5])
    assert out["none"]["roots"] == []
    assert out["asym"]["roots"] == [] and out["asym2"]["roots"] == []      # a sign change across an asymptote is not a root
    assert near(out["cubic"]["roots"], [-3, 1, 2.5])
    assert near(out["touch"]["roots"], [0])                                # a sample lands on 0 here
    assert near(out["sq"]["roots"], [4])
    assert out["flat"]["more"] is True                                     # y = 0 everywhere: capped, flagged


@node
def test_pairwise_intersections():
    out = _js("""const f=["x^2","2x + 3","x + 10"].map((s)=>graphParse(s).f);
const g=[graphParse("x").f,null,graphParse("x + 1").f,graphParse("2x").f];
console.log(JSON.stringify({a:graphIntersections(f,-10,10),b:graphIntersections(g,-10,10),
 c:graphIntersections([graphParse("x").f,graphParse("x").f],-10,10)}));""")
    a = {(o["i"], o["j"]): [(round(p["x"], 6), round(p["y"], 6)) for p in o["points"]] for o in out["a"]}
    assert a[(0, 1)] == [(-1, 1), (3, 9)]
    assert a[(1, 2)] == [(7, 17)]
    assert [x for x, _ in a[(0, 2)]] == [round((1 - 41 ** 0.5) / 2, 6), round((1 + 41 ** 0.5) / 2, 6)]
    b = {(o["i"], o["j"]): o["points"] for o in out["b"]}
    assert set(b) == {(0, 2), (0, 3), (2, 3)} and b[(0, 2)] == []         # parallel lines never meet; empty slot skipped
    assert out["c"][0]["more"] is True                                     # the same line twice: overlap, not a list


def test_panel_is_labelled_honestly_and_sat_only():
    html = APP.read_text(encoding="utf-8")
    assert "Graphing panel (practice). The real test uses Desmos." in html
    assert CALCULATOR_NOTE["sat_math"] == "Basic calculator and a practice graphing panel; the real test has Desmos."
    assert GRAPHING_PANEL == frozenset({"sat_math"})
    assert "desmos.com" not in html.lower()                                # not embedded: licence is the owner's call
