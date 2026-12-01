"""Spec families: question families written as DATA, verified by code (Session 2, docs/learning-engine/
02_SESSION2_CONTRACT.md section A).

A model may DRAFT a spec; nothing a model writes is executed. Every expression in a spec is evaluated by `_Expr`, a
whitelist over Python's syntax tree with exact fractions (names must be declared parameters; only + - * / // % **,
comparisons, and/or/not, and the functions gcd, lcm, abs, min, max, floor, ceil, sqrt of a perfect square). Equations
(`givens`, `wrong_givens`) are solved by the engine's safe parser and SymPy after the numbers are filled in.

`verify(spec, cartridges)` runs every code gate over many seeds and returns a report; only a spec whose report has
no errors is ever loaded. `load_dir()` registers verified specs as transfer-only families (never used for the bank
top-up), and their items carry the provenance label "model-generated, code-verified".
"""

from __future__ import annotations

import ast
import hashlib
import json
import math
import random
import re
from fractions import Fraction
from pathlib import Path
from typing import Any

FAMILIES_DIR = Path(__file__).resolve().parent / "families"
SEEDS = 200
LABEL = "model-generated, code-verified"
_NAME = re.compile(r"^[a-z][a-z0-9_]{0,15}$")
_UNKNOWN = re.compile(r"^[a-df-hj-z]$")                 # one letter, never e or i (constants)
_PLACEHOLDER = re.compile(r"\{([a-z][a-z0-9_]*)\}")
_RESERVED = {"key", "e", "i", "pi", "and", "or", "not", "if", "else", "for", "in", "is", "none", "true", "false"}
_FUNCS = {"gcd", "lcm", "abs", "min", "max", "floor", "ceil", "sqrt"}
MAX_EXPR = 300
MAX_BITS = 256                    # every intermediate value: numerator and denominator under 2**256
MAX_DERIVED = 20
MAX_DEGREE = 4                    # equations above degree 4 are refused (SymPy has no time limit)
SOLVE_SECONDS = 5
LETTERS = {"multiple_choice": "ABCD", "multiple_choice_one": "ABCDE"}
VALUE_FORMATS = {"numeric_entry", "student_produced_response"}


# printed maths a student should never see: coefficient 1 or 0 on a letter, doubled signs ("- -6", "+ -3")
_SEPARATOR = re.compile(r"(?m)^[ \t]*\|?[ \t]*:?-{3,}:?[ \t]*(\|[ \t]*:?-{3,}:?[ \t]*)*\|?[ \t]*\n?")
_CLAIMS = re.compile(r"\b(verified|expert|human|teacher|official|guaranteed)\b", re.I)
_LINT = re.compile(r"(?<![\d.])[01][a-z](?![a-z])|[+\-]\s*-\s*\d|\+\s*\+|\b0[a-z]\^")


class SpecError(ValueError):
    pass


# ---------------------------------------------------------------------- the safe evaluator
class _Expr:
    """An expression over declared names, evaluated exactly. Parsing builds a syntax tree only; the tree is walked
    by a whitelist, so attribute access, calls of anything but _FUNCS, subscripts and lambdas are impossible."""

    def __init__(self, text: str, names: set[str]) -> None:
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_EXPR or "__" in text:
            raise SpecError(f"bad expression: {text!r}")
        try:
            self.tree = ast.parse(text.replace("^", "**"), mode="eval").body
        except SyntaxError as exc:
            raise SpecError(f"cannot parse {text!r}") from exc
        self.text = text
        self._check(self.tree, names)

    def _check(self, node, names) -> None:
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv,
                                                                ast.Mod, ast.Pow)):
            self._check(node.left, names)
            self._check(node.right, names)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd, ast.Not)):
            self._check(node.operand, names)
        elif isinstance(node, ast.BoolOp):
            for v in node.values:
                self._check(v, names)
        elif isinstance(node, ast.Compare) and all(isinstance(o, (ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE))
                                                   for o in node.ops):
            self._check(node.left, names)
            for c in node.comparators:
                self._check(c, names)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS \
                and not node.keywords and 1 <= len(node.args) <= 3:
            for a in node.args:
                self._check(a, names)
        elif isinstance(node, ast.Name):
            if node.id not in names:
                raise SpecError(f"unknown name {node.id!r} in {self.text!r}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            if abs(node.value) > 10 ** 9:
                raise SpecError("constant too large")
        else:
            raise SpecError(f"not allowed in {self.text!r}: {type(node).__name__}")

    def __call__(self, env: dict[str, Fraction]):
        return self._ev(self.tree, env)

    def _ev(self, n, env):
        v = self._ev1(n, env)
        if isinstance(v, Fraction) and (v.numerator.bit_length() > MAX_BITS or v.denominator.bit_length() > MAX_BITS):
            raise SpecError("a value grew too large")         # review: chained powers could exhaust memory
        return v

    def _ev1(self, n, env):
        if isinstance(n, ast.Constant):
            return Fraction(str(n.value))
        if isinstance(n, ast.Name):
            return env[n.id]
        if isinstance(n, ast.UnaryOp):
            v = self._ev(n.operand, env)
            return (not v) if isinstance(n.op, ast.Not) else (-v if isinstance(n.op, ast.USub) else v)
        if isinstance(n, ast.BoolOp):
            vals = [self._ev(v, env) for v in n.values]
            return all(vals) if isinstance(n.op, ast.And) else any(vals)
        if isinstance(n, ast.Compare):
            left = self._ev(n.left, env)
            for op, c in zip(n.ops, n.comparators):
                right = self._ev(c, env)
                ok = {ast.Eq: left == right, ast.NotEq: left != right, ast.Lt: left < right, ast.LtE: left <= right,
                      ast.Gt: left > right, ast.GtE: left >= right}[type(op)]
                if not ok:
                    return False
                left = right
            return True
        if isinstance(n, ast.BinOp):
            a, b = self._ev(n.left, env), self._ev(n.right, env)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, (ast.Div, ast.FloorDiv, ast.Mod)) and b == 0:
                raise ZeroDivisionError
            if isinstance(n.op, ast.Div):
                return a / b
            if isinstance(n.op, ast.FloorDiv):
                return Fraction(math.floor(a / b))
            if isinstance(n.op, ast.Mod):
                return a - b * math.floor(a / b)
            if b.denominator != 1 or abs(b) > 12 or abs(a) > 10 ** 6:
                raise SpecError("only small integer powers")
            return a ** int(b)
        f = n.func.id
        args = [self._ev(a, env) for a in n.args]
        if f in ("gcd", "lcm"):
            if any(x.denominator != 1 for x in args):
                raise SpecError(f"{f} of a non-integer")
            ints = [int(x) for x in args]
            return Fraction(math.gcd(*ints) if f == "gcd" else math.lcm(*ints))
        if f == "abs":
            return abs(args[0])
        if f == "min":
            return min(args)
        if f == "max":
            return max(args)
        if f == "floor":
            return Fraction(math.floor(args[0]))
        if f == "ceil":
            return Fraction(math.ceil(args[0]))
        x = args[0]                                            # sqrt: exact or refused
        rn, rd = math.isqrt(x.numerator), math.isqrt(x.denominator)
        if x < 0 or rn * rn != x.numerator or rd * rd != x.denominator:
            raise SpecError("sqrt of a non-square")
        return Fraction(rn, rd)


# ---------------------------------------------------------------------- the spec
def _num(v: Fraction) -> str:
    from prepzy_check.templates import num
    return num(v)


def _fill(text: str, env: dict[str, Any], what: str) -> str:
    def sub(m):
        k = m.group(1)
        if k not in env:
            raise SpecError(f"{what}: unknown placeholder {{{k}}}")
        v = env[k]
        return _num(v) if isinstance(v, Fraction) else str(v)
    out = _PLACEHOLDER.sub(sub, text)
    if "{" in out or "}" in out:
        raise SpecError(f"{what}: unfilled or stray brace")
    return out


class Spec:
    """A parsed, structurally valid spec (types, names, expressions). Not yet proven: see verify()."""

    def __init__(self, raw: dict) -> None:
        if not isinstance(raw, dict):
            raise SpecError("a spec must be an object")
        self.raw = raw
        for k in ("name", "cartridge", "skill", "answer_format", "params", "unknown", "givens", "key", "question",
                  "solution", "traps"):
            if k not in raw:
                raise SpecError(f"missing {k}")
        self.name = str(raw["name"])
        if not re.fullmatch(r"g_[a-z0-9_]{2,30}", self.name):
            raise SpecError("name must look like g_<slug>")
        self.cartridge, self.skill, self.fmt = str(raw["cartridge"]), str(raw["skill"]), str(raw["answer_format"])
        if self.fmt not in LETTERS and self.fmt not in VALUE_FORMATS:
            raise SpecError(f"answer_format {self.fmt} is not supported")
        self.params: dict[str, tuple[str, list]] = {}
        for k, v in (raw["params"] or {}).items():
            if not _NAME.match(k) or k in _RESERVED or k in _FUNCS or len(k) == 1 and k in "ei":
                raise SpecError(f"bad parameter name {k!r}")
            if isinstance(v, dict) and "int" in v and isinstance(v["int"], list) and len(v["int"]) == 2 \
                    and all(isinstance(x, int) for x in v["int"]) and v["int"][0] <= v["int"][1] \
                    and v["int"][1] - v["int"][0] <= 10 ** 6:
                self.params[k] = ("int", v["int"])
            elif isinstance(v, dict) and isinstance(v.get("choice"), list) and 1 <= len(v["choice"]) <= 50 \
                    and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v["choice"]):
                self.params[k] = ("choice", [Fraction(str(x)) for x in v["choice"]])
            else:
                raise SpecError(f"parameter {k}: want {{'int': [lo, hi]}} or {{'choice': [...]}}")
        if not self.params:
            raise SpecError("no parameters")
        names = set(self.params)
        self.derived: list[tuple[str, _Expr]] = []
        if len(raw.get("derived") or {}) > MAX_DERIVED:
            raise SpecError(f"at most {MAX_DERIVED} derived values")
        for k, text in (raw.get("derived") or {}).items():
            if not _NAME.match(k) or k in names or k in _RESERVED or k in _FUNCS:
                raise SpecError(f"bad derived name {k!r}")
            self.derived.append((k, _Expr(text, names)))
            names.add(k)
        self.constraints = [_Expr(c, names) for c in raw.get("constraints") or []]
        self.key = _Expr(str(raw["key"]), names)
        self.names = names
        self.words: dict[str, list[str]] = {}
        for k, opts in (raw.get("words") or {}).items():
            if not _NAME.match(k) or k in names or not isinstance(opts, list) or not 1 <= len(opts) <= 12 \
                    or not all(isinstance(o, str) and 0 < len(o) <= 60 and "{" not in o for o in opts):
                raise SpecError(f"words {k}: want a list of short strings")
            self.words[k] = opts
        self.unknown = str(raw["unknown"])
        if not _UNKNOWN.match(self.unknown) or self.unknown in names:
            raise SpecError("unknown must be one letter (not e or i) that is not a parameter")
        self.givens = [str(g) for g in raw["givens"]]
        if not 1 <= len(self.givens) <= 3:
            raise SpecError("1 to 3 givens")
        self.question = str(raw["question"])
        if not 20 <= len(self.question) <= 700:
            raise SpecError("question length")
        self.solution = [str(s) for s in raw["solution"]]
        if not 1 <= len(self.solution) <= 8:
            raise SpecError("1 to 8 solution lines")
        self.faster = raw.get("faster")
        self.prefix = str(raw.get("prefix") or "")
        if self.prefix not in ("", "$"):
            raise SpecError("prefix may be empty or $")
        self.traps = []
        for t in raw["traps"]:
            if not isinstance(t, dict) or not all(k in t for k in ("misconception", "wrong_givens", "why", "corrected")):
                raise SpecError("each trap needs misconception, wrong_givens, why, corrected")
            self.traps.append({"misconception": str(t["misconception"]), "wrong_givens": [str(g) for g in t["wrong_givens"]],
                               "why": str(t["why"]), "corrected": str(t["corrected"])})
        if not 1 <= len(self.traps) <= 4:
            raise SpecError("1 to 4 traps")
        self.misconceptions = tuple(dict.fromkeys(t["misconception"] for t in self.traps))

    # ------------------------------------------------------------------ sampling and solving
    def sample(self, rng: random.Random, tries: int = 400) -> dict[str, Any]:
        for _ in range(tries):
            env: dict[str, Any] = {}
            for k, (kind, spec) in self.params.items():
                env[k] = Fraction(rng.randint(*spec)) if kind == "int" else rng.choice(spec)
            try:
                for k, e in self.derived:
                    env[k] = e(env)
                if all(bool(c(env)) for c in self.constraints):
                    env["key"] = self.key(env)
                    for k, opts in self.words.items():
                        env[k] = rng.choice(opts)
                    return env
            except (ZeroDivisionError, SpecError, OverflowError, ValueError):
                continue
        raise SpecError("constraints are not satisfiable often enough")

    def solve(self, equations: list[str], env: dict[str, Any]) -> Fraction:
        """The unique real value of the unknown satisfying the filled-in equations, by SymPy (code decides)."""
        import sympy as sp
        from engine.pipeline.verifier import safe_parse
        x = None
        eqs = []
        for g in equations:
            text = _fill(g, env, "equation")
            if text.count("=") != 1:
                raise SpecError(f"an equation needs exactly one '=': {text}")
            lhs, rhs = text.split("=")
            a, b = safe_parse(lhs.replace("^", "**")), safe_parse(rhs.replace("^", "**"))
            free = (a - b).free_symbols
            if any(str(f) != self.unknown for f in free):
                raise SpecError(f"equation has names other than {self.unknown}: {text}")
            for f in free:
                x = f                                   # the parser's own symbol for the unknown
            if free:
                try:
                    deg = sp.Poly(sp.together(a - b).as_numer_denom()[0], x).degree()
                except sp.PolynomialError:      # exponential or radical: allowed while small (solve stays fast)
                    deg = 0
                    if sp.count_ops(a - b) > 40:
                        raise SpecError(f"equation too complex: {text}") from None
                if deg > MAX_DEGREE:
                    raise SpecError(f"degree {deg} is above {MAX_DEGREE}")
            eqs.append(sp.Eq(a, b))
        if x is None:
            raise SpecError("no equation mentions the unknown")
        sols = [s for s in sp.solve(eqs, x, dict=True)] if len(eqs) > 1 else \
            [{x: s} for s in sp.solve(eqs[0], x)]
        vals = {sp.nsimplify(s[x]) for s in sols if s.get(x) is not None and s[x].is_real}
        if len(vals) != 1:
            raise SpecError(f"{len(vals)} real solutions")
        v = vals.pop()
        if not v.is_rational:
            raise SpecError("solution is not rational")
        return Fraction(int(v.p), int(v.q))

    def build_item(self, rng: random.Random) -> tuple[dict, list]:
        """One item. A rare parameter draw that fails a gate is redrawn (the rng moves on), so a student's request
        never fails on one bad draw; only a family that fails again and again raises."""
        last = None
        for _ in range(25):
            try:
                return self._build_once(rng)
            except SpecError as exc:
                last = exc
        raise last

    def _build_once(self, rng: random.Random) -> tuple[dict, list]:
        """One item: key and every trap value are re-derived by solving the equations (never taken from the spec)."""
        from prepzy_check.templates_v22_transfer import _build
        env = self.sample(rng)
        key = self.solve(self.givens, env)
        if key != env["key"]:
            raise SpecError(f"the key expression gives {env['key']} but solving the givens gives {key}")
        traps = []
        for t in self.traps:
            wrong = self.solve(t["wrong_givens"], env)
            traps.append((t["misconception"], _num(wrong), _fill(t["why"], env, "why"),
                          _fill(t["corrected"], env, "corrected")))
        q = _SEPARATOR.sub("", _fill(self.question, env, "question"))
        sol = [_fill(s, env, "solution") for s in self.solution]
        k = key
        trap_vals = [Fraction(t[1]) for t in traps if re.fullmatch(r"-?\d+(?:/\d+)?(?:\.\d+)?", t[1])]
        if 0 <= k <= 1 and all(0 <= v <= 1 for v in trap_vals):       # a probability or a share: stay in [0, 1]
            fillers = [_num(v) for v in (1 - k, k / 2, (1 + k) / 2, k / 3, (2 + k) / 3) if 0 < v < 1 and v != k]
        else:
            fillers = [_num(v) for v in (k + 1, k + 2, 2 * k, k - 1, k + 3) if v > 0 and v != k]
        letters = LETTERS.get(self.fmt)
        givens = [_fill(g, env, "givens").replace("^", "**") for g in self.givens]
        item, cases = _build(rng, letters, q, _num(key), traps, fillers, sol, givens, {self.unknown: key},
                             _fill(self.faster, env, "faster") if self.faster else None, self.prefix)
        item["provenance"] = {"source": "model_generated", "label": LABEL, "family": self.name,
                              **{k: v for k, v in (self.raw.get("provenance") or {}).items()
                                 if k in ("drafter", "confirmer", "confirmation_independent", "spec_sha256")}}
        return item, cases

    def template(self):
        from prepzy_check.templates import Template
        return Template(self.name, self.cartridge, self.skill, self.raw.get("content_area", ""), self.fmt,
                        self.build_item, self.misconceptions)


def spec_sha(raw: dict) -> str:
    body = {k: v for k, v in raw.items() if k != "provenance"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


# ---------------------------------------------------------------------- the code gates
def verify(raw: dict, cartridges: dict, *, seeds: int = SEEDS, existing_shapes: set[str] | None = None,
           bank: dict | None = None) -> dict:
    """Every code gate (contract A). Returns {"ok", "errors", "warnings", "spec": parsed or None, "samples": [...]}.
    Nothing here asks a model anything.

    bank={"band": n} adds the exam-bank gates (brief A4/A5, docs/content/LEVEL_AUDIT.md): no seed is below exam level,
    the median measured band reaches n, and every wrong option of a choice item is tied to a named misconception."""
    from prepzy_check import misconceptions as mc
    from prepzy_check.learning import _shape, sets_trap
    from prepzy_check.practice import grade
    errors: list[str] = []
    out = {"ok": False, "errors": errors, "warnings": [], "spec": None, "samples": []}
    try:
        spec = Spec(raw)
    except SpecError as exc:
        errors.append(f"structure: {exc}")
        return out
    cart = cartridges.get(spec.cartridge)
    if cart is None or spec.skill not in cart.skills:
        errors.append("unknown cartridge or skill")
        return out
    if spec.fmt not in cart.answer_formats:
        errors.append(f"{spec.cartridge} does not use {spec.fmt}")
        return out
    raw = dict(raw, content_area=cart.skills[spec.skill]["content_area"])
    spec = Spec(raw)
    for m in spec.misconceptions:
        if m not in mc.LIBRARY:
            errors.append(f"misconception {m} is not in the library")
    if errors:
        return out
    from prepzy_check.checker import Checker, CheckRequest
    tpl = spec.template()
    shapes, texts, failures = set(), set(), {}
    bands: list[int] = []
    if bank is not None:
        from prepzy_check import level_audit
    import signal

    class _Timeout(BaseException):
        pass

    def _alarm(*_):
        raise _Timeout()
    import threading
    # in the main thread a per-seed alarm stops a slow solve; in worker threads the degree and size caps hold
    use_alarm = hasattr(signal, "SIGALRM") and threading.current_thread() is threading.main_thread()
    if use_alarm:
        old = signal.signal(signal.SIGALRM, _alarm)
    for seed in range(seeds):
        rng = random.Random(f"spec-{spec.name}-{seed}")
        if use_alarm:
            signal.alarm(SOLVE_SECONDS)
        try:
            item, _ = spec.build_item(rng)
            item.update(id=f"twin-{spec.name}-{seed}", content_area=tpl.content_area, skill=spec.skill,
                        answer_format=spec.fmt)
            q = cart.item_to_question(item)
            key = sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value
            if not grade(q, key).correct:
                raise SpecError("the key does not grade correct")
            for m in spec.misconceptions:
                if not sets_trap(q, m):
                    raise SpecError(f"the trap for {m} does not grade to it")
            if q.choices and len(set(q.choices.values())) != len(q.choices):
                raise SpecError("duplicate options")
            if seed < 6:                                # the worked solution checks correct with the code-only checker
                one = Checker({**cartridges, cart.id: cart.with_questions([item])})
                r = one.check(CheckRequest(cartridge=cart.id, question_id=item["id"],
                                           working_text="\n".join(q.solution)))
                if r.verdict != "correct":
                    raise SpecError(f"the worked solution checks {r.verdict}, not correct")
            for t in q.traps:
                if _CLAIMS.search(t.why or "") or _CLAIMS.search(t.corrected_step or ""):
                    raise SpecError("model text claims verification or authority")
            for txt in [q.question, *q.solution, *(q.choices or {}).values()]:
                if (bad := _LINT.search(txt)) is not None:
                    raise SpecError(f"wording: {bad.group(0)!r} (write 't' not '1t', drop '+ 0t', avoid '- -6')")
            if bank is not None:
                if q.choices:
                    named = {t.answer for t in q.traps if t.misconception}
                    filler = [k for k in q.choices if k not in q.correct_choices and k not in named]
                    if filler:
                        raise SpecError(f"wrong option(s) {filler} map to no misconception (two traps gave the same "
                                        "value, or too few traps): every wrong option needs its own trap")
                la = level_audit.audit_item(q)
                if la["below_exam_level"]:
                    raise SpecError(f"below exam level ({la['steps']} steps, concepts {la['concepts']})")
                bands.append(la["band"])
            shapes.add(_shape(q.question))
            texts.add(q.question)
            if len(out["samples"]) < 3:
                out["samples"].append({"question": q.question, "choices": q.choices, "answer": key,
                                       "traps": [(t.misconception, t.answer) for t in q.traps]})
        except _Timeout:
            errors.append(f"seed {seed} took more than {SOLVE_SECONDS} s")
            break
        except Exception as exc:                        # noqa: BLE001 - a failing seed is a finding, not a crash
            failures[type(exc).__name__ + ": " + str(exc)[:120]] = failures.get(
                type(exc).__name__ + ": " + str(exc)[:120], 0) + 1
        finally:
            if use_alarm:
                signal.alarm(0)
    if use_alarm:
        signal.signal(signal.SIGALRM, old)
    bad = sum(failures.values())
    if bad:
        errors.append(f"{bad} of {seeds} seeds failed: " + "; ".join(f"{k} (x{v})" for k, v in
                                                                       sorted(failures.items(), key=lambda kv: -kv[1])[:4]))
    if not errors and len(texts) < min(20, seeds // 4):
        errors.append(f"only {len(texts)} different questions in {seeds} seeds: widen the parameters or words")
    if bank is not None and not errors and bands:
        med = sorted(bands)[len(bands) // 2]
        if med < int(bank.get("band", 1)):
            errors.append(f"measured band {med} is below the target band {bank['band']}: add reasoning steps or "
                          "combine concepts")
    if existing_shapes and shapes & existing_shapes:
        errors.append("the question has the same shape as an existing family or bank item")
    out.update(ok=not errors, spec=spec if not errors else None, shapes=sorted(shapes)[:20],
               bands=dict(__import__("collections").Counter(bands)))
    return out


# ---------------------------------------------------------------------- loading
def load_dir(directory: Path = FAMILIES_DIR) -> list:
    """Verified specs saved by the generation job, as Templates. A file that fails to parse is skipped loudly."""
    import logging
    out = []
    for path in sorted(Path(directory).glob("*.json")):
        try:
            for raw in json.loads(path.read_text(encoding="utf-8")).get("families", []):
                prov = raw.get("provenance") or {}
                if prov.get("source") != LABEL or prov.get("confirmation_independent") is not True \
                        or prov.get("drafter") == prov.get("confirmer"):
                    logging.getLogger("prepzy.families").error("%s: %s lacks independent confirmation; skipped",
                                                               path.name, raw.get("name"))
                    continue
                if prov.get("spec_sha256") != spec_sha(raw):
                    logging.getLogger("prepzy.families").error("%s: %s changed after verification; skipped",
                                                               path.name, raw.get("name"))
                    continue
                out.append(Spec(raw).template())
        except (OSError, ValueError, SpecError):
            logging.getLogger("prepzy.families").exception("could not load %s", path)
    return out
