"""Shared helpers for the held-out Checker V2 pilot (owned folder: eval/checker_heldout/).

Everything that spends goes through family_gen.Client / Spend with ONE ledger (reports/generation/spend_heldout.jsonl)
and one cap: US$60 hard, US$58 enforced (the cap handed to Spend is 58 minus what the ledger already shows, so it holds
across processes and resumes). Reply cache: eval/checker_heldout/cache (not the shared cache, so every cost is real).
The key is read from the environment by family_gen.Client and is never written anywhere.
"""
from __future__ import annotations

import ast
import json
import re
import sys
import time
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from prepzy_check import family_gen as fg   # noqa: E402

HERE = ROOT / "eval" / "checker_heldout"
DATA = HERE / "data"
CACHE = HERE / "cache"
OUTR = ROOT / "reports" / "checker_heldout"
LEDGER = fg.REPORTS / "spend_heldout.jsonl"
HARD_CAP = Decimal("60")
STOP_AT = Decimal("58")
EXAMS = {"sat_math": "SAT Math (digital, calculator allowed)", "gre_quant": "GRE Quantitative Reasoning",
         "gmat_quant": "GMAT Quantitative Reasoning (problem solving, no calculator, no geometry)"}
DRAFTER = "gpt-5.5-2026-04-23"
SOLVER = "gpt-5.4-2026-03-05"
WRITER = "gpt-6-luna"           # student writer only; undated, resolved id recorded per row
VERSION = "heldout-2026-11-19.1"


def ledger_total() -> Decimal:
    t = Decimal(0)
    if LEDGER.exists():
        for ln in LEDGER.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                t += Decimal(str(json.loads(ln).get("usd", 0)))
    return t


def make_spend(extra_reserve: Decimal = Decimal(0)) -> "fg.Spend":
    left = STOP_AT - ledger_total() - extra_reserve
    if left <= 0:
        raise SystemExit(f"job cap reached: ledger {ledger_total()} of {STOP_AT} enforced (US$60 hard)")
    # luna is metered at the gpt-5.4-mini list price: an overstatement of its real price, never an understatement
    fg.PRICES["gpt-6-luna"] = (Decimal("0.75"), Decimal("4.50"))
    fg.MAX_OUT.setdefault("gpt-6-luna", 6000)
    return fg.Spend(left, LEDGER)


def client(model: str, spend: "fg.Spend", effort: str | None = None) -> "fg.Client":
    if model != WRITER and not re.search(r"\d{4}-\d{2}-\d{2}$", model):
        raise SystemExit(f"{model}: only dated snapshots (owner decision D5)")
    return fg.Client(model, spend, CACHE, effort=effort)


class Deadline:
    def __init__(self, seconds: float):
        self.t = time.time() + seconds

    def over(self) -> bool:
        return time.time() > self.t


# ---------------------------------------------------------------------- numbers and arithmetic checks (code decides)
def num(s) -> Fraction | None:
    try:
        t = str(s).strip().replace(" ", "").replace(",", "").replace("$", "").rstrip(".")
        t = re.sub(r"[a-zA-Z%°]+$", "", t)
        return Fraction(t)
    except (ValueError, ZeroDivisionError):
        try:
            return Fraction(str(float(str(s).strip()))).limit_denominator(10000)
        except ValueError:
            return None


def final_value(lines: list[str]) -> Fraction | None:
    if not lines:
        return None
    m = re.search(r"answer\s*:?\s*(.+)$", lines[-1], re.I)
    if not m:
        return None
    return num(m.group(1).split("=")[-1])


_ALLOWED = re.compile(r"^[\d\s\.\+\-\*/\^\(\)]*$")


def _ev(node):
    if isinstance(node, ast.Expression):
        return _ev(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return Fraction(str(node.value))
    if isinstance(node, ast.BinOp):
        a, b = _ev(node.left), _ev(node.right)
        if isinstance(node.op, ast.Add):
            return a + b
        if isinstance(node.op, ast.Sub):
            return a - b
        if isinstance(node.op, ast.Mult):
            return a * b
        if isinstance(node.op, ast.Div):
            return a / b
        if isinstance(node.op, ast.Pow):
            if b.denominator != 1 or abs(b) > 12 or abs(a) > 10 ** 6:
                raise ValueError
            return a ** int(b)
    if isinstance(node, ast.UnaryOp):
        v = _ev(node.operand)
        return -v if isinstance(node.op, ast.USub) else v if isinstance(node.op, ast.UAdd) else (_ for _ in ()).throw(ValueError())
    raise ValueError


def _numeric(expr: str) -> Fraction | None:
    t = expr.strip().replace("×", "*").replace("÷", "/").replace("−", "-").replace("·", "*")
    t = re.sub(r"(?<=[\d\)])\s*[xX]\s*(?=[\d\(])", "*", t)
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    t = t.replace("^", "**")
    if not t or not re.match(r"^[\d\s\.\+\-\*/\(\)]*$", t) or not re.search(r"\d", t):
        return None
    try:
        return _ev(ast.parse(t, mode="eval"))
    except (ValueError, SyntaxError, ZeroDivisionError, RecursionError):
        return None


def false_numeric_lines(lines: list[str]) -> list[int]:
    """1-based numbers of lines holding a chain of pure-number expressions joined by '=' that is not true.
    Lines with letters, units, approximations or anything the evaluator cannot read are skipped (not judged)."""
    bad = []
    for i, ln in enumerate(lines, 1):
        if "=" not in ln or "≈" in ln or "<" in ln or ">" in ln:
            continue
        body = re.sub(r"^\s*(answer|ans)\s*:?\s*", "", ln, flags=re.I)
        parts = [p for p in re.split(r"=", body)]
        vals = [_numeric(p) for p in parts]
        if any(v is None for v in vals) or len(vals) < 2:
            continue
        if any(v != vals[0] for v in vals):
            bad.append(i)
    return bad


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def write_jsonl(p: Path, rows) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
