"""Review queue for crowd-sourced items (AQuA-RAT): approve or reject, with proof where code can.

v0.22.1: the queue is reviewed by the app itself (`tools auto-review`, auto_review.py): code verifies every item,
a model only translates, and nothing needs a person. The manual commands below remain as an override, never as a
required step.

    python -m prepzy_check.tools review --exam gre_quant --list
    python -m prepzy_check.tools review --exam gre_quant --approve gre-quant-aqua-00218
    python -m prepzy_check.tools review --exam gre_quant --approve ID --human-verified --skill averages
    python -m prepzy_check.tools review --exam gre_quant --reject ID --reason "key is wrong"

Rules (each covered by tests/test_review_cli.py)
  * Items live in cartridges/<exam>/review/*.jsonl, which the loader NEVER serves. Approval moves
    an item into cartridges/<exam>/imported/<dataset>.jsonl with review_status "approved".
  * Code decides first. verify_item() solves the question from its text alone with a small set of
    strict, safe solvers (exact arithmetic via datasets.safe_eval) and compares the result with
    the keyed option. It never trusts the crowd-sourced rationale: a rationale can be arithmetically
    self-consistent and still solve the wrong problem (queue row 0 does exactly that).
      verified      code solved it and the key matches exactly one option -> approvable
      contradicted  code solved it and the key does NOT match -> approval refused, even with
                    --human-verified (reject it, or fix the source row and re-import)
      unverifiable  no solver applies -> approvable only with --human-verified; the item is tagged
                    verified_by "human" so the weaker evidence is visible forever
  * Fail closed: the approved item must validate against the cartridge (skill, format, choices),
    must not duplicate a served question, and needs a skill (from --skill or from the solver).
  * Every decision records reviewer, UTC timestamp, method and reason in
    cartridges/<exam>/review/decisions.jsonl (append-only). Rejected items move to
    review/rejected.jsonl. Decisions are never flipped by this tool.
  * Idempotent: repeating an approve or reject is a no-op, and an approve interrupted half way
    (item already imported, still queued) completes on re-run.
"""

from __future__ import annotations

import getpass
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable

from prepzy_check.datasets import safe_eval

# ---------------------------------------------------------------------- code verification


@dataclass
class Solved:
    method: str
    value: Fraction
    steps: list[str]
    skill: str | None = None          # suggested skill for gre_quant; None = reviewer must choose


@dataclass
class Verification:
    status: str                       # verified | contradicted | unverifiable
    method: str | None = None
    detail: str = ""
    steps: list[str] = field(default_factory=list)
    skill: str | None = None
    computed: str | None = None


_NUM = r"-?\d[\d,]*(?:\.\d+)?"


def _frac(text: str) -> Fraction:
    return Fraction(text.replace(",", ""))


def _show(v: Fraction) -> str:
    return str(v.numerator) if v.denominator == 1 else f"{float(v):.6g}"


_EXPR_CHARS = re.compile(r"^[0-9+\-*/×x÷().\[\] ]+$")


def _normalise_expr(text: str) -> str | None:
    e = text.strip()
    if not e or not _EXPR_CHARS.match(e):
        return None
    e = e.replace("[", "(").replace("]", ")").replace("×", "*").replace("÷", "/")
    e = re.sub(r"(?<=[\d)])\s+x\s+(?=[\d(])", "*", e)           # 17 x 15
    e = re.sub(r"\)\s*\(", ")*(", e)                              # (a)(b)
    e = re.sub(r"^\+", "", e)
    if re.search(r"[a-zA-Z]", e) or not re.search(r"[+\-*/]", e):
        return None
    return e


def _solve_expression(q: str) -> Solved | None:
    m = re.match(r"^\s*(?:find|evaluate|calculate|compute|simplify|what is)?\s*:?\s*"
                 r"(?P<e>[0-9+\-*/×x÷().\[\] ]*?)\s*(?:=\s*\?|\?)?\s*$", q, re.I)
    if not m:
        return None
    e = _normalise_expr(m.group("e"))
    if e is None:
        return None
    v = safe_eval(e)
    if v is None:
        return None
    return Solved("expression", v, [f"{e} = {_show(v)}"])


def _solve_add(q: str) -> Solved | None:
    m = re.match(rf"^\s*add:?\s*([+-]?\d+(?:\.\d+)?)\s+and\s+([+-]?\d+(?:\.\d+)?)\s*$", q, re.I)
    if not m:
        return None
    a, b = Fraction(m.group(1).lstrip("+")), Fraction(m.group(2).lstrip("+"))
    return Solved("sum", a + b, [f"{_show(a)} + ({_show(b)}) = {_show(a + b)}"])


def _solve_percent_chain(q: str) -> Solved | None:
    m = re.match(rf"^\s*what is ({_NUM})\s*%\s*of\s*({_NUM})\s*%\s*of\s*({_NUM})\s*[a-z]*\s*\?\s*$",
                 q, re.I)
    if m:
        a, b, n = (_frac(m.group(i)) for i in (1, 2, 3))
        v = n * a / 100 * b / 100
        return Solved("percent_of_percent", v,
                      [f"{_show(n)} × {_show(a)}/100 × {_show(b)}/100 = {_show(v)}"],
                      "fractions_percents")
    m = re.match(rf"^\s*what is ({_NUM})\s*%\s*of\s*({_NUM})\s*[a-z]*\s*\?\s*$", q, re.I)
    if m:
        a, n = _frac(m.group(1)), _frac(m.group(2))
        v = n * a / 100
        return Solved("percent_of", v, [f"{_show(n)} × {_show(a)}/100 = {_show(v)}"],
                      "fractions_percents")
    return None


def _solve_interest_days(q: str) -> Solved | None:
    m = re.match(rf"^\s*what is the interest due after (\d+) days for (?:rs\.?|\$)\s*({_NUM}) at "
                 rf"({_NUM})\s*%\s*(?:simple )?interest per year\s*\?\s*$", q, re.I)
    if not m:
        return None
    d, p, r = int(m.group(1)), _frac(m.group(2)), _frac(m.group(3))
    v = p * r / 100 * Fraction(d, 365)
    return Solved("simple_interest_days", v,
                  [f"interest = {_show(p)} × {_show(r)}/100 × {d}/365 (365-day year) = "
                   f"{float(v):.4f}"], "fractions_percents")


def _solve_units_digit(q: str) -> Solved | None:
    m = re.match(r"^\s*what is the units digit of ([0-9^+\-* ]+)\s*\?\s*$", q, re.I)
    if not m:
        return None
    e = m.group(1).strip()
    for _ in range(8):
        pw = re.search(r"(\d+)\^(\d+)", e)
        if not pw:
            break
        a, b = int(pw.group(1)), int(pw.group(2))
        if a > 10_000 or b > 64:
            return None
        e = e[:pw.start()] + str(a ** b) + e[pw.end():]
    if "^" in e:
        return None
    v = safe_eval(e)
    if v is None or v.denominator != 1 or v < 0:
        return None
    return Solved("units_digit", Fraction(int(v) % 10),
                  [f"{m.group(1).strip()} = {int(v)}", f"units digit = {int(v) % 10}"],
                  "integers_divisibility")


def _solve_percent_reduction(q: str) -> Solved | None:
    m = re.match(rf"^\s*if ({_NUM}) is reduced to ({_NUM}), what is the reduction percent\s*\?\s*$",
                 q, re.I)
    if not m:
        return None
    a, b = _frac(m.group(1)), _frac(m.group(2))
    if a == 0:
        return None
    v = (a - b) / a * 100
    return Solved("percent_reduction", v, [f"({_show(a)} − {_show(b)}) / {_show(a)} × 100 = {_show(v)}"],
                  "percent_change")


SOLVERS: list[Callable[[str], Solved | None]] = [
    _solve_add, _solve_percent_chain, _solve_interest_days, _solve_units_digit,
    _solve_percent_reduction, _solve_expression]


_OPTION = re.compile(r"^([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s*(%|[A-Za-z][A-Za-z/ .]*)?$")


def option_value(text: str) -> tuple[Fraction, int] | None:
    """(value, decimal places) of an option such as 'Rs.4,270', '20%', '252 gms', 'A)59'; None when
    it is not a plain number (fractions, lists, expressions, words)."""
    t = re.sub(r"^\s*[A-E]\s*\)\s*", "", text.strip())
    t = re.sub(r"^(?:rs\.?|\$)\s*", "", t, flags=re.I)
    m = _OPTION.match(t)
    if not m:
        return None
    num = m.group(1).replace(",", "")
    return Fraction(num.lstrip("+")), (len(num.split(".")[1]) if "." in num else 0)


def _matches(value: Fraction, opt: tuple[Fraction, int]) -> bool:
    ov, dp = opt
    if value == ov:
        return True
    if dp >= 1:                                   # a rounded decimal answer
        return abs(value - ov) <= Fraction(1, 2 * 10 ** dp)
    return False


def verify_item(item: dict[str, Any]) -> Verification:
    """Solve the question from its text and compare with the keyed option (never from the rationale)."""
    q = " ".join(str(item.get("question", "")).split())
    key = str((item.get("answer") or {}).get("choice", "")).upper()
    choices = {k.upper(): str(v) for k, v in (item.get("choices") or {}).items()}
    if key not in choices:
        return Verification("unverifiable", detail="the keyed choice is not among the options")
    solved = next((s for s in (f(q) for f in SOLVERS) if s is not None), None)
    if solved is None:
        return Verification("unverifiable", detail="no code solver applies to this question")
    parsed = {k: option_value(v) for k, v in choices.items()}
    computed = _show(solved.value)
    if parsed[key] is None:
        return Verification("unverifiable", solved.method,
                            f"code computed {computed} but the keyed option is not a plain number",
                            solved.steps, solved.skill, computed)
    if not _matches(solved.value, parsed[key]):
        return Verification("contradicted", solved.method,
                            f"code computed {computed}; the key ({key}: {choices[key]}) differs",
                            solved.steps, solved.skill, computed)
    others = [k for k, o in parsed.items() if k != key and o is not None
              and _matches(solved.value, o)]
    if others:
        return Verification("unverifiable", solved.method,
                            f"code computed {computed} but options {sorted([key, *others])} all match",
                            solved.steps, solved.skill, computed)
    return Verification("verified", solved.method, f"code computed {computed} = option {key}",
                        solved.steps, solved.skill, computed)


# ---------------------------------------------------------------------- queue files


def _read(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def _write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                   encoding="utf-8")
    os.replace(tmp, path)


QUEUE_RESERVED = {"decisions.jsonl", "rejected.jsonl"}


@dataclass
class Result:
    ok: bool
    message: str
    changed: bool = False


class ReviewQueue:
    def __init__(self, cartridges_dir: str | Path, exam: str,
                 now: Callable[[], datetime] | None = None):
        self.root = Path(cartridges_dir) / exam
        self.exam = exam
        self.review_dir = self.root / "review"
        self.imported_dir = self.root / "imported"
        self.decisions_path = self.review_dir / "decisions.jsonl"
        self.rejected_path = self.review_dir / "rejected.jsonl"
        self.now = now or (lambda: datetime.now(timezone.utc))

    # -- reading
    def queue_files(self) -> list[Path]:
        if not self.review_dir.is_dir():
            return []
        return sorted(p for p in self.review_dir.glob("*.jsonl") if p.name not in QUEUE_RESERVED)

    def pending(self) -> list[tuple[Path, dict[str, Any]]]:
        return [(p, r) for p in self.queue_files() for r in _read(p)]

    def decisions(self) -> list[dict[str, Any]]:
        return _read(self.decisions_path)

    def _decision(self, item_id: str) -> dict[str, Any] | None:
        found = [d for d in self.decisions() if d["id"] == item_id]
        return found[-1] if found else None

    def _imported(self, item_id: str) -> tuple[Path, dict[str, Any]] | None:
        if not self.imported_dir.is_dir():
            return None
        for p in sorted(self.imported_dir.glob("*.jsonl")):
            for r in _read(p):
                if r.get("id") == item_id:
                    return p, r
        return None

    # -- listing
    def listing(self) -> list[dict[str, Any]]:
        rows = []
        for _path, item in self.pending():
            v = verify_item(item)
            rows.append({"id": item["id"], "status": v.status, "method": v.method,
                         "detail": v.detail, "question": " ".join(item["question"].split())})
        return rows

    # -- deciding
    def approve(self, item_id: str, *, reviewer: str, cartridge, human_verified: bool = False,
                skill: str | None = None, relevel: Callable[[Path], Any] | None = None,
                verification: Verification | None = None, provenance_extra: dict | None = None) -> Result:
        if not reviewer:
            return Result(False, "a reviewer name is required (--reviewer or PREPZY_REVIEWER)")
        prior = self._decision(item_id)
        if prior and prior["decision"] == "rejected":
            return Result(False, f"{item_id} was rejected on {prior['at']} by {prior['reviewer']}; "
                                 "this tool never flips a decision")
        queued = next(((p, r) for p, r in self.pending() if r["id"] == item_id), None)
        done = self._imported(item_id)
        if done is not None and queued is None:
            return Result(True, f"{item_id} is already approved (no change)")
        if done is not None and queued is not None:
            # a previous run stopped after importing: finish the clean-up and the log
            self._finish_approval(queued[0], item_id, done[1], reviewer, prior)
            return Result(True, f"{item_id} was already imported; queue clean-up completed",
                          changed=True)
        if queued is None:
            return Result(False, f"{item_id} is not in the review queue of {self.exam}")
        path, item = queued
        v = verify_item(item)
        # auto_review passes a verification made by code from a model translation; the exact solvers above
        # still run and always win when they reach a verdict
        if verification is not None and v.status == "unverifiable":
            v = verification
        if v.status == "contradicted":
            return Result(False, f"REFUSED: {v.detail}. Code outranks a human flag; reject this "
                                 "item or correct the source row.")
        if v.status == "unverifiable" and not human_verified:
            return Result(False, f"REFUSED: code cannot verify this item ({v.detail}). Check the "
                                 "key yourself and re-run with --human-verified to approve it.")
        chosen_skill = skill or v.skill
        if chosen_skill is None:
            return Result(False, "REFUSED: no skill assigned; pass --skill (one of: "
                                 + ", ".join(sorted(cartridge.skills)) + ")")
        approved = self._approved_item(item, v, cartridge, chosen_skill, reviewer, human_verified,
                                       provenance_extra)
        if isinstance(approved, Result):
            return approved
        dest = self.imported_dir / f"{item['provenance']['dataset']}.jsonl"
        rows = [r for r in _read(dest) if r.get("id") != item_id] + [approved]
        _write(dest, rows)
        self._finish_approval(path, item_id, approved, reviewer, prior)
        if relevel is not None:
            relevel(self.root)
        how = "code" if v.status == "verified" else "human"
        return Result(True, f"approved {item_id} (verified by {how}) -> {dest}", changed=True)

    def _approved_item(self, item, v: Verification, cartridge, skill: str, reviewer: str,
                       human_verified: bool, provenance_extra: dict | None = None):
        if skill not in cartridge.skills:
            return Result(False, f"REFUSED: unknown skill {skill!r} for {self.exam}")
        fmt = next((f for f in (item.get("answer_format"), "multiple_choice_one", "multiple_choice")
                    if f and f in cartridge.answer_formats and f.startswith("multiple_choice")
                    and f != "multiple_choice_multi"), None)
        if fmt is None:
            return Result(False, f"REFUSED: {self.exam} declares no one-answer multiple-choice format")
        method = "code" if v.status == "verified" else "human"
        if method == "code":
            solution = [*v.steps]
        else:
            solution = [ln.strip() for ln in str(item.get("rationale", "")).splitlines()
                        if ln.strip() and not re.match(r"^\s*(correct )?answer\b", ln, re.I)]
        from prepzy_check.datasets import valid_choice_key
        key = valid_choice_key((item.get("answer") or {}).get("choice"), item.get("choices"))
        if key is None:                                           # defence in depth (handoff finding A)
            return Result(False, "REFUSED: the answer key is not exactly one of the item's choice letters")
        solution = (solution or ["Reviewed by a human; no worked solution is available."]) \
            + [f"Answer: {key}"]
        prov = dict(item.get("provenance") or {})
        if method == "code" and v.method and v.method.startswith("model_translation"):
            prov["translation"] = "model (translation only; code solved and matched the choice)"
        prov.update({"verified_by": method, "reviewer": reviewer,
                     "reviewed_at": self.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "verification": {"status": v.status, "method": v.method,
                                      "detail": v.detail}})
        if method == "human":
            prov["human_verified"] = True
            prov["approval"] = {"kind": "human", "gate": "review_cli", "human_verified": True}
        elif provenance_extra:
            prov.update(provenance_extra)
        else:
            prov["approval"] = {"kind": "code", "gate": "review_cli", "human_verified": False}
        out = {"id": item["id"], "content_area": cartridge.skills[skill]["content_area"],
               "skill": skill, "answer_format": fmt, "question": item["question"],
               "choices": item["choices"], "answer": dict(item["answer"], choice=key), "solution": solution,
               "review_status": "approved", "provenance": prov}
        try:
            q = cartridge.item_to_question(out)
        except Exception as exc:                                  # fail closed on any schema problem
            return Result(False, f"REFUSED: the approved item does not validate: {exc}")
        from prepzy_check.cartridge import _normalise
        taken = {_normalise(x.question) for x in cartridge.questions.values()}
        if _normalise(q.question) in taken:
            return Result(False, "REFUSED: an identical question is already served")
        return out

    def _finish_approval(self, queue_path: Path, item_id: str, approved: dict, reviewer: str,
                         prior: dict | None) -> None:
        if prior is None or prior.get("decision") != "approved":
            prov = approved.get("provenance", {})
            self._log({"id": item_id, "decision": "approved", "reviewer": prov.get("reviewer", reviewer),
                       "at": prov.get("reviewed_at", self.now().strftime("%Y-%m-%dT%H:%M:%SZ")),
                       "method": prov.get("verified_by"), "skill": approved.get("skill"),
                       "verification": prov.get("verification"), "reason": None})
        _write(queue_path, [r for r in _read(queue_path) if r.get("id") != item_id])

    def reject(self, item_id: str, *, reviewer: str, reason: str) -> Result:
        if not reviewer:
            return Result(False, "a reviewer name is required (--reviewer or PREPZY_REVIEWER)")
        if not reason or not reason.strip():
            return Result(False, "--reason is required to reject an item")
        prior = self._decision(item_id)
        if prior and prior["decision"] == "approved":
            return Result(False, f"{item_id} was approved on {prior['at']}; this tool never flips "
                                 "a decision")
        queued = next(((p, r) for p, r in self.pending() if r["id"] == item_id), None)
        if queued is None:
            if prior and prior["decision"] == "rejected":
                return Result(True, f"{item_id} is already rejected (no change)")
            return Result(False, f"{item_id} is not in the review queue of {self.exam}")
        path, item = queued
        if prior and prior["decision"] == "rejected":      # an earlier run stopped before clean-up
            _write(path, [r for r in _read(path) if r.get("id") != item_id])
            return Result(True, f"{item_id} was already rejected; queue clean-up completed",
                          changed=True)
        at = self.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        v = verify_item(item)
        rejected = {**item, "review_status": "rejected",
                    "rejection": {"reviewer": reviewer, "at": at, "reason": reason.strip()}}
        _write(self.rejected_path, [r for r in _read(self.rejected_path) if r["id"] != item_id]
               + [rejected])
        self._log({"id": item_id, "decision": "rejected", "reviewer": reviewer, "at": at,
                   "method": None, "skill": None, "reason": reason.strip(),
                   "verification": {"status": v.status, "method": v.method, "detail": v.detail}})
        _write(path, [r for r in _read(path) if r.get("id") != item_id])
        return Result(True, f"rejected {item_id}", changed=True)

    def _log(self, row: dict[str, Any]) -> None:
        rows = self.decisions()
        rows.append(row)
        _write(self.decisions_path, rows)


def default_reviewer() -> str:
    name = os.environ.get("PREPZY_REVIEWER", "").strip()
    if name:
        return name
    try:
        return getpass.getuser()
    except Exception:                                             # no resolvable user: fail closed
        return ""


def run(args, cartridges: dict[str, Any], *, relevel: Callable[[Path], Any] | None = None,
        out=print) -> int:
    """Entry point used by tools.py."""
    if not args.exam or args.exam not in cartridges:
        out("review needs --exam <cartridge id>")
        return 1
    actions = [bool(args.approve), bool(args.reject)]
    if sum(actions) > 1 or (args.list and any(actions)):
        out("choose exactly one of --list, --approve ID, --reject ID")
        return 1
    queue = ReviewQueue(args.cartridges, args.exam)
    reviewer = (args.reviewer or default_reviewer()).strip()
    if args.approve:
        res = queue.approve(args.approve, reviewer=reviewer, cartridge=cartridges[args.exam],
                            human_verified=args.human_verified, skill=args.skill, relevel=relevel)
        out(res.message)
        return 0 if res.ok else 1
    if args.reject:
        res = queue.reject(args.reject, reviewer=reviewer, reason=args.reason or "")
        out(res.message)
        return 0 if res.ok else 1
    rows = queue.listing()
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
        label = {"verified": "CODE-VERIFIED", "contradicted": "KEY CONTRADICTED BY CODE",
                 "unverifiable": "needs --human-verified"}[r["status"]]
        extra = f"  {r['detail']}" if r["status"] != "unverifiable" else ""
        out(f"{r['id']}  [{label}]{extra}  | {r['question'][:90]}")
    done = queue.decisions()
    out(f"{args.exam}: {len(rows)} pending ({counts.get('verified', 0)} code-verified, "
        f"{counts.get('contradicted', 0)} key contradicted by code, "
        f"{counts.get('unverifiable', 0)} need a human); decided so far: "
        f"{sum(d['decision'] == 'approved' for d in done)} approved, "
        f"{sum(d['decision'] == 'rejected' for d in done)} rejected")
    return 0
