"""Question templates: one template -> hundreds of verified, original questions.

Writing cartridge questions by hand (givens, key values, traps) is the slowest part of the
product. A template writes them instead. For one skill it samples parameters, then emits:

  * a cartridge item (question text, choices, answer key, givens, key values, solution, faster
    method) whose answer is computed by code, not typed,
  * traps generated from the mistake library (misconceptions.py): each misconception computes
    where its wrong path leads, so every distractor is a real, explainable mistake,
  * labelled benchmark cases: clean working, shortcut working (backsolving / plugging in) and
    flawed working with the exact first wrong line and misconception.

So the content library and the benchmark grow together, and every item is original: the
skill and the maths are general knowledge, the wording and numbers are generated here. Items
adapted from outside sources go through provenance.py instead.

    from prepzy_check.templates import generate
    items, cases = generate("sat_math", per_template=50, seed=7)
"""

from __future__ import annotations

import random
import re
import zlib
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Callable

from prepzy_check import misconceptions as mc

LETTERS_SAT = "ABCD"
LETTERS_GRE = "ABCDE"


@dataclass
class BenchCase:
    case_id: str
    cartridge: str
    item: dict[str, Any]
    kind: str                         # clean | shortcut | flawed
    lines: list[str]
    first_wrong: int | None = None    # 0-based line index, flawed cases only
    misconception: str | None = None
    error_type: str | None = None

    @property
    def content_area(self) -> str:
        return self.item["content_area"]

    @property
    def skill(self) -> str:
        return self.item["skill"]


@dataclass
class Template:
    name: str
    cartridge: str
    skill: str
    content_area: str
    answer_format: str
    build: Callable[[random.Random], tuple[dict[str, Any], list[tuple]]]
    misconceptions: tuple[str, ...] = field(default_factory=tuple)


# ---------------------------------------------------------------------- helpers

def num(v: Any) -> str:
    """A number as a student would write it: 50, 2.5, 25/3."""
    f = Fraction(v).limit_denominator(10_000)
    if f.denominator == 1:
        return str(f.numerator)
    as_float = f.numerator / f.denominator
    if round(as_float, 4) == as_float and len(repr(as_float)) <= 7:
        return f"{as_float:g}"
    return f"{f.numerator}/{f.denominator}"


def _choices(rng: random.Random, values: list[str], letters: str, fillers: list[str],
             prefix: str = "") -> tuple[dict[str, str], dict[str, str]]:
    """Choices from the key value, the trap values and fillers. Returns (choices, value->letter)."""
    seen: list[str] = []
    for v in values + fillers:
        if v not in seen:
            seen.append(v)
        if len(seen) == len(letters):
            break
    rng.shuffle(seen)
    if len(seen) < len(letters):
        # v0.15: when the traps and fillers collapse onto each other (small numbers, a key of 0)
        # the item used to ship with 2-4 options and was excluded from mocks. Top it up with
        # distinct numeric neighbours of the key. This draws nothing from `rng`, so every other
        # generated item stays byte-for-byte identical; the rotation is a stable hash so the
        # added options are not always the last letters.
        extra = filler_neighbours(values[0] if values else seen[0], seen, len(letters) - len(seen))
        if extra:
            seen = seen + extra
            turn = zlib.crc32("|".join(seen).encode()) % len(seen)
            seen = seen[turn:] + seen[:turn]
    choices = {letters[i]: f"{prefix}{v}" for i, v in enumerate(seen)}
    return choices, {v: letters[i] for i, v in enumerate(seen)}


_NUM_CHOICE = re.compile(r"^(?P<lead>[$]?)(?P<num>-?\d+(?:\.\d+)?(?:/\d+)?)(?P<tail>\s*(?:%|π|°)?)$")


def _as_fraction(text: str) -> Fraction | None:
    m = _NUM_CHOICE.match(text.strip())
    if not m:
        return None
    try:
        return Fraction(m.group("num"))
    except (ValueError, ZeroDivisionError):
        return None


def filler_neighbours(key: str, existing: list[str], need: int) -> list[str]:
    """`need` numeric options near `key`, written the way the key is written, that differ in
    value from every option already shown. Only a number can be topped up this way: for an
    expression key the list comes back short and the item stays out of mocks, as before."""
    m = _NUM_CHOICE.match(str(key).strip())
    if not m or need <= 0:
        return []
    lead, raw, tail = m.group("lead"), m.group("num"), m.group("tail")
    k = Fraction(raw)
    taken = {v for v in (_as_fraction(x) for x in existing) if v is not None}
    if "/" in raw:
        step = Fraction(1, Fraction(raw).denominator)
    elif "." in raw:
        step = Fraction(1, 10 ** len(raw.split(".")[1]))
    else:
        step = Fraction(1)
    if tail.strip() == "%" and k.denominator == 1 and k % 5 == 0 and k != 0:
        step = Fraction(5)                      # 150% sits next to 155%, not 151%
    cands = [k + step, k - step, 2 * k, k + 2 * step, k - 2 * step, k + 3 * step, k * 3,
             k + 5 * step, k + 10 * step, k + 4 * step, k + 6 * step, k + 7 * step]
    if k / 2 == int(k / 2) or "/" in raw or "." in raw:
        cands.insert(3, k / 2)
    nonneg = k >= 0 and all((_as_fraction(x) or 0) >= 0 for x in existing)
    out: list[str] = []
    for c in cands:
        if c in taken or (nonneg and c < 0):
            continue
        if "/" in raw:
            text = num(c) if c.denominator != 1 else str(c.numerator)
            if c.denominator != 1:
                text = f"{c.numerator}/{c.denominator}"
        elif "." in raw:
            places = len(raw.split(".")[1])
            text = f"{float(c):.{places}f}"
        else:
            if c.denominator != 1:
                continue
            text = str(c.numerator)
        taken.add(c)
        out.append(f"{lead}{text}{tail}")
        if len(out) == need:
            break
    return out


def _trap(m_id: str, answer: str, params: dict, trap_values: list[float] = ()) -> dict:
    m = mc.LIBRARY[m_id]
    why, corrected = m.render(params)
    return {"answer": answer, "error_type": m.error_type, "why": why,
            "corrected_step": corrected, "trap_values": list(trap_values),
            "misconception": m_id}


def _signed(coef: int, var: str = "") -> str:
    """'+ 3x' / '- 3x' for building equations."""
    sign = "+" if coef >= 0 else "-"
    mag = abs(coef)
    body = (f"{mag}{var}" if mag != 1 or not var else var)
    return f"{sign} {body}"


# ---------------------------------------------------------------------- SAT Algebra

def _linear_one(letters: str, fmt: str):
    def build(rng: random.Random):
        a, x, b = rng.randint(2, 9), rng.randint(2, 12), rng.randint(2, 15)
        c = a * x + b
        wrong = Fraction(c + b, a)
        p = {"a": a, "b": b, "c": c, "x": x, "c_minus_b": c - b}
        q = rng.choice(["If {a}x + {b} = {c}, what is the value of x?",
                        "What value of x satisfies {a}x + {b} = {c}?",
                        "Solve for x: {a}x + {b} = {c}."]).format(**p)
        item = {"question": q, "givens": [f"{a}*x + {b} = {c}"], "key_values": {"x": x},
                "solution": [f"{a}x + {b} = {c}", f"{a}x = {c - b} (subtract {b})", f"x = {x}"],
                "faster_method": f"Try the choices: {a}({x}) + {b} = {c}."}
        traps = [("lin.move_term_keeps_sign", num(wrong), [c + b]),
                 ("lin.stopped_early", num(c - b), [])]
        if fmt.startswith("multiple_choice"):
            choices, at = _choices(rng, [num(x)] + [t[1] for t in traps], letters,
                                   [num(x + 1), num(2 * x), num(x - 1)])
            item.update(choices=choices, answer={"choice": at[num(x)]})
            key = at[num(x)]
            tr = [_trap(m, at[v], p, tv) for m, v, tv in traps]
            ans = lambda v: f"Answer: {at[v]}"  # noqa: E731
        else:
            item.update(answer={"value": num(x)})
            key = num(x)
            tr = [_trap(m, v, p, tv) for m, v, tv in traps]
            ans = lambda v: f"Answer: {v}"  # noqa: E731
        item["solution"].append(f"Answer: {key}")
        item["traps"] = tr
        cases = [
            ("clean", [f"{a}x + {b} = {c}", f"{a}x = {c - b}", f"x = {x}", ans(num(x))], None, None),
            ("shortcut", [f"{a}*{x} + {b} = {c}", ans(num(x))], None, None),
            ("flawed", [f"{a}x + {b} = {c}", f"{a}x = {c + b}", f"x = {num(wrong)}",
                        ans(num(wrong))], 1, "lin.move_term_keeps_sign"),
            ("flawed", [f"{a}x + {b} = {c}", f"{a}x = {c - b + 2}",
                        f"x = {num(Fraction(c - b + 2, a))}",
                        f"Answer: {num(Fraction(c - b + 2, a))}"], 1, None),
        ]
        if fmt.startswith("multiple_choice"):
            cases.append(("flawed", [f"{a}x + {b} = {c}", f"{a}x = {c - b}", ans(num(c - b))],
                          2, "lin.stopped_early"))
        return item, cases
    return build


def _systems(rng: random.Random):
    x = rng.randint(4, 15)
    y = rng.randint(1, x - 1)
    s, d = x + y, x - y
    p = {"s": s, "d": d, "x": x, "y": y}
    q = rng.choice(["x + y = {s} and x - y = {d}. What is the value of x?",
                    "If x + y = {s} and x - y = {d}, what is x?"]).format(**p)
    item = {"question": q, "givens": [f"x + y = {s}", f"x - y = {d}"],
            "key_values": {"x": x, "y": y}, "answer": {"value": str(x)},
            "solution": [f"Add the equations: 2x = {s + d}", f"x = {x}", f"Answer: {x}"],
            "faster_method": f"Adding the equations removes y at once: 2x = {s + d}.",
            "traps": [_trap("sys.solved_other_variable", str(y), p)]}
    cases = [
        ("clean", [f"x + y = {s}", f"x - y = {d}", f"2x = {s + d}", f"x = {x}", f"Answer: {x}"],
         None, None),
        ("shortcut", [f"2x = {s + d}", f"x = {x}", f"Answer: {x}"], None, None),
        ("flawed", [f"x + y = {s}", f"x - y = {d}", f"2x = {s + d + 2}", f"x = {x + 1}",
                    f"Answer: {x + 1}"], 2, None),
        ("flawed", [f"x + y = {s}", f"x - y = {d}", f"2y = {2 * y}", f"y = {y}",
                    f"Answer: {y}"], 4, "sys.solved_other_variable"),
    ]
    return item, cases


# ---------------------------------------------------------------------- SAT Advanced Math

def _quadratic(rng: random.Random):
    # v0.13: wider ranges (82 distinct equations was too few for the release benchmark)
    p_, q_ = rng.randint(2, 16), rng.randint(1, 12)
    while q_ == p_:
        q_ = rng.randint(1, 12)
    b = p_ - q_                       # x^2 - b x - pq
    pq = p_ * q_
    eq = f"x^2 {_signed(-b, 'x')} - {pq} = 0" if b else f"x^2 - {pq} = 0"
    params = {"p": p_, "q": q_, "pq": pq, "b": b}
    item = {"question": f"What is the positive solution to {eq}?",
            "givens": [eq.replace("^", "**")], "key_values": {"x": p_},
            "answer": {"value": str(p_)},
            "solution": [eq, f"(x - {p_})(x + {q_}) = 0", f"x = {p_} or x = -{q_}",
                         f"Answer: {p_}"],
            "faster_method": f"Plug in: {p_}² {_signed(-b)}({p_}) - {pq} = 0.",
            "traps": [_trap("quad.factor_sign_flip", str(q_), params)]}
    cases = [
        ("clean", [eq, f"(x - {p_})(x + {q_}) = 0", f"x = {p_}", f"Answer: {p_}"], None, None),
        ("shortcut", [f"{p_}^2 {_signed(-b)}*{p_} - {pq} = 0", f"Answer: {p_}"], None, None),
        ("flawed", [eq, f"(x + {p_})(x - {q_}) = 0", f"x = {q_}", f"Answer: {q_}"],
         1, "quad.factor_sign_flip"),
    ]
    return item, cases


def _exponential(rng: random.Random):
    base = rng.choice([2, 3, 5])
    k = rng.randint(1, 4)
    n = rng.randint(k + 2, k + {2: 6, 3: 4, 5: 3}[base])     # v0.13: 40 shapes, not 18
    value = base ** n
    x = n - k
    p = {"base": base, "k": k, "n": n, "x": x}
    item = {"question": f"If {base}^(x + {k}) = {value}, what is the value of x?",
            "givens": [f"{base}**(x + {k}) = {value}"], "key_values": {"x": x},
            "answer": {"value": str(x)},
            "solution": [f"{value} = {base}^{n}", f"x + {k} = {n}", f"x = {x}", f"Answer: {x}"],
            "faster_method": f"Write {value} as a power of {base}, then match exponents.",
            "traps": [_trap("exp.added_offset", str(n + k), p, [n + k])]}
    cases = [
        ("clean", [f"{base}^(x + {k}) = {base}^{n}", f"x + {k} = {n}", f"x = {x}",
                   f"Answer: {x}"], None, None),
        ("shortcut", [f"{base}^({x} + {k}) = {value}", f"Answer: {x}"], None, None),
        ("flawed", [f"{base}^(x + {k}) = {base}^{n}", f"x + {k} = {n}", f"x = {n + k}",
                    f"Answer: {n + k}"], 2, "exp.added_offset"),
    ]
    return item, cases


# ---------------------------------------------------------------------- SAT PSDA

ITEMS = ["jacket", "bicycle", "lamp", "backpack", "speaker", "pair of shoes"]


def _discount(rng: random.Random):
    pct = rng.choice([10, 20, 25, 40, 50])
    m = Fraction(100 - pct, 100)
    while True:
        P = rng.randrange(20, 401, 20)
        s = P * m
        if s.denominator == 1:
            break
    s = int(s)
    ps = Fraction(s * pct, 100)
    wrong_base = s + ps
    again = s - ps
    params = {"p": pct, "s": s, "m": num(m), "P": P}
    q = rng.choice(["A {item} costs ${s} after a {p}% discount. What was its original price?",
                    "After a {p}% discount, a {item} sells for ${s}. What was the price before "
                    "the discount?"]).format(item=rng.choice(ITEMS), **params)
    choices, at = _choices(rng, [num(P), num(wrong_base), num(again)], LETTERS_SAT,
                           [num(P + 10), num(2 * s)], prefix="$")
    item = {"question": q, "givens": [f"{num(m)}*P = {s}"], "key_values": {"P": P},
            "aliases": {"P": ["p"]}, "choices": choices, "answer": {"choice": at[num(P)]},
            "solution": ["Let P be the original price.", f"After {pct}% off, the price is "
                         f"{num(m)}P.", f"{num(m)}P = {s}", f"P = {s}/{num(m)} = {P}",
                         f"Answer: {at[num(P)]}"],
            "faster_method": f"Backsolve: {pct}% off ${P} is ${s}.",
            "traps": [_trap("pct.wrong_base", at[num(wrong_base)], params, [float(ps)]),
                      _trap("pct.subtracted_again", at[num(again)], params, [float(ps)])]}
    L = at[num(P)]
    cases = [
        ("clean", [f"{num(m)}P = {s}", f"P = {s}/{num(m)}", f"P = {P}", f"Answer: {L}"],
         None, None),
        ("shortcut", [f"{num(m)}*{P} = {s}", f"Answer: {L}"], None, None),
        ("flawed", [f"{pct}% of {s} = {num(ps)}", f"{s} + {num(ps)} = {num(wrong_base)}",
                    f"Answer: {at[num(wrong_base)]}"], 0, "pct.wrong_base"),
        ("flawed", [f"{pct}% of {s} = {num(ps)}", f"{s} - {num(ps)} = {num(again)}",
                    f"Answer: {at[num(again)]}"], 0, "pct.subtracted_again"),
        ("flawed", [f"{num(m)}P = {s}", f"P = {s}/{num(m)}", f"P = {P + 5}",
                    f"Answer: {P + 5}"], 2, None),
    ]
    return item, cases


def _mean(fmt_value: str):
    def build(rng: random.Random):
        n = rng.randint(4, 6)
        mean = rng.randint(8, 20)
        while True:
            given = [rng.randint(mean - 6, mean + 6) for _ in range(n - 1)]
            missing = n * mean - sum(given)
            wrong = (n - 1) * mean - sum(given)
            if missing > 0 and wrong > 0 and missing not in given:
                break
        total, S = n * mean, sum(given)
        listed = ", ".join(map(str, given[:-1])) + f" and {given[-1]}"
        p = {"n": n, "m": mean, "n_minus_1": n - 1, "total": total}
        item = {"question": f"The mean of {n} numbers is {mean}. {n - 1} of the numbers are "
                            f"{listed}. What is the remaining number?",
                "givens": [f"({' + '.join(map(str, given))} + x)/{n} = {mean}"],
                "key_values": {"x": missing}, "answer": {"value": str(missing)},
                "solution": [f"Total = {n} × {mean} = {total}", f"Sum of the {n - 1} = {S}",
                             f"x = {total} - {S} = {missing}", f"Answer: {missing}"],
                "faster_method": "Balance method: add up how far each number is from the mean; "
                                 "the missing number cancels the total.",
                "traps": [_trap("mean.total_from_wrong_count", str(wrong), p,
                                [(n - 1) * mean])]}
        plus = " + ".join(map(str, given))
        cases = [
            ("clean", [f"{n}*{mean} = {total}", f"{plus} = {S}",
                       f"x = {total} - {S}", f"x = {missing}", f"Answer: {missing}"], None, None),
            ("shortcut", [f"({plus} + {missing})/{n} = {mean}", f"Answer: {missing}"],
             None, None),
            ("flawed", [f"{n - 1}*{mean} = {(n - 1) * mean}", f"{plus} = {S}",
                        f"x = {(n - 1) * mean} - {S}", f"x = {wrong}", f"Answer: {wrong}"],
             0, "mean.total_from_wrong_count"),
            ("flawed", [f"{n}*{mean} = {total}", f"{plus} = {S + 3}",
                        f"x = {total} - {S + 3}", f"x = {missing - 3}",
                        f"Answer: {missing - 3}"], 1, None),
        ]
        return item, cases
    return build


# ---------------------------------------------------------------------- Geometry

# Every integer right triangle with hypotenuse <= 150, legs in both orders (v0.13: the six
# hand-picked families gave only 32 distinct items, too few for the release benchmark).
TRIPLES = [(a, b, c) for c in range(5, 151) for a in range(3, c) for b in range(3, c)
           if a != b and a * a + b * b == c * c]


def _pythagoras(letters: str | None, wording: str):
    def build(rng: random.Random):
        a, b, c = rng.choice(TRIPLES)
        ss = a * a + b * b
        p = {"a": a, "b": b, "c": c, "sum_sq": ss}
        q = wording.format(**p)
        item = {"question": q, "givens": [f"d**2 = {a}**2 + {b}**2"], "key_values": {"d": c},
                "solution": [f"d² = {a}² + {b}² = {ss}", f"d = {c}"],
                "faster_method": f"Spot the Pythagorean triple: {a}, {b}, {c}."}
        # no trap value for forgot_root: a^2 + b^2 also appears in correct working
        traps = [("pyth.added_legs", str(a + b), []), ("pyth.forgot_root", str(ss), [])]
        if letters:
            choices, at = _choices(rng, [str(c), str(a + b), str(ss)], letters,
                                   [str(c + 2), str(c - 1)])
            item.update(choices=choices, answer={"choice": at[str(c)]})
            ans = lambda v: f"Answer: {at[v]}"  # noqa: E731
            item["traps"] = [_trap(m, at[v], p, tv) for m, v, tv in traps]
            key = at[str(c)]
        else:
            item.update(answer={"value": str(c)})
            ans = lambda v: f"Answer: {v}"  # noqa: E731
            item["traps"] = [_trap(m, v, p, tv) for m, v, tv in traps]
            key = str(c)
        item["solution"].append(f"Answer: {key}")
        cases = [
            ("clean", [f"d^2 = {a}^2 + {b}^2", f"d^2 = {ss}", f"d = {c}", ans(str(c))],
             None, None),
            ("shortcut", [f"{a}^2 + {b}^2 = {c}^2", ans(str(c))], None, None),
            ("flawed", [f"d = {a} + {b}", f"d = {a + b}", ans(str(a + b))],
             0, "pyth.added_legs"),
            ("flawed", [f"d^2 = {a}^2 + {b}^2", f"d^2 = {ss}", f"d = {ss}", ans(str(ss))],
             2, "pyth.forgot_root"),
        ]
        return item, cases
    return build


# ---------------------------------------------------------------------- GRE Arithmetic

def _percent_change(rng: random.Random):
    r = rng.choice([25, 60, 100, 150, 300])
    while True:
        a = rng.randrange(20, 201, 5)
        b = Fraction(a * (100 + r), 100)
        if b.denominator == 1:
            break
    b = int(b)
    d = b - a
    on_new = Fraction(d * 100, b)
    ratio = Fraction(b * 100, a)
    p = {"a": a, "b": b, "answer": r}
    q = rng.choice(["The price of a book rises from ${a} to ${b}. By what percent did the "
                    "price increase?",
                    "A town's population grew from {a} to {b} thousand. What was the percent "
                    "increase?"]).format(**p)
    choices, at = _choices(rng, [num(r), num(on_new), num(ratio)], LETTERS_GRE,
                           [num(r + 10), num(d)])
    choices = {k: v + "%" for k, v in choices.items()}
    item = {"question": q, "choices": choices, "answer": {"choice": at[num(r)]},
            "solution": [f"Increase = {b} - {a} = {d}", f"{d}/{a} × 100 = {r}%",
                         f"Answer: {at[num(r)]}"],
            "faster_method": f"{b}/{a} = {num(Fraction(b, a))}, so the increase is {r}%.",
            "traps": [_trap("pctchg.new_as_base", at[num(on_new)], p,
                            [float(Fraction(d, b))])]}
    L = at[num(r)]
    cases = [
        ("clean", [f"{b} - {a} = {d}", f"{d}/{a} = {num(Fraction(d, a))}",
                   f"{num(Fraction(d, a))}*100 = {r}", f"Answer: {L}"], None, None),
        ("shortcut", [f"{b}/{a} = {num(Fraction(b, a))}", f"Answer: {L}"], None, None),
        ("flawed", [f"{b} - {a} = {d}", f"{d}/{b} = {num(Fraction(d, b))}",
                    f"{num(Fraction(d, b))}*100 = {num(on_new)}", f"Answer: {at[num(on_new)]}"],
         1, "pctchg.new_as_base"),
        ("flawed", [f"{b} - {a} = {d + 5}", f"{d + 5}/{a} = {num(Fraction(d + 5, a))}",
                    f"Answer: {num(Fraction(d + 5, a) * 100)}"], 0, None),
    ]
    return item, cases


# ---------------------------------------------------------------------- GMAT Data Sufficiency

def _data_sufficiency(rng: random.Random):
    from prepzy_check.ds import CHOICES, analyse
    x, y = rng.randint(2, 12), rng.randint(2, 12)
    a, b = rng.randint(2, 6), rng.randint(1, 9)
    shape = rng.choice("ABCDE")
    alone_x = f"{a}x + {b} = {a * x + b}"
    other = f"x + y = {x + y}"
    diff = f"x - y = {x - y}"
    double = f"{a}x + {a}y = {a * (x + y)}"
    s1, s2 = {"A": (alone_x, other), "B": (other, alone_x), "C": (other, diff),
              "D": (alone_x, f"x - {b} = {x - b}"), "E": (other, double)}[shape]
    r = analyse("x", [s1], [s2], [])
    params = {"s1_alone": r.explanation[0], "s2_alone": r.explanation[1],
              "together": r.explanation[-2]}
    wrong = {"C": "ds.combined_too_early", "E": "ds.missed_together",
             "D": "ds.overcounted_sufficiency"}
    traps = [_trap(m, letter, params) for letter, m in wrong.items() if letter != r.answer]
    item = {"question": f"What is the value of x? (1) {s1} (2) {s2}", "choices": dict(CHOICES),
            "answer": {"choice": r.answer}, "solution": list(r.explanation), "traps": traps,
            "ds": {"unknown": "x", "s1": [s1], "s2": [s2]}}
    cases = [("clean", [f"Answer: {r.answer}"], None, None)]
    for t_ in traps:
        cases.append(("flawed", [f"Answer: {t_['answer']}"], 0, t_["misconception"]))
    return item, cases


def _data_sufficiency_y(rng: random.Random):
    """v0.13: a second value-type DS template (unknown y, subtraction forms), so the DS slice
    can reach the ~300 clean cases the release gate's 1% bound needs."""
    from prepzy_check.ds import CHOICES, analyse
    y, z = rng.randint(2, 15), rng.randint(2, 15)
    a, b = rng.randint(2, 7), rng.randint(1, 12)
    shape = rng.choice("ABCDE")
    alone_y = f"{a}y - {b} = {a * y - b}"
    other = f"y + z = {y + z}"
    diff = f"z - y = {z - y}"
    double = f"{a}y + {a}z = {a * (y + z)}"
    s1, s2 = {"A": (alone_y, other), "B": (other, alone_y), "C": (other, diff),
              "D": (alone_y, f"y + {b} = {y + b}"), "E": (other, double)}[shape]
    r = analyse("y", [s1], [s2], [])
    params = {"s1_alone": r.explanation[0], "s2_alone": r.explanation[1],
              "together": r.explanation[-2]}
    wrong = {"C": "ds.combined_too_early", "E": "ds.missed_together",
             "D": "ds.overcounted_sufficiency"}
    traps = [_trap(m, letter, params) for letter, m in wrong.items() if letter != r.answer]
    item = {"question": f"What is the value of y? (1) {s1} (2) {s2}", "choices": dict(CHOICES),
            "answer": {"choice": r.answer}, "solution": list(r.explanation), "traps": traps,
            "ds": {"unknown": "y", "s1": [s1], "s2": [s2]}}
    cases = [("clean", [f"Answer: {r.answer}"], None, None)]
    for t_ in traps:
        cases.append(("flawed", [f"Answer: {t_['answer']}"], 0, t_["misconception"]))
    return item, cases


# ---------------------------------------------------------------------- registry

TEMPLATES: list[Template] = [
    Template("lin1", "sat_math", "linear_equations_one_variable", "Algebra", "multiple_choice",
             _linear_one(LETTERS_SAT, "multiple_choice"),
             ("lin.move_term_keeps_sign", "lin.stopped_early")),
    Template("sys", "sat_math", "linear_systems", "Algebra", "student_produced_response",
             _systems, ("sys.solved_other_variable",)),
    Template("quad", "sat_math", "quadratics", "Advanced Math", "student_produced_response",
             _quadratic, ("quad.factor_sign_flip",)),
    Template("exp", "sat_math", "exponential_equations", "Advanced Math",
             "student_produced_response", _exponential, ("exp.added_offset",)),
    Template("pct", "sat_math", "percentages", "Problem-Solving and Data Analysis",
             "multiple_choice", _discount, ("pct.wrong_base", "pct.subtracted_again")),
    Template("mean", "sat_math", "center_spread", "Problem-Solving and Data Analysis",
             "student_produced_response", _mean("value"), ("mean.total_from_wrong_count",)),
    Template("pyth", "sat_math", "right_triangles", "Geometry and Trigonometry",
             "multiple_choice",
             _pythagoras(LETTERS_SAT, "A rectangle has length {a} and width {b}. What is the "
                                      "length of its diagonal?"),
             ("pyth.added_legs", "pyth.forgot_root")),
    Template("pctchg", "gre_quant", "percent_change", "Arithmetic", "multiple_choice_one",
             _percent_change, ("pctchg.new_as_base",)),
    Template("lin", "gre_quant", "linear_equations", "Algebra", "numeric_entry",
             _linear_one(LETTERS_GRE, "numeric_entry"),
             ("lin.move_term_keeps_sign", "lin.stopped_early")),   # v0.22.1: it always set both traps
    Template("tri", "gre_quant", "triangles", "Geometry", "numeric_entry",
             _pythagoras(None, "A right triangle has legs of length {a} and {b}. What is the "
                               "length of the hypotenuse?"),
             ("pyth.added_legs", "pyth.forgot_root")),
    Template("avg", "gre_quant", "averages", "Data Analysis", "numeric_entry", _mean("value"),
             ("mean.total_from_wrong_count",)),
    Template("lin1", "act_math", "linear_equations", "Algebra", "multiple_choice",
             _linear_one(LETTERS_SAT, "multiple_choice"),
             ("lin.move_term_keeps_sign", "lin.stopped_early")),
    Template("pct", "act_math", "percentages", "Integrating Essential Skills", "multiple_choice",
             _discount, ("pct.wrong_base", "pct.subtracted_again")),
    Template("pyth", "act_math", "right_triangles", "Geometry", "multiple_choice",
             _pythagoras(LETTERS_SAT, "A ramp rises {a} feet over a horizontal distance of {b} "
                                      "feet. How long is the ramp, in feet?"),
             ("pyth.added_legs", "pyth.forgot_root")),
    Template("lin", "gmat_quant", "equations_inequalities", "Algebra", "multiple_choice_one",
             _linear_one(LETTERS_GRE, "multiple_choice_one"),
             ("lin.move_term_keeps_sign", "lin.stopped_early")),
    Template("pctchg", "gmat_quant", "percents", "Arithmetic", "multiple_choice_one",
             _percent_change, ("pctchg.new_as_base",)),
    Template("ds", "gmat_di", "ds_algebra", "Data Sufficiency", "data_sufficiency",
             _data_sufficiency,
             ("ds.combined_too_early", "ds.missed_together", "ds.overcounted_sufficiency")),
    Template("dsy", "gmat_di", "ds_algebra", "Data Sufficiency", "data_sufficiency",
             _data_sufficiency_y,
             ("ds.combined_too_early", "ds.missed_together", "ds.overcounted_sufficiency")),
]


def _dedupe_traps(item: dict[str, Any]) -> None:
    """A wrong answer must name one mistake: drop traps whose answer equals the key or an
    earlier trap's answer (rare parameter coincidences, found by the v0.9 grading sweep)."""
    key = item.get("answer", {})
    taken = {str(key.get("choice") or key.get("value") or "")}
    kept = []
    for trap in item.get("traps", []):
        a = str(trap["answer"])
        if a not in taken:
            kept.append(trap)
            taken.add(a)
    item["traps"] = kept


SPEC_PER_TEMPLATE = 25


def generate(cartridge: str | None = None, *, per_template: int = 20, seed: int = 1
             ) -> tuple[list[dict[str, Any]], list[BenchCase]]:
    """Items (cartridge JSONL dicts) and labelled benchmark cases. Deterministic per seed."""
    items: list[dict[str, Any]] = []
    cases: list[BenchCase] = []
    for t in TEMPLATES:
        if cartridge and t.cartridge != cartridge:
            continue
        rng = random.Random(f"{seed}-{t.name}-{t.cartridge}")
        seen: set[str] = set()
        attempts = 0
        # spec families (g_*) solve with SymPy and were already proven on 200 seeds each when saved: a smaller
        # sample keeps the benchmark and the suite fast (round 3: 233 bank families)
        want = min(per_template, SPEC_PER_TEMPLATE) if t.name.startswith("g_") else per_template
        made = 0
        while made < want and attempts < want * 20:
            attempts += 1
            item, raw = t.build(rng)
            _dedupe_traps(item)
            if item["question"] in seen:
                continue
            seen.add(item["question"])
            n = len(seen)
            prefix = t.cartridge.replace("_", "-")
            item.update(id=f"{prefix}-gen-{t.name}-{seed}-{n:04d}", content_area=t.content_area,
                        skill=t.skill, answer_format=t.answer_format,
                        template=f"{t.cartridge}:{t.name}",
                        provenance={"source": "original_template", "template": t.name,
                                    "seed": seed})
            items.append(item)
            made += 1
            for k, (kind, lines, first, m_id) in enumerate(raw):
                error_type = mc.LIBRARY[m_id].error_type if m_id else ("slip" if first is not None
                                                                       else None)
                cases.append(BenchCase(f"{item['id']}#{k}", t.cartridge, item, kind, lines,
                                       first, m_id, error_type))
    from prepzy_check.difficulty import assign_levels
    assign_levels(items)            # easy / medium / hard within each skill
    return items, cases


# v0.9 templates register themselves into TEMPLATES (kept in their own module for size)
from prepzy_check import templates_more  # noqa: E402,F401
from prepzy_check import templates_v16  # noqa: E402,F401
from prepzy_check import templates_v22  # noqa: E402,F401  (v0.22.1 maths coverage)
from prepzy_check import templates_v22_transfer  # noqa: E402,F401  (dev(7) P0.1: transfer families)
from prepzy_check import family_spec as _family_spec  # noqa: E402  (Session 2: model-drafted, code-verified)
TEMPLATES.extend(_family_spec.load_dir())
TEMPLATES.extend(_family_spec.load_dir(_family_spec.FAMILIES_DIR / "bank"))   # A4: exam-level bank families
from prepzy_check import templates_twins  # noqa: E402,F401  (2 Dec: twins for the figure-bank SAT traps)
from prepzy_check import seed_gen_gre as _seed_gen_gre  # noqa: E402  (2 Dec: GRE QC families as twins, keys proved)
TEMPLATES.extend(_seed_gen_gre.qc_templates())
# Maths-only product: templates written for sections that are no longer offered (ACT Math, GMAT Data Insights) stay
# in their modules but are not registered, so nothing generates items or twins for a cartridge that does not exist.
_OFFERED = ("sat_math", "gre_quant", "gmat_quant")
TEMPLATES[:] = [t for t in TEMPLATES if t.cartridge in _OFFERED]


def top_up_choices(item: dict[str, Any], want: int) -> bool:
    """Give a stored item with too few options `want` options, in place.

    For items already written to a cartridge (so their letters, traps and benchmark cases must
    not move): the existing options keep their letters and the new distinct numeric options take
    the next letters. Returns True when the item changed."""
    choices = item.get("choices") or {}
    if len(choices) >= want or "choice" not in (item.get("answer") or {}):
        return False
    letters = "ABCDE"[:want]
    key_text = str(choices.get(str(item["answer"]["choice"]).upper(), ""))
    lead = "$" if key_text.startswith("$") and all(str(v).startswith("$") for v in choices.values()) else ""
    extra = filler_neighbours(key_text, list(choices.values()), want - len(choices))
    if len(extra) < want - len(choices):
        return False
    free = [x for x in letters if x not in choices]
    for letter, value in zip(free, extra):
        choices[letter] = value if value.startswith(lead) else lead + value
    item["choices"] = dict(sorted(choices.items()))
    return True
