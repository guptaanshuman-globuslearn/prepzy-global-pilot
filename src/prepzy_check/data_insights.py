"""GMAT Data Insights (all five question types) and GRE data-interpretation sets, generated with
every answer computed by code from the data the student sees.

v0.14 banked Data Sufficiency only. This module adds, for GMAT Data Insights:

  * Table Analysis (TA)          a sortable table and three Yes/No statements (all three must
                                 be right, as on the exam)
  * Graphics Interpretation (GI) a chart drawn from data (charts.py) and a statement with two
                                 drop-down blanks
  * Two-Part Analysis (TPA)      two response columns over one option list; a linear system
                                 with a unique solution guarantees exactly one right pair
  * Multi-Source Reasoning (MSR) two or three tabbed sources and a set of three questions that
                                 are always served together (set_id)

and for GRE Quantitative Reasoning, data-interpretation sets: one chart, three questions
(multiple choice, numeric entry, select-all), served together.

Rules, as for every generated item:
  * the key is computed from the stored data; nothing is typed by hand,
  * a statement or option is used only when its truth is decided with a safe margin (no
    "approximately" option sits within a third of a step of the true value, no "greatest"
    statement is used when two rows tie),
  * every wrong option of a multiple-choice question is a named mistake (traps), and
  * all entities are fictional; numbers are generated, so no item copies official material.

    from prepzy_check.data_insights import generate_gmat_di, generate_gre_di
    items = generate_gmat_di(seed=15, per_type=12)
"""
from __future__ import annotations

import random
import statistics
from fractions import Fraction
from typing import Any

from prepzy_check.charts import figure

YES_NO = {"A": "Yes", "B": "No"}
TRUE_FALSE = {"A": "True", "B": "False"}
PLACES = ["Arden", "Belmor", "Carrow", "Dunmere", "Elsby", "Fenwick", "Galloway", "Harrow",
          "Ivel", "Jarrow", "Kelso", "Lindon"]
PROV = {"source": "original_template", "template": "data_insights.v15"}


def _fmt(v: float | Fraction) -> str:
    f = Fraction(v).limit_denominator(1000)
    if f.denominator == 1:
        return f"{f.numerator:,}"
    return f"{float(f):,.2f}".rstrip("0").rstrip(".")


def _level(steps: int) -> str:
    return "easy" if steps <= 1 else "medium" if steps == 2 else "hard"


def _mc(rng: random.Random, key: str, wrongs: list[tuple[str, str, str]], letters: str = "ABCDE"):
    """Choices from the key and (value, misconception, why) wrongs; returns choices, key letter,
    traps. Wrong values equal to the key or to each other are dropped and replaced by fillers
    by the caller, so the option list is always distinct."""
    vals = [key]
    kept = []
    for v, m, w in wrongs:
        if v not in vals:
            vals.append(v)
            kept.append((v, m, w))
        if len(vals) == len(letters):
            break
    if len(vals) != len(letters):
        raise ValueError("not enough distinct options")
    order = list(vals)
    rng.shuffle(order)
    choices = {letters[i]: v for i, v in enumerate(order)}
    at = {v: k for k, v in choices.items()}
    traps = [{"answer": at[v], "error_type": "concept" if m.endswith(("base", "scope", "rule")) else "slip",
              "why": w, "corrected_step": "", "misconception": m} for v, m, w in kept[:len(letters) - 1]
             if m]
    return choices, at[key], traps


def _pad_numeric(key: float, wrongs: list[tuple[str, str, str]], fmt=_fmt, need: int = 4,
                 step: float | None = None) -> list[tuple[str, str, str]]:
    """Top up wrong options with plain numeric neighbours (no misconception) when traps collide."""
    out = list(wrongs)
    have = {fmt(key), *[w[0] for w in out]}
    step = step or max(1, abs(key) * 0.1)
    k = 1
    while len({w[0] for w in out} - {fmt(key)}) < need and k < 40:
        for v in (key + k * step, key - k * step):
            t = fmt(v)
            if v > 0 and t not in have:
                out.append((t, "", ""))
                have.add(t)
        k += 1
    return out


def _blank_item(qid: str, *, area: str, skill: str, question: str, stimulus: dict, prompts: dict,
                options: dict, key: dict, solution: list[str], difficulty: str, task_type: str,
                set_id: str | None = None, set_pos: int | None = None) -> dict:
    stim = dict(stimulus)
    stim["prompts"] = prompts
    stim["options"] = options
    item = {"id": qid, "content_area": area, "skill": skill, "task_type": task_type,
            "answer_format": "multi_blank_choice", "question": question, "choices": {},
            "answer": {"blanks": key}, "solution": solution, "stimulus": stim,
            "difficulty": difficulty, "key_check": {"type": "computed", "method": task_type},
            "provenance": dict(PROV, template=f"data_insights.{task_type}.v15")}
    if set_id:
        item.update(set_id=set_id, set_pos=set_pos)
    return item


# ====================================================================== Table Analysis

_TA_TABLES = [
    ("Branch results for a fictional retail chain, last financial year", "Branch",
     [("Staff", 8, 60, 0), ("Revenue ($ thousands)", 400, 2400, 0), ("Customers (thousands)", 20, 140, 0),
      ("Satisfaction (%)", 62, 97, 0)]),
    ("Field trial of fictional wheat varieties", "Variety",
     [("Yield (bushels per acre)", 30, 95, 1), ("Water used (mm)", 300, 700, 0),
      ("Days to harvest", 95, 150, 0), ("Protein (%)", 9, 16, 1)]),
    ("Fictional regional bus operators, one month", "Operator",
     [("Buses", 12, 90, 0), ("Passengers (thousands)", 80, 900, 0), ("On-time (%)", 70, 98, 0),
      ("Routes", 4, 30, 0)]),
    ("Fictional software releases, one quarter", "Product",
     [("Developers", 3, 40, 0), ("Features shipped", 6, 80, 0), ("Bugs reported", 10, 220, 0),
      ("Uptime (%)", 95, 100, 2)]),
]
_NAMES = {"Branch": PLACES, "Variety": ["Amber", "Brisk", "Cobalt", "Dune", "Ember", "Flint", "Garnet", "Hollow"],
          "Operator": ["Northline", "Riverway", "Hillbus", "Coastal", "Metrolink", "Valleyrun", "Ridgeway", "Lakeside"],
          "Product": ["Atlas", "Beacon", "Cirrus", "Delta", "Echo", "Fable", "Glint", "Harbor"]}


def _distinct_values(rng: random.Random, n: int, lo: float, hi: float, places: int) -> list[float]:
    seen: set[float] = set()
    out = []
    while len(out) < n:
        v = round(rng.uniform(lo, hi), places) if places else rng.randint(int(lo), int(hi))
        if v not in seen:
            seen.add(v)
            out.append(v)
    return out


def _ta_statements(rng: random.Random, names: list[str], cols: list[str], data: dict[str, list[float]]):
    """Candidate (text, truth, explanation, steps) statements computed from the table."""
    out = []
    col = lambda c: [data[n][cols.index(c)] for n in names]  # noqa: E731
    for c1 in cols:
        for c2 in cols:
            if c1 == c2:
                continue
            v1, v2 = col(c1), col(c2)
            top1 = names[v1.index(max(v1))]
            top2 = names[v2.index(max(v2))]
            truth = top1 == top2
            out.append((f"The {names and 'row'} with the greatest {c1.split(' (')[0].lower()} also has the greatest "
                        f"{c2.split(' (')[0].lower()}.".replace("The row", "The " + _ROW[0].lower()),
                        truth, f"Greatest {c1}: {top1}; greatest {c2}: {top2}.", 1))
    for c in cols:
        vals = sorted(col(c))
        med = statistics.median(vals)
        gap = min(abs(a - b) for a, b in zip(vals, vals[1:])) or 1
        thr = med + rng.choice([-1, 1]) * max(gap / 2, abs(med) * 0.02)
        thr = round(thr, 1) if any(v != int(v) for v in vals) else round(thr)
        if thr == med:
            continue
        out.append((f"The median {c.split(' (')[0].lower()} is greater than {_fmt(thr)}.", med > thr,
                    f"Sorted {c}: {', '.join(_fmt(v) for v in vals)}; the median is {_fmt(med)}.", 2))
        k = rng.randint(2, len(vals) - 2)
        cut = sorted(vals, reverse=True)[k - 1]
        thr2 = cut - (cut - sorted(vals, reverse=True)[k]) / 2
        claim = rng.choice([k, k + 1])
        count = sum(v > thr2 for v in vals)
        out.append((f"At least {claim} of the {len(names)} {_ROW[1]} have {c.split(' (')[0].lower()} above "
                    f"{_fmt(round(thr2, 1))}.", count >= claim,
                    f"{count} values of {c} are above {_fmt(round(thr2, 1))}.", 1))
    a, b = rng.sample(names, 2)
    num_c, den_c = rng.sample(cols[:3], 2)
    ra = Fraction(data[a][cols.index(num_c)]).limit_denominator(1000) / Fraction(data[a][cols.index(den_c)]).limit_denominator(1000)
    rb = Fraction(data[b][cols.index(num_c)]).limit_denominator(1000) / Fraction(data[b][cols.index(den_c)]).limit_denominator(1000)
    if ra != rb and abs(ra - rb) / max(ra, rb) > 0.03:
        out.append((f"{a} has a greater ratio of {num_c.split(' (')[0].lower()} to {den_c.split(' (')[0].lower()} "
                    f"than {b} does.", ra > rb,
                    f"{a}: {_fmt(float(ra))}; {b}: {_fmt(float(rb))}.", 3))
    return out


_ROW = ("Row", "rows")


def table_analysis(rng: random.Random, n: int) -> dict:
    global _ROW
    title, row_header, spec = rng.choice(_TA_TABLES)
    names = rng.sample(_NAMES[row_header], 7)
    _ROW = (row_header, {"Branch": "branches", "Variety": "varieties", "Operator": "operators",
                         "Product": "products"}[row_header])
    cols = [c for c, *_ in spec]
    data_cols = [_distinct_values(rng, len(names), lo, hi, pl) for _, lo, hi, pl in spec]
    data = {nm: [data_cols[j][i] for j in range(len(cols))] for i, nm in enumerate(names)}
    cands = _ta_statements(rng, names, cols, data)
    rng.shuffle(cands)
    picked: list = []
    for c in cands:                     # three statements, not all with the same truth value
        if len(picked) < 3 and c[0] not in {p[0] for p in picked}:
            if len(picked) == 2 and picked[0][1] == picked[1][1] == c[1]:
                continue
            picked.append(c)
    key = {str(i + 1): ("A" if p[1] else "B") for i, p in enumerate(picked)}
    table = {"caption": title, "headers": [row_header, *cols],
             "rows": [[nm, *[_fmt(v) for v in data[nm]]] for nm in names], "sortable": True}
    return _blank_item(
        f"gmat-di-ta-15-{n:04d}", area="Table Analysis", skill="di_table_analysis",
        task_type="table_analysis",
        question="For each statement, select Yes if it is true based on the information in the "
                 "table. Otherwise, select No.",
        stimulus={"type": "data_table", "title": title, "table": table,
                  "instruction": "The table can be sorted by any column."},
        prompts={str(i + 1): p[0] for i, p in enumerate(picked)},
        options={str(i + 1): dict(YES_NO) for i in range(len(picked))}, key=key,
        solution=[f"Statement {i + 1}: {p[2]} So {'Yes' if p[1] else 'No'}." for i, p in enumerate(picked)]
        + ["All three statements must be answered correctly to earn credit, as on the exam."],
        difficulty=_level(max(p[3] for p in picked)))


# ====================================================================== Graphics Interpretation

def _closest_option(rng: random.Random, true: float, step: float, count: int = 4, fmt=_fmt,
                    suffix: str = "") -> tuple[dict[str, str], str]:
    """Options on a grid of `step` with the true value nearest one option by a safe margin."""
    k = round(true / step)
    if abs(true - k * step) > step / 3:
        raise ValueError("true value is too close to the midpoint between options")
    start = max(1 if true > 0 else k - count, k - rng.randint(0, count - 1))
    grid = [start + i for i in range(count)]
    if k not in grid:
        grid = [k + i - rng.randint(0, count - 1) for i in range(count)]
        grid = sorted(set(max(0, g) for g in grid))
        while len(grid) < count:
            grid.append(grid[-1] + 1)
    letters = "ABCDE"[:count]
    opts = {letters[i]: f"{fmt(g * step)}{suffix}" for i, g in enumerate(grid)}
    key = letters[grid.index(k)]
    return opts, key


def graphics_interpretation(rng: random.Random, n: int) -> dict:
    kind = rng.choice(["bar", "line", "scatter"])
    if kind == "scatter":
        m = rng.choice([-1, 1])
        pts = []
        xs = rng.sample(range(5, 60), 12)
        b = m * rng.uniform(0.8, 2.2)
        a = rng.randint(10, 60) + (int(-b * 60) if m < 0 else 0)
        for x in xs:
            pts.append({"x": x, "y": round(max(2, a + b * x + rng.uniform(-12, 12)))})
        cut = rng.choice([20, 25, 30, 35, 40])
        pts = [p for p in pts if abs(p["x"] - cut) > 2]        # no point is ambiguous to the eye
        above = sum(p["x"] > cut for p in pts)
        spec = {"kind": "scatter", "title": "Fictional study: hours of practice and test errors" if m < 0
                else "Fictional study: hours of practice and words learned",
                "points": pts, "x_label": "Hours of practice", "y_label": "Errors" if m < 0 else "Words learned"}
        lo = max(0, above - rng.randint(0, 3))
        opts1 = {"ABCD"[i]: str(lo + i) for i in range(4)}
        key1 = "ABCD"[above - lo]
        opts2 = {"A": "positive", "B": "negative", "C": "no clear"}
        key2 = "A" if m > 0 else "B"
        text = (f"Of the people shown, (1) ______ practised for more than {cut} hours, and the graph shows a "
                f"(2) ______ association between hours of practice and {spec['y_label'].lower()}.")
        sol = [f"Count the points to the right of {cut} hours: {above}.",
               f"As hours rise, {spec['y_label'].lower()} tend to {'rise' if m > 0 else 'fall'}: a "
               f"{'positive' if m > 0 else 'negative'} association."]
        steps = 1
    elif kind == "bar":
        years = [str(y) for y in range(2019, 2025)]
        s1 = [rng.randint(2, 9) * 50 for _ in years]
        s2 = [rng.randint(2, 9) * 50 for _ in years]
        names = rng.choice([("Online", "In store"), ("Region North", "Region South"), ("Members", "Guests")])
        spec = {"kind": "bar", "title": "Fictional company: orders by channel (thousands)", "categories": years,
                "series": [{"name": names[0], "values": s1}, {"name": names[1], "values": s2}],
                "y_label": "Orders (thousands)", "x_label": "Year", "labels": True}
        for _ in range(20):
            i = rng.randrange(len(years))
            if s1[i] != s2[i]:
                big, small = max(s1[i], s2[i]), min(s1[i], s2[i])
                pct = (big - small) / small * 100
                try:
                    opts1, key1 = _closest_option(rng, pct, 25, suffix="%")
                    break
                except ValueError:
                    s2[i] += 50
        else:
            raise ValueError("no usable year")
        leader = names[0] if s1[i] > s2[i] else names[1]
        other = names[1] if leader == names[0] else names[0]
        thr = rng.choice([225, 275, 325])
        first = next((y for y, v in zip(years, s1) if v > thr), None)
        if first is None:
            s1[-1] = thr + 75
            first = years[-1]
        spec["series"][0]["values"] = s1
        opts2 = {"ABCD"[j]: y for j, y in enumerate(years[:4] if years.index(first) < 4 else years[2:])}
        key2 = next(k for k, v in opts2.items() if v == first)
        text = (f"In {years[i]}, orders through {leader} exceeded orders through {other} by approximately "
                f"(1) ______, and the first year in which {names[0]} orders exceeded {thr} thousand was (2) ______.")
        sol = [f"{years[i]}: {leader} {big}, {other} {small}; ({big} - {small}) / {small} = {pct:.1f}%, closest to "
               f"{opts1[key1]}.", f"{names[0]} first exceeds {thr} in {first}."]
        steps = 2
    else:
        temps = ["10", "20", "30", "40", "50"]
        r = rng.uniform(1.25, 1.6)
        base = rng.uniform(1.5, 3.0)
        va = [round(base * r ** i, 1) for i in range(5)]
        vb = [round(base * 0.6 * (r - 0.15) ** i, 1) for i in range(5)]
        spec = {"kind": "line", "title": "Fictional experiment: reaction rate by temperature",
                "categories": temps, "series": [{"name": "Catalyst A", "values": va},
                                                 {"name": "Catalyst B", "values": vb}],
                "y_label": "Rate (mL of gas per minute)", "x_label": "Temperature (°C)", "labels": True}
        ratio = va[4] / va[0]
        try:
            opts1, key1 = _closest_option(rng, ratio, 0.5, fmt=lambda v: f"{v:g}")
        except ValueError:
            opts1, key1 = _closest_option(rng, round(ratio * 2) / 2, 0.5, fmt=lambda v: f"{v:g}")
            ratio = round(ratio * 2) / 2
            va[4] = round(va[0] * ratio, 1)
            spec["series"][0]["values"] = va
        gaps = [round(a - b, 1) for a, b in zip(va, vb)]
        widest = temps[gaps.index(max(gaps))]
        opts2 = {"ABCDE"[j]: f"{t} °C" for j, t in enumerate(temps)}
        key2 = "ABCDE"[temps.index(widest)]
        text = ("From 10 °C to 50 °C, the rate with Catalyst A increased by a factor of about (1) ______, and the "
                "difference between the two catalysts' rates was greatest at (2) ______.")
        sol = [f"Catalyst A: {va[0]} at 10 °C and {va[4]} at 50 °C; {va[4]} / {va[0]} ≈ {va[4] / va[0]:.2f}, closest "
               f"to {opts1[key1]}.", f"Differences A - B by temperature: {', '.join(map(str, gaps))}; greatest at {widest} °C."]
        steps = 3                                     # a ratio and a five-way comparison
    return _blank_item(
        f"gmat-di-gi-15-{n:04d}", area="Graphics Interpretation", skill="di_graphics",
        task_type="graphics_interpretation",
        question="Use the drop-down menus to complete each statement so that it is accurate according to "
                 "the information in the graph.",
        stimulus={"type": "graphic", "title": spec["title"], "figure": figure(spec), "text": text},
        prompts={"1": "Blank (1)", "2": "Blank (2)"}, options={"1": opts1, "2": opts2},
        key={"1": key1, "2": key2}, solution=sol, difficulty=_level(steps))


# ====================================================================== Two-Part Analysis

_TPA = [
    ("A stationery shop sells every pen at one price and every notebook at another. {a1} pens and {b1} "
     "notebooks cost ${t1}; {a2} pens and {b2} notebooks cost ${t2}.",
     ("Price of one pen ($)", "Price of one notebook ($)"), ("the price of one pen", "the price of one notebook"), (1, 9)),
    ("Machine P and machine Q each run at a constant rate. Running P for {a1} hours and Q for {b1} hours "
     "fills {t1} boxes; running P for {a2} hours and Q for {b2} hours fills {t2} boxes.",
     ("Boxes per hour, machine P", "Boxes per hour, machine Q"), ("machine P's hourly rate", "machine Q's hourly rate"), (6, 30)),
    ("A theatre sells adult and student tickets at fixed prices. {a1} adult and {b1} student tickets cost "
     "${t1}; {a2} adult and {b2} student tickets cost ${t2}.",
     ("Adult ticket ($)", "Student ticket ($)"), ("the adult ticket price", "the student ticket price"), (5, 40)),
]


def two_part(rng: random.Random, n: int) -> dict:
    stem, cols, short, (lo, hi) = rng.choice(_TPA)
    level = ("easy", "medium", "hard")[n % 3]          # bigger coefficients, harder elimination
    top = {"easy": 3, "medium": 4, "hard": 7}[level]
    while True:
        x, y = rng.sample(range(lo, hi + 1), 2)
        a1, b1, a2, b2 = (rng.randint(2, top) for _ in range(4))
        if a1 * b2 - a2 * b1 != 0:
            break
    t1, t2 = a1 * x + b1 * y, a2 * x + b2 * y
    # distractors: the swapped pair, the values one equation alone allows with the other's
    # neighbours, and plain neighbours; all distinct and positive
    pool = {x, y}
    for v in (y + 1, x - 1, x + 2, y - 2, (t1 - b1 * (y + 1)) / a1 if a1 else 0, x + y):
        if len(pool) >= 6:
            break
        if v and v > 0 and v == int(v) and int(v) not in pool:
            pool.add(int(v))
    k = 3
    while len(pool) < 6:
        pool.add(x + k)
        k += 1
    vals = sorted(pool)
    opts = {"ABCDEF"[i]: str(v) for i, v in enumerate(vals)}
    at = {str(v): k for k, v in opts.items()}
    text = stem.format(a1=a1, b1=b1, t1=t1, a2=a2, b2=b2, t2=t2)
    det = a1 * b2 - a2 * b1
    sol = [f"Let the first quantity be x and the second y: {a1}x + {b1}y = {t1} and {a2}x + {b2}y = {t2}.",
           f"Eliminating gives x = ({t1}·{b2} - {t2}·{b1}) / ({det}) = {x} and y = {y}.",
           f"Check: {a1}·{x} + {b1}·{y} = {t1} and {a2}·{x} + {b2}·{y} = {t2}."]
    return _blank_item(
        f"gmat-di-tpa-15-{n:04d}", area="Two-Part Analysis", skill="di_two_part", task_type="two_part_analysis",
        question=f"{text} Select a value for {short[0]} and a value for {short[1]} that are jointly "
                 "consistent with this information. Make only one selection in each column.",
        stimulus={"type": "two_part", "title": "Two-Part Analysis", "columns": list(cols)},
        prompts={"1": cols[0], "2": cols[1]}, options={"1": dict(opts), "2": dict(opts)},
        key={"1": at[str(x)], "2": at[str(y)]}, solution=sol, difficulty=level)


# ====================================================================== Multi-Source Reasoning

def _msr_delivery(rng: random.Random, n: int) -> list[dict]:
    base = rng.choice([4, 5, 6])
    free_km = rng.choice([3, 5])
    per_km = rng.choice([Fraction(1, 2), Fraction(3, 4), Fraction(1)])
    express = rng.choice([20, 25, 50])
    member_off = rng.choice([2, 3])
    orders = []
    for i in range(6):
        orders.append({"id": f"#{101 + i}", "km": rng.randint(1, 14), "express": rng.random() < 0.5,
                       "member": rng.random() < 0.5})

    def fee(o, base=base):
        f = Fraction(base) + per_km * max(0, o["km"] - free_km)
        if o["express"]:
            f = f * (100 + express) / 100
        if o["member"]:
            f = f - member_off
        return f

    tabs = [
        {"title": "Fee policy", "text":
            f"Every delivery costs a base fee of ${base}. Each kilometre beyond the first {free_km} km adds "
            f"${_fmt(per_km)}. Express deliveries pay {express}% more than the standard fee (base plus distance). "
            f"Members then receive ${member_off} off the total."},
        {"title": "Today's orders", "table": {"caption": "Orders placed today", "headers": ["Order", "Distance (km)", "Express", "Member"],
                                              "rows": [[o["id"], str(o["km"]), "Yes" if o["express"] else "No",
                                                        "Yes" if o["member"] else "No"] for o in orders]}},
        {"title": "Manager's note", "text":
            f"From next month the base fee rises by $1; nothing else in the fee policy changes."},
    ]
    sid = f"gmat-di-msr-15-{n:03d}"
    stim = {"type": "multi_source", "title": "Delivery fees", "sources": tabs}
    # Q1: fee for one express member order (order of operations is the trap)
    o = next((x for x in orders if x["express"] and x["member"] and x["km"] > free_km), None)
    if o is None:
        orders[0].update(express=True, member=True, km=max(orders[0]["km"], free_km + 4))
        stim["sources"][1]["table"]["rows"][0] = [orders[0]["id"], str(orders[0]["km"]), "Yes", "Yes"]
        o = orders[0]
    right = fee(o)
    std = Fraction(base) + per_km * max(0, o["km"] - free_km)
    wrong_order = (std - member_off) * (100 + express) / 100
    no_free = (Fraction(base) + per_km * o["km"]) * (100 + express) / 100 - member_off
    no_member = std * (100 + express) / 100
    money = lambda v: f"${float(v):,.2f}"  # noqa: E731
    wrongs = [(money(wrong_order), "di.msr.order_of_operations",
               "The member discount comes off the total, after the express surcharge, not before it."),
              (money(no_free), "di.msr.missed_condition",
               f"The first {free_km} km are covered by the base fee; only kilometres beyond them are charged."),
              (money(no_member), "di.msr.missed_source",
               "The order table shows this customer is a member, so the member discount applies.")]
    wrongs = _pad_numeric(float(right), wrongs, fmt=money, step=0.5)
    choices, key, traps = _mc(rng, money(right), wrongs)
    q1 = {"id": f"{sid}-1", "content_area": "Multi-Source Reasoning", "skill": "di_msr",
          "task_type": "multi_source_reasoning", "answer_format": "multiple_choice_one",
          "question": f"What is the fee for order {o['id']}?", "choices": choices, "answer": {"choice": key},
          "traps": traps, "stimulus": stim, "set_id": sid, "set_pos": 1, "difficulty": "medium",
          "solution": [f"Standard fee: ${base} + ${_fmt(per_km)} × ({o['km']} - {free_km}) = {money(std)}.",
                       f"Express: {money(std)} × {100 + express}% = {money(std * (100 + express) / 100)}.",
                       f"Member: minus ${member_off} = {money(right)}."],
          "key_check": {"type": "computed", "method": "msr_delivery_fee"},
          "provenance": dict(PROV, template="data_insights.msr_delivery.v15")}
    # Q2: yes/no for three orders against a threshold, computed today
    picks = rng.sample(orders, 3)
    thr = rng.choice([6, 8, 10])
    q2 = _blank_item(
        f"{sid}-2", area="Multi-Source Reasoning", skill="di_msr", task_type="multi_source_reasoning",
        question=f"For each order, select Yes if its fee today is more than ${thr}. Otherwise, select No.",
        stimulus=stim, prompts={str(i + 1): f"Order {p['id']}" for i, p in enumerate(picks)},
        options={str(i + 1): dict(YES_NO) for i in range(3)},
        key={str(i + 1): ("A" if fee(p) > thr else "B") for i, p in enumerate(picks)},
        solution=[f"Order {p['id']}: {money(fee(p))}, so {'Yes' if fee(p) > thr else 'No'}." for p in picks],
        difficulty="medium", set_id=sid, set_pos=2)
    # Q3: after the manager's change, how many of today's orders would cost more than T
    thr3 = rng.choice([7, 9, 11])
    count = sum(fee(x, base + 1) > thr3 for x in orders)
    now = sum(fee(x) > thr3 for x in orders)
    wrongs = [(str(now), "di.msr.missed_source", "This counts today's fees; the manager's note raises the base fee by $1."),
              (str(len(orders) - count), "di.msr.complement", "This counts the orders at or below the threshold."),
              (str(count + 1), "", ""), (str(max(0, count - 1)), "", ""), (str(count + 2), "", ""),
              (str(count + 3), "", "")]
    choices, key, traps = _mc(rng, str(count), wrongs)
    q3 = {"id": f"{sid}-3", "content_area": "Multi-Source Reasoning", "skill": "di_msr",
          "task_type": "multi_source_reasoning", "answer_format": "multiple_choice_one",
          "question": f"After next month's change, how many of today's {len(orders)} orders would have a fee of more than ${thr3}?",
          "choices": choices, "answer": {"choice": key}, "traps": traps, "stimulus": stim,
          "set_id": sid, "set_pos": 3, "difficulty": "hard",
          "solution": [f"With a base fee of ${base + 1}: " + "; ".join(f"{x['id']} {money(fee(x, base + 1))}" for x in orders) + ".",
                       f"{count} of them exceed ${thr3}."],
          "key_check": {"type": "computed", "method": "msr_delivery_count"},
          "provenance": dict(PROV, template="data_insights.msr_delivery.v15")}
    return [q1, q2, q3]


def _msr_scholarship(rng: random.Random, n: int) -> list[dict]:
    gpa_min = rng.choice([3.2, 3.4, 3.5])
    hours_min = rng.choice([20, 30, 40])
    income_max = rng.choice([45, 50, 60])
    names = rng.sample(["Asha", "Bram", "Chen", "Dalia", "Eitan", "Farah", "Goran", "Hana"], 6)
    people = [{"name": nm, "gpa": round(rng.uniform(2.9, 3.95), 2), "hours": rng.randint(5, 60),
               "income": rng.randint(30, 80)} for nm in names]

    def ok(p, h=hours_min):
        return p["gpa"] >= gpa_min and p["hours"] >= h and p["income"] <= income_max

    stim = {"type": "multi_source", "title": "Community scholarship", "sources": [
        {"title": "Eligibility rules", "text":
            f"An applicant is eligible only if all three conditions hold: a grade point average of at least {gpa_min}, "
            f"at least {hours_min} hours of documented community service, and a household income of at most "
            f"${income_max},000."},
        {"title": "Applicants", "table": {"caption": "Applicant summary", "headers": ["Applicant", "GPA", "Service hours", "Household income ($ thousands)"],
                                          "rows": [[p["name"], f"{p['gpa']:.2f}", str(p["hours"]), str(p["income"])] for p in people]}},
        {"title": "Committee email", "text":
            f"Because of a larger donation, the committee may lower the service requirement to {hours_min - 10} hours. "
            "The grade and income conditions will not change."}]}
    sid = f"gmat-di-msr-15-{n:03d}"
    picks = rng.sample(people, 3)
    q1 = _blank_item(f"{sid}-1", area="Multi-Source Reasoning", skill="di_msr", task_type="multi_source_reasoning",
                     question="For each applicant, select Yes if the applicant is eligible under the current rules. Otherwise, select No.",
                     stimulus=stim, prompts={str(i + 1): p["name"] for i, p in enumerate(picks)},
                     options={str(i + 1): dict(YES_NO) for i in range(3)},
                     key={str(i + 1): ("A" if ok(p) else "B") for i, p in enumerate(picks)},
                     solution=[f"{p['name']}: GPA {p['gpa']:.2f}, {p['hours']} hours, ${p['income']},000 → "
                               f"{'eligible' if ok(p) else 'not eligible'}." for p in picks],
                     difficulty="easy", set_id=sid, set_pos=1)
    now = sum(ok(p) for p in people)
    later = sum(ok(p, hours_min - 10) for p in people)
    gained = later - now
    wrongs = [(str(later), "di.msr.wrong_quantity", "That is how many would be eligible in total, not how many more."),
              (str(gained + 1), "", ""), (str(max(0, gained - 1) if gained else gained + 2), "", ""),
              (str(gained + 3), "", ""), (str(gained + 2), "", ""), (str(gained + 4), "", "")]
    choices, key, traps = _mc(rng, str(gained), wrongs)
    q2 = {"id": f"{sid}-2", "content_area": "Multi-Source Reasoning", "skill": "di_msr", "task_type": "multi_source_reasoning",
          "answer_format": "multiple_choice_one", "question": "If the committee lowers the service requirement as its email describes, how many more of the listed applicants become eligible?",
          "choices": choices, "answer": {"choice": key}, "traps": traps, "stimulus": stim, "set_id": sid, "set_pos": 2,
          "difficulty": "medium", "solution": [f"Eligible now: {now}. Eligible with {hours_min - 10} hours: {later}. More: {gained}."],
          "key_check": {"type": "computed", "method": "msr_scholarship_count"},
          "provenance": dict(PROV, template="data_insights.msr_scholarship.v15")}
    blocking = {"grade": sum(p["gpa"] < gpa_min for p in people), "service": sum(p["hours"] < hours_min for p in people),
                "income": sum(p["income"] > income_max for p in people)}
    top = max(blocking.values())
    if list(blocking.values()).count(top) > 1:
        people[0]["income"] = income_max + 5 + (people[0]["income"] > income_max) * 3
        stim["sources"][1]["table"]["rows"][0][3] = str(people[0]["income"])
        blocking = {"grade": sum(p["gpa"] < gpa_min for p in people), "service": sum(p["hours"] < hours_min for p in people),
                    "income": sum(p["income"] > income_max for p in people)}
        top = max(blocking.values())
    labels = {"grade": "The grade point average condition", "service": "The community service condition",
              "income": "The household income condition"}
    if list(blocking.values()).count(top) > 1:
        return []                                      # ambiguous: skip this set
    which = max(blocking, key=blocking.get)
    choices = {"A": labels["grade"], "B": labels["service"], "C": labels["income"],
               "D": "No condition is failed by any applicant", "E": "Every condition is failed by the same number of applicants"}
    key = {"grade": "A", "service": "B", "income": "C"}[which]
    traps = [{"answer": k, "error_type": "concept", "why": f"Count the applicants failing each condition: grade {blocking['grade']}, "
              f"service {blocking['service']}, income {blocking['income']}.", "corrected_step": "", "misconception": "di.msr.miscount"}
             for k in "ABC" if k != key]
    q3 = {"id": f"{sid}-3", "content_area": "Multi-Source Reasoning", "skill": "di_msr", "task_type": "multi_source_reasoning",
          "answer_format": "multiple_choice_one", "question": "Under the current rules, which condition is failed by the greatest number of the listed applicants?",
          "choices": choices, "answer": {"choice": key}, "traps": traps, "stimulus": stim, "set_id": sid, "set_pos": 3,
          "difficulty": "medium", "solution": [f"Failing grade: {blocking['grade']}; failing service: {blocking['service']}; failing income: {blocking['income']}."],
          "key_check": {"type": "computed", "method": "msr_scholarship_condition"},
          "provenance": dict(PROV, template="data_insights.msr_scholarship.v15")}
    # q1 may have been built before a tie-break edit to the table: rebuild its key from the final data
    q1["answer"]["blanks"] = {str(i + 1): ("A" if ok(p) else "B") for i, p in enumerate(picks)}
    q1["solution"] = [f"{p['name']}: GPA {p['gpa']:.2f}, {p['hours']} hours, ${p['income']},000 → "
                      f"{'eligible' if ok(p) else 'not eligible'}." for p in picks]
    later = sum(ok(p, hours_min - 10) for p in people)
    now = sum(ok(p) for p in people)
    if later - now != gained:
        return []
    return [q1, q2, q3]


def multi_source(rng: random.Random, n: int) -> list[dict]:
    for _ in range(10):
        out = rng.choice([_msr_delivery, _msr_scholarship])(rng, n)
        if out:
            return out
    return []


# ====================================================================== GRE data interpretation

def gre_di_set(rng: random.Random, n: int) -> list[dict]:
    cats = rng.sample(["Ashford", "Brook", "Calder", "Delph", "Easton", "Fairley", "Glenn", "Hayle"], 5)
    y1 = [rng.randint(12, 60) * 5 for _ in cats]
    y2 = [max(20, v + rng.randint(-12, 16) * 5) for v in y1]
    spec = {"kind": "bar", "title": "Fictional library network: books borrowed (hundreds)", "categories": cats,
            "series": [{"name": "2023", "values": y1}, {"name": "2024", "values": y2}],
            "y_label": "Books borrowed (hundreds)", "x_label": "Branch", "labels": True}
    stim = {"type": "graphic", "title": spec["title"], "figure": figure(spec)}
    sid = f"gre-quant-di-15-{n:03d}"
    # Q1 percent change for one branch (base is the earlier year)
    i = next((j for j in range(5) if y1[j] != y2[j] and ((y2[j] - y1[j]) * 100) % y1[j] == 0), None)
    if i is None:
        i = 0
        y2[0] = y1[0] + y1[0] // 5 if y1[0] % 5 == 0 else y1[0] * 2
        y2[0] = y1[0] + (y1[0] // 5)
        spec["series"][1]["values"] = y2
        stim = {"type": "graphic", "title": spec["title"], "figure": figure(spec)}
    pc = Fraction(y2[i] - y1[i], y1[i]) * 100
    pct = lambda v: f"{_fmt(v)}%"  # noqa: E731
    wrong_base = Fraction(y2[i] - y1[i], y2[i]) * 100
    wrongs = [(pct(wrong_base), "pct.wrong_base", "Percent change divides by the earlier year's value, not the later one."),
              (pct(abs(y2[i] - y1[i])), "pct.difference_as_percent", "The difference in hundreds of books is not a percent."),
              (pct(Fraction(y2[i], y1[i]) * 100), "pct.ratio_as_change", "The ratio of the two years is not the percent change."),
              (pct(-pc), "pct.sign", "The direction of the change is reversed.")]
    wrongs = _pad_numeric(float(pc), wrongs, fmt=pct, step=5)
    choices, key, traps = _mc(rng, pct(pc), wrongs)
    q1 = {"id": f"{sid}-1", "content_area": "Data Analysis", "skill": "data_interpretation",
          "task_type": "data_interpretation", "answer_format": "multiple_choice_one",
          "question": f"By what percent did the number of books borrowed at {cats[i]} change from 2023 to 2024?",
          "choices": choices, "answer": {"choice": key}, "traps": traps, "stimulus": stim,
          "set_id": sid, "set_pos": 1, "difficulty": "medium",
          "solution": [f"{cats[i]}: {y1[i]} in 2023 and {y2[i]} in 2024 (hundreds).",
                       f"Percent change = ({y2[i]} - {y1[i]}) / {y1[i]} × 100 = {pct(pc)}."],
          "key_check": {"type": "computed", "method": "gre_di_percent_change"},
          "provenance": dict(PROV, template="data_insights.gre_di.v15")}
    # Q2 numeric entry: total across all branches in 2024, in books (not hundreds)
    total = sum(y2) * 100
    q2 = {"id": f"{sid}-2", "content_area": "Data Analysis", "skill": "data_interpretation",
          "task_type": "data_interpretation", "answer_format": "numeric_entry",
          "question": "How many books in total were borrowed across the five branches in 2024? (Give the number of books, not hundreds.)",
          "answer": {"value": str(total)}, "stimulus": stim, "set_id": sid, "set_pos": 2, "difficulty": "easy",
          "solution": [f"2024 values: {' + '.join(map(str, y2))} = {sum(y2)} hundred = {total} books."],
          "traps": [{"answer": str(sum(y2)), "error_type": "misread", "why": "The axis is in hundreds of books; multiply by 100.",
                     "corrected_step": f"{sum(y2)} hundred = {total}", "misconception": None}],
          "key_check": {"type": "computed", "method": "gre_di_total"},
          "provenance": dict(PROV, template="data_insights.gre_di.v15")}
    # Q3 select all: branches above a threshold in both years
    mins = sorted({min(a, b) for a, b in zip(y1, y2)})
    if len(mins) < 2:                                   # all branches tie: nudge one so the set has an answer
        y1[0] += 25
        y2[0] += 25
        spec["series"][0]["values"], spec["series"][1]["values"] = y1, y2
        stim = {"type": "graphic", "title": spec["title"], "figure": figure(spec)}
        mins = sorted({min(a, b) for a, b in zip(y1, y2)})
    thr = mins[max(0, len(mins) // 2 - 1)]              # at least one and never every branch qualifies
    both = [c for c, a, b in zip(cats, y1, y2) if a > thr and b > thr]
    letters = "ABCDE"
    choices3 = {letters[j]: c for j, c in enumerate(cats)}
    key3 = [letters[cats.index(c)] for c in both]
    q3 = {"id": f"{sid}-3", "content_area": "Data Analysis", "skill": "data_interpretation",
          "task_type": "data_interpretation", "answer_format": "multiple_choice_multi",
          "question": f"At which branches were more than {thr} hundred books borrowed in both 2023 and 2024? Indicate all such branches.",
          "choices": choices3, "answer": {"choices": key3}, "stimulus": stim, "set_id": sid, "set_pos": 3,
          "difficulty": "hard",
          "solution": [f"Above {thr} in both years: {', '.join(both)}."] +
                      [f"{c}: {a} and {b}." for c, a, b in zip(cats, y1, y2)],
          "key_check": {"type": "computed", "method": "gre_di_select_all"},
          "provenance": dict(PROV, template="data_insights.gre_di.v15")}
    q1["stimulus"] = q2["stimulus"] = q3["stimulus"] = stim
    return [q1, q2, q3]


# ---- v16: more GRE data-interpretation sets (new scenarios; the v15 sets above are unchanged)

_V16_LINE = [("Fictional port authority: containers handled (thousands)", "Containers (thousands)", "Year"),
             ("Fictional water utility: reservoir inflow (megalitres)", "Inflow (megalitres)", "Year"),
             ("Fictional bakery chain: loaves sold (thousands)", "Loaves (thousands)", "Year"),
             ("Fictional bus operator: boardings (thousands)", "Boardings (thousands)", "Year"),
             ("Fictional museum: paid visits (hundreds)", "Visits (hundreds)", "Year"),
             ("Fictional orchard co-operative: crates picked (hundreds)", "Crates (hundreds)", "Year")]
_V16_BAR = [("Fictional seed company: packets sold (thousands) by region", "Packets (thousands)", "Region"),
            ("Fictional ferry line: passengers (thousands) by route", "Passengers (thousands)", "Route"),
            ("Fictional school district: enrolments (hundreds) by school", "Enrolment (hundreds)", "School"),
            ("Fictional brewery: barrels shipped (hundreds) by depot", "Barrels (hundreds)", "Depot"),
            ("Fictional clinic network: appointments (hundreds) by site", "Appointments (hundreds)", "Site"),
            ("Fictional print shop: orders (hundreds) by branch", "Orders (hundreds)", "Branch")]


def _gre_item(sid: str, pos: int, stim: dict, **kw) -> dict:
    it = {"id": f"{sid}-{pos}", "content_area": "Data Analysis", "skill": "data_interpretation",
          "task_type": "data_interpretation", "stimulus": stim, "set_id": sid, "set_pos": pos,
          "provenance": dict(PROV, template="data_insights.gre_di.v16")}
    it.update(kw)
    return it


def _gre_line_set_v16(rng: random.Random, n: int) -> list[dict]:
    title, ylab, xlab = _V16_LINE[(n // 2) % len(_V16_LINE)]
    years = [str(2018 + j) for j in range(6)]
    for _ in range(400):
        vals = [rng.randint(8, 40) * 5]
        for _ in range(5):
            vals.append(max(20, vals[-1] + rng.randint(-6, 8) * 5))
        diffs = [vals[j + 1] - vals[j] for j in range(5)]
        top = sorted(diffs, reverse=True)
        if top[0] - top[1] < 15 or top[0] <= 0:         # ambiguity margin: one clear largest rise
            continue
        if sum(vals) % 6 or (vals[-1] - vals[0]) * 100 % vals[0] or vals[-1] == vals[0]:
            continue
        break
    else:
        raise ValueError("no unambiguous line set")
    spec = {"kind": "line", "title": title, "categories": years, "series": [{"name": ylab, "values": vals}],
            "y_label": ylab, "x_label": xlab, "labels": True}
    stim = {"type": "graphic", "title": title, "figure": figure(spec)}
    sid = f"gre-quant-di-16-{n:03d}"
    # Q1: interval of the greatest rise
    k = diffs.index(top[0])
    ivs = [f"{years[j]} to {years[j + 1]}" for j in range(5)]
    ch1 = dict(zip("ABCDE", ivs))
    q1 = _gre_item(sid, 1, stim, answer_format="multiple_choice_one",
                   question="Between which two consecutive years was the increase in the plotted value the largest?",
                   choices=ch1, answer={"choice": "ABCDE"[k]}, difficulty="easy",
                   traps=[{"answer": "ABCDE"[j], "error_type": "slip",
                           "why": f"That interval changes by {diffs[j]:+d}, less than the largest rise of {diffs[k]}.",
                           "corrected_step": f"Largest rise: {ivs[k]} ({diffs[k]:+d}).", "misconception": None}
                          for j in range(5) if j != k][:3],
                   solution=[f"Year-to-year changes: {', '.join(f'{iv}: {d:+d}' for iv, d in zip(ivs, diffs))}.",
                             f"The largest increase is {ivs[k]} ({diffs[k]:+d})."],
                   key_check={"type": "computed", "method": "gre_di_largest_rise"})
    # Q2: mean of six values (numeric entry)
    mean = sum(vals) // 6
    q2 = _gre_item(sid, 2, stim, answer_format="numeric_entry",
                   question="What is the average of the six plotted values, in the units shown on the vertical axis?",
                   answer={"value": str(mean)}, difficulty="medium",
                   traps=[{"answer": str(sum(vals) // 5), "error_type": "slip",
                           "why": "Dividing by five instead of six leaves out one year of the count.",
                           "corrected_step": f"{sum(vals)} / 6 = {mean}", "misconception": None}],
                   solution=[f"Sum = {' + '.join(map(str, vals))} = {sum(vals)}.", f"Mean = {sum(vals)} / 6 = {mean}."],
                   key_check={"type": "computed", "method": "gre_di_mean"})
    # Q3: percent change first to last
    pc = Fraction((vals[-1] - vals[0]) * 100, vals[0])
    pct = lambda v: f"{_fmt(v)}%"  # noqa: E731
    wrongs = [(pct(Fraction((vals[-1] - vals[0]) * 100, vals[-1])), "pct.wrong_base", "The earlier year is the base, not the later one."),
              (pct(abs(vals[-1] - vals[0])), "pct.difference_as_percent", "The raw difference is in axis units, not a percent."),
              (pct(Fraction(vals[-1] * 100, vals[0])), "pct.ratio_as_change", "The ratio of the two values is not the percent change."),
              (pct(-pc), "pct.sign", "The direction of the change is reversed.")]
    wrongs = _pad_numeric(float(pc), wrongs, fmt=pct, step=5)
    ch3, key3, traps3 = _mc(rng, pct(pc), wrongs)
    q3 = _gre_item(sid, 3, stim, answer_format="multiple_choice_one",
                   question=f"By what percent did the plotted value change from {years[0]} to {years[-1]}?",
                   choices=ch3, answer={"choice": key3}, traps=traps3, difficulty="medium",
                   solution=[f"{years[0]}: {vals[0]}; {years[-1]}: {vals[-1]}.",
                             f"Percent change = ({vals[-1]} - {vals[0]}) / {vals[0]} x 100 = {pct(pc)}."],
                   key_check={"type": "computed", "method": "gre_di_percent_change"})
    return [q1, q2, q3]


def _gre_bar_set_v16(rng: random.Random, n: int) -> list[dict]:
    title, ylab, xlab = _V16_BAR[(n // 2) % len(_V16_BAR)]
    cats = rng.sample(["Ashford", "Brook", "Calder", "Delph", "Easton", "Fairley", "Glenn", "Hayle"], 5)
    for _ in range(400):
        a = [rng.randint(8, 40) * 5 for _ in cats]
        b = [max(20, v + rng.randint(-8, 12) * 5) for v in a]
        rel = sorted((Fraction((y - x) * 100, x) for x, y in zip(a, b)), reverse=True)
        if rel[0] - rel[1] < 6 or rel[0] <= 0:           # one category clearly has the largest percent rise
            continue
        tgt = rng.randrange(5)
        share = Fraction(b[tgt] * 100, sum(b))
        frac = share - int(share)
        if abs(frac - Fraction(1, 2)) < Fraction(1, 5):  # keep away from a rounding boundary
            continue
        if sum(b) == sum(a):
            continue
        break
    else:
        raise ValueError("no unambiguous bar set")
    spec = {"kind": "bar", "title": title, "categories": cats,
            "series": [{"name": "2023", "values": a}, {"name": "2024", "values": b}],
            "y_label": ylab, "x_label": xlab, "labels": True}
    stim = {"type": "graphic", "title": title, "figure": figure(spec)}
    sid = f"gre-quant-di-16-{n:03d}"
    # Q1: difference in totals (numeric)
    d = sum(b) - sum(a)
    q1 = _gre_item(sid, 1, stim, answer_format="numeric_entry",
                   question="By how much did the five-category total for 2024 differ from the total for 2023? Give the absolute difference in the units shown on the vertical axis.",
                   answer={"value": str(abs(d))}, difficulty="easy",
                   traps=[{"answer": str(sum(b)), "error_type": "misread",
                           "why": "That is the 2024 total itself, not its difference from 2023.",
                           "corrected_step": f"|{sum(b)} - {sum(a)}| = {abs(d)}", "misconception": None}],
                   solution=[f"2023 total = {sum(a)}; 2024 total = {sum(b)}.", f"Difference = {abs(d)}."],
                   key_check={"type": "computed", "method": "gre_di_total_difference"})
    # Q2: greatest percent increase
    pcs = [Fraction((y - x) * 100, x) for x, y in zip(a, b)]
    k = pcs.index(max(pcs))
    ab = [y - x for x, y in zip(a, b)]
    kabs = ab.index(max(ab))
    q2 = _gre_item(sid, 2, stim, answer_format="multiple_choice_one",
                   question=f"Which {xlab.lower()} had the greatest percent increase from 2023 to 2024?",
                   choices=dict(zip("ABCDE", cats)), answer={"choice": "ABCDE"[k]}, difficulty="hard",
                   traps=[{"answer": "ABCDE"[j], "error_type": "concept",
                           "why": f"{cats[j]} rose by {_fmt(pcs[j])}%, less than {cats[k]} at {_fmt(pcs[k])}%.",
                           "corrected_step": f"Compare percent changes: {cats[k]} is largest at {_fmt(pcs[k])}%.",
                           "misconception": "pct.wrong_base" if j == kabs and kabs != k else None}
                          for j in range(5) if j != k][:3],
                   solution=[f"{c}: ({y} - {x}) / {x} = {_fmt(p)}%." for c, x, y, p in zip(cats, a, b, pcs)] +
                            [f"Greatest percent increase: {cats[k]}."],
                   key_check={"type": "computed", "method": "gre_di_greatest_percent_rise"})
    # Q3: share of the 2024 total, nearest percent
    t = tgt
    r = round(share)
    pct = lambda v: f"{v}%"  # noqa: E731
    share_a = round(Fraction(a[t] * 100, sum(a)))
    wrongs = [(pct(share_a), "", "That divides the 2023 value by the 2023 total."),
              (pct(round(Fraction(b[t] * 100, sum(a)))), "", "The 2024 value was divided by the 2023 total."),
              (pct(round(Fraction(b[t] * 100, max(b)))), "", "That compares with the largest category, not the total."),
              (pct(r + 5), "", "A neighbouring value, not the computed share."),
              (pct(max(1, r - 5)), "", "A neighbouring value, not the computed share.")]
    wrongs = [w for w in wrongs if abs(int(w[0][:-1]) - r) >= 3]          # no option within 2 points of the key
    for step in (5, 8, 11, 14, 17):
        for v in (r + step, r - step):
            if v > 0 and pct(v) not in {w[0] for w in wrongs}:
                wrongs.append((pct(v), "", "A neighbouring value, not the computed share."))
    ch3, key3, _ = _mc(rng, pct(r), wrongs)
    q3 = _gre_item(sid, 3, stim, answer_format="multiple_choice_one",
                   question=f"To the nearest whole percent, {cats[t]}'s 2024 value was what percent of the 2024 total for all five categories?",
                   choices=ch3, answer={"choice": key3}, difficulty="medium",
                   solution=[f"2024 total = {sum(b)}; {cats[t]} = {b[t]}.",
                             f"{b[t]} / {sum(b)} x 100 = {float(share):.1f}%, which is {r}% to the nearest percent."],
                   key_check={"type": "computed", "method": "gre_di_share_of_total"})
    return [q1, q2, q3]


def gre_di_set_v16(rng: random.Random, n: int) -> list[dict]:
    """Alternates a line-graph set and a grouped-bar set; keys come from the stored series and
    every set is rejected unless the intended answer wins by a clear margin."""
    return (_gre_line_set_v16 if n % 2 else _gre_bar_set_v16)(rng, n)


def generate_gre_di_v16(seed: int = 16, sets: int = 12, first: int = 1) -> list[dict]:
    global _KNOWN
    _KNOWN = _known_misconceptions()
    rng = random.Random(seed + 2000)
    items: list[dict] = []
    for n in range(first, first + sets):
        items += gre_di_set_v16(rng, n)
    for it in items:
        it["exam"] = "GRE"
        for t in it.get("traps", []):
            if t.get("misconception") and t["misconception"] not in _KNOWN:
                t["misconception"] = None
    return items


_KNOWN: set[str] = set()


def _known_misconceptions() -> set[str]:
    from prepzy_check import misconceptions
    return set(misconceptions.LIBRARY)


def generate_gmat_di(seed: int = 15, per_type: int = 12) -> list[dict]:
    global _KNOWN
    _KNOWN = _known_misconceptions()
    rng = random.Random(seed)
    items: list[dict] = []
    for n in range(1, per_type + 1):
        items.append(table_analysis(rng, n))
    made = 0
    n = 0
    while made < per_type and n < per_type * 5:
        n += 1
        try:
            items.append(graphics_interpretation(rng, made + 1))
            made += 1
        except ValueError:
            continue
    for n in range(1, per_type + 1):
        items.append(two_part(rng, n))
    for n in range(1, max(2, per_type // 2) + 1):
        items += multi_source(rng, n)
    for it in items:
        it["exam"] = "GMAT"
        for t in it.get("traps", []):
            if t.get("misconception") and t["misconception"] not in _KNOWN:
                t["misconception"] = None
    return items


def generate_gre_di(seed: int = 15, sets: int = 12) -> list[dict]:
    global _KNOWN
    _KNOWN = _known_misconceptions()
    rng = random.Random(seed + 1000)
    items: list[dict] = []
    for n in range(1, sets + 1):
        items += gre_di_set(rng, n)
    for it in items:
        it["exam"] = "GRE"
        for t in it.get("traps", []):
            if t.get("misconception") and t["misconception"] not in _KNOWN:
                t["misconception"] = None
    return items
