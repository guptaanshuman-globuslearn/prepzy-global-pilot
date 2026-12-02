"""Twin families for the SAT figure-bank traps (twin coverage, 2 Dec 2026).

The figure bank (seed_gen_sat_figures, cartridges/sat_math/generated/figures2026.jsonl) diagnoses seven
(skill, misconception) pairs that no template family set, so a student who made one of those mistakes got no fresh
twin. Each family here sets that exact trap in words (every measure the figure carried is stated in the stem, so no
figure is needed), computes the key from its parameters and computes each named distractor by following the wrong
path the misconception names. tests/test_v22_math_coverage.py checks every family over 60 seeds: the key grades
correct and each trap grades to its own misconception.
"""
from __future__ import annotations

from fractions import Fraction

from prepzy_check import misconceptions as mc
from prepzy_check.templates import LETTERS_SAT, TEMPLATES, Template, _choices, num

GEO = "Geometry and Trigonometry"
NAMES = ["PQR", "ABC", "JKL", "XYZ", "DEF", "LMN", "RST"]


def _pi(coef: Fraction | int) -> str:
    """12π, π, 50π/3: a multiple of π as the SAT writes it."""
    c = Fraction(coef)
    head = "" if c.numerator == 1 else str(c.numerator)
    return f"{head}π" if c.denominator == 1 else f"{head}π/{c.denominator}"


def _rad(k: int, m: int) -> str:
    """k√m with the square factors of m moved out (k√1 is k)."""
    out, rest = k, m
    f = 2
    while f * f <= rest:
        while rest % (f * f) == 0:
            out, rest = out * f, rest // (f * f)
        f += 1
    if rest == 1:
        return str(out)
    return f"√{rest}" if out == 1 else f"{out}√{rest}"


def _trap(m_id: str, answer: str, why: str, corrected: str) -> dict:
    return {"answer": answer, "error_type": mc.LIBRARY[m_id].error_type, "why": why, "corrected_step": corrected,
            "trap_values": [], "misconception": m_id}


def _mc(rng, q: str, key: str, traps: list[tuple[str, str, str, str]], fillers: list[str], solution: list[str],
        faster: str | None = None):
    """A 4-choice SAT item: the key, each named wrong answer (misconception, value, why, corrected step) and fillers.
    A wrong value equal to the key or to an earlier trap is dropped, so every wrong answer names one mistake."""
    kept, seen = [], {key}
    for m, v, why, step in traps:
        if v not in seen:
            kept.append((m, v, why, step))
            seen.add(v)
    choices, at = _choices(rng, [key] + [t[1] for t in kept], LETTERS_SAT, [f for f in fillers if f not in seen])
    item = {"question": q, "choices": choices, "answer": {"choice": at[key]},
            "solution": [*solution, f"Answer: {at[key]}"],
            "traps": [_trap(m, at[v], why, step) for m, v, why, step in kept if v in at]}
    if faster:
        item["faster_method"] = faster
    cases = [("clean", [f"Answer: {at[key]}"], None, None)]
    cases += [("flawed", [f"Answer: {t['answer']}"], 0, t["misconception"]) for t in item["traps"]]
    return item, cases


# ---------------------------------------------------------------------- circles
def circumference(rng):
    """gen.circle.used_pi_r_for_circumference: C = 2πr written as πr."""
    r = rng.randint(3, 18)
    given = rng.choice(["radius", "diameter"])
    thing, unit = rng.choice([("circle", "units"), ("circular garden", "meters"), ("circular track", "meters"),
                              ("circular rug", "feet"), ("circular pond", "yards")])
    size = f"a radius of {r}" if given == "radius" else f"a diameter of {2 * r}"
    q = f"A {thing} has {size} {unit}. What is the circumference of the {thing}, in {unit}?"
    if thing == "circle":
        q = f"A circle has {size}. What is the circumference of the circle?"
    key = _pi(2 * r)
    sol = ([f"The diameter is {2 * r}, so the radius is {r}."] if given == "diameter" else [f"The radius is {r}."]) + \
        [f"C = 2πr = 2π · {r} = {key}"]
    traps = [("gen.circle.used_pi_r_for_circumference", _pi(r),
              f"πr = {_pi(r)} leaves out the factor 2: the circumference is 2πr.", f"C = 2π · {r} = {key}")]
    return _mc(rng, q, key, traps, [_pi(r * r), _pi(4 * r), _pi(2 * r * r), _pi(Fraction(r * r, 2))], sol,
               "Circumference is π times the diameter.")


def sector_area(rng):
    """gen.circles.sector_area_missing_half: the ½ in A = ½·r·(arc) or A = ½·r²·θ left out."""
    if rng.random() < 0.5:
        r = rng.randint(3, 16)
        L = rng.randint(2, 20)
        if (r * L) % 2:
            L += 1
        unit = rng.choice(["centimeters", "inches", "meters"])
        q = (f"A sector of a circle has a radius of {r} {unit} and an arc length of {L} {unit}. What is the area "
             f"of the sector, in square {unit}?")
        key = num(Fraction(r * L, 2))
        sol = ["A sector is the fraction (arc length)/(circumference) of the circle: A = (L/(2πr)) · πr² = ½ · r · L.",
               f"A = ½ · {r} · {L} = {key}"]
        traps = [("gen.circles.sector_area_missing_half", num(r * L),
                  f"r · L = {r * L} leaves out the factor ½: the sector area is ½ · r · L.", f"A = ½ · {r} · {L} = {key}")]
        fillers = [num(Fraction(r * L, 4)), num(r * L + r), num(Fraction(L * L, 2)), num(Fraction(r * r, 2))]
        return _mc(rng, q, key, traps, fillers, sol, "Think of the sector as a 'triangle' with base L and height r.")
    r = rng.randint(3, 12)
    ang = rng.choice([20, 30, 36, 40, 45, 60, 72, 80, 90, 100, 120, 135, 150])
    part = Fraction(ang, 360)
    q = f"A circle has a radius of {r}. What is the area of a sector of this circle with a central angle of {ang}°?"
    key = _pi(part * r * r)
    sol = [f"The sector is {ang}/360 = {num(part)} of the circle.", f"Area of the circle = π · {r}² = {r * r}π",
           f"Sector area = {num(part)} · {r * r}π = {key}"]
    traps = [("gen.circles.sector_area_missing_half", _pi(2 * part * r * r),
              f"Dividing {ang} by 180 (or using r²θ without the ½) doubles the sector: the area is ½ · r² · θ.",
              f"A = ({ang}/360) · π · {r}² = {key}")]
    fillers = [_pi(r * r), _pi(part * 2 * r), _pi(part * r), _pi(part * r * r + 1)]
    return _mc(rng, q, key, traps, fillers, sol)


# ---------------------------------------------------------------------- lines and angles
def isosceles(rng):
    """gen.triangles.equal_sides_wrong_angle: the equal angles are opposite the equal sides, not next to them."""
    P, Q, R = rng.choice(NAMES)
    if rng.random() < 0.5:
        v = rng.randrange(20, 160, 2)
        while v in (60, 90):
            v = rng.randrange(20, 160, 2)
        base = (180 - v) // 2
        q = (f"In triangle {P}{Q}{R}, side {Q}{R} has the same length as side {R}{P}, and angle {R} measures {v}°. "
             f"What is the measure, in degrees, of angle {Q}?")
        key = str(base)
        sol = [f"{Q}{R} = {R}{P}, so the angles opposite them, at {P} and {Q}, are equal.", f"x + x + {v} = 180",
               f"x = ({180} − {v})/2 = {base}"]
        traps = [("gen.triangles.equal_sides_wrong_angle", str(v),
                  f"Angle {R} sits between the equal sides; it is not equal to angle {Q}. The equal angles are at "
                  f"{P} and {Q}, opposite the equal sides.", f"angle {Q} = (180 − {v})/2 = {base}"),
                 ("gen.triangles.equal_sides_wrong_angle", str(180 - v),
                  f"180 − {v} = {180 - v} is the two equal angles at {P} and {Q} together; each is half of it.",
                  f"angle {Q} = {180 - v}/2 = {base}")]
        fillers = [str(v // 2), str(base + 10), str(180 - base), str(90 - v // 2 + 5)]
    else:
        b = rng.randint(25, 85)
        while b in (45, 60) or 180 - 2 * b == b:
            b = rng.randint(25, 85)
        top = 180 - 2 * b
        q = (f"In triangle {P}{Q}{R}, side {Q}{R} has the same length as side {R}{P}, and angle {P} measures {b}°. "
             f"What is the measure, in degrees, of angle {R}?")
        key = str(top)
        sol = [f"{Q}{R} = {R}{P}, so the angles opposite them, at {P} and {Q}, are equal: angle {Q} = {b}°.",
               f"angle {R} = 180 − {b} − {b} = {top}"]
        wrong_half = Fraction(180 - b, 2)
        traps = [("gen.triangles.equal_sides_wrong_angle", str(b),
                  f"Angle {R} is between the equal sides; the angle equal to angle {P} is angle {Q}, opposite side "
                  f"{R}{P}.", f"angle {R} = 180 − 2 · {b} = {top}")]
        if wrong_half.denominator == 1:
            traps.append(("gen.triangles.equal_sides_wrong_angle", str(int(wrong_half)),
                          f"This treats {P} as the angle between the equal sides and splits the rest equally; the "
                          f"equal angles are at {P} and {Q}.", f"angle {R} = 180 − 2 · {b} = {top}"))
        fillers = [str(180 - b), str(2 * b), str(top + 10), str(90 - b + 40)]
    return _mc(rng, q, key, traps, fillers, sol, "Equal sides face equal angles.")


def exterior(rng):
    """gen.triangles.exterior_equals_one_remote and gen.triangles.exterior_as_interior."""
    P, Q, R = rng.choice(NAMES)
    S = rng.choice([c for c in "SUVWT" if c not in (P, Q, R)])
    a, c = rng.randrange(24, 86), rng.randrange(24, 86)
    while a == c or a + c >= 160 or abs(a - c) < 3:
        a, c = rng.randrange(24, 86), rng.randrange(24, 86)
    q = (f"In triangle {P}{Q}{R}, angle {P} measures {a}° and angle {R} measures {c}°. Side {P}{Q} is extended past "
         f"{Q} to point {S}. What is the measure, in degrees, of angle {R}{Q}{S}?")
    key = str(a + c)
    inner = 180 - a - c
    sol = [f"Angle {R}{Q}{S} is the exterior angle at {Q}; it equals the sum of the two remote interior angles.",
           f"angle {R}{Q}{S} = {a} + {c} = {a + c}", f"Check: angle {Q} = 180 − {a} − {c} = {inner}, and "
           f"180 − {inner} = {a + c}."]
    one = rng.choice([a, c])
    traps = [("gen.triangles.exterior_as_interior", str(inner),
              f"{inner}° is the interior angle at {Q}; angle {R}{Q}{S} is the exterior angle next to it.",
              f"angle {R}{Q}{S} = 180 − {inner} = {a + c}"),
             ("gen.triangles.exterior_equals_one_remote", str(one),
              "An exterior angle equals the sum of BOTH remote interior angles, not one of them.",
              f"angle {R}{Q}{S} = {a} + {c} = {a + c}")]
    return _mc(rng, q, key, traps, [str(360 - a - c), str(a + c + 10), str(abs(a - c)), str(180 - one)], sol,
               "Exterior angle = sum of the two remote interior angles.")


def missing_known_angle(rng):
    """gen.triangles.omitted_known_angle: the given numerical angle left out of the 180° sum."""
    P, Q, R = rng.choice(NAMES)
    if rng.random() < 0.5:
        k = rng.choice([1, 2, 3, 4, 5, 8])        # angles x and kx: (180 − a) and 180 must both split into k + 1
        n = k + 1
        a = n * rng.randint(max(2, 20 // n + 1), (150 // n))
        x = Fraction(180 - a, n)
        while a >= 170 or x < 5 or Fraction(180, n).denominator != 1:
            k = rng.choice([1, 2, 3, 4, 5, 8])
            n = k + 1
            a = n * rng.randint(max(2, 20 // n + 1), (150 // n))
            x = Fraction(180 - a, n)
        kx = "x" if k == 1 else f"{k}x"
        q = (f"In triangle {P}{Q}{R}, angle {P} measures {a}°, angle {Q} measures x°, and angle {R} measures {kx}°. "
             f"What is the value of x?")
        key = num(x)
        sol = ["The angles of a triangle add to 180°.", f"{a} + x + {kx} = 180", f"{n}x = {180 - a}", f"x = {key}"]
        traps = [("gen.triangles.omitted_known_angle", num(Fraction(180, n)),
                  f"The {a}° angle at {P} was left out of the sum: x + {kx} = 180 ignores it.",
                  f"{a} + x + {kx} = 180, so x = {key}")]
        fillers = [num(Fraction(360 - a, n)), num(Fraction(180 + a, n)), num(x + 5), num(180 - a)]
    else:
        a, b = rng.randrange(25, 95), rng.randrange(25, 95)
        while a == b or 180 - a - b < 15:
            a, b = rng.randrange(25, 95), rng.randrange(25, 95)
        c = 180 - a - b
        q = f"In triangle {P}{Q}{R}, angle {P} measures {a}° and angle {Q} measures {b}°. What is the measure, in degrees, of angle {R}?"
        key = str(c)
        sol = ["The angles of a triangle add to 180°.", f"angle {R} = 180 − {a} − {b} = {c}"]
        traps = [("gen.triangles.omitted_known_angle", str(180 - a),
                  f"Only the {a}° angle was subtracted; the {b}° angle at {Q} must come off 180° too.",
                  f"angle {R} = 180 − {a} − {b} = {c}")]
        fillers = [str(a + b), str(360 - a - b), str(180 - b), str(c + 10)]
    return _mc(rng, q, key, traps, fillers, sol)


# ---------------------------------------------------------------------- right triangles
def hypotenuse_as_leg(rng):
    """gen.triangles.hypotenuse_used_as_leg: the given hypotenuse put in a leg's place."""
    P, Q, R = rng.choice(NAMES)
    if rng.random() < 0.5:                        # 30°-60°-90°
        s = rng.randint(2, 15)
        h = 2 * s
        ask = rng.choice(["long", "short"])
        if ask == "long":
            q = (f"In right triangle {P}{Q}{R}, angle {R} is a right angle, angle {P} measures 30°, and the hypotenuse "
                 f"{P}{Q} has length {h}. What is the length of side {P}{R}?")
            key = _rad(s, 3)
            sol = [f"In a 30°-60°-90° triangle the sides are s, s√3 and 2s, with 2s the hypotenuse.",
                   f"2s = {h}, so s = {s}", f"{P}{R} is opposite the 60° angle at {Q}: {P}{R} = s√3 = {key}"]
            traps = [("gen.triangles.hypotenuse_used_as_leg", _rad(h, 3),
                      f"{h} is the hypotenuse (2s), not the short leg s: s = {s}.", f"{P}{R} = {s}√3 = {key}")]
            fillers = [str(s), _rad(s, 2), _rad(2 * h, 3), _rad(s, 6)]
        else:
            q = (f"In right triangle {P}{Q}{R}, angle {R} is a right angle, angle {P} measures 30°, and the hypotenuse "
                 f"{P}{Q} has length {h}. What is the length of side {Q}{R}?")
            key = str(s)
            sol = [f"In a 30°-60°-90° triangle the side opposite 30° is half the hypotenuse.", f"{Q}{R} = {h}/2 = {s}"]
            wrong = _rad(h // 3, 3) if h % 3 == 0 else f"{h}√3/3"          # {h}/√3, as if {h} were s√3
            traps = [("gen.triangles.hypotenuse_used_as_leg", wrong,
                      f"{h} was treated as the long leg s√3; it is the hypotenuse 2s.", f"{Q}{R} = {h}/2 = {s}")]
            fillers = [_rad(s, 3), str(h), _rad(s, 2), str(s + 2)]
        return _mc(rng, q, key, traps, fillers, sol, "Hypotenuse = 2 × short leg in a 30°-60°-90° triangle.")
    a0, b0, c0 = rng.choice([(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29), (9, 40, 41)])
    k = rng.randint(1, 4)
    a, b, c = a0 * k, b0 * k, c0 * k
    if rng.random() < 0.5:
        a, b = b, a
    q = (f"In right triangle {P}{Q}{R}, angle {R} is a right angle, {Q}{R} = {a}, and {P}{Q} = {c}. What is the "
         f"length of {P}{R}?")
    key = str(b)
    sol = [f"{P}{Q} is opposite the right angle, so it is the hypotenuse.", f"{P}{R}² + {a}² = {c}²",
           f"{P}{R}² = {c * c} − {a * a} = {b * b}", f"{P}{R} = {b}"]
    traps = [("gen.triangles.hypotenuse_used_as_leg", _rad(1, a * a + c * c),
              f"{c} was used as a leg, but {P}{Q} is opposite the right angle: it is the hypotenuse.",
              f"{P}{R}² = {c}² − {a}² = {b * b}")]
    fillers = [str(c - a), str(c + a), str(b + 1), _rad(1, c * c - a * a + 1)]
    return _mc(rng, q, key, traps, fillers, sol, "The hypotenuse is the side opposite the right angle.")


TEMPLATES.extend([
    Template("circf", "sat_math", "circles", GEO, "multiple_choice", circumference,
             ("gen.circle.used_pi_r_for_circumference",)),
    Template("sectorh", "sat_math", "circles", GEO, "multiple_choice", sector_area,
             ("gen.circles.sector_area_missing_half",)),
    Template("isosw", "sat_math", "lines_angles", GEO, "multiple_choice", isosceles,
             ("gen.triangles.equal_sides_wrong_angle",)),
    Template("extang", "sat_math", "lines_angles", GEO, "multiple_choice", exterior,
             ("gen.triangles.exterior_as_interior", "gen.triangles.exterior_equals_one_remote")),
    Template("trimiss", "sat_math", "lines_angles", GEO, "multiple_choice", missing_known_angle,
             ("gen.triangles.omitted_known_angle",)),
    Template("hypleg", "sat_math", "right_triangles", GEO, "multiple_choice", hypotenuse_as_leg,
             ("gen.triangles.hypotenuse_used_as_leg",)),
])
# used only for the mistake they target: twins.twin_for leaves them out of its untargeted fallback pool
TARGETED_ONLY = frozenset(t.name for t in TEMPLATES[-6:])
