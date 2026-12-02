"""Question gates (backlog 1 Dec 2026, sections 3.1, 3.2 and the provenance part of 8): an AUDIT of the served banks.

Every gate here REPORTS. None changes an item, a key, an approval or what a student is served: the serve gate
(serve_gate.py) stays the only thing that decides serving during the pilot. Code only; gate 2 (blind solve) is the one
gate that calls a model, and it runs only when asked, behind a spending cap (`--blind-solve --cap-usd`).

Per served item (the bank `load_cartridge` serves today), with a status per gate: pass, flag, or n/a (the gate does
not apply to this item, or code cannot settle it; the reason is recorded):

  1  independent key     two routes agree. Items with givens and key values: route A substitutes the key values into
                         the givens (the serve gate's route); route B solves the givens with SymPy, never looking at the
                         key, and must find the keyed value. Quantitative comparison: route A is the exact proof
                         (qc_proof); route B samples admissible points numerically (floats, a grid) and must never see
                         a relation that contradicts the keyed letter (for D: must see two different relations).
  2  blind solve         (paid; not run by default) a model that never sees the key answers; disagreement -> review.
  3  distractor audit    each wrong option traced to a named error path: a verified diagnosis rule that reproduces it
                         (reproduced), a trap naming a library misconception (named), a trap with only a description
                         (described), or nothing (none). Options with no path are listed.
  4  uniqueness          one key; no two options with the same value (0.5 and 1/2); no wrong option that also
                         satisfies the givens; multiple select: exact set, and no other subset provably correct;
                         numeric entry: the accepted forms (integer, decimal, fraction; SAT grid-in decimals) listed
                         and checked against practice grading (practice.grade).
  5  near-copy           the stem with numbers blanked and names replaced; items with the same structure are grouped.
  6  difficulty/reality  label vs first-attempt correct rate, adult accounts only, items with 30+ such attempts.
  7  authenticity        what code can check: GMAT Quant has no geometry and no Data Sufficiency; GRE QC uses the four
                         fixed statements; option counts per format; SAT grid-in length; GMAT numbers friendly to
                         mental maths (no calculator).
  8  reading load        stem words against a provisional cap per difficulty band.
  9  solution quality    every worked-solution line the student checker can decide (key values, arithmetic,
                         identities: key_check) is true; lines it proves wrong are listed.
  10 provenance          question, key, solution, misconception notes and plain explanation versioned together: a
                         content hash per item, and mismatches listed (plain rewrites that no longer fit the item and
                         fall back to the original, plain wrong-option notes that fall back, misconception ids missing
                         from the library, diagnosis rules that point at the key or at no option).

Section 3.2 extras: GRE QC "cannot be determined" needs two substitutions with different outcomes (qc_proof already
requires it; reported per item), and GRE Data Interpretation sets use only the shown data (reported).

Run: python -m prepzy_check.question_gates --exam gre_quant --out reports/question_gates/
     (--exam all for the three open exams; --db PATH for gate 6; gate 2 only with --blind-solve --cap-usd N)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import signal
import sys
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OPEN = ("sat_math", "gre_quant", "gmat_quant")
RULES_VERSION = "gates-2026-12-01.1"
PASS, FLAG, NA = "pass", "flag", "n/a"
GATES = {
    "g1_independent_key": "Independent key",
    "g2_blind_solve": "Blind solve (paid, opt-in)",
    "g3_distractors": "Distractor audit",
    "g4_uniqueness": "Uniqueness",
    "g5_near_copy": "Near-copy",
    "g6_difficulty_reality": "Difficulty vs reality",
    "g7_authenticity": "Authenticity",
    "g8_reading_load": "Reading load",
    "g9_solution_quality": "Solution quality",
    "g10_provenance": "Provenance",
}
MIN_ATTEMPTS = 30                                  # gate 6: adult first attempts before the real rate is compared
# gate 8: provisional stem-word caps per difficulty band (a report threshold, not a rule yet; calibrate with reviewers)
WORD_CAPS = {"sat_math": {"easy": 70, "medium": 100, "hard": 130},
             "gre_quant": {"easy": 60, "medium": 90, "hard": 120},
             "gmat_quant": {"easy": 70, "medium": 100, "hard": 130}}
SOLVE_SECONDS = 4                                  # gate 1 route B: SymPy time per item before "unsettled"
BLIND_TOKENS_IN, BLIND_TOKENS_OUT = 700, 300       # gate 2 per-item estimate
BLIND_DEFAULT_PRICE = (1.0, 5.0)                   # USD per million tokens (in, out) when no price is configured


# ------------------------------------------------------------------------------ helpers
class _Timeout(Exception):
    pass


@contextmanager
def _time_limit(seconds: int):
    """SIGALRM limit (main thread, Unix); elsewhere no limit."""
    try:
        old = signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(_Timeout()))
    except (ValueError, AttributeError):           # not the main thread, or no SIGALRM
        yield
        return
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def _num(text: Any):
    """An exact SymPy number for an option or key ('$400', '3/4', '0.5'), else None."""
    from prepzy_check.answers import to_value
    try:
        return to_value(str(text))
    except Exception:                              # noqa: BLE001
        return None


def _eq(a, b) -> bool:
    try:
        return abs(float(a) - float(b)) <= 1e-9 * max(1.0, abs(float(b)))
    except (TypeError, ValueError):
        return False


def _keyed_value(q):
    if q.answer_format in ("student_produced_response", "numeric_entry"):
        return _num(q.correct_value or "")
    if len(q.correct_choices) == 1:
        return _num(q.choices.get(next(iter(q.correct_choices)), ""))
    return None


# ------------------------------------------------------------------------------ gate 1: independent key
_ROUTE_B: dict[tuple, dict] = {}


def solve_givens(q) -> dict:
    """Cached per item content (gates 1 and 4 both use it)."""
    k = (q.id, q.givens, tuple(sorted(q.key_values.items())))
    if k not in _ROUTE_B:
        if len(_ROUTE_B) > 20000:
            _ROUTE_B.clear()
        _ROUTE_B[k] = _solve_givens(q)
    return _ROUTE_B[k]


def _solve_givens(q) -> dict:
    """Route B: solve the givens for the declared unknowns with SymPy, without the key. Returns
    {"status": solved|unsettled, "solutions": [{name: value}], "why": ...}."""
    import sympy as sp

    from prepzy_check import key_check
    names = list(q.key_values)
    eqs = []
    for g in q.givens:
        parsed = key_check._sides(g)
        if parsed is None:
            return {"status": "unsettled", "why": f"cannot parse given {g!r}"}
        exprs, rels = parsed
        if any(r != "=" for r in rels):
            return {"status": "unsettled", "why": "a given is an inequality"}
        eqs += [sp.Eq(a, b) for a, b in zip(exprs, exprs[1:])]
    syms = {s.name: s for e in eqs for s in e.free_symbols}
    if not names or not set(names) <= set(syms) or set(syms) - set(names):
        return {"status": "unsettled", "why": "the givens use names other than the declared unknowns"}
    order = [syms[n] for n in names]
    try:
        with _time_limit(SOLVE_SECONDS):
            sols = sp.solve(eqs, order, dict=True)
    except _Timeout:
        return {"status": "unsettled", "why": "SymPy did not finish in time"}
    except Exception as exc:                       # noqa: BLE001
        return {"status": "unsettled", "why": f"SymPy could not solve: {type(exc).__name__}"}
    real = []
    for s in sols:
        if len(s) != len(order) or any(v.free_symbols for v in s.values()):
            return {"status": "unsettled", "why": "the givens do not fix every unknown"}
        try:
            if all(abs(complex(v).imag) < 1e-12 for v in s.values()):
                real.append({k.name: v for k, v in s.items()})
        except (TypeError, ValueError):
            return {"status": "unsettled", "why": "a solution is not a number"}
    if not real:
        return {"status": "unsettled", "why": "no real solution"}
    return {"status": "solved", "solutions": real}


def _qc_sample(cert: dict) -> set[str] | None:
    """Route B for QC: evaluate the quantities on a fixed grid of points that satisfy the givens (floats)."""
    import sympy as sp

    from prepzy_check import qc_proof
    c = qc_proof._Cert(cert)
    syms = [c.syms[v] for v in c.names]
    mods = [{"floor": math.floor, "ceiling": math.ceil, "Abs": abs, "sqrt": math.sqrt}, "math"]
    fa, fb = sp.lambdify(syms, c.a, mods), sp.lambdify(syms, c.b, mods)
    gs = [sp.lambdify(syms, g.lhs - g.rhs, mods) if isinstance(g, sp.Rel) else None for g in c.given]
    if any(f is None for f in gs):
        return None
    kinds = [type(g) for g in c.given]
    if len(syms) == 0:
        grid = [()]
    elif len(syms) == 1:
        vals = sorted({*range(-120, 121), *(k / 2 for k in range(-40, 41)), *(k / 4 for k in range(-12, 13)),
                       *(float(p) + d for p in c.params.values() for d in (-1, -0.5, 0, 0.5, 1))})
        grid = [(v,) for v in vals]
    else:
        vals = sorted({*range(-30, 31), *(k / 2 for k in range(-8, 9))})
        grid = [(a, b) for a in vals for b in vals]
    tests = {sp.Eq: lambda d: abs(d) < 1e-9, sp.Ne: lambda d: abs(d) >= 1e-9, sp.Lt: lambda d: d < -1e-12,
             sp.Le: lambda d: d <= 1e-12, sp.Gt: lambda d: d > 1e-12, sp.Ge: lambda d: d >= -1e-12}
    seen: set[str] = set()
    for pt in grid:
        if any(abs(x - round(x)) > 1e-12 for v, x in zip(c.names, pt) if v in c.integer):
            continue
        try:
            if not all(tests[k](float(f(*pt))) for f, k in zip(gs, kinds)):
                continue
            a, b = float(fa(*pt)), float(fb(*pt))
        except (ValueError, ZeroDivisionError, OverflowError, TypeError, KeyError):
            continue
        if not (math.isfinite(a) and math.isfinite(b)):
            continue
        if c.compare == "squares":
            if a < 0 or b < 0:
                continue
            a, b = math.sqrt(a), math.sqrt(b)
        d = a - b
        seen.add("C" if abs(d) <= 1e-9 * max(1.0, abs(a), abs(b)) else "A" if d > 0 else "B")
    return seen


def gate1(q) -> tuple[str, dict]:
    kc = q.key_check if isinstance(q.key_check, dict) else None
    if q.answer_format == "quantitative_comparison":
        if not kc or kc.get("type") != "qc_proof" or len(q.correct_choices) != 1:
            return NA, {"why": "no QC certificate"}
        from prepzy_check import qc_proof
        key = next(iter(q.correct_choices))
        ok, why = qc_proof.prove(kc, key)
        try:
            seen = _qc_sample(kc)
        except Exception as exc:                   # noqa: BLE001
            return (FLAG if not ok else NA), {"route_a": why, "route_b": f"sampling failed: {type(exc).__name__}"}
        if not ok:
            return FLAG, {"route_a": why, "route_b": sorted(seen or ())}
        if not seen:
            return NA, {"route_a": why, "route_b": "no admissible grid point (route B unsettled)"}
        if key != "D" and seen == {key}:
            return PASS, {"route_a": "proved", "route_b": f"every sampled point gives {key}"}
        if key == "D" and len(seen) >= 2:
            return PASS, {"route_a": "proved", "route_b": f"sampled points give {''.join(sorted(seen))}"}
        if key == "D":
            return NA, {"route_a": "proved", "route_b": "the grid found only one relation (D proved by witnesses)"}
        return FLAG, {"route_a": "proved", "route_b": f"sampled points give {''.join(sorted(seen))}, key {key}"}
    if q.id.startswith("sat-math-fig-") and kc and kc.get("type") == "computed":
        return NA, {"why": "key recomputed from the figure spec (tests/test_sat_figure_items.py); no second route here"}
    if not (q.givens and q.key_values):
        return NA, {"why": "no givens and key values"}
    from prepzy_check import serve_gate
    ok_a, why_a = serve_gate.key_is_proved(q)
    keyed = _keyed_value(q)
    rb = solve_givens(q)
    if rb["status"] != "solved":
        return (NA if ok_a else FLAG), {
            "route_a": why_a, "route_b": rb["why"]}
    if keyed is None:
        return NA, {"route_a": why_a, "route_b": "the keyed answer is not a single number"}
    asked = [n for n in q.key_values if _eq(q.key_values[n], keyed)]
    hits = [s for s in rb["solutions"] if any(_eq(s[n], keyed) for n in asked)]
    detail = {"route_a": why_a, "route_b": [{k: str(v) for k, v in s.items()} for s in rb["solutions"][:4]]}
    if ok_a and hits:
        return PASS, detail
    return FLAG, detail


# ------------------------------------------------------------------------------ gate 3: distractors
def _library():
    """The misconception library as the app sees it: the template modules register their entries on import."""
    from prepzy_check import misconceptions, templates  # noqa: F401
    return misconceptions.LIBRARY


def option_paths(q) -> dict[str, str]:
    """Per wrong option: reproduced | named | named_unknown_id | described | none."""
    from prepzy_check import diagnosis
    library = _library()
    out: dict[str, str] = {}
    for letter, text in q.choices.items():
        if letter in q.correct_choices:
            continue
        traps = [t for t in q.traps if str(t.answer).strip().upper() == letter
                 or (_num(t.answer) is not None and _num(text) is not None and _eq(_num(t.answer), _num(text)))]
        try:
            rule = diagnosis.lookup(q.id, letter)
        except Exception:                          # noqa: BLE001
            rule = None
        if rule:
            out[letter] = "reproduced"
        elif any(t.misconception and t.misconception in library for t in traps):
            out[letter] = "named"
        elif any(t.misconception for t in traps):
            out[letter] = "named_unknown_id"
        elif any((t.why or "").strip() for t in traps):
            out[letter] = "described"
        else:
            out[letter] = "none"
    return out


def gate3(q) -> tuple[str, dict]:
    if not q.choices or q.answer_format == "quantitative_comparison":
        return NA, {"why": "no distractors to trace (numeric entry or the four fixed QC statements)"}
    paths = option_paths(q)
    keyed_traps = [t.answer for t in q.traps if str(t.answer).strip().upper() in q.correct_choices]
    bad = {k: v for k, v in paths.items() if v in ("none", "named_unknown_id")}
    d = {"paths": paths}
    if keyed_traps:
        d["trap_on_key"] = keyed_traps
    if bad:
        d["no_path"] = sorted(k for k, v in bad.items() if v == "none")
    return (FLAG if bad or keyed_traps else PASS), d


# ------------------------------------------------------------------------------ gate 4: uniqueness
def accepted_forms(q) -> dict[str, bool]:
    """Equivalent forms of a numeric key and whether practice grading (practice.grade, what students are marked by)
    accepts each."""
    from prepzy_check.practice import grade
    key = _num(q.correct_value or "")
    if key is None:
        return {}
    try:
        fr = Fraction(str(key)) if key.is_Rational else None
    except (TypeError, ValueError):
        fr = None
    forms: list[str] = [str(q.correct_value).strip()]
    if fr is not None:
        if fr.denominator == 1:
            forms += [str(fr.numerator), f"{fr.numerator}.0"]
        else:
            forms.append(f"{fr.numerator}/{fr.denominator}")
            d = fr.denominator
            while d % 2 == 0:
                d //= 2
            while d % 5 == 0:
                d //= 5
            if d == 1:                                             # terminating decimal
                forms.append(format(float(fr), "f").rstrip("0").rstrip("."))
            if q.exam.lower().startswith("sat") or q.id.startswith("sat-"):
                # SAT grid-in: a repeating decimal is accepted to the grid's precision (truncated or rounded)
                f = float(fr)
                whole = str(abs(math.trunc(f))) if abs(f) >= 1 else ""          # ".6667", not "0.6667"
                places = (6 if f < 0 else 5) - len(whole) - 1 - (1 if f < 0 else 0)
                if places > 0:
                    sign = "-" if f < 0 else ""
                    for v in (math.trunc(abs(f) * 10**places) / 10**places, round(abs(f), places)):
                        txt = f"{v:.{places}f}"
                        forms.append(sign + (txt[1:] if txt.startswith("0.") else txt))
    out: dict[str, bool] = {}
    for f in dict.fromkeys(forms):
        try:
            out[f] = bool(grade(q, f).correct)
        except Exception:                                          # noqa: BLE001
            out[f] = False
    return out


def gate4(q, route_b: dict | None) -> tuple[str, dict]:
    d: dict[str, Any] = {}
    flags: list[str] = []
    if q.answer_format in ("student_produced_response", "numeric_entry"):
        forms = accepted_forms(q)
        d["accepted_forms"] = forms
        if not forms:
            flags.append("key_not_numeric")
        rejected = [f for f, ok in forms.items() if not ok]
        if rejected:
            flags.append("equivalent_form_rejected")
            d["rejected"] = rejected
    elif q.choices:
        if q.answer_format == "multiple_choice_multi":
            if not q.correct_choices:
                flags.append("no_key")
            d["multi_select"] = "exact set keyed; no per-option truth on record, so other subsets cannot be ruled out by code"
            flags.append("other_subsets_unchecked")
        elif len(q.correct_choices) != 1:
            flags.append("not_exactly_one_key")
        vals = {k: _num(v) for k, v in q.choices.items()}
        vals = {k: v for k, v in vals.items() if v is not None}
        same = sorted({tuple(sorted((a, b))) for a in vals for b in vals if a != b and _eq(vals[a], vals[b])})
        if same:
            flags.append("equivalent_options")
            d["equivalent_options"] = ["=".join(p) for p in same]
        if route_b and route_b.get("status") == "solved" and len(q.correct_choices) == 1:
            keyed = _keyed_value(q)
            asked = [n for n in q.key_values if keyed is not None and _eq(q.key_values[n], keyed)]
            others = {k for k, v in vals.items() if k not in q.correct_choices
                      and any(_eq(s[n], v) for s in route_b["solutions"] for n in asked)}
            if others:
                flags.append("wrong_option_satisfies_givens")
                d["also_satisfies_givens"] = sorted(others)
    else:
        return NA, {"why": "no options and no numeric key"}
    if flags:
        d["flags"] = flags
    return (FLAG if flags else PASS), d


# ------------------------------------------------------------------------------ gate 5: near-copy
_WORD = re.compile(r"[A-Za-z]+(?:'s)?|[-+]?\$?\d[\d,]*(?:\.\d+)?%?|[^\sA-Za-z\d]")
# words that start sentences in stems and are not names (a capitalised word outside this list is a name or a place)
_COMMON = set("""a an the if in of on at for to from by with what which how many much who whose when where why
each every all some any no one two three four five six seven eight nine ten there this that these those it its
let suppose assume given find solve consider after before during then on a an quantity column set list table
both neither either is are was were be has have had do does did can could will would should may might must
i ii iii x y z n k p q r s t""".split())


def skeleton(text: str) -> str:
    """The stem with numbers blanked and names replaced (structure only): "A train leaves Dover at 3 pm" and
    "A train leaves Leeds at 5 pm" have the same skeleton."""
    out = []
    for w in _WORD.findall(str(text or "")):
        if w[0].isdigit() or w[0] in "+-$" and len(w) > 1 and any(ch.isdigit() for ch in w):
            out.append("#")
        elif w[0].isalpha():
            low = w.lower()
            out.append("NAME" if w[0].isupper() and low not in _COMMON and len(w) > 1 else low)
    return " ".join(out)


# ------------------------------------------------------------------------------ gate 6: difficulty vs reality
def observed_difficulty(store, cartridge: str, *, now: datetime | None = None) -> dict[str, dict]:
    """Per item with MIN_ATTEMPTS+ adult first attempts: {n, correct, rate}. Empty when the table is missing."""
    from prepzy_check import consent
    year = (now or datetime.now(timezone.utc)).year
    try:
        rows = store.all("SELECT item_id, student, correct, at, id FROM attempts WHERE cartridge=? AND student IN "
                         "(SELECT id FROM accounts WHERE birth_year IS NOT NULL AND (? - birth_year - 1) > ?) "
                         "ORDER BY at, id", (cartridge, year, consent.ADULT_AGE))
    except Exception:                              # noqa: BLE001 - no table: no signal, never a guess
        return {}
    first: dict[tuple, int] = {}
    for r in rows:
        first.setdefault((r["item_id"], r["student"]), int(r["correct"] or 0))
    per: dict[str, list[int]] = defaultdict(list)
    for (item, _), c in first.items():
        per[item].append(c)
    return {i: {"n": len(v), "correct": sum(v), "rate": round(sum(v) / len(v), 3)}
            for i, v in per.items() if len(v) >= MIN_ATTEMPTS}


def band_from_rate(rate: float) -> str:
    return "easy" if rate >= 0.75 else "medium" if rate >= 0.45 else "hard"


def gate6(q, observed: dict | None) -> tuple[str, dict]:
    if observed is None:
        return NA, {"why": "no attempts database given"}
    o = observed.get(q.id)
    if not o:
        return NA, {"why": f"fewer than {MIN_ATTEMPTS} adult first attempts"}
    real = band_from_rate(o["rate"])
    d = {**o, "label": q.difficulty, "observed_band": real}
    return (PASS if real == q.difficulty else FLAG), d


# ------------------------------------------------------------------------------ gate 7: authenticity
_GEOMETRY = re.compile(r"\btriangle|\bcircle|\bangle\b|\bangles\b|\bperimeter\b|\bradius\b|\bdiameter\b|\bpolygon|"
                       r"\brectangle|\bcylinder|(?<!perfect )\bcube\b(?! root)|\bsphere|\bhypotenuse|\barea\b|\bvolume of\b|"
                       r"\bcoordinate plane\b|\bparallel lines\b", re.I)
# "\barea\b", not "\barea of\b" (1 Dec review): "If the new area is 2^24 square inches" was missed
_DS = re.compile(r"\bstatement \(?1\)?|\bstatements? \(1\) and \(2\)|\bsufficient to answer\b", re.I)


def _heavy_number(text: str) -> bool:
    for m in re.findall(r"\d[\d,]*(?:\.\d+)?", text):
        digits = m.replace(",", "")
        if "." in digits and len(digits.split(".")[1]) > 2:
            return True
        if len(digits.replace(".", "").strip("0")) > 5:
            return True
    return False


def gate7(q, cartridge: str) -> tuple[str, dict]:
    from prepzy_check.serve_gate import QC_CHOICES
    flags: list[str] = []
    stem = q.question or ""
    if cartridge == "gmat_quant":
        if q.answer_format == "data_sufficiency" or _DS.search(stem):
            flags.append("data_sufficiency_in_quant")
        if _GEOMETRY.search(stem):
            flags.append("geometry_in_gmat_quant")
        if q.answer_format == "multiple_choice_one" and len(q.choices) != 5:
            flags.append("not_five_options")
        if _heavy_number(stem + " " + " ".join(q.choices.values())):
            flags.append("numbers_not_mental_maths_friendly")
    elif cartridge == "gre_quant":
        if q.answer_format == "quantitative_comparison":
            if {k: " ".join(str(v).split()) for k, v in q.choices.items()} != QC_CHOICES:
                flags.append("qc_not_the_four_fixed_statements")
        elif q.answer_format == "multiple_choice_one" and len(q.choices) != 5:
            flags.append("not_five_options")
        elif q.answer_format == "numeric_entry" and q.choices:
            flags.append("numeric_entry_with_options")
        if q.answer_format not in ("quantitative_comparison", "multiple_choice_one", "multiple_choice_multi",
                                   "numeric_entry"):
            flags.append(f"format_not_in_gre_quant:{q.answer_format}")
    elif cartridge == "sat_math":
        if q.answer_format == "multiple_choice" and sorted(q.choices) != ["A", "B", "C", "D"]:
            flags.append("not_four_options_a_to_d")
        if q.answer_format == "student_produced_response":
            v = str(q.correct_value or "").strip()
            if len(v) > (6 if v.startswith("-") else 5):
                flags.append("grid_in_answer_too_long")
    return (FLAG if flags else PASS), ({"flags": flags} if flags else {})


# ------------------------------------------------------------------------------ gate 8: reading load
def words(q) -> int:
    text = q.question or ""
    if isinstance(q.stimulus, dict):
        text += " " + " ".join(str(v) for v in q.stimulus.values() if isinstance(v, str))
    return len(re.findall(r"[A-Za-z]+(?:'[a-z]+)?", text))


def gate8(q, cartridge: str) -> tuple[str, dict]:
    caps = WORD_CAPS.get(cartridge, {})
    cap = caps.get(q.difficulty or "medium", caps.get("medium", 100))
    n = words(q)
    return (FLAG if n > cap else PASS), {"words": n, "cap": cap}


# ------------------------------------------------------------------------------ gate 9: solution quality
def gate9(q) -> tuple[str, dict]:
    from prepzy_check import key_check
    lines = [None if re.match(r"\s*answer\b", s, re.I) else s for s in q.solution]
    checks = [key_check.check_key_values(q, lines), key_check.check_numeric(lines)]
    if q.identity_lines:
        checks.append(key_check.check_identities(lines))
    res = key_check.merge(*checks)
    decided = len(res.true_lines | {f.line for f in res.wrong})
    d = {"lines": sum(1 for x in lines if x), "decided": decided}
    if res.wrong:
        d["wrong"] = [{"line": f.line + 1, "text": q.solution[f.line][:160], "evidence": f.evidence} for f in res.wrong]
        return FLAG, d
    return (PASS if decided else NA), d


# ------------------------------------------------------------------------------ gate 10: provenance
def content_version(q) -> str:
    """One hash over everything a student sees for the item: question, options, key, solution, wrong-path notes."""
    blob = {"question": q.question, "choices": q.choices, "answer": q.answer, "solution": list(q.solution),
            "traps": [{"answer": t.answer, "why": t.why, "corrected_step": t.corrected_step,
                       "misconception": t.misconception} for t in q.traps]}
    return hashlib.sha256(json.dumps(blob, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def gate10(q, cartridge: str) -> tuple[str, dict]:
    from prepzy_check import diagnosis, plain_explanations as pe
    library = _library()
    d: dict[str, Any] = {"content_version": content_version(q)}
    flags: list[str] = []
    row = pe._load(str(ROOT / "cartridges")).get(q.id)
    if row is None:
        d["plain"] = "none"
    elif not pe._fits(row, q):
        d["plain"] = "stale"
        flags.append("plain_solution_falls_back")
    else:
        d["plain"] = "fits"
        stale = []
        for letter, note in row.get("traps", {}).items():
            live = [t for t in q.traps if str(t.answer).strip().upper() == letter.upper()]
            orig = live[0].why if live else None
            if letter.upper() in q.correct_choices or not live:
                stale.append(letter)
                continue
            if pe._on() and pe.trap_why(q, letter, orig) != note:
                stale.append(letter)
        if stale:
            flags.append("plain_trap_note_falls_back")
            d["stale_trap_notes"] = sorted(stale)
    unknown = sorted({t.misconception for t in q.traps if t.misconception and t.misconception not in library})
    if unknown:
        flags.append("misconception_not_in_library")
        d["unknown_misconceptions"] = unknown
    try:
        rules = diagnosis._load().get(q.id, ())
    except Exception:                              # noqa: BLE001
        rules = ()
    bad_rules = []
    for r in rules:
        ans = str(r.get("answer", ""))
        if q.choices:
            letter = ans.strip().upper()
            if letter in q.choices:
                if letter in q.correct_choices:
                    bad_rules.append(f"{ans}: points at the key")
            elif not any(_num(ans) is not None and _num(v) is not None and _eq(_num(ans), _num(v))
                         for v in q.choices.values()):
                bad_rules.append(f"{ans}: matches no option")
        else:
            key = _num(q.correct_value or "")
            if key is not None and _num(ans) is not None and _eq(_num(ans), key):
                bad_rules.append(f"{ans}: equals the key")
    if bad_rules:
        flags.append("diagnosis_rule_mismatch")
        d["diagnosis_rules"] = bad_rules
    if flags:
        d["flags"] = flags
    return (FLAG if flags else PASS), d


# ------------------------------------------------------------------------------ section 3.2
def qc_d_check(q) -> dict | None:
    """GRE QC keyed D: the certificate must carry two admissible substitutions with different outcomes."""
    if q.answer_format != "quantitative_comparison" or q.correct_choices != {"D"}:
        return None
    from prepzy_check import qc_proof
    kc = q.key_check if isinstance(q.key_check, dict) else {}
    try:
        c = qc_proof._Cert(kc)
        rels = {}
        for w in c.witnesses:
            ok, rel = c.at(w)
            if ok:
                rels.setdefault(rel, {k: str(v) for k, v in w.items()})
    except Exception as exc:                       # noqa: BLE001
        return {"ok": False, "why": f"certificate: {type(exc).__name__}"}
    return {"ok": len(rels) >= 2, "substitutions": rels}


def di_shown_data(q) -> dict | None:
    """Data Interpretation set item: numbers the solution uses as inputs must be in the shown data or stem, or be
    results of an earlier line. Report only."""
    if not q.set_id or not isinstance(q.stimulus, dict):
        return None
    shown = set(re.findall(r"\d+(?:\.\d+)?", json.dumps(q.stimulus) + " " + q.question))
    derived: set[str] = set()
    outside: list[str] = []
    for line in q.solution:
        left, _, right = line.partition("=")
        for n in re.findall(r"\d+(?:\.\d+)?", left):
            if n not in shown and n not in derived and n not in {"0", "1", "2", "100"}:
                outside.append(n)
        derived |= set(re.findall(r"\d+(?:\.\d+)?", right or left))
    return {"ok": not outside, "numbers_not_shown": sorted(set(outside))}


# ------------------------------------------------------------------------------ gate 2: blind solve (paid)
def blind_estimate(n_items: int, price: tuple[float, float] = BLIND_DEFAULT_PRICE) -> float:
    return n_items * (BLIND_TOKENS_IN * price[0] + BLIND_TOKENS_OUT * price[1]) / 1e6


def blind_solve(questions: list, provider, *, cap_usd: float, price: tuple[float, float] = BLIND_DEFAULT_PRICE) -> dict:
    """Ask a model that never sees the key; compare with the key by code. Refuses when the estimate exceeds the cap."""
    from prepzy_check.answers import check_answer, find_answer
    est = blind_estimate(len(questions), price)
    if est > cap_usd:
        return {"run": False, "why": f"estimate ${est:.2f} exceeds the cap ${cap_usd:.2f}", "estimate_usd": round(est, 4)}
    system = ("Solve the exam question. Reply with JSON only: {\"answer\": \"<the option letter(s) or the number>\", "
              "\"ambiguous\": true|false, \"why_ambiguous\": \"...\"}.")
    spent, out = 0.0, {}
    for q in questions:
        if spent + blind_estimate(1, price) > cap_usd:
            break
        opts = "\n".join(f"{k}. {v}" for k, v in q.choices.items())
        resp = provider.complete_json(system=system, prompt=f"{q.question}\n{opts}".strip(), max_tokens=BLIND_TOKENS_OUT)
        u = getattr(resp, "usage", None)
        spent += ((getattr(u, "input_tokens", 0) or BLIND_TOKENS_IN) * price[0]
                  + (getattr(u, "output_tokens", 0) or BLIND_TOKENS_OUT) * price[1]) / 1e6
        ans = str((resp.payload or {}).get("answer", ""))
        agree = check_answer(q, find_answer([f"Answer: {ans}"])).status == "correct"
        out[q.id] = {"model_answer": ans[:40], "agrees": agree, "ambiguous": bool((resp.payload or {}).get("ambiguous"))}
    return {"run": True, "spent_usd_estimate": round(spent, 4), "items": out,
            "disagree": sorted(i for i, r in out.items() if not r["agrees"] or r["ambiguous"])}


# ------------------------------------------------------------------------------ the run
def audit_exam(cartridge: str, *, store=None, root: Path = ROOT, carts: dict | None = None) -> dict:
    """Every gate on the bank served today for one exam. Read-only."""
    from prepzy_check.cartridge import load_cartridge
    cart = (carts or {}).get(cartridge) or load_cartridge(root / "cartridges" / cartridge)
    observed = observed_difficulty(store, cartridge) if store is not None else None
    rows: list[dict] = []
    groups: dict[str, list[str]] = defaultdict(list)
    from prepzy_check.level_audit import family
    fam = {q.id: family(q) for q in cart.questions.values()}
    for q in cart.questions.values():
        groups[skeleton(q.question)].append(q.id)
    for q in cart.questions.values():
        g: dict[str, tuple[str, dict]] = {}
        g["g1_independent_key"] = gate1(q)
        route_b = solve_givens(q) if (q.givens and q.key_values and q.choices) else None
        g["g2_blind_solve"] = (NA, {"why": "paid gate, not run (use --blind-solve --cap-usd)"})
        g["g3_distractors"] = gate3(q)
        g["g4_uniqueness"] = gate4(q, route_b)
        twins = groups[skeleton(q.question)]
        g["g5_near_copy"] = (FLAG, {"group": min(twins), "group_size": len(twins),
                                    "families": sorted({fam[i] for i in twins}),
                                    "same_structure_as": [i for i in twins if i != q.id][:5]}) \
            if len(twins) > 1 else (PASS, {})
        g["g6_difficulty_reality"] = gate6(q, observed)
        g["g7_authenticity"] = gate7(q, cartridge)
        g["g8_reading_load"] = gate8(q, cartridge)
        g["g9_solution_quality"] = gate9(q)
        g["g10_provenance"] = gate10(q, cartridge)
        row = {"id": q.id, "skill": q.skill, "format": q.answer_format, "difficulty": q.difficulty,
               "status": {k: s for k, (s, _) in g.items()},
               "detail": {k: v for k, (s, v) in g.items() if s == FLAG},
               "words": g["g8_reading_load"][1]["words"],
               "content_version": g["g10_provenance"][1]["content_version"]}
        qc = qc_d_check(q)
        if qc is not None:
            row["qc_cannot_be_determined"] = qc
        di = di_shown_data(q)
        if di is not None:
            row["di_shown_data"] = di
        rows.append(row)
    return {"cartridge": cartridge, "rows": rows, "summary": summarise(cartridge, rows, observed)}


def _spread(xs: list[int]) -> dict:
    xs = sorted(xs)
    if not xs:
        return {"items": 0}
    return {"items": len(xs), "median": xs[len(xs) // 2], "p90": xs[min(len(xs) - 1, int(len(xs) * 0.9))],
            "max": xs[-1]}


def summarise(cartridge: str, rows: list[dict], observed: dict | None) -> dict:
    per: dict[str, Counter] = {k: Counter(r["status"][k] for r in rows) for k in GATES}
    flags: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        for k, d in r["detail"].items():
            for f in d.get("flags", []):
                flags[k][f] += 1
    near = {r["detail"]["g5_near_copy"]["group"]: len(r["detail"]["g5_near_copy"]["families"])
            for r in rows if "g5_near_copy" in r["detail"]}
    qc = [r["qc_cannot_be_determined"] for r in rows if "qc_cannot_be_determined" in r]
    di = [r["di_shown_data"] for r in rows if "di_shown_data" in r]
    return {
        "cartridge": cartridge, "rules_version": RULES_VERSION, "served_items": len(rows),
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "gates": {k: {"name": GATES[k], **{s: per[k].get(s, 0) for s in (PASS, FLAG, NA)},
                      **({"flag_kinds": dict(flags[k].most_common())} if flags[k] else {})} for k in GATES},
        "g5_near_copy_groups": len(near),
        "g5_groups_spanning_families": sum(1 for n in near.values() if n > 1),
        "g8_words_by_band": {b: _spread([r["words"] for r in rows if (r["difficulty"] or "medium") == b])
                             for b in ("easy", "medium", "hard")},
        "g6_items_measured": None if observed is None else len(observed),
        "qc_cannot_be_determined": {"items": len(qc), "two_different_substitutions": sum(1 for x in qc if x["ok"])},
        "di_sets": {"items": len(di), "only_shown_data": sum(1 for x in di if x["ok"])},
        "serving_changed": False,
        "note": "Audit only: nothing here changes what students are served. Flags are for review, not verdicts.",
    }


def option_path_totals(rows: list[dict], cart) -> Counter:
    c = Counter()
    for r in rows:
        q = cart.questions.get(r["id"])
        if q is not None and q.choices and q.answer_format != "quantitative_comparison":
            c.update(option_paths(q).values())
    return c


def markdown(s: dict) -> str:
    lines = [f"# Question gates: {s['cartridge']} ({s['rules_version']}, {s['generated']})", "",
             f"Served items audited: {s['served_items']}. {s['note']}", "",
             "| Gate | Pass | Flag | n/a | Flag kinds |", "|---|---|---|---|---|"]
    for g in s["gates"].values():
        kinds = ", ".join(f"{a} {b}" for a, b in (g.get("flag_kinds") or {}).items())
        lines.append(f"| {g['name']} | {g[PASS]} | {g[FLAG]} | {g[NA]} | {kinds} |")
    if s.get("g3_option_paths"):
        lines += ["", "Wrong-option paths (gate 3): " + ", ".join(f"{k} {v}" for k, v in s["g3_option_paths"].items())]
    lines += ["", f"Near-copy groups (gate 5): {s['g5_near_copy_groups']} (same structure, numbers and names blanked); "
              f"{s['g5_groups_spanning_families']} span more than one template family or source. Items from one "
              "template family are copies by this definition; serve at most one per student session.",
              "Reading load (gate 8), stem words by band (median / p90 / max; cap): " + "; ".join(
                  f"{b} {w.get('median', '-')} / {w.get('p90', '-')} / {w.get('max', '-')} ({WORD_CAPS[s['cartridge']][b]})"
                  for b, w in s["g8_words_by_band"].items()) + ".",
              "Difficulty vs reality (gate 6): "
              + ("not run (no attempts database given)." if s["g6_items_measured"] is None
                 else f"{s['g6_items_measured']} items with {MIN_ATTEMPTS}+ adult first attempts."),
              f"GRE QC 'cannot be determined': {s['qc_cannot_be_determined']['two_different_substitutions']} of "
              f"{s['qc_cannot_be_determined']['items']} carry two substitutions with different outcomes.",
              f"Data Interpretation set items: {s['di_sets']['items']} served; {s['di_sets']['only_shown_data']} use only "
              "shown data.",
              "", "Per-item flags: `<exam>.flags.ndjson` (only items with at least one flag)."]
    return "\n".join(lines) + "\n"


def write(result: dict, out_dir: Path, cart=None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    cid, rows, s = result["cartridge"], result["rows"], dict(result["summary"])
    if cart is not None:
        s["g3_option_paths"] = dict(option_path_totals(rows, cart))
    lines = []
    for r in rows:
        if not (r["detail"] or not r.get("qc_cannot_be_determined", {"ok": True})["ok"]):
            continue
        detail = dict(r["detail"])
        if "g5_near_copy" in detail:               # the group is enough to find the others
            detail["g5_near_copy"] = {k: v for k, v in detail["g5_near_copy"].items() if k != "same_structure_as"}
        slim = {k: r[k] for k in ("id", "skill", "format", "difficulty", "content_version")}
        slim["flags"] = detail
        if "qc_cannot_be_determined" in r and not r["qc_cannot_be_determined"]["ok"]:
            slim["qc_cannot_be_determined"] = r["qc_cannot_be_determined"]
        lines.append(json.dumps(slim, sort_keys=True, ensure_ascii=False, default=str) + "\n")
    (out_dir / f"{cid}.flags.ndjson").write_text("".join(lines), encoding="utf-8")
    (out_dir / f"{cid}.summary.json").write_text(json.dumps(s, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (out_dir / f"{cid}.md").write_text(markdown(s), encoding="utf-8")
    return s


def load_summary(cartridge: str, out_dir: Path | None = None) -> dict | None:
    path = (out_dir or ROOT / "reports" / "question_gates") / f"{cartridge}.summary.json"
    if cartridge not in OPEN or not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m prepzy_check.question_gates",
        description="Question gates audit (reports only; never changes what students are served).",
        epilog=f"Gate 2 cost: about ${blind_estimate(1):.4f} per item at ${BLIND_DEFAULT_PRICE[0]:g}/${BLIND_DEFAULT_PRICE[1]:g} "
               f"per million tokens (~{BLIND_TOKENS_IN} in, ~{BLIND_TOKENS_OUT} out), so ~${blind_estimate(1200):.2f} for "
               "1,200 items; it refuses to start when the estimate exceeds --cap-usd.")
    ap.add_argument("--exam", required=True, help="sat_math | gre_quant | gmat_quant | all")
    ap.add_argument("--out", default=str(ROOT / "reports" / "question_gates"))
    ap.add_argument("--db", help="attempts database for gate 6 (SQLite path); omitted: gate 6 not run")
    ap.add_argument("--blind-solve", action="store_true", help="run gate 2 (paid model calls; needs --cap-usd)")
    ap.add_argument("--cap-usd", type=float, default=0.0, help="spending cap for gate 2 (USD)")
    a = ap.parse_args(argv)
    exams = OPEN if a.exam == "all" else (a.exam,)
    if any(e not in OPEN for e in exams):
        ap.error(f"--exam must be one of {', '.join(OPEN)} or all")
    if a.blind_solve and a.cap_usd <= 0:
        ap.error("--blind-solve needs --cap-usd greater than 0")
    store = None
    if a.db:
        from prepzy_check.db import Store
        store = Store(a.db, migrate=False)
    from prepzy_check.cartridge import load_cartridge
    for cid in exams:
        cart = load_cartridge(ROOT / "cartridges" / cid)
        res = audit_exam(cid, store=store, carts={cid: cart})
        if a.blind_solve:
            from prepzy_check import ai_cost
            provider = ai_cost.provider_from_env()
            if provider is None:
                ap.error("--blind-solve needs PREPZY_LLM and PREPZY_LLM_MODEL set")
            res["summary"]["g2_blind_solve"] = blind_solve(list(cart.questions.values()), provider, cap_usd=a.cap_usd)
        s = write(res, Path(a.out), cart)
        print(cid, s["served_items"], {k: g[FLAG] for k, g in s["gates"].items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
