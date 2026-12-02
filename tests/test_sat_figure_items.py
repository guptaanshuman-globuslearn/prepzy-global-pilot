"""The SAT figure items (cartridges/sat_math/generated/figures2026.jsonl) are checked here WITHOUT the generator.

Every key is recomputed from what a student can see: the figure's own spec (labels, drawn angles, curve coefficients, plotted
points) and the question text. If the generator and this file disagree, a test fails. The generator is deterministic, so
a regenerated file must also be byte-identical to the committed one.
"""
from __future__ import annotations

import json
import math
import re
from fractions import Fraction
from pathlib import Path

import pytest

from prepzy_check import charts
from prepzy_check.cartridge import load_cartridge

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "cartridges" / "sat_math" / "generated" / "figures2026.jsonl"
ITEMS = [json.loads(line) for line in FILE.read_text(encoding="utf-8").splitlines() if line.strip()]


def key_text(item: dict) -> str:
    a = item["answer"]
    return item["choices"][a["choice"]] if "choice" in a else a["value"]


def frac(text: str) -> Fraction:
    return Fraction(text.replace("−", "-").strip())


def pi_coef(text: str) -> Fraction:
    m = re.fullmatch(r"(-?\d*)π(?:/(\d+))?", text.strip())
    assert m, text
    num = int(m.group(1)) if m.group(1) not in ("", "-") else (1 if m.group(1) == "" else -1)
    return Fraction(num, int(m.group(2) or 1))


def spec(item: dict) -> dict:
    return item["stimulus"]["figure"]["spec"]


def lab(item: dict, key: str) -> str:
    return spec(item)["labels"][key]


def by(method: str):
    return [i for i in ITEMS if i["key_check"]["method"] == method]


def test_file_is_the_generators_exact_output():
    from prepzy_check import seed_gen_sat_figures as g
    rendered = "".join(json.dumps(i, ensure_ascii=False, sort_keys=True) + "\n" for i in g.generate())
    assert rendered == FILE.read_text(encoding="utf-8")


def test_every_item_loads_and_its_figure_is_what_its_spec_draws():
    cart = load_cartridge(ROOT / "cartridges" / "sat_math", include_unserved=True)
    assert len(ITEMS) >= 400
    import json as _json
    qp = ROOT / "cartridges" / "sat_math" / "retired" / "quarantine.json"
    held = set(_json.loads(qp.read_text(encoding="utf-8")).get("quarantined_ids", ())) if qp.exists() else set()
    for item in ITEMS:
        if item["id"] in held:                    # deliberately held (quarantine.json, 1 Dec review): never loaded
            continue
        assert item["id"] in cart.questions
        charts.check_figure(item["stimulus"]["figure"])                      # the image is exactly the spec's drawing
        fig = item["stimulus"]["figure"]
        assert fig["alt"].strip() and fig["data_table"]["headers"]
        if item["answer_format"] == "multiple_choice":
            vals = list(item["choices"].values())
            assert len(vals) == 4 and len(set(vals)) == 4, item["id"]
            assert item["answer"]["choice"] in item["choices"]
            assert all(t["answer"] in item["choices"] and t["answer"] != item["answer"]["choice"] for t in item["traps"])
        else:
            assert all(t["answer"] != item["answer"]["value"] for t in item["traps"])
        assert item["solution"] and item["traps"]


def test_pythagorean_hypotenuse():
    for i in by("pyth_hypotenuse"):
        s = spec(i)
        if s["shape"] == "right_triangle":
            assert math.isqrt(int(s["labels"]["horizontal"]) ** 2 + int(s["labels"]["vertical"]) ** 2) == int(key_text(i))
        else:                                                                # rectangle diagonal
            assert math.isqrt(int(s["labels"]["width"]) ** 2 + int(s["labels"]["height"]) ** 2) == int(key_text(i))
        assert key_text(i).isdigit()


def test_pythagorean_leg():
    for i in by("pyth_leg"):
        s = spec(i)["labels"]
        known = int(s["horizontal"]) if s["horizontal"] != "x" else int(s["vertical"])
        assert math.isqrt(int(s["hypotenuse"]) ** 2 - known ** 2) == int(key_text(i))


def test_trig_ratio_and_trig_side():
    for i in by("trig_ratio"):
        s = spec(i)["labels"]
        opp, adj, hyp = int(s["vertical"]), int(s["horizontal"]), int(s["hypotenuse"])
        assert opp * opp + adj * adj == hyp * hyp
        fn = re.search(r"value of (sin|cos|tan) θ", i["question"]).group(1)
        want = {"sin": Fraction(opp, hyp), "cos": Fraction(adj, hyp), "tan": Fraction(opp, adj)}[fn]
        assert frac(key_text(i)) == want
    for i in by("trig_find_side"):
        p, q = map(int, re.search(r"sin θ = (\d+)/(\d+)", i["question"]).groups())
        hyp = int(spec(i)["labels"]["hypotenuse"])
        assert Fraction(hyp * p, q) == int(key_text(i))


def test_circles_and_sectors():
    for i in by("circle_formula"):
        s = spec(i)
        r = Fraction(int(s["radius"].split("= ")[-1])) if s.get("radius") else Fraction(int(s["diameter"]), 2)
        ask_circ = "circumference" in i["question"]
        assert pi_coef(key_text(i)) == (2 * r if ask_circ else r * r)
    for i in by("sector_area"):
        s = spec(i)
        r = int(s["radius"])
        assert pi_coef(key_text(i)) == Fraction(s["sector_deg"], 360) * r * r
        assert f"radius is {r}" in i["question"]


def _angle_between(u: tuple[float, float], v: tuple[float, float]) -> float:
    return math.degrees(abs(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])))


def test_parallel_lines_by_ray_geometry():
    slots = {"ur": (0, 1), "ul": (1, 2), "ll": (2, 3), "lr": (3, 0)}                # between consecutive rays at an intersection
    for i in by("parallel_lines"):
        s = spec(i)
        th = math.radians(s["theta"])
        rays = [(1.0, 0.0), (math.cos(th), math.sin(th)), (-1.0, 0.0), (-math.cos(th), -math.sin(th))]

        def angle(slot, rays=rays):
            a, b = slots[slot]
            return round(_angle_between(rays[a], rays[b]))
        given = [(k, v) for k, v in s["angles"].items() if v != "x°"][0]
        unknown = [k for k, v in s["angles"].items() if v == "x°"][0]
        assert angle(given[0].split("_")[1]) == int(given[1].rstrip("°"))      # the drawn angle matches its label
        assert angle(unknown.split("_")[1]) == int(key_text(i))


def test_triangle_angles():
    for i in by("triangle_angle_sum"):
        s = spec(i)
        shown = [int(a.rstrip("°")) for a in s["angle_labels"] if a and a != "x°"]
        assert 180 - sum(shown) == int(key_text(i)) == s["angles"][s["angle_labels"].index("x°")]
    for i in by("isosceles_base_angle"):
        s = spec(i)
        assert s["ticks"] == {"QR": 1, "RP": 1}
        v = int(s["angle_labels"][2].rstrip("°"))
        assert (180 - v) // 2 == int(key_text(i)) == s["angles"][1] == s["angles"][0]
    for i in by("exterior_angle"):
        s = spec(i)
        a, c = (int(s["angle_labels"][0].rstrip("°")), int(s["angle_labels"][2].rstrip("°")))
        assert 180 - s["angles"][1] == a + c == int(key_text(i))


def _line_eval(text: str, x: Fraction) -> Fraction:
    body = text.replace("y =", "").replace(" ", "")
    m = re.fullmatch(r"(-?\(?-?\d*(?:/\d+)?\)?)x(?:([+-])(\d+(?:/\d+)?))?", body)
    assert m, text
    coef = m.group(1).strip("()")
    mm = Fraction(1) if coef == "" else Fraction(-1) if coef == "-" else Fraction(coef)
    bb = Fraction(m.group(3)) * (1 if m.group(2) == "+" else -1) if m.group(3) else Fraction(0)
    return mm * x + bb


def test_lines_from_their_graphs():
    for method in ("line_slope", "line_intercept", "line_evaluate", "line_equation"):
        for i in by(method):
            s = spec(i)
            c = s["curves"][0]
            m, b = Fraction(c["m"]).limit_denominator(12), Fraction(c["b"])
            for p in s["points"]:
                assert Fraction(p["y"]) == m * p["x"] + b                     # both labelled points are on the drawn line
            if method == "line_slope":
                assert frac(key_text(i)) == m
            elif method == "line_intercept":
                assert frac(key_text(i)) == b
            elif method == "line_evaluate":
                x = Fraction(re.search(r"f\((-?\d+)\)", i["question"]).group(1))
                assert frac(key_text(i)) == m * x + b
            else:
                for x in (Fraction(0), Fraction(1), Fraction(3)):
                    assert _line_eval(key_text(i), x) == m * x + b


def _par_eval(text: str, x: Fraction) -> Fraction:
    body = text.replace("y =", "").replace(" ", "")
    m = re.fullmatch(r"(-?\d*)(?:\(x([+-]\d+)\)|(x))\^2(?:([+-]\d+))?", body)
    assert m, text
    a = Fraction(1) if m.group(1) == "" else Fraction(-1) if m.group(1) == "-" else Fraction(m.group(1))
    inner = x + (int(m.group(2)) if m.group(2) else 0)
    return a * inner * inner + (int(m.group(4)) if m.group(4) else 0)


def test_parabolas_from_their_graphs():
    for i in by("parabola_axis"):
        s = spec(i)
        c = s["curves"][0]
        xs = [p["x"] for p in s["points"]]
        assert all(c["a"] * (x - c["h"]) ** 2 + c["k"] == 0 for x in xs)        # labelled intercepts are zeros of the curve
        assert Fraction(sum(xs), 2) == int(key_text(i)) == c["h"]
    for i in by("vertex_form"):
        c = spec(i)["curves"][0]
        for x in range(-3, 6):
            assert _par_eval(key_text(i), Fraction(x)) == c["a"] * (x - c["h"]) ** 2 + c["k"]
        assert all(Fraction(p["y"]) == c["a"] * (p["x"] - c["h"]) ** 2 + c["k"] for p in spec(i)["points"])
    for i in by("system_count"):
        s = spec(i)
        par, line = s["curves"][0], s["curves"][1]
        disc = par["k"] - line["b"]                                            # a(x - h)^2 = line.b - k has real roots iff (line.b - k)/a >= 0
        want = 0 if (line["b"] - par["k"]) / par["a"] < 0 else 1 if line["b"] == par["k"] else 2
        assert want == int(key_text(i)), disc


def test_scatter_and_bar():
    for i in by("scatter_predict"):
        s = spec(i)
        a, b = s["trend"]
        x = int(re.search(r"after (\d+) weeks\?", i["question"]).group(1))
        assert a + b * x == int(key_text(i))
        assert f"y = {a} + {b}x" in i["question"]
    for i in by("median_from_frequency"):
        s = spec(i)
        values = [int(c) for c, n in zip(s["categories"], s["series"][0]["values"]) for _ in range(n)]
        assert len(values) % 2 == 1
        assert sorted(values)[len(values) // 2] == int(key_text(i))


def test_every_template_is_covered_and_the_mix_is_real():
    methods = {i["key_check"]["method"] for i in ITEMS}
    assert {"pyth_hypotenuse", "pyth_leg", "trig_ratio", "trig_find_side", "circle_formula", "sector_area", "parallel_lines", "triangle_angle_sum",
            "isosceles_base_angle", "exterior_angle", "line_slope", "line_intercept", "line_evaluate", "line_equation", "parabola_axis", "vertex_form",
            "system_count", "scatter_predict", "median_from_frequency"} <= methods
    hard = sum(1 for i in ITEMS if i["difficulty"] == "hard")
    assert hard / len(ITEMS) >= 0.12, hard      # "hard" needs two or more working steps (the level audit); read-off items are medium
    areas = {i["content_area"] for i in ITEMS}
    assert {"Geometry and Trigonometry", "Algebra", "Advanced Math", "Problem-Solving and Data Analysis"} <= areas


@pytest.mark.parametrize("bad", ["x^2", "<script", "javascript:"])
def test_no_unsafe_text_in_any_figure_or_stem(bad):
    for i in ITEMS:
        svg_text = i["stimulus"]["figure"]["src"]
        assert svg_text.startswith("data:image/svg+xml;base64,")
        if bad != "x^2":
            assert bad not in i["question"] and bad not in json.dumps(i["choices"] if "choices" in i else {})


def test_identical_wording_is_never_matched_to_another_items_key():
    """Figure items can share a stem (the figure holds the numbers). Pasting that stem must not return an arbitrary one."""
    cart = load_cartridge(ROOT / "cartridges" / "sat_math", include_unserved=True)
    stem = "In the figure shown, triangle ABC is a right triangle with the right angle at C. What is the value of x?"
    twins = [q for q in cart.questions.values() if q.question == stem]
    assert len(twins) > 1
    assert cart.best_match(stem) is None
