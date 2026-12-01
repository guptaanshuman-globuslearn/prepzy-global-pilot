"""A provable key for GRE quantitative comparison (QC) items.

A QC item asks how Quantity A compares with Quantity B under stated givens: A (A greater), B (B greater), C (equal) or
D (cannot be determined). Before this module the key was found by evaluating both quantities on a grid of values, which
is evidence, not proof, so the serve gate withheld every QC item. A QC item now carries a certificate in `key_check`:

    {"type": "qc_proof", "version": 1,
     "vars": ["x"],                         free variables (0 to 2 single letters)
     "params": {"r": "20", "c": "18"},      the exact numbers of this item (fractions as "p/q")
     "given": ["x > r/2"],                  the givens of the stem, as boolean expressions
     "quantity_a": "(x - r)**2 + c",        exact values of the two quantities
     "quantity_b": "x**2 + c",
     "compare": "values" | "squares",       "squares": the quantities shown are the positive square roots of these
     "witnesses": [{"x": "11"}, ...]}       admissible points (exact), checked by substitution

and `prove(cert, key)` decides by code, with SymPy, exactly (no floating point, no sampling):

  A, B or C   S = the set of values allowed by the givens (solveset over the reals; integer variables, written
              "x == floor(x)", are enumerated when bounded and relaxed to the reals otherwise, which only enlarges S).
              Both quantities must be defined on all of S, and the set of points of S where the relation fails must be
              provably empty: {A - B <= 0} for A, {A - B >= 0} for B, {A - B != 0} for C. A finite S is checked point by
              point. At least one witness must satisfy the givens (so the givens are not vacuous).
  D           two witnesses that satisfy every given exactly, at which both quantities are defined, with different
              relations. That is a complete proof that the relation cannot be determined.

Anything the prover cannot settle (two free real variables for A/B/C, a solve SymPy leaves as a ConditionSet, a sign
SymPy cannot decide, a variable exponent over an infinite set) is "not proved" and the item is not served (fail-closed).
Expressions are parsed by the same whitelist as family specs (`family_spec._Expr`): no attribute access, no calls but
abs, min, max, floor, ceil, sqrt, gcd, lcm, so nothing in a certificate is ever executed.

The certificate is written by the same code that fills the question text (`seed_gen_gre.QCSpec`), from the same exact
parameter draw; the independent confirming model reviews the wording against the givens.
"""
from __future__ import annotations

import ast
import json
import re
from fractions import Fraction
from functools import lru_cache

LETTERS = ("A", "B", "C", "D")
MAX_POINTS = 2000                 # largest finite set checked point by point
MAX_DEGREE = 6                    # polynomial degree in the variable above which solveset is not attempted
_VAR = re.compile(r"^[a-df-hj-z]$")


class ProofError(ValueError):
    pass


# ---------------------------------------------------------------------- parsing (whitelist -> SymPy)
def _sympy():
    import sympy as sp
    return sp


def _to_sympy(text: str, symbols: dict, params: dict):
    """Validate with the family-spec whitelist, then translate the syntax tree to SymPy (params as exact rationals)."""
    from prepzy_check.family_spec import SpecError, _Expr
    sp = _sympy()
    try:
        tree = _Expr(str(text), set(symbols) | set(params)).tree
    except SpecError as exc:
        raise ProofError(str(exc)) from exc

    def tr(n):
        if isinstance(n, ast.Constant):
            return sp.Rational(str(n.value))
        if isinstance(n, ast.Name):
            return symbols[n.id] if n.id in symbols else sp.Rational(params[n.id].numerator, params[n.id].denominator)
        if isinstance(n, ast.UnaryOp):
            v = tr(n.operand)
            return sp.Not(v) if isinstance(n.op, ast.Not) else (-v if isinstance(n.op, ast.USub) else v)
        if isinstance(n, ast.BoolOp):
            vals = [tr(v) for v in n.values]
            return sp.And(*vals) if isinstance(n.op, ast.And) else sp.Or(*vals)
        if isinstance(n, ast.Compare):
            parts, left = [], tr(n.left)
            for op, c in zip(n.ops, n.comparators):
                right = tr(c)
                rel = {ast.Eq: sp.Eq, ast.NotEq: sp.Ne, ast.Lt: sp.Lt, ast.LtE: sp.Le, ast.Gt: sp.Gt,
                       ast.GtE: sp.Ge}[type(op)]
                parts.append(rel(left, right, evaluate=False) if rel in (sp.Eq, sp.Ne) else rel(left, right))
                left = right
            return parts[0] if len(parts) == 1 else sp.And(*parts)
        if isinstance(n, ast.BinOp):
            a, b = tr(n.left), tr(n.right)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Div):
                return a / b
            if isinstance(n.op, ast.FloorDiv):
                return sp.floor(a / b)
            if isinstance(n.op, ast.Mod):
                return sp.Mod(a, b)
            if b.is_number and (not b.is_integer or abs(b) > 12):
                raise ProofError("only small integer powers")
            return a ** b
        f = n.func.id
        args = [tr(a) for a in n.args]
        if f in ("gcd", "lcm"):
            if not all(x.is_Integer for x in args):
                raise ProofError(f"{f} of a non-integer or a variable")
            return sp.igcd(*args) if f == "gcd" else sp.ilcm(*args)
        return {"abs": sp.Abs, "min": sp.Min, "max": sp.Max, "floor": sp.floor, "ceil": sp.ceiling,
                "sqrt": sp.sqrt}[f](*args)
    return tr(tree)


def _frac(v) -> Fraction:
    try:
        return Fraction(str(v))
    except (ValueError, ZeroDivisionError) as exc:
        raise ProofError(f"not an exact number: {v!r}") from exc


def _truth(rel) -> bool:
    """A relation with every variable substituted: True or False, or ProofError when SymPy cannot decide."""
    sp = _sympy()
    if rel in (sp.true, True):
        return True
    if rel in (sp.false, False):
        return False
    if isinstance(rel, (sp.And, sp.Or, sp.Not)):
        vals = [_truth(a) for a in rel.args]
        return all(vals) if isinstance(rel, sp.And) else any(vals) if isinstance(rel, sp.Or) else not vals[0]
    if isinstance(rel, sp.Rel):
        d = sp.nsimplify(sp.simplify(rel.lhs - rel.rhs))
        s = _sign(d)
        return {sp.Eq: s == 0, sp.Ne: s != 0, sp.Lt: s < 0, sp.Le: s <= 0, sp.Gt: s > 0, sp.Ge: s >= 0}[type(rel)]
    raise ProofError(f"cannot decide {rel}")


def _sign(v) -> int:
    sp = _sympy()
    v = sp.simplify(v)
    if v.has(sp.zoo, sp.oo, -sp.oo, sp.nan) or v.free_symbols or v.is_real is False:
        raise ProofError("undefined or not real")
    if v.is_zero:
        return 0
    if v.is_positive:
        return 1
    if v.is_negative:
        return -1
    raise ProofError(f"cannot decide the sign of {v}")


# ---------------------------------------------------------------------- the certificate
class _Cert:
    def __init__(self, cert: dict) -> None:
        sp = _sympy()
        if not isinstance(cert, dict) or cert.get("type") != "qc_proof" or cert.get("version") != 1:
            raise ProofError("not a qc_proof certificate")
        names = [str(v) for v in cert.get("vars") or []]
        if len(names) > 2 or len(set(names)) != len(names) or not all(_VAR.match(v) for v in names):
            raise ProofError("vars: at most two single letters")
        self.names = names
        self.syms = {v: sp.Symbol(v, real=True) for v in names}
        params = cert.get("params") or {}
        if not isinstance(params, dict) or set(params) & set(names):
            raise ProofError("params must be a mapping disjoint from vars")
        self.params = {str(k): _frac(v) for k, v in params.items()}
        self.compare = cert.get("compare", "values")
        if self.compare not in ("values", "squares"):
            raise ProofError("compare is values or squares")
        given = cert.get("given") or []
        if not isinstance(given, list) or len(given) > 8:
            raise ProofError("given: a list of at most 8 conditions")
        self.integer: set[str] = set()
        self.given = []
        for g in given:
            rel = _to_sympy(str(g), self.syms, self.params)
            m = re.fullmatch(r"\s*([a-z])\s*==\s*floor\(\s*\1\s*\)\s*", str(g))
            if m and m.group(1) in self.syms:
                self.integer.add(m.group(1))          # integrality: handled by enumeration or relaxation
                continue
            self.given.append(rel)
        self.a = _to_sympy(str(cert["quantity_a"]), self.syms, self.params)
        self.b = _to_sympy(str(cert["quantity_b"]), self.syms, self.params)
        cond = (sp.Rel, sp.logic.boolalg.BooleanFunction, sp.logic.boolalg.BooleanAtom)
        if isinstance(self.a, cond) or isinstance(self.b, cond):
            raise ProofError("a quantity is a condition, not a value")
        wit = cert.get("witnesses") or []
        if not isinstance(wit, list) or len(wit) > 6:
            raise ProofError("witnesses: a list of at most 6 points")
        self.witnesses = []
        for w in wit:
            if not isinstance(w, dict) or set(w) != set(names):
                raise ProofError("a witness must give every variable a value")
            self.witnesses.append({v: _frac(w[v]) for v in names})

    # -------------------------------------------------------------- one point
    def at(self, point: dict) -> tuple[bool, str | None]:
        """(the givens hold at the point, the relation there or None when not admissible). Values are exact:
        Fractions or SymPy numbers."""
        sp = _sympy()
        sub = {self.syms[v]: (sp.Rational(x.numerator, x.denominator) if isinstance(x, Fraction) else sp.sympify(x))
               for v, x in point.items()}
        if any(sub[self.syms[v]].is_integer is not True for v in self.integer):
            return False, None
        for g in self.given:
            if not _truth(g.subs(sub)):
                return False, None
        a, b = self.a.subs(sub), self.b.subs(sub)
        for q in (a, b):
            if q.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
                raise ProofError(f"a quantity is undefined at an allowed point {point}")
        if self.compare == "squares" and (_sign(a) < 0 or _sign(b) < 0):
            raise ProofError("compare=squares with a negative square")
        s = _sign(a - b)
        return True, "A" if s > 0 else "B" if s < 0 else "C"

    # -------------------------------------------------------------- the whole allowed set
    def _set_one(self, v: str):
        """The real solution set of the givens in the single variable v (no other variable)."""
        sp = _sympy()
        x = self.syms[v]
        S = sp.S.Reals
        for g in self.given:
            if g.free_symbols - {x}:
                raise ProofError("a given links two variables")
            S = sp.Intersection(S, _solve(g, x))
        if isinstance(S, sp.ConditionSet) or S.has(sp.ConditionSet):
            raise ProofError("cannot solve the givens")
        return S

    def _finite_points(self) -> list[dict] | None:
        """Every admissible point (exact SymPy numbers) when the allowed set is finite and small, else None."""
        sp = _sympy()
        if not self.names:
            return [{}]
        per: dict[str, list] = {}
        for v in self.names:
            x = self.syms[v]
            own = [g for g in self.given if g.free_symbols <= {x}]
            saved, self.given = self.given, own
            try:
                S = self._set_one(v)
            finally:
                self.given = saved
            if isinstance(S, sp.FiniteSet):
                per[v] = list(S)
            elif v in self.integer:
                lo, hi = S.inf, S.sup
                if not (lo.is_finite and hi.is_finite) or hi - lo > MAX_POINTS:
                    return None
                per[v] = [sp.Integer(n) for n in range(int(sp.ceiling(lo)), int(sp.floor(hi)) + 1)
                          if S.contains(n) == sp.true]
            else:
                return None
        pts: list[dict] = [{}]
        for v in self.names:
            pts = [{**p, v: x} for p in pts for x in per[v]]
            if len(pts) > MAX_POINTS:
                return None
        return [p for p in pts if self.at(p)[0]]

    def _relation_on_interval_set(self, key: str) -> None:
        """One real variable, an infinite allowed set S: every point of S has the keyed relation (or ProofError)."""
        sp = _sympy()
        from sympy.calculus.util import continuous_domain
        (v,) = self.names
        x = self.syms[v]
        S = self._set_one(v)
        if S == sp.S.EmptySet:
            raise ProofError("no value satisfies the givens")
        for q in (self.a, self.b):
            if q.has(sp.floor, sp.ceiling, sp.Mod) or any(isinstance(p, sp.Pow) and p.exp.has(x) for p in q.atoms(sp.Pow)):
                raise ProofError("floor, remainder or a variable exponent over an infinite set")
            _degree_ok(q, x)
            dom = continuous_domain(q, x, S)
            if sp.Complement(S, dom) != sp.S.EmptySet:
                raise ProofError("a quantity is undefined somewhere in the allowed set")
        d = sp.simplify(_drop_abs(self.a - self.b, x, S))
        if self.compare == "squares":
            for q in (self.a, self.b):
                neg = sp.solveset(q < 0, x, S)
                if neg != sp.S.EmptySet:
                    raise ProofError("compare=squares with a square that can be negative")
        if key == "C":
            if d == 0:
                return
            bad = sp.solveset(sp.Ne(d, 0), x, S)
        else:
            bad = sp.solveset(d <= 0 if key == "A" else d >= 0, x, S)
        if isinstance(bad, sp.ConditionSet) or bad.has(sp.ConditionSet):
            raise ProofError("SymPy could not settle the comparison")
        if bad != sp.S.EmptySet:
            raise ProofError(f"the relation fails on {bad}")


def _solve(g, x):
    """The real set where the condition g (in x alone) holds. A ConditionSet means SymPy could not solve it."""
    sp = _sympy()
    if not g.free_symbols:
        return sp.S.Reals if _truth(g) else sp.S.EmptySet
    if isinstance(g, sp.And):
        return sp.Intersection(*[_solve(a, x) for a in g.args])
    if isinstance(g, sp.Or):
        return sp.Union(*[_solve(a, x) for a in g.args])
    if isinstance(g, sp.Not):
        return sp.Complement(sp.S.Reals, _solve(g.args[0], x))
    if isinstance(g, sp.Rel):
        _degree_ok(g, x)
        if g.has(sp.floor, sp.ceiling, sp.Mod):
            raise ProofError("floor or remainder inside a given")
        out = sp.solveset(g, x, sp.S.Reals)
        if isinstance(out, sp.ConditionSet) or out.has(sp.ConditionSet):
            raise ProofError(f"cannot solve the given {g}")
        return out
    raise ProofError(f"not a condition: {g}")


def _drop_abs(expr, x, S):
    """Replace |u| by u or -u where u provably keeps one sign on all of S (solveset decides; else left as is)."""
    sp = _sympy()
    for ab in sorted(expr.atoms(sp.Abs), key=lambda t: -sp.count_ops(t)):
        u = ab.args[0]
        try:
            if sp.solveset(u < 0, x, S) == sp.S.EmptySet:
                expr = expr.subs(ab, u)
            elif sp.solveset(u > 0, x, S) == sp.S.EmptySet:
                expr = expr.subs(ab, -u)
        except (NotImplementedError, ValueError, TypeError):
            continue
    return expr


def _degree_ok(expr, x) -> None:
    sp = _sympy()
    try:
        num = sp.together(expr.lhs - expr.rhs if isinstance(expr, sp.Rel) else expr).as_numer_denom()[0]
        if sp.Poly(num, x).degree() > MAX_DEGREE:
            raise ProofError("degree too high to solve")
    except sp.PolynomialError:
        pass                                     # abs, sqrt, min/max: solveset handles or leaves a ConditionSet
    except (AttributeError, TypeError):
        pass


# ---------------------------------------------------------------------- the entry point
def prove(cert: dict, key: str) -> tuple[bool, str]:
    """(proved, why). Never raises; an error is "not proved"."""
    try:
        return _prove_cached(json.dumps(cert, sort_keys=True), str(key).upper())
    except (TypeError, ValueError) as exc:
        return False, f"bad certificate: {exc}"


@lru_cache(maxsize=4096)
def _prove_cached(cert_json: str, key: str) -> tuple[bool, str]:
    try:
        return _prove(json.loads(cert_json), key)
    except ProofError as exc:
        return False, f"QC key not proved: {exc}"
    except Exception as exc:                     # noqa: BLE001 - an item the prover cannot judge is not served
        return False, f"QC key not proved: {type(exc).__name__}"


def _prove(cert: dict, key: str) -> tuple[bool, str]:
    if key not in LETTERS:
        raise ProofError("the key is not A, B, C or D")
    c = _Cert(cert)
    seen = {}
    for w in c.witnesses:
        ok, rel = c.at(w)
        if not ok:
            raise ProofError(f"witness {w} does not satisfy the givens")
        seen.setdefault(rel, w)
    if not seen:
        raise ProofError("no witness: the givens might be vacuous")
    if key == "D":
        if len(seen) < 2:
            raise ProofError("D needs two witnesses with different relations")
        return True, "two allowed values give different relations (witnesses checked exactly)"
    if set(seen) != {key}:
        raise ProofError(f"a witness gives {sorted(seen)}, not {key}")
    pts = c._finite_points()
    if pts is not None:
        if not pts:
            raise ProofError("no value satisfies the givens")
        rels = {c.at(p)[1] for p in pts}
        if rels != {key}:
            raise ProofError(f"the allowed values give {sorted(rels)}")
        return True, f"every one of the {len(pts)} allowed value(s) gives {key} (exact)"
    if len(c.names) != 1:
        raise ProofError("two free real variables: no proof method for A, B or C")
    c._relation_on_interval_set(key)
    return True, f"{key} holds on the whole allowed set (SymPy solveset over the reals)"


def make_certificate(vars_: list[str], params: dict, given: list[str], quantity_a: str, quantity_b: str,
                     compare: str, witnesses: list[dict]) -> dict:
    """The certificate for one item; exact numbers are written as strings ("p/q")."""
    return {"type": "qc_proof", "version": 1, "vars": list(vars_),
            "params": {k: str(Fraction(v)) for k, v in params.items()},
            "given": [str(g) for g in given], "quantity_a": str(quantity_a), "quantity_b": str(quantity_b),
            "compare": compare, "witnesses": [{k: str(Fraction(x)) for k, x in w.items()} for w in witnesses]}
