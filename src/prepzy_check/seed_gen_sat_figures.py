"""SAT Math items that carry a figure: geometry diagrams and graphs. Every answer is computed by code.

    python -m prepzy_check.seed_gen_sat_figures            # writes cartridges/sat_math/generated/figures2026.jsonl

Each template draws its figure from a spec (geofig.py / charts.py), computes the key from the same numbers with exact
arithmetic (Fractions, integer Pythagorean triples), and builds every wrong option from a named mistake, so a student's
wrong answer points at a specific misconception. No model writes or checks anything here: the key is arithmetic, the
figure is a function of the spec, and tests re-derive both. Output is deterministic for a given SEED.

Wording follows the Digital SAT: "In the figure shown, ...", "The graph of the linear function f is shown.", point letters,
"Note: Figure not drawn to scale." where the drawing is not to scale, and four answer choices (or a student-produced response).
"""
from __future__ import annotations

import json
import math
import random
from fractions import Fraction
from pathlib import Path
from typing import Any

from prepzy_check import charts

SEED = 20261119
OUT = Path(__file__).resolve().parent.parent.parent / "cartridges" / "sat_math" / "generated" / "figures2026.jsonl"
TRIPLES = [(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29), (9, 40, 41), (6, 8, 10)]
GEO, ALG, ADV, PSDA = "Geometry and Trigonometry", "Algebra", "Advanced Math", "Problem-Solving and Data Analysis"


def fr(x: Fraction | int) -> str:
    x = Fraction(x)
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


def pi_text(coef: Fraction) -> str:
    coef = Fraction(coef)
    if coef.denominator == 1:
        return f"{coef.numerator}π" if coef != 1 else "π"
    return f"{coef.numerator}π/{coef.denominator}"


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def par(n: int) -> str:
    """A number inside an expression: negatives in brackets."""
    return f"({n})" if n < 0 else str(n)


def add_term(expr: str, n: int | Fraction) -> str:
    n = Fraction(n)
    return expr if n == 0 else f"{expr} + {fr(n)}" if n > 0 else f"{expr} - {fr(-n)}"


def par_eq(a: int, h: int, k: int) -> str:
    """y = a(x - h)^2 + k in the bank's plain-text style (the app typesets the ^2)."""
    core = "x" if h == 0 else f"(x - {h})" if h > 0 else f"(x + {-h})"
    return "y = " + add_term(f"{'' if a == 1 else '-' if a == -1 else a}{core}^2", k)


class Draft:
    """One item under construction: the key, named wrong answers, the figure and the worked solution."""

    def __init__(self, tid: str, skill: str, area: str, difficulty: str, question: str, figure: dict, key: str,
                 wrong: list[tuple[str, str | None, str, str, str]], solution: list[str], spr: bool, method: str,
                 faster: str | None = None):
        self.tid, self.skill, self.area, self.difficulty = tid, skill, area, difficulty
        self.question, self.figure, self.key, self.wrong = question, figure, key, wrong
        self.solution, self.spr, self.method, self.faster = solution, spr, method, faster


SINGLE_STEP = {"bar_median", "system_count", "line_eq"}


def build(d: Draft, n: int, rng: random.Random) -> dict | None:
    """Turn a draft into a bank item. Returns None when the wrong answers are not distinct from the key and each other."""
    # The level audit counts a "hard" item with one working step as mislabelled; these read-off tasks are one step, so they are medium.
    if d.difficulty == "hard" and d.tid in SINGLE_STEP:
        d.difficulty = "medium"
    seen = {d.key}
    wrong = []
    for text, misc, why, step, etype in d.wrong:
        if text in seen:
            continue
        seen.add(text)
        wrong.append((text, misc, why, step, etype))
    item: dict[str, Any] = {
        "id": f"sat-math-fig-{d.tid}-{n:03d}", "skill": d.skill, "content_area": d.area, "difficulty": d.difficulty,
        "question": d.question, "stimulus": {"type": "figure", "figure": d.figure},
        "solution": [*d.solution, f"Answer: {d.key}" if d.spr else ""], "template": f"sat_math:fig_{d.tid}",
        "provenance": {"source": "original_template", "label": "code-generated, code-verified", "template": f"sat_math.figures.{d.tid}",
                       "generator": "seed_gen_sat_figures", "seed": SEED},
        "key_check": {"method": d.method, "type": "computed"},
    }
    if d.faster:
        item["faster_method"] = d.faster
    if d.spr:
        item.update(answer_format="student_produced_response", answer={"value": d.key},
                    traps=[{"answer": t, "error_type": e, "why": w, "corrected_step": s, "trap_values": [], "misconception": m}
                           for t, m, w, s, e in wrong])
    else:
        if len(wrong) < 3:
            return None
        opts = [(d.key, None)] + [(w[0], w) for w in wrong[:3]]
        rng.shuffle(opts)
        letters = "ABCD"
        item.update(answer_format="multiple_choice", choices={letters[i]: o[0] for i, o in enumerate(opts)},
                    answer={"choice": letters[[o[0] for o in opts].index(d.key)]})
        item["solution"] = [*d.solution, f"Answer: {item['answer']['choice']}"]
        item["traps"] = [{"answer": letters[i], "error_type": o[1][4], "why": o[1][2], "corrected_step": o[1][3],
                          "trap_values": [], "misconception": o[1][1]} for i, o in enumerate(opts) if o[1]]
    item["solution"] = [s for s in item["solution"] if s]
    return item


def fig_geo(shape: str, title: str, description: str, measures: list[list[str]], **kw: Any) -> dict:
    spec = {"kind": "geometry", "shape": shape, "title": title, "description": description, "measures": measures, **kw}
    return charts.figure(spec)


def fig_graph(title: str, description: str, **kw: Any) -> dict:
    return charts.figure({"kind": "graph", "title": title, "description": description, **kw})


# ---------------------------------------------------------------- geometry

def t_pyth_hyp(rng: random.Random) -> Draft:
    a0, b0, c0 = rng.choice(TRIPLES)
    k = rng.choice([1, 1, 2, 3, 4, 5])
    a, b, c = a0 * k, b0 * k, c0 * k
    if rng.random() < 0.5:
        a, b = b, a
    fig = fig_geo("right_triangle", "Right triangle ABC", f"Right triangle ABC with the right angle at C. Leg CB is {a}, leg CA is {b}, and the side opposite the right angle is labelled x.",
                  [["CB", str(a)], ["CA", str(b)]], a=a, b=b, labels={"horizontal": str(a), "vertical": str(b), "hypotenuse": "x"},
                  vertex_labels=["A", "B", "C"], not_to_scale=True)
    q = rng.choice(["In the figure shown, triangle ABC is a right triangle with the right angle at C. What is the value of x?",
                    "Triangle ABC is shown, with a right angle at C. What is the length of side AB, represented by x?"])
    return Draft("pyth_hyp", "right_triangles", GEO, "easy", q, fig, str(c),
                 [(str(a + b), "pyth.added_legs", "The legs were added, but the Pythagorean theorem adds their squares.", f"x² = {a}² + {b}²", "concept"),
                  (str(a * a + b * b), "pyth.forgot_root", "The square root was left out: this is x², not x.", f"x = √({a}² + {b}²)", "slip"),
                  (str(abs(a - b)), None, "The legs were subtracted.", f"x² = {a}² + {b}²", "concept"),
                  (str(c + 1), None, "The root was estimated instead of computed.", f"x = √({a * a + b * b}) = {c}", "slip")],
                 [f"The legs are {a} and {b}, and x is the hypotenuse.", f"x² = {a}² + {b}² = {a * a} + {b * b} = {a * a + b * b}", f"x = √{a * a + b * b} = {c}"],
                 True, "pyth_hypotenuse", f"{a}, {b}, {c} is a multiple of the {a0}-{b0}-{c0} right triangle.")


def t_pyth_leg(rng: random.Random) -> Draft:
    a0, b0, c0 = rng.choice(TRIPLES)
    k = rng.choice([1, 2, 3, 4, 5])
    a, b, c = a0 * k, b0 * k, c0 * k
    if rng.random() < 0.5:
        a, b = b, a
    fig = fig_geo("right_triangle", "Right triangle ABC", f"Right triangle ABC with the right angle at C. Leg CB is {a}, hypotenuse AB is {c}, and leg CA is labelled x.",
                  [["CB", str(a)], ["AB", str(c)]], a=a, b=b, labels={"horizontal": str(a), "vertical": "x", "hypotenuse": str(c)},
                  vertex_labels=["A", "B", "C"], not_to_scale=True)
    return Draft("pyth_leg", "right_triangles", GEO, "medium", "In the figure shown, triangle ABC is a right triangle with the right angle at C. What is the value of x?",
                 fig, str(b),
                 [(str(c - a), None, "The hypotenuse and leg were subtracted instead of using squares.", f"x² + {a}² = {c}²", "concept"),
                  (str(c * c + a * a), "pyth.forgot_root", "Squares were added and the root left out, treating the hypotenuse as a leg.", f"x² = {c}² − {a}²", "concept"),
                  (str(int(math.isqrt(c * c + a * a))), "gen.triangles.hypotenuse_used_as_leg", "The hypotenuse was treated as a leg.", f"x² + {a}² = {c}²", "concept"),
                  (str(b + 2), None, "The root was estimated instead of computed.", f"x = √({c * c - a * a}) = {b}", "slip")],
                 [f"The hypotenuse is {c} and one leg is {a}.", f"x² + {a}² = {c}²", f"x² = {c * c} − {a * a} = {c * c - a * a}", f"x = {b}"],
                 True, "pyth_leg")


def t_trig_ratio(rng: random.Random) -> Draft:
    a0, b0, c0 = rng.choice(TRIPLES[:6])
    a, b, c = a0, b0, c0
    if rng.random() < 0.5:
        a, b = b, a
    fn = rng.choice(["sin", "cos", "tan"])
    # angle theta at B: opposite = CA (vertical, b), adjacent = CB (horizontal, a), hypotenuse AB (c)
    right = {"sin": Fraction(b, c), "cos": Fraction(a, c), "tan": Fraction(b, a)}[fn]
    fig = fig_geo("right_triangle", "Right triangle ABC", f"Right triangle ABC with the right angle at C. Side CB is {a}, side CA is {b}, side AB is {c}, and angle B is marked θ.",
                  [["CB", str(a)], ["CA", str(b)], ["AB", str(c)]], a=a, b=b, labels={"horizontal": str(a), "vertical": str(b), "hypotenuse": str(c)},
                  vertex_labels=["A", "B", "C"], angle={"at": "B", "text": "θ"}, not_to_scale=True)
    other = {"sin": Fraction(a, c), "cos": Fraction(b, c), "tan": Fraction(a, b)}[fn]
    recip = {"sin": Fraction(c, b), "cos": Fraction(c, a), "tan": Fraction(a, b)}[fn]
    third = {"sin": Fraction(b, a), "cos": Fraction(a, b), "tan": Fraction(b, c)}[fn]
    why_other = {"sin": "This is cos θ: it uses the side adjacent to θ.", "cos": "This is sin θ: it uses the side opposite θ.", "tan": "The opposite and adjacent sides were swapped."}[fn]
    return Draft("trig_ratio", "trigonometry", GEO, "easy", f"In the figure shown, triangle ABC is a right triangle with the right angle at C. What is the value of {fn} θ?", fig, fr(right),
                 [(fr(other), "gen.trigonometry.cosine_tangent_confusion", why_other, f"{fn} θ uses the {'opposite and hypotenuse' if fn == 'sin' else 'adjacent and hypotenuse' if fn == 'cos' else 'opposite and adjacent'} sides.", "concept"),
                  (fr(recip), "gen.trig.reciprocal_sine", "The ratio was inverted.", "Put the named side first, over the other.", "slip"),
                  (fr(third), None, "The wrong pair of sides was used.", f"{fn} θ = {'opposite/hypotenuse' if fn == 'sin' else 'adjacent/hypotenuse' if fn == 'cos' else 'opposite/adjacent'}", "concept")],
                 ["Relative to θ at B: the opposite side is CA, the adjacent side is CB, and the hypotenuse is AB.",
                  f"opposite = {b}, adjacent = {a}, hypotenuse = {c}",
                  f"{fn} θ = {'opposite/hypotenuse' if fn == 'sin' else 'adjacent/hypotenuse' if fn == 'cos' else 'opposite/adjacent'} = {fr(right)}"],
                 False, "trig_ratio")


def t_trig_side(rng: random.Random) -> Draft:
    a0, b0, c0 = rng.choice(TRIPLES[:6])
    k = rng.choice([2, 3, 4, 5])
    a, b, c = a0, b0, c0
    if rng.random() < 0.5:
        a, b = b, a
    hyp = c * k
    ans = b * k
    fig = fig_geo("right_triangle", "Right triangle ABC", f"Right triangle ABC with the right angle at C. Side AB is {hyp}, angle B is marked θ, and side CA is labelled x.",
                  [["AB", str(hyp)]], a=a, b=b, labels={"vertical": "x", "hypotenuse": str(hyp)}, vertex_labels=["A", "B", "C"],
                  angle={"at": "B", "text": "θ"}, not_to_scale=True)
    q = f"In the figure shown, triangle ABC is a right triangle with the right angle at C, and sin θ = {b}/{c}. What is the value of x?"
    return Draft("trig_side", "trigonometry", GEO, "hard", q, fig, str(ans),
                 [(str(a * k), "gen.trigonometry.cosine_tangent_confusion", "The adjacent side was found (cosine) instead of the side opposite θ.", f"x = {hyp} · sin θ", "concept"),
                  (fr(Fraction(hyp * c, b)), "gen.trig.inverted_sine_ratio", "The sine ratio was inverted before multiplying.", f"x = {hyp} · {b}/{c}", "slip"),
                  (str(hyp - ans), None, "A difference was taken instead of using the ratio.", f"x/{hyp} = {b}/{c}", "concept"),
                  (str(hyp + ans), None, "The sides were added.", f"x/{hyp} = {b}/{c}", "concept")],
                 [f"CA is opposite θ and AB is the hypotenuse, so sin θ = x/{hyp}.", f"x/{hyp} = {b}/{c}", f"x = {hyp} · {b}/{c} = {ans}"],
                 True, "trig_find_side")


def t_circle_area(rng: random.Random) -> Draft:
    r = rng.choice([2, 3, 4, 5, 6, 7, 8, 9, 10, 12])
    mode = rng.choice(["area", "circ", "diam_area"])
    if mode == "area":
        fig = fig_geo("circle", "Circle with center O", f"A circle with center O and a radius labelled {r}.", [["radius", str(r)]], radius=str(r))
        q, key = f"The circle shown has center O and a radius of {r}. What is the area of the circle, in square units?", pi_text(Fraction(r * r))
        wrong = [(pi_text(Fraction(r)), None, "The radius was not squared.", "A = πr²", "slip"),
                 (pi_text(Fraction(2 * r)), "gen.circle.used_pi_r_for_circumference", "This is the circumference formula, 2πr.", "A = πr²", "concept"),
                 (pi_text(Fraction(r * r, 2)), "gen.circle.half_squared_diameter", "The area was halved.", "A = πr²", "concept"),
                 (pi_text(Fraction(4 * r * r)), None, "The radius was doubled before squaring.", "A = πr², with r given", "slip")]
        sol = [f"The radius is {r}.", f"A = πr² = π · {r}² = {r * r}π"]
    elif mode == "circ":
        fig = fig_geo("circle", "Circle with center O", f"A circle with center O and a radius labelled {r}.", [["radius", str(r)]], radius=str(r))
        q, key = f"The circle shown has center O and a radius of {r}. What is the circumference of the circle, in units?", pi_text(Fraction(2 * r))
        wrong = [(pi_text(Fraction(r * r)), "gen.circle.used_pi_r_for_circumference", "This is the area formula, πr².", "C = 2πr", "concept"),
                 (pi_text(Fraction(r)), None, "The factor 2 was left out.", "C = 2πr", "slip"),
                 (pi_text(Fraction(4 * r)), None, "The radius was doubled twice.", "C = 2πr, with r given", "slip"),
                 (pi_text(Fraction(r * r * 2)), None, "The radius was squared and doubled.", "C = 2πr", "concept")]
        sol = [f"The radius is {r}.", f"C = 2πr = 2π · {r} = {2 * r}π"]
    else:
        d = 2 * r
        fig = fig_geo("circle", "Circle with center O", f"A circle with center O and a diameter labelled {d}.", [["diameter", str(d)]], diameter=str(d))
        q, key = f"The circle shown has center O and a diameter of {d}. What is the area of the circle, in square units?", pi_text(Fraction(r * r))
        wrong = [(pi_text(Fraction(d * d)), "gen.circle.half_squared_diameter", "The diameter was squared instead of the radius.", f"r = {d}/2 = {r}", "concept"),
                 (pi_text(Fraction(d)), None, "This is the circumference, πd.", "A = πr², with r = d/2", "concept"),
                 (pi_text(Fraction(d * d, 2)), None, "The squared diameter was halved instead of finding the radius first.", f"r = {d}/2 = {r}", "concept"),
                 (pi_text(Fraction(r)), None, "The radius was not squared.", "A = πr²", "slip")]
        sol = [f"The diameter is {d}, so the radius is {d}/2 = {r}.", f"A = πr² = π · {r}² = {r * r}π"]
    return Draft("circle_area", "circles", GEO, "easy" if mode != "diam_area" else "medium", q, fig, key, wrong, sol, False, "circle_formula")


def t_sector(rng: random.Random) -> Draft:
    r = rng.choice([4, 5, 6, 8, 9, 10, 12])
    ang = rng.choice([45, 60, 72, 90, 120, 135, 150, 240])
    part = Fraction(ang, 360)
    fig = fig_geo("circle", "Circle with a shaded sector", f"A circle with center O and radius {r}. A sector with a central angle of {ang} degrees is shaded.",
                  [["radius", str(r)], ["central angle", f"{ang}°"]], radius=str(r), sector_deg=ang, sector_label=f"{ang}°")
    area = part * r * r
    wrong = [(pi_text(Fraction(r * r)), "gen.circles.sector_area_missing_half", "The whole circle's area was given; the fraction of the circle was left out.", f"{ang}/360 of πr²", "concept"),
             (pi_text(Fraction(ang, 180) * r * r), "gen.circles.sector_area_missing_half", "The angle was divided by 180 instead of 360.", f"{ang}/360 of πr²", "slip"),
             (pi_text(part * 2 * r), None, "This is the arc length, not the area.", f"A = ({ang}/360) · π · {r}²", "concept"),
             (pi_text(Fraction(ang * r * r, 100)), None, "The angle was used as if it were a percent.", f"{ang}/360 of πr²", "concept")]
    return Draft("sector", "circles", GEO, "hard", f"In the circle shown, O is the center and the radius is {r}. What is the area of the shaded sector, in square units?", fig, pi_text(area), wrong,
                 [f"The shaded sector is {ang}/360 = {fr(part)} of the circle.", f"Area of the circle = π · {r}² = {r * r}π", f"Sector area = {fr(part)} · {r * r}π = {pi_text(area)}"],
                 False, "sector_area")


def t_rect_diag(rng: random.Random) -> Draft:
    a0, b0, c0 = rng.choice(TRIPLES)
    k = rng.choice([1, 2, 3])
    w, h, dd = a0 * k, b0 * k, c0 * k
    if rng.random() < 0.5:
        w, h = h, w
    fig = fig_geo("rectangle", "Rectangle ABCD", f"Rectangle ABCD with width AB = {w} and height BC = {h}. The diagonal AC is drawn and labelled d.",
                  [["AB", str(w)], ["BC", str(h)]], w=w, h=h, labels={"width": str(w), "height": str(h)}, diagonal="d", vertex_labels=["A", "B", "C", "D"], not_to_scale=True)
    return Draft("rect_diag", "right_triangles", GEO, "medium", "Rectangle ABCD is shown. What is the length of diagonal AC, labelled d?", fig, str(dd),
                 [(str(w + h), "pyth.added_legs", "The sides were added instead of using the Pythagorean theorem.", f"d² = {w}² + {h}²", "concept"),
                  (str(w * h), None, "The area was found instead of the diagonal.", f"d² = {w}² + {h}²", "misread"),
                  (str(w * w + h * h), "pyth.forgot_root", "The square root was left out.", f"d = √({w}² + {h}²)", "slip"),
                  (str(2 * (w + h)), None, "The perimeter was found instead of the diagonal.", f"d² = {w}² + {h}²", "misread")],
                 ["The diagonal AC is the hypotenuse of right triangle ABC.", f"d² = {w}² + {h}² = {w * w + h * h}", f"d = {dd}"], True, "pyth_hypotenuse")


def t_parallel(rng: random.Random) -> Draft:
    theta = rng.choice([35, 40, 50, 55, 62, 65, 70, 110, 115, 125, 130, 145])
    val = lambda slot: theta if slot in ("ur", "ll") else 180 - theta                 # noqa: E731
    given_slot, x_slot = rng.choice([("ur", "ur"), ("ur", "ll"), ("ur", "ul"), ("ul", "ur"), ("ll", "ur"), ("ul", "lr"), ("ur", "lr"), ("ll", "ll")])
    giv, x = val(given_slot), val(x_slot)
    same = given_slot == x_slot
    fig = fig_geo("parallel_lines", "Two parallel lines cut by a transversal", f"Parallel lines m and n are cut by a transversal. One angle at line m is labelled {giv} degrees and an angle at line n is labelled x degrees.",
                  [["angle at line m", f"{giv}°"]], theta=theta, line_names=["m", "n"], angles={f"p1_{given_slot}": f"{giv}°", f"p2_{x_slot}": "x°"}, not_to_scale=True)
    wrong_sup = 180 - x
    wrong = [(str(wrong_sup), "angle.assumed_equal" if x != giv else None, "The angles were treated as equal when they add to 180°." if x != giv else "The angles were treated as supplementary when they are equal.",
              "Decide whether the two angles are equal or add to 180° before solving.", "concept"),
             (str(90 - (x if x < 90 else 180 - x)), None, "The angle was subtracted from 90°.", "Parallel lines make angles that are equal or add to 180°.", "concept"),
             (str(x + 10), None, "A slip in the arithmetic.", f"x = {x}", "slip"),
             (str(180 - x + 20), None, "The wrong supplement was used.", f"x = {x}", "concept")]
    return Draft("parallel", "lines_angles", GEO, "easy" if same else "medium", "In the figure shown, line m is parallel to line n. What is the value of x?", fig, str(x), wrong,
                 [f"Line m is parallel to line n, so the marked angles are {'equal' if x == giv else 'supplementary (they add to 180°)'}.",
                  f"x = {giv}" if x == giv else f"x = 180 − {giv} = {x}"], False, "parallel_lines")


def t_tri_third(rng: random.Random) -> Draft:
    a, b = rng.randrange(25, 85, 5), rng.randrange(25, 95, 5)
    if a == b or 180 - a - b < 20:
        return t_tri_third(rng)
    c = 180 - a - b
    fig = fig_geo("triangle", "Triangle PQR", f"Triangle PQR with the angle at P labelled {a} degrees, the angle at Q labelled {b} degrees, and the angle at R labelled x degrees.",
                  [["angle P", f"{a}°"], ["angle Q", f"{b}°"]], angles=[a, b, c], angle_labels=[f"{a}°", f"{b}°", "x°"], vertex_labels=["P", "Q", "R"], not_to_scale=True)
    return Draft("tri_third", "lines_angles", GEO, "easy", "In triangle PQR shown, what is the value of x?", fig, str(c),
                 [(str(a + b), "gen.angles.added_known_angles_for_third", "The two known angles were added; the third angle makes the sum 180°.", "x = 180 − (a + b)", "concept"),
                  (str(180 - a), "gen.triangles.omitted_known_angle", "Only one known angle was subtracted.", f"x = 180 − {a} − {b}", "slip"),
                  (str(360 - a - b), None, "360° was used instead of 180°.", "The angles of a triangle sum to 180°.", "concept")],
                 ["The angles of a triangle add to 180°.", f"x = 180 − {a} − {b} = {c}"], False, "triangle_angle_sum")


def t_isosceles(rng: random.Random) -> Draft:
    v = rng.randrange(20, 150, 2)
    if v == 60:
        return t_isosceles(rng)
    base = (180 - v) // 2 if (180 - v) % 2 == 0 else None
    if base is None:
        return t_isosceles(rng)
    fig = fig_geo("triangle", "Isosceles triangle PQR", f"Triangle PQR with sides QR and RP marked equal. The angle at R is {v} degrees and the angle at Q is labelled x degrees.",
                  [["angle R", f"{v}°"], ["QR and RP", "equal"]], angles=[base, base, v], angle_labels=[None, "x°", f"{v}°"], ticks={"QR": 1, "RP": 1}, vertex_labels=["P", "Q", "R"], not_to_scale=True)
    return Draft("isosceles", "lines_angles", GEO, "medium", "In triangle PQR shown, side QR has the same length as side RP. What is the value of x?", fig, str(base),
                 [(str(180 - v), "gen.triangles.equal_sides_wrong_angle", "The base angles sum was reported as one base angle.", "Each base angle is half of 180° − vertex angle.", "slip"),
                  (str(v // 2), None, "The vertex angle was halved.", f"x = (180 − {v})/2", "concept"),
                  (str(v), "gen.triangles.equal_sides_wrong_angle", "The given angle was reused as a base angle.", "The equal sides meet at R, so the equal angles are at P and Q.", "concept")],
                 ["QR = RP, so the angles opposite them, at P and Q, are equal.", f"x + x + {v} = 180", f"2x = {180 - v}", f"x = {base}"], False, "isosceles_base_angle")


def t_exterior(rng: random.Random) -> Draft:
    a, c = rng.randrange(25, 85, 5), rng.randrange(25, 85, 5)
    if a == c:
        return t_exterior(rng)
    q_ang = 180 - a - c
    fig = fig_geo("triangle", "Triangle PQR with an exterior angle", f"Triangle PQR with the angle at P labelled {a} degrees and the angle at R labelled {c} degrees. Side PQ is extended past Q, forming an exterior angle at Q labelled x degrees.",
                  [["angle P", f"{a}°"], ["angle R", f"{c}°"]], angles=[a, q_ang, c], angle_labels=[f"{a}°", None, f"{c}°"], vertex_labels=["P", "Q", "R"], exterior="x°", not_to_scale=True)
    return Draft("exterior", "lines_angles", GEO, "medium", "In triangle PQR shown, side PQ is extended past Q. What is the value of x?", fig, str(a + c),
                 [(str(q_ang), "gen.triangles.exterior_as_interior", "The interior angle at Q was found; x is the exterior angle.", "x = 180 − (angle Q)", "misread"),
                  (str(a), "gen.triangles.exterior_equals_one_remote", "Only one remote interior angle was used.", "x = sum of both remote interior angles", "concept"),
                  (str(360 - a - c), None, "360° was used instead of 180°.", "The exterior angle equals the sum of the two remote interior angles.", "concept")],
                 [f"The exterior angle equals the sum of the two remote interior angles: x = {a} + {c} = {a + c}.", f"Check: angle Q = 180 − {a} − {c} = {q_ang}, and x = 180 − {q_ang} = {a + c}."],
                 False, "exterior_angle")


# ---------------------------------------------------------------- graphs

def _line_points(rng: random.Random, m: Fraction, b: int, lo: int = -6, hi: int = 6) -> list[tuple[int, int]]:
    xs = [x for x in range(lo, hi + 1) if lo <= m * x + b <= hi and (m * x + b).denominator == 1]
    return [(x, int(m * x + b)) for x in xs]


def _pick_two(rng: random.Random, pts: list[tuple[int, int]]) -> tuple[tuple[int, int], tuple[int, int]] | None:
    if len(pts) < 3:
        return None
    for _ in range(20):
        p, q = rng.sample(pts, 2)
        if abs(p[0] - q[0]) >= 2:
            return (p, q) if p[0] < q[0] else (q, p)
    return None


def _lin(rng: random.Random):
    for _ in range(100):
        m = rng.choice([Fraction(1), Fraction(2), Fraction(3), Fraction(-1), Fraction(-2), Fraction(1, 2), Fraction(-1, 2), Fraction(3, 2), Fraction(-3, 2), Fraction(2, 3), Fraction(-3)])
        b = rng.randint(-4, 4)
        two = _pick_two(rng, _line_points(rng, m, b))
        if two and all(p[0] != 0 for p in two) and abs(b) > 0:
            return m, b, two
    raise RuntimeError("no line")


def _lin_fig(m, b, two, ask: str) -> dict:
    (x1, y1), (x2, y2) = two
    return fig_graph("Graph of a line", f"A line graphed on the xy-plane. The line passes through the labelled points ({x1}, {y1}) and ({x2}, {y2}).",
                     xrange=[-6, 6], yrange=[-6, 6], curves=[{"type": "line", "m": float(m), "b": b}],
                     points=[{"x": x1, "y": y1, "label": f"({x1}, {y1})"}, {"x": x2, "y": y2, "label": f"({x2}, {y2})"}])


def t_slope(rng: random.Random) -> Draft:
    m, b, two = _lin(rng)
    (x1, y1), (x2, y2) = two
    fig = _lin_fig(m, b, two, "slope")
    wrong = [(fr(1 / m), None, "Run over rise was used.", "slope = (y₂ − y₁)/(x₂ − x₁)", "slip"),
             (fr(-m), None, "The sign of the slope was reversed.", "Look at whether the line rises or falls left to right.", "slip"),
             (fr(Fraction(b)), None, "The y-intercept was given instead of the slope.", "slope = change in y over change in x", "misread"),
             (fr(m + 1), None, "A slip in the arithmetic.", "slope = (y₂ − y₁)/(x₂ − x₁)", "slip")]
    return Draft("slope", "linear_functions", ALG, "easy", "The graph of the linear function f is shown in the xy-plane. What is the slope of the graph of y = f(x)?", fig, fr(m), wrong,
                 [f"The graph passes through ({x1}, {y1}) and ({x2}, {y2}).", f"slope = ({y2} - {par(y1)})/({x2} - {par(x1)}) = {y2 - y1}/{x2 - x1} = {fr(m)}"], False, "line_slope")


def t_yint(rng: random.Random) -> Draft:
    m, b, two = _lin(rng)
    fig = _lin_fig(m, b, two, "yint")
    (x1, y1), _ = two
    xint = Fraction(-b) / m
    wrong = [(fr(xint), None, "The x-intercept was given instead of the y-intercept.", "The y-intercept is where x = 0.", "misread"),
             (fr(-b), None, "The sign of the intercept was reversed.", "Read where the line crosses the y-axis.", "slip"),
             (fr(m), None, "The slope was given instead of the y-intercept.", "The y-intercept is the value of y when x = 0.", "misread"),
             (fr(Fraction(y1)), None, "The y-coordinate of a labelled point was used.", "The y-intercept is where x = 0.", "misread")]
    return Draft("yint", "linear_functions", ALG, "medium", "The graph of the linear function f is shown in the xy-plane. What is the y-intercept of the graph of y = f(x)?", fig, str(b), wrong,
                 [f"The slope is {fr(m)} from the two labelled points.", f"Using ({x1}, {y1}): {y1} = {fr(m)}({x1}) + b, so b = {y1} - {par(int(m * x1)) if (m * x1).denominator == 1 else fr(m * x1)} = {b}.", f"The graph crosses the y-axis at (0, {b})."], False, "line_intercept")


def t_line_value(rng: random.Random) -> Draft:
    m, b, two = _lin(rng)
    fig = _lin_fig(m, b, two, "value")
    xs = [x for x in range(-6, 7) if x not in (two[0][0], two[1][0], 0) and (m * x + b).denominator == 1 and -6 <= m * x + b <= 6]
    if not xs:
        return t_line_value(rng)
    x = rng.choice(xs)
    ans = int(m * x + b)
    return Draft("line_value", "linear_functions", ALG, "medium", f"The graph of the linear function f is shown in the xy-plane. What is the value of f({x})?", fig, str(ans),
                 [(str(x), None, "The input was reported as the output.", "f(x) is the y-value at that x.", "misread"),
                  (str(-ans), None, "The sign was reversed.", "Read the y-value where x is " + str(x), "slip"),
                  (str(int(b)), None, "The y-intercept was given.", f"Find y when x = {x}, not x = 0.", "misread"),
                  (str(ans + 1), None, "One grid square off.", f"Equation y = {fr(m)}x + {b}", "slip")],
                 [f"The slope is {fr(m)} and the y-intercept is {b}, so f(x) = {_eq(m, b)[4:]}.", f"f({x}) = {fr(m)}({x}) + ({b}) = {ans}"], False, "line_evaluate")


def _eq(m: Fraction, b: int) -> str:
    ms = "" if m == 1 else "-" if m == -1 else fr(m) if m.denominator == 1 else f"({fr(m)})"
    return "y = " + add_term(f"{ms}x", b)


def t_line_equation(rng: random.Random) -> Draft:
    m, b, two = _lin(rng)
    fig = _lin_fig(m, b, two, "eq")
    wrong = [(_eq(Fraction(b), int(m)) if m.denominator == 1 else _eq(Fraction(b), 0), None, "The slope and the y-intercept were swapped.", "y = mx + b: m is the slope, b is where the line crosses the y-axis.", "concept"),
             (_eq(m, -b), None, "The sign of the y-intercept was reversed.", "Read the y-intercept from the graph.", "slip"),
             (_eq(-m, b), None, "The sign of the slope was reversed.", "Decide whether the line rises or falls left to right.", "slip")]
    return Draft("line_eq", "linear_functions", ALG, "hard", "Which of the following is an equation of the line shown in the xy-plane?", fig, _eq(m, b), wrong,
                 [f"The slope is {fr(m)} and the line crosses the y-axis at {b}.", _eq(m, b)], False, "line_equation")


def _par(rng: random.Random):
    for _ in range(100):
        h = rng.randint(-3, 4)
        k = rng.randint(-5, -1)
        a = rng.choice([1, 1, 2, -1, 1])
        a = abs(a) if k < 0 else a
        r = rng.choice([1, 2, 3])
        if a == 1 and rng.random() < 0.8:
            k = -r * r
        elif a == 2:
            k = -2 * r * r
        else:
            continue
        if -6 <= k <= 6 and -4 <= h - r and h + r <= 8:
            return a, h, k, r
    raise RuntimeError("no parabola")


def t_vertex_x(rng: random.Random) -> Draft:
    a, h, k, r = _par(rng)
    x1, x2 = h - r, h + r
    fig = fig_graph("Graph of a parabola", f"A parabola opening upward that crosses the x-axis at ({x1}, 0) and ({x2}, 0).", xrange=[min(-2, x1 - 2), max(8, x2 + 2)], yrange=[-8, 6] if k >= -6 else [-10, 6],
                    curves=[{"type": "parabola", "a": a, "h": h, "k": k}],
                    points=[{"x": x1, "y": 0, "label": f"({x1}, 0)"}, {"x": x2, "y": 0, "label": f"({x2}, 0)"}])
    return Draft("vertex_x", "nonlinear_functions", ADV, "medium", "The graph of the quadratic function f is shown in the xy-plane. What is the x-coordinate of the vertex of the graph?", fig, str(h),
                 [(str(k), "gen.nonlinear_functions.vertex_value_as_input", "The y-coordinate (minimum value) was given instead of the x-coordinate.", "The vertex lies on the axis of symmetry, halfway between the x-intercepts.", "misread"),
                  (str(x2 - x1), None, "The distance between the intercepts was found.", "Take the midpoint, not the difference.", "concept"),
                  (str(x1 + x2), None, "The intercepts were added without halving.", "Midpoint = (sum)/2", "slip"),
                  (str(h + 1), None, "One unit off the axis of symmetry.", f"({x1} + {x2})/2 = {h}", "slip")],
                 ["A parabola is symmetric about the vertical line through its vertex.", f"The x-intercepts are {x1} and {x2}, so the vertex is halfway between them.", f"x = ({x1} + {x2})/2 = {h}"], False, "parabola_axis")


def t_vertex_min(rng: random.Random) -> Draft:
    a, h, k, r = _par(rng)
    x1, x2 = h - r, h + r
    fig = fig_graph("Graph of a parabola", f"A parabola opening upward with its vertex labelled ({h}, {k}) and crossing the x-axis at ({x1}, 0) and ({x2}, 0).",
                    xrange=[min(-2, x1 - 2), max(8, x2 + 2)], yrange=[-8, 6] if k >= -6 else [-10, 6], curves=[{"type": "parabola", "a": a, "h": h, "k": k}],
                    points=[{"x": h, "y": k, "label": f"({h}, {k})"}, {"x": x1, "y": 0, "label": f"({x1}, 0)"}, {"x": x2, "y": 0, "label": f"({x2}, 0)"}])
    wrong = [(par_eq(a, -h, k), "gen.nonlinear_functions.center_sign_in_cube", "The sign of h was wrong: in vertex form the factor is (x - h).", "y = a(x - h)^2 + k", "slip"),
             (par_eq(a, h, -k), None, "The sign of k was wrong.", "y = a(x - h)^2 + k, with the vertex (h, k)", "slip"),
             (par_eq(a, k, h) if -9 < k < 9 else par_eq(a, h, k + 1), None, "h and k were swapped.", "The vertex is (h, k): h goes inside the bracket, k outside.", "concept"),
             (par_eq(a + 1 if a > 0 else a - 1, h, k), None, "The vertex matches, but the curve does not pass through the labelled intercepts with this a.", f"Use an intercept, ({x1}, 0), to find a.", "concept")]
    return Draft("vertex_eq", "nonlinear_functions", ADV, "hard", "The graph of the quadratic function f is shown in the xy-plane. Which of the following equations defines f?",
                 fig, par_eq(a, h, k), wrong,
                 [f"The vertex is ({h}, {k}), so f(x) = a(x - {h})^2 + ({k}).".replace("- -", "+ ").replace("(x - 0)", "x"),
                  f"The graph passes through ({x1}, 0): 0 = a({x1 - h})^2 + ({k}), so a = {a}.", par_eq(a, h, k)], False, "vertex_form")


def t_system_count(rng: random.Random) -> Draft:
    a, h, k, r = _par(rng)
    c = rng.choice([k - 1, k, k + 2, k + 4])
    if a == 1:
        n = 0 if c < k else 1 if c == k else 2
    else:
        n = 0 if c < k else 1 if c == k else 2
    fig = fig_graph("A parabola and a horizontal line", f"A parabola opening upward with its vertex at ({h}, {k}), and the horizontal line y = {c}.", xrange=[min(-2, h - 5), max(8, h + 5)], yrange=[-8, 8],
                    curves=[{"type": "parabola", "a": a, "h": h, "k": k}, {"type": "line", "m": 0.0, "b": c}], points=[{"x": h, "y": k, "label": f"({h}, {k})"}])
    return Draft("system_count", "nonlinear_functions", ADV, "hard", f"The graph of a quadratic function and the line y = {c} are shown in the xy-plane. How many solutions does the system of the quadratic function and the line have?", fig, str(n),
                 [(str(x), None, "Intersections were miscounted from the picture.", "Count the points where the line meets the parabola.", "misread") for x in (0, 1, 2, 3) if x != n] + [("4", None, "More intersections than a parabola and a line can have.", "A line meets a parabola at most twice.", "concept")],
                 [f"The lowest point of the parabola is y = {k}.", f"The line y = {c} is {'below' if c < k else 'at the same height as' if c == k else 'above'} the vertex.", f"It meets the parabola {n} time{'s' if n != 1 else ''}."], False, "system_count")


def t_scatter_predict(rng: random.Random) -> Draft:
    slope = rng.choice([2, 3, 4, 5])
    a0 = rng.choice([4, 6, 8, 10])
    xs = list(range(1, 9))
    pts = []
    for x in xs:
        j = rng.choice([-slope // 2 - 1, -1, 0, 1, slope // 2 + 1])
        pts.append({"x": x, "y": a0 + slope * x + j})
    px = rng.choice([4, 6, 9, 10])
    pred = a0 + slope * px
    spec_title = "Scatterplot with a line of best fit"
    spec = {"kind": "scatter", "title": spec_title, "points": pts, "trend": [a0, slope], "x_label": "Weeks of practice", "y_label": "Problems solved correctly",
            "x_from_zero": True, "y_from_zero": True}
    fig = charts.figure({**spec, "points": pts})
    fig["alt"] = (f"Scatterplot of weeks of practice (horizontal) against problems solved correctly (vertical), with a line of best fit that rises about {slope} problems per week and meets the vertical axis near {a0}. "
                  "The data table below lists every point.")
    q = (f"The scatterplot shows the number of problems a student solved correctly after each of 8 weeks of practice, with a line of best fit. "
         f"The equation of the line of best fit is y = {a0} + {slope}x. According to the line of best fit, about how many problems will the student solve correctly after {px} weeks?")
    return Draft("scatter_predict", "linear_functions", ALG, "medium", q, fig, str(pred),
                 [(str(a0 + slope), None, "The weekly gain was added once, not for every week.", "Substitute the number of weeks for x.", "slip"),
                  (str(slope * px), None, "The starting value was left out.", f"y = {a0} + {slope}({px})", "slip"),
                  (str(a0 * px + slope), None, "The coefficients were swapped.", f"y = {a0} + {slope}x, with x = {px}", "concept"),
                  (str(pred + slope), None, "One week too many.", f"y = {a0} + {slope}({px})", "slip")],
                 [f"Substitute x = {px} into y = {a0} + {slope}x.", f"y = {a0} + {slope} · {px} = {pred}"], False, "scatter_predict")


def t_bar_median(rng: random.Random) -> Draft:
    cats = [str(i) for i in range(1, 8)]
    n_total = 0
    for _ in range(100):
        vals = [rng.randint(1, 9) for _ in cats]
        n_total = sum(vals)
        if n_total % 2 == 1:
            break
    seq = [int(c) for c, v in zip(cats, vals) for _ in range(v)]
    med = sorted(seq)[n_total // 2]
    mode_vals = [int(cats[i]) for i, v in enumerate(vals) if v == max(vals)]
    mean = Fraction(sum(int(c) * v for c, v in zip(cats, vals)), n_total)
    spec = {"kind": "bar", "title": "Number of students at each quiz score", "categories": cats, "series": [{"name": "Students", "values": vals}],
            "x_label": "Quiz score", "y_label": "Number of students", "labels": True}
    fig = charts.figure(spec)
    wrong = [(str(mode_vals[0]), None, "The mode (tallest bar) was given.", f"Find the middle of the {n_total} scores in order.", "concept"),
             (str(round(float(mean), 1)), None, "The mean was given.", "The median is the middle value.", "concept"),
             (str(int(cats[len(cats) // 2])), None, "The middle category was used without counting students.", f"The middle score is the {ordinal((n_total + 1) // 2)} of {n_total}.", "concept"),
             (str(med + 1 if med < 7 else med - 1), None, "Off by one score.", f"The {ordinal((n_total + 1) // 2)} score is {med}.", "slip")]
    return Draft("bar_median", "center_spread", PSDA, "hard", "The bar graph shows the quiz scores of the students in a class. What is the median quiz score?", fig, str(med), wrong,
                 [f"There are {n_total} students, so the median is the {ordinal((n_total + 1) // 2)} score in order.", f"Counting up the bars, the {ordinal((n_total + 1) // 2)} score is {med}."], False, "median_from_frequency")


TEMPLATES: list[tuple[str, Any, int]] = [
    ("pyth_hyp", t_pyth_hyp, 26), ("pyth_leg", t_pyth_leg, 24), ("trig_ratio", t_trig_ratio, 28), ("trig_side", t_trig_side, 22),
    ("circle_area", t_circle_area, 30), ("sector", t_sector, 24), ("rect_diag", t_rect_diag, 18), ("parallel", t_parallel, 32),
    ("tri_third", t_tri_third, 14), ("isosceles", t_isosceles, 16), ("exterior", t_exterior, 16),
    ("slope", t_slope, 24), ("yint", t_yint, 22), ("line_value", t_line_value, 22), ("line_eq", t_line_equation, 22),
    ("vertex_x", t_vertex_x, 18), ("vertex_eq", t_vertex_min, 14), ("system_count", t_system_count, 14),
    ("scatter_predict", t_scatter_predict, 20), ("bar_median", t_bar_median, 24),
]


def generate() -> list[dict]:
    rng = random.Random(SEED)
    items, seen = [], set()
    for tid, fn, count in TEMPLATES:
        made, tries = 0, 0
        while made < count and tries < count * 30:
            tries += 1
            d = fn(rng)
            fp = (d.question, json.dumps(d.figure["spec"], sort_keys=True))
            if fp in seen:
                continue
            item = build(d, made + 1, rng)
            if item is None:
                continue
            seen.add(fp)
            items.append(item)
            made += 1
        if made < count * 0.6:                      # a template that cannot make distinct items is a bug; a few fewer is not
            raise RuntimeError(f"template {tid}: only {made} of {count} distinct items")
        print(f"  {tid:16} {made:3} items")
    return items


def main() -> int:
    items = generate()
    OUT.write_text("".join(json.dumps(i, ensure_ascii=False, sort_keys=True) + "\n" for i in items), encoding="utf-8")
    print(f"wrote {len(items)} items to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
