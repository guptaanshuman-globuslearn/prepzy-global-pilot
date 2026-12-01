"""ACT Science (optional section of the enhanced ACT): original passages with code-computed keys.

v0.14 had no ACT Science items at all. Each generated passage is a fictional experiment with two
studies. Study 1's results are drawn as a chart from data (charts.py); Study 2's results are a
table. Six questions are generated per passage, and the passage is served as one set:

  read        a value read off Figure 1 (wrong options: the other series, the neighbouring row)
  trend       how the measured quantity changes as the factor increases (classified by code)
  interpolate a value between two tested settings (the key is the bracket the data imply)
  compare     the setting where the two series differ most (unique maximum, checked)
  design      which factor the researchers changed in Study 2, versus held constant
  support     whether Study 2's results support a stated hypothesis (code evaluates it)

Conflicting-viewpoints passages are hand-written (two scientists, five questions each) and keyed
by construction, with every wrong option naming the misreading it reflects.

Content areas follow the enhanced ACT Science reporting categories: Interpretation of Data,
Scientific Investigation, and Evaluation of Models, Inferences and Experimental Results.
"""
from __future__ import annotations

import math
import random
from typing import Any, Callable

from prepzy_check.charts import figure

AREA_DATA = "Interpretation of Data"
AREA_INV = "Scientific Investigation"
AREA_EVAL = "Evaluation of Models, Inferences and Experimental Results"
SKILLS = {
    "act.science.data_representation": {"name": "Reading and interpreting data", "content_area": AREA_DATA},
    "act.science.research_summaries": {"name": "Experimental design and investigation", "content_area": AREA_INV},
    "act.science.conflicting_viewpoints": {"name": "Evaluating models and viewpoints", "content_area": AREA_EVAL},
}
LETTERS = "ABCD"
PROV = {"source": "original_template", "template": "act_science.v15"}

# name, factor (x), unit, xs, measured (y), y unit, series names, series functions, Study 2 factor,
# Study 2 levels, Study 2 effect (multiplier per level), constant conditions
Scenario = dict[str, Any]


def _scenarios() -> list[Scenario]:
    return [
        {"topic": "Light and seedling growth",
         "intro": "Botanists grew seedlings of two fictional plant species, Species K and Species M, under "
                  "lamps of different brightness for 14 days and measured how tall each seedling grew.",
         "x": "light intensity", "xu": "kilolux", "xs": [2, 4, 6, 8, 10, 12],
         "y": "growth", "yu": "mm", "series": ("Species K", "Species M"),
         "f": (lambda x: 30 * (1 - math.exp(-x / 4)) + 4, lambda x: 22 * (1 - math.exp(-x / 6)) + 2),
         "x2": "soil temperature", "x2u": "°C", "levels": [12, 16, 20, 24], "effect": 1.12,
         "const": ["watering schedule", "pot size", "day length"]},
        {"topic": "Enzyme activity and temperature",
         "intro": "Students measured how quickly two fictional enzymes, Enzyme R and Enzyme T, broke down a "
                  "starch solution at different temperatures.",
         "x": "temperature", "xu": "°C", "xs": [10, 20, 30, 40, 50, 60],
         "y": "reaction rate", "yu": "mg/min", "series": ("Enzyme R", "Enzyme T"),
         "f": (lambda x: 40 * math.exp(-((x - 38) / 14) ** 2) + 3, lambda x: 30 * math.exp(-((x - 28) / 12) ** 2) + 2),
         "x2": "starch concentration", "x2u": "g/L", "levels": [5, 10, 15, 20], "effect": 1.18,
         "const": ["solution volume", "pH", "stirring speed"]},
        {"topic": "Solubility of two salts",
         "intro": "Chemists dissolved two fictional salts, Salt X and Salt Z, in 100 g of water at different "
                  "temperatures and recorded the greatest mass of each that dissolved.",
         "x": "water temperature", "xu": "°C", "xs": [0, 20, 40, 60, 80, 100],
         "y": "mass dissolved", "yu": "g", "series": ("Salt X", "Salt Z"),
         "f": (lambda x: 14 + 0.62 * x, lambda x: 30 + 0.12 * x),
         "x2": "stirring time", "x2u": "min", "levels": [1, 2, 4, 8], "effect": 1.0,
         "const": ["mass of water", "container shape", "salt grain size"]},
        {"topic": "Pendulum timing",
         "intro": "A physics class timed pendulums made with two fictional bob materials, Bob A and Bob B, "
                  "at different string lengths and recorded the time for one full swing.",
         "x": "string length", "xu": "cm", "xs": [20, 40, 60, 80, 100, 120],
         "y": "period", "yu": "s", "series": ("Bob A", "Bob B"),
         "f": (lambda x: 0.2007 * math.sqrt(x), lambda x: 0.2007 * math.sqrt(x) * 1.03),
         "x2": "release angle", "x2u": "degrees", "levels": [5, 10, 15, 20], "effect": 1.0,
         "const": ["string material", "room temperature", "bob mass"]},
        {"topic": "Bacteria and an antibiotic",
         "intro": "Microbiologists grew two fictional bacterial strains, Strain P and Strain Q, on plates "
                  "containing different concentrations of a fictional antibiotic and counted the colonies after 24 hours.",
         "x": "antibiotic concentration", "xu": "µg/mL", "xs": [0, 1, 2, 4, 6, 8],
         "y": "colonies", "yu": "", "series": ("Strain P", "Strain Q"),
         "f": (lambda x: 220 * math.exp(-x / 2.2) + 6, lambda x: 180 * math.exp(-x / 5) + 10),
         "x2": "incubation temperature", "x2u": "°C", "levels": [25, 30, 35, 40], "effect": 1.1,
         "const": ["plate size", "volume of culture spread", "type of growth medium"]},
        {"topic": "Gas pressure in a sealed syringe",
         "intro": "Students sealed two fictional gases, Gas F and Gas G, in syringes and measured the pressure "
                  "as they pushed the plunger to smaller volumes at constant temperature.",
         "x": "volume", "xu": "mL", "xs": [10, 15, 20, 25, 30, 35],
         "y": "pressure", "yu": "kPa", "series": ("Gas F", "Gas G"),
         "f": (lambda x: 3000 / x, lambda x: 2400 / x),
         "x2": "starting temperature", "x2u": "°C", "levels": [10, 20, 30, 40], "effect": 1.035,
         "const": ["amount of gas", "syringe type", "plunger speed"]},
        {"topic": "Insulation and cooling",
         "intro": "Engineers filled cups wrapped in two fictional insulating materials, Wrap S and Wrap W, with "
                  "water at 90 °C and recorded the temperature drop after different times.",
         "x": "time", "xu": "min", "xs": [5, 10, 15, 20, 25, 30],
         "y": "temperature drop", "yu": "°C", "series": ("Wrap S", "Wrap W"),
         "f": (lambda x: 60 * (1 - math.exp(-x / 18)), lambda x: 60 * (1 - math.exp(-x / 30))),
         "x2": "number of wrap layers", "x2u": "", "levels": [1, 2, 3, 4], "effect": 0.86,
         "const": ["volume of water", "room temperature", "cup material"]},
    ]


def _round(v: float, places: int) -> float:
    return round(v, places) if places else float(round(v))


def _fmt(v: float) -> str:
    return f"{v:g}"


def _choice(rng: random.Random, key: str, wrongs: list[tuple[str, str | None, str]]):
    texts = [key]
    kept = []
    for t, m, why in wrongs:
        if t not in texts:
            texts.append(t)
            kept.append((t, m, why))
        if len(texts) == 4:
            break
    if len(texts) < 4:
        raise ValueError("not enough distinct options")
    order = list(texts)
    rng.shuffle(order)
    choices = {LETTERS[i]: t for i, t in enumerate(order)}
    at = {t: k for k, t in choices.items()}
    traps = [{"answer": at[t], "error_type": "misread" if m and "read" in m else "concept", "why": why,
              "corrected_step": "", "misconception": m} for t, m, why in kept if m]
    return choices, at[key], traps


def _trend(vals: list[float]) -> str:
    d = [b - a for a, b in zip(vals, vals[1:])]
    if all(x > 0 for x in d):
        return "increased only"
    if all(x < 0 for x in d):
        return "decreased only"
    peak = vals.index(max(vals))
    if 0 < peak < len(vals) - 1 and all(x > 0 for x in d[:peak]) and all(x < 0 for x in d[peak:]):
        return "increased and then decreased"
    low = vals.index(min(vals))
    if 0 < low < len(vals) - 1 and all(x < 0 for x in d[:low]) and all(x > 0 for x in d[low:]):
        return "decreased and then increased"
    return "varied with no consistent pattern"


TRENDS = ["increased only", "decreased only", "increased and then decreased", "decreased and then increased"]


def passage(rng: random.Random, sc: Scenario, n: int) -> list[dict[str, Any]]:
    sid = f"act-sci-15-{n:03d}"
    places = 1 if max(abs(sc["f"][0](x)) for x in sc["xs"]) < 20 else 0
    if sc["topic"] == "Pendulum timing":
        places = 2
    a = [_round(sc["f"][0](x) * rng.uniform(0.97, 1.03), places) for x in sc["xs"]]
    b = [_round(sc["f"][1](x) * rng.uniform(0.97, 1.03), places) for x in sc["xs"]]
    sa, sb = sc["series"]
    xl = f"{sc['x'].capitalize()} ({sc['xu']})" if sc["xu"] else sc["x"].capitalize()
    yl = f"{sc['y'].capitalize()} ({sc['yu']})" if sc["yu"] else sc["y"].capitalize()
    spec = {"kind": "line", "title": f"Figure 1: {sc['y']} by {sc['x']}", "categories": [_fmt(x) for x in sc["xs"]],
            "series": [{"name": sa, "values": a}, {"name": sb, "values": b}], "x_label": xl, "y_label": yl,
            "labels": True}
    base = a[2]
    lv = sc["levels"]
    t2 = [_round(base * sc["effect"] ** i * rng.uniform(0.99, 1.01) if sc["effect"] != 1.0 else base * rng.uniform(0.995, 1.005), places)
          for i in range(len(lv))]
    if sc["effect"] == 1.0:
        t2 = [base] * len(lv)
    x2l = f"{sc['x2'].capitalize()} ({sc['x2u']})" if sc["x2u"] else sc["x2"].capitalize()
    const_x = sc["xs"][2]
    text = (f"{sc['intro']}\n\nStudy 1\nThe {sc['x']} was set to six values while the "
            f"{', '.join(sc['const'][:-1])} and {sc['const'][-1]} were kept the same. The results are shown in Figure 1.\n\n"
            f"Study 2\nUsing {sa} only, the {sc['x']} was fixed at {_fmt(const_x)} {sc['xu']} and the {sc['x2']} was "
            f"changed. All other conditions matched Study 1. The results are shown in Table 1.")
    table = {"caption": f"Table 1: {sa}, {sc['x']} {_fmt(const_x)} {sc['xu']}".strip(),
             "headers": [x2l, yl], "rows": [[_fmt(l), _fmt(v)] for l, v in zip(lv, t2)]}
    stim = {"type": "science", "title": sc["topic"], "text": text, "figure": figure(spec), "table": table}
    out: list[dict[str, Any]] = []

    def add(q: str, key: str, wrongs, skill: str, area: str, sol: list[str], diff: str):
        choices, k, traps = _choice(rng, key, wrongs)
        out.append({"id": f"{sid}-{len(out) + 1}", "exam": "ACT", "content_area": area, "skill": skill,
                    "task_type": "act_science", "answer_format": "multiple_choice", "question": q,
                    "choices": choices, "answer": {"choice": k}, "traps": traps, "solution": sol,
                    "stimulus": stim, "set_id": sid, "set_pos": len(out) + 1, "difficulty": diff,
                    "key_check": {"type": "computed", "method": "act_science"},
                    "provenance": dict(PROV)})

    dr = "act.science.data_representation"
    # read
    i = rng.randrange(1, len(sc["xs"]) - 1)
    unit = f" {sc['yu']}" if sc["yu"] else ""
    add(f"According to Figure 1, at a {sc['x']} of {_fmt(sc['xs'][i])} {sc['xu']}, the {sc['y']} for {sb} was closest to which value?".replace("  ", " "),
        f"{_fmt(b[i])}{unit}",
        [(f"{_fmt(a[i])}{unit}", "sci.read.wrong_series", f"That value is for {sa}; the question asks about {sb}."),
         (f"{_fmt(b[i + 1])}{unit}", "sci.read.wrong_axis", f"That is {sb} at the next setting, {_fmt(sc['xs'][i + 1])} {sc['xu']}."),
         (f"{_fmt(b[i - 1])}{unit}", "sci.read.wrong_axis", f"That is {sb} at the previous setting, {_fmt(sc['xs'][i - 1])} {sc['xu']}."),
         (f"{_fmt(a[i + 1])}{unit}", None, "")],
        dr, AREA_DATA, [f"Find {_fmt(sc['xs'][i])} on the horizontal axis, go up to the {sb} line and read {_fmt(b[i])}{unit}."], "easy")
    # trend
    s_name, vals = rng.choice([(sa, a), (sb, b)])
    tr = _trend(vals)
    if tr in TRENDS:
        wrong = [t for t in TRENDS if t != tr]
        add(f"Based on Figure 1, as the {sc['x']} increased, the {sc['y']} for {s_name}:",
            tr, [(w, "sci.trend.reversed" if w in ("increased only", "decreased only") else None,
                  f"Compare the first and last points of {s_name}: {_fmt(vals[0])} to {_fmt(vals[-1])}, and check every step.")
                 for w in wrong],
            dr, AREA_DATA, [f"{s_name}: {', '.join(_fmt(v) for v in vals)}. It {tr}."], "easy")
    # interpolate between two tested settings for a locally monotone series
    for _ in range(10):
        j = rng.randrange(0, len(sc["xs"]) - 1)
        s_name, vals = rng.choice([(sa, a), (sb, b)])
        lo, hi = sorted((vals[j], vals[j + 1]))
        if hi - lo >= 2 * 10 ** -places * 5:
            break
    mid_x = (sc["xs"][j] + sc["xs"][j + 1]) / 2
    step = hi - lo
    key = f"Between {_fmt(lo)}{unit} and {_fmt(hi)}{unit}"
    add(f"If {s_name} had also been tested at a {sc['x']} of {_fmt(mid_x)} {sc['xu']} in Study 1, the {sc['y']} would most likely have been:",
        key, [(f"Less than {_fmt(lo)}{unit}", "sci.interp.extrapolated_wrongly", "A setting between two tested ones gives a value between their results."),
              (f"Greater than {_fmt(_round(hi + step, places))}{unit}", "sci.interp.extrapolated_wrongly", "Nothing in the data suggests a jump above both neighbouring results."),
              (f"Between {_fmt(hi)}{unit} and {_fmt(_round(hi + step, places))}{unit}", "sci.interp.extrapolated_wrongly",
               "The neighbouring results bracket the value; it cannot exceed both of them.")],
        dr, AREA_DATA, [f"At {_fmt(sc['xs'][j])} and {_fmt(sc['xs'][j + 1])} {sc['xu']}, {s_name} gave {_fmt(vals[j])} and {_fmt(vals[j + 1])}; "
                        f"the value at {_fmt(mid_x)} lies between them."], "medium")
    # compare: unique greatest difference
    gaps = [abs(x - y) for x, y in zip(a, b)]
    top = max(gaps)
    if gaps.count(top) == 1 and sorted(gaps)[-2] < top - 10 ** -places:
        g = gaps.index(top)
        others = [k for k in range(len(sc["xs"])) if k != g]
        rng.shuffle(others)
        add(f"According to Figure 1, at which {sc['x']} was the difference between the {sc['y']} for {sa} and for {sb} greatest?",
            f"{_fmt(sc['xs'][g])} {sc['xu']}".strip(),
            [(f"{_fmt(sc['xs'][k])} {sc['xu']}".strip(), "sci.read.wrong_axis" if gaps[k] == max(gaps[q] for q in others) else None,
              f"The gap there is {_fmt(_round(gaps[k], places))}, smaller than {_fmt(_round(top, places))} at {_fmt(sc['xs'][g])} {sc['xu']}.")
             for k in others],
            dr, AREA_DATA, ["Gaps: " + "; ".join(f"{_fmt(x)}: {_fmt(_round(d, places))}" for x, d in zip(sc["xs"], gaps)) + "."], "hard")
    # design (Study 2)
    rs = "act.science.research_summaries"
    add("In Study 2, which factor was deliberately changed by the researchers?",
        sc["x2"].capitalize(),
        [(sc["y"].capitalize(), "sci.design.wrong_variable", f"The {sc['y']} was measured; it is the result, not the factor that was set."),
         (sc["x"].capitalize(), "sci.design.wrong_variable", f"In Study 2 the {sc['x']} was fixed at {_fmt(const_x)} {sc['xu']}."),
         (sc["const"][0].capitalize(), "sci.design.wrong_variable", f"The {sc['const'][0]} was kept the same in both studies.")],
        rs, AREA_INV, [f"Study 2 fixed the {sc['x']} and changed the {sc['x2']}."], "easy" if n % 2 else "medium")
    # support: does Study 2 support "increasing x2 increases y"?
    tr2 = _trend(t2) if len(set(t2)) > 1 else "stayed the same"
    if tr2 in ("increased only", "decreased only", "stayed the same"):
        verdict = {"increased only": f"Yes; the {sc['y']} increased each time the {sc['x2']} increased.",
                   "decreased only": f"No; the {sc['y']} decreased each time the {sc['x2']} increased.",
                   "stayed the same": f"No; the {sc['y']} stayed the same at every {sc['x2']}."}[tr2]
        pool = [f"Yes; the {sc['y']} increased each time the {sc['x2']} increased.",
                f"No; the {sc['y']} decreased each time the {sc['x2']} increased.",
                f"No; the {sc['y']} stayed the same at every {sc['x2']}.",
                f"Yes; the {sc['y']} stayed the same, so the {sc['x2']} had a strong effect."]
        add(f"A student hypothesized that increasing the {sc['x2']} increases the {sc['y']} of {sa}. Do the results of Study 2 support this hypothesis?",
            verdict, [(p, "sci.claim.unsupported", "Compare the Table 1 values row by row as the factor increases.") for p in pool if p != verdict],
            "act.science.conflicting_viewpoints", AREA_EVAL,
            [f"Table 1: {', '.join(_fmt(v) for v in t2)}. The {sc['y']} {tr2}."], "hard" if n % 2 else "medium")
    return out


# ---------------------------------------------------------------- conflicting viewpoints (hand-written)

_CV = [
    {"title": "Why a fictional lake turned green",
     "text": "Each summer, Lake Varra turns bright green as algae multiply. Two scientists explain why.\n\n"
             "Scientist 1\nFertilizer washed in from nearby farms adds phosphorus to the lake. Algae need phosphorus "
             "to grow, so the extra phosphorus allows them to multiply quickly. In years with heavy spring rain, more "
             "fertilizer reaches the lake and the bloom is larger.\n\n"
             "Scientist 2\nThe lake's phosphorus level has barely changed in twenty years. Instead, summers have grown "
             "warmer, and the algae in Lake Varra grow fastest in warm, still water. In years with the warmest Julys, the "
             "bloom is larger, whatever the rainfall.",
     "qs": [
         ("Scientist 1 would most likely predict that the bloom will be largest in a year with:",
          "heavy spring rain.",
          [("the warmest July.", "sci.viewpoint.swapped", "Warm Julys are Scientist 2's explanation, not Scientist 1's."),
           ("a cool, dry summer.", "sci.claim.unsupported", "Scientist 1 links the bloom to rain carrying fertilizer, not to dry weather."),
           ("low fertilizer use on the farms.", "sci.trend.reversed", "Less fertilizer means less phosphorus, which Scientist 1 says shrinks the bloom.")]),
         ("Scientist 2's explanation depends most on which claim?",
          "The algae grow fastest in warm, still water.",
          [("Fertilizer adds phosphorus to the lake.", "sci.viewpoint.swapped", "That is the basis of Scientist 1's explanation."),
           ("Heavy rain carries fertilizer into the lake.", "sci.viewpoint.swapped", "Scientist 2 says the bloom grows whatever the rainfall."),
           ("Phosphorus levels have risen sharply.", "sci.claim.unsupported", "Scientist 2 says phosphorus has barely changed.")]),
         ("Both scientists would most likely agree that:",
          "the size of the bloom changes from year to year.",
          [("phosphorus is the main cause of the bloom.", "sci.viewpoint.swapped", "Only Scientist 1 holds this view."),
           ("summer temperature controls the bloom.", "sci.viewpoint.swapped", "Only Scientist 2 holds this view."),
           ("rainfall has no effect on the lake.", "sci.claim.unsupported", "Scientist 1 says rainfall matters, so they would not agree.")]),
         ("Which finding, if true, would most weaken Scientist 2's explanation?",
          "In the warmest July on record, the bloom was unusually small.",
          [("Phosphorus levels have stayed steady for twenty years.", "sci.claim.unsupported", "This supports Scientist 2, who says phosphorus has barely changed."),
           ("Blooms were largest in the years with the warmest Julys.", "sci.claim.unsupported", "This supports Scientist 2."),
           ("Farms near the lake used more fertilizer this year.", "sci.claim.unsupported", "This bears on Scientist 1's explanation, not on whether warmth drives the bloom.")]),
         ("Suppose the farms stopped using fertilizer but the bloom stayed the same size. This result would be more consistent with:",
          "Scientist 2's explanation only.",
          [("Scientist 1's explanation only.", "sci.viewpoint.swapped", "Scientist 1 predicts a smaller bloom without fertilizer."),
           ("both explanations.", "sci.claim.unsupported", "An unchanged bloom without fertilizer contradicts Scientist 1."),
           ("neither explanation.", "sci.claim.unsupported", "Scientist 2 says fertilizer does not drive the bloom, so an unchanged bloom fits that view.")]),
     ]},
    {"title": "How a fictional desert beetle collects water",
     "text": "The fictional Namor beetle survives in a desert where it almost never rains. Two students explain how it gets water.\n\n"
             "Student 1\nOn foggy mornings the beetle tilts its back into the wind. Tiny droplets of fog collect on bumps on "
             "its shell, grow heavy and roll down to its mouth. Without fog, the beetle would get almost no water.\n\n"
             "Student 2\nThe beetle gets most of its water from the plants it eats. Desert seeds and leaves hold water, and "
             "the beetle's body loses very little of it. Fog-basking is rare and supplies only a small share of its water.",
     "qs": [
         ("According to Student 1, the beetle gets water mainly from:",
          "fog that collects on its shell.",
          [("the plants it eats.", "sci.viewpoint.swapped", "That is Student 2's explanation."),
           ("rain that falls on the sand.", "sci.claim.unsupported", "Both students say it almost never rains there."),
           ("water stored in its shell over months.", "sci.claim.unsupported", "Neither student describes stored water.")]),
         ("Student 2 would most likely predict that beetles kept in a fog-free cage with plenty of moist leaves would:",
          "stay healthy.",
          [("lose water quickly and weaken.", "sci.viewpoint.swapped", "Student 1 would predict this; Student 2 says food supplies most water."),
           ("stop eating leaves.", "sci.claim.unsupported", "Neither student says the beetle stops eating."),
           ("grow more shell bumps.", "sci.claim.unsupported", "Shell bumps are not part of Student 2's explanation.")]),
         ("Which observation would best support Student 1?",
          "Beetles that were kept from basking in fog lost body water even when given seeds.",
          [("Beetles given moist leaves stayed healthy without fog.", "sci.viewpoint.swapped", "This supports Student 2."),
           ("Desert seeds contain a large share of water.", "sci.viewpoint.swapped", "This supports Student 2's claim about food."),
           ("Fog is rare in the beetle's desert.", "sci.trend.reversed", "Rare fog weakens Student 1, who says fog is the main source.")]),
         ("The two students disagree mainly about:",
          "which source supplies most of the beetle's water.",
          [("whether the beetle needs water at all.", "sci.claim.unsupported", "Both assume the beetle needs water."),
           ("whether it ever rains in the desert.", "sci.claim.unsupported", "Both say it almost never rains."),
           ("whether the beetle eats plants.", "sci.claim.unsupported", "Student 1 does not deny that the beetle eats plants.")]),
         ("Both students would most likely agree that:",
          "the beetle must get water without relying on rain.",
          [("fog is the beetle's main water source.", "sci.viewpoint.swapped", "Only Student 1 says this."),
           ("food is the beetle's main water source.", "sci.viewpoint.swapped", "Only Student 2 says this."),
           ("the beetle loses water quickly.", "sci.claim.unsupported", "Student 2 says the beetle loses very little water.")]),
     ]},
]


def conflicting_viewpoints(start: int) -> list[dict[str, Any]]:
    out = []
    for k, cv in enumerate(_CV):
        sid = f"act-sci-15-{start + k:03d}"
        stim = {"type": "science", "title": cv["title"], "text": cv["text"]}
        rng = random.Random(sid)
        for pos, (q, key, wrongs) in enumerate(cv["qs"], 1):
            choices, letter, traps = _choice(rng, key, list(wrongs))
            out.append({"id": f"{sid}-{pos}", "exam": "ACT", "content_area": AREA_EVAL,
                        "skill": "act.science.conflicting_viewpoints", "task_type": "act_science_viewpoints",
                        "answer_format": "multiple_choice", "question": q, "choices": choices,
                        "answer": {"choice": letter}, "traps": traps,
                        "solution": [f"The answer follows from the text: {key}"], "stimulus": stim,
                        "set_id": sid, "set_pos": pos, "difficulty": "easy" if pos <= 2 else "medium",
                        "key_check": {"type": "template_answer", "correct_text": key, "template": "act_science.viewpoints.v15"},
                        "provenance": dict(PROV, template="act_science.viewpoints.v15")})
    return out


def generate(seed: int = 15, rounds: int = 2) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    items: list[dict[str, Any]] = []
    n = 0
    for _ in range(rounds):
        for sc in _scenarios():
            n += 1
            items += passage(rng, sc, n)
    items += conflicting_viewpoints(n + 1)
    return items


def manifest() -> dict[str, Any]:
    return {"id": "act_science", "name": "ACT Science (optional section)", "exam": "ACT", "version": "2026.11-v15",
            "source_note": "Original fictional experiments; every chart is drawn from stored data and every "
                           "data-question key is computed by prepzy_check.act_science. Not official ACT items.",
            "content_areas": [AREA_DATA, AREA_INV, AREA_EVAL], "answer_formats": ["multiple_choice"],
            "skills": SKILLS}
