"""Revision: two-minute notes, trap alerts, strategy cards, my revision sheet and flashcards (backlog section 6).

Everything a student sees here about THEIR work is read from their own rows only (every query is keyed on the
signed-in student): the revision sheet and the flashcards never use another student's mistakes or lines.

  notes        revision_notes.py: one per skill on SAT Math, GRE Quant and GMAT Quant; each worked example passes the
               same code checks as a bank item (tests/test_revision.py), and each note shows its reviewer and date.
  trap alerts  for a named misconception (misconceptions.py) the student has repaired: a verified rewrite of the
               wrong line, or a pattern that reached review or mastery. A fixed mistake is the one that sneaks back.
  strategy     per-exam cards and a pacing table from the official section timings. No score promises.
  sheet        the five mistakes the student repeated most, the rule and one example each; printable.
  flashcards   from the student's own proven wrong lines: front the line, back the corrected line and the rule. A card
               is made only when a corrected line is known (the student's own verified rewrite, or the bank item's
               corrected step for that trap); a wrong line with no known correction is not turned into a card.
"""
from __future__ import annotations

import json
import string

from prepzy_check import misconceptions
from prepzy_check.cartridge import Cartridge
from prepzy_check.concepts import KEY_IDEAS
from prepzy_check.db import Store
from prepzy_check.revision_notes import NOTES, REVIEW, example_item

OPEN_EXAMS = tuple(NOTES)

# Official section timings (College Board, ETS, GMAC published formats). Average seconds per question is plain division;
# it is a pacing guide, not a rule, and says nothing about the score.
PACING = {
    "sat_math": {"exam": "SAT Math", "sections": [
        {"name": "Math module 1", "questions": 22, "minutes": 35},
        {"name": "Math module 2", "questions": 22, "minutes": 35}]},
    "gre_quant": {"exam": "GRE Quantitative Reasoning", "sections": [
        {"name": "Quant section 1", "questions": 12, "minutes": 21},
        {"name": "Quant section 2", "questions": 15, "minutes": 26}]},
    "gmat_quant": {"exam": "GMAT Quantitative Reasoning", "sections": [
        {"name": "Quantitative Reasoning", "questions": 21, "minutes": 45}]},
}

STRATEGY = {
    "sat_math": [
        {"title": "Plug in an answer when the answers are numbers",
         "body": "When the choices are numbers, try one in the question. Start with a middle value: if it is too big "
                 "or too small, you also know which way to move.",
         "example": "If 3x + 5 = 20, try x = 5: 3(5) + 5 = 20, so x = 5 is the answer."},
        {"title": "Underline what the question asks for",
         "body": "Many wrong choices are the right value of the wrong thing: x instead of y, the smaller angle instead "
                 "of the larger. Check your final line answers the question that was asked."},
        {"title": "Answer every question",
         "body": "A wrong answer costs nothing more than a blank one on the SAT, so never leave a question empty. Mark "
                 "a hard one, guess, and come back if time allows."},
        {"title": "Check by substituting back",
         "body": "For an equation, put your answer into the original line. It takes seconds and catches sign slips."},
    ],
    "gre_quant": [
        {"title": "Quantitative comparison: try a negative, zero and a fraction",
         "body": "Before you decide that one quantity is always larger, test more than one kind of number. If two test "
                 "values give different winners, the answer is that the relationship cannot be determined.",
         "example": "x^2 against x: at x = 2, x^2 is larger; at x = 1/2, x is larger. So it cannot be determined."},
        {"title": "Simplify both quantities the same way",
         "body": "You may add, subtract, or multiply both sides by the same positive number. Do not multiply by "
                 "something that could be negative or zero."},
        {"title": "Use the on-screen calculator for arithmetic, not for thinking",
         "body": "Set up the working first; reach for the calculator only for an awkward multiplication or division."},
        {"title": "Answer every question",
         "body": "The GRE does not take marks off for a wrong answer, so guess rather than leave a blank, and mark the "
                 "question to revisit."},
    ],
    "gmat_quant": [
        {"title": "Estimate, and use friendly numbers: there is no calculator",
         "body": "GMAT Quantitative Reasoning has no calculator. Round to friendly numbers to rule choices out, and "
                 "pick easy values (100 for percents, 10 or 12 for rates) to test a relationship.",
         "example": "A 10% rise then a 10% fall: start at 100, go to 110, then 99. The result is 1% below the start."},
        {"title": "Read the choices before you compute",
         "body": "If the choices are far apart, a rough estimate is enough. If they are close, compute exactly."},
        {"title": "Keep moving: one hard question is not worth three easy ones",
         "body": "If a question has taken twice the average time, make your best guess and move on. Every question "
                 "must be answered before time runs out."},
    ],
}


def _pacing(cid: str) -> dict:
    p = PACING[cid]
    rows = []
    for s in p["sections"]:
        per = round(s["minutes"] * 60 / s["questions"])
        rows.append({**s, "seconds_per_question": per,
                     "halfway": {"question": s["questions"] // 2 + s["questions"] % 2,
                                 "minutes_left": round(s["minutes"] / 2)}})
    return {"exam": p["exam"], "sections": rows,
            "note": "Times are the published section timings. The pace is an average, not a rule: easy questions take "
                    "less time, so you bank time for the hard ones."}


def strategy(cid: str) -> dict:
    if cid not in STRATEGY:
        raise KeyError(cid)
    return {"cartridge": cid, "cards": STRATEGY[cid], "pacing": _pacing(cid), "review": REVIEW,
            "note": "Strategy cards help you use the time you have. They do not promise a score."}


def _misc(mid: str | None) -> dict | None:
    m = misconceptions.get(mid)
    if m is None:
        return None
    return {"id": m.id, "name": m.name, "stage": m.stage}


def _note_out(cid: str, n: dict, cart: Cartridge | None) -> dict:
    ex = n["example"]
    item = example_item(cid, n)
    return {"cartridge": cid, "skill": n["skill"],
            "name": cart.skills[n["skill"]]["name"] if cart and n["skill"] in cart.skills else n["skill"],
            "rule": n["rule"], "check": n["check"],
            "example": {"id": item["id"], "question": ex["question"], "choices": ex["choices"] or {},
                        "solution": ex["solution"], "answer": ex["answer"]},
            "trap": {"text": n["trap"]["text"], "wrong_line": n["trap"]["wrong_line"],
                     "misconception": _misc(n["trap"]["misconception"])},
            "review": REVIEW}


def note(cid: str, skill: str, cart: Cartridge | None = None) -> dict | None:
    for n in NOTES.get(cid, ()):
        if n["skill"] == skill:
            return _note_out(cid, n, cart)
    return None


def notes(cid: str, cart: Cartridge | None = None) -> list[dict]:
    return [_note_out(cid, n, cart) for n in NOTES.get(cid, ())]


def _rule(cid: str, skill: str) -> str | None:
    n = next((n for n in NOTES.get(cid, ()) if n["skill"] == skill), None)
    return n["rule"] if n else KEY_IDEAS.get(skill)


def _plain(text: str) -> bool:
    """True when a library string has no {placeholders} left to fill."""
    return not any(f for _, f, _, _ in string.Formatter().parse(text) if f is not None)


class Revision:
    def __init__(self, store: Store, cartridges: dict[str, Cartridge]) -> None:
        self.db, self.carts = store, cartridges

    # ------------------------------------------------------------------ helpers (all keyed on the student)
    def _mistakes(self, student: str, cid: str) -> list[dict]:
        return [dict(r) for r in self.db.all(
            "SELECT id, skill, misconception, state, occurrences, last_seen FROM mistakes "
            "WHERE student=? AND cartridge=? ORDER BY occurrences DESC, last_seen DESC, id", (student, cid))]

    def _events(self, student: str, cid: str, where: str, args: tuple = ()) -> list[dict]:
        return [dict(r) for r in self.db.all(
            "SELECT id, kind, skill, item_id, correct, response, misconception, mistake_id, parent_event, detail, at "
            f"FROM learning_events WHERE student=? AND cartridge=? AND {where} ORDER BY at, id", (student, cid, *args))]

    def _bank_correction(self, cid: str, item_id: str | None, mid: str | None) -> str | None:
        cart = self.carts.get(cid)
        q = cart.questions.get(item_id) if (cart and item_id) else None
        if q is None:
            return None
        t = next((t for t in q.traps if mid and t.misconception == mid), None)
        return t.corrected_step if t else None

    def _skill_name(self, cid: str, skill: str | None) -> str:
        cart = self.carts.get(cid)
        return cart.skills[skill]["name"] if cart and skill in cart.skills else (skill or "")

    def _wrong_lines(self, student: str, cid: str) -> list[dict]:
        """The student's own proven wrong lines, each with its correction when one is known."""
        events = self._events(student, cid, "kind='attempt:check' AND correct=0 AND detail IS NOT NULL")
        repairs = self._events(student, cid, "kind='repair' AND correct=1")
        by_parent = {}
        for r in repairs:
            by_parent.setdefault(r["parent_event"], r)
        out = []
        for e in events:
            try:
                fe = json.loads(e["detail"]).get("first_error")
            except (ValueError, AttributeError):
                fe = None
            if not fe or not (fe.get("text") or "").strip():
                continue
            rep = by_parent.get(e["id"])
            if rep and rep["response"]:
                first = next((ln.strip() for ln in rep["response"].splitlines() if ln.strip()), "")
                corrected, source = first or None, "your_rewrite"
            else:
                corrected, source = self._bank_correction(cid, e["item_id"], e["misconception"]), "worked_solution"
            out.append({"event": e["id"], "skill": e["skill"], "misconception": e["misconception"],
                        "mistake_id": e["mistake_id"], "wrong_line": fe["text"].strip(),
                        "corrected": corrected, "corrected_source": source if corrected else None, "at": e["at"]})
        return out

    # ------------------------------------------------------------------ trap alerts
    def trap_alerts(self, student: str, cid: str, skill: str | None = None) -> list[dict]:
        """One alert per named misconception the student has repaired. Repaired means a verified rewrite of the wrong
        line, or the pattern reached the review or mastery steps. Unnamed patterns get no alert: there is no named
        trap to warn about."""
        rewritten = {r["mistake_id"] for r in self._events(student, cid, "kind='repair' AND correct=1")}
        out = []
        for m in self._mistakes(student, cid):
            if skill and m["skill"] != skill:
                continue
            lib = misconceptions.get(m["misconception"])
            if lib is None:
                continue
            repaired = m["id"] in rewritten or m["state"] in ("review_due", "provisionally_mastered", "mastered")
            if not repaired:
                continue
            n = next((n for n in NOTES.get(cid, ()) if n["skill"] == m["skill"]), None)
            note_trap = n["trap"] if n and n["trap"]["misconception"] == lib.id else None
            check = next((d for d in lib.drill if _plain(d)), None) or (n["check"] if n else None)
            out.append({"mistake_id": m["id"], "skill": m["skill"], "skill_name": self._skill_name(cid, m["skill"]),
                        "misconception": {"id": lib.id, "name": lib.name, "stage": lib.stage},
                        "title": f"Trap alert: {lib.name}",
                        "watch_for": note_trap["text"] if note_trap else lib.name + ".",
                        "check": check, "basis": "verified_rewrite" if m["id"] in rewritten else "pattern_progress",
                        "note_available": n is not None})
        return out

    # ------------------------------------------------------------------ my revision sheet
    def sheet(self, student: str, cid: str) -> dict:
        lines = self._wrong_lines(student, cid)
        items = []
        for m in self._mistakes(student, cid)[:5]:
            lib = misconceptions.get(m["misconception"])
            own = next((x for x in reversed(lines) if x["mistake_id"] == m["id"]), None)
            n = next((n for n in NOTES.get(cid, ()) if n["skill"] == m["skill"]), None)
            if own:
                example = {"source": "your_working", "wrong_line": own["wrong_line"], "corrected": own["corrected"]}
            elif n:
                example = {"source": "prepzy_example", "question": n["example"]["question"],
                           "solution": n["example"]["solution"], "review": REVIEW["label"]}
            else:
                example = None
            items.append({"mistake_id": m["id"], "skill": m["skill"], "skill_name": self._skill_name(cid, m["skill"]),
                          "name": lib.name if lib else f"Answers to look at again in {self._skill_name(cid, m['skill'])}",
                          "times": m["occurrences"], "state": m["state"], "rule": _rule(cid, m["skill"]),
                          "example": example})
        return {"cartridge": cid, "items": items,
                "note": "Your five most repeated mistakes, from your own practice and checked working only."}

    # ------------------------------------------------------------------ flashcards
    def flashcards(self, student: str, cid: str) -> dict:
        cards, seen, skipped = [], set(), 0
        for x in reversed(self._wrong_lines(student, cid)):                  # newest first
            key = " ".join(x["wrong_line"].split()).casefold()
            if key in seen:
                continue
            seen.add(key)
            if not x["corrected"]:
                skipped += 1
                continue
            lib = misconceptions.get(x["misconception"])
            cards.append({"id": x["event"], "front": x["wrong_line"],
                          "back": {"corrected": x["corrected"], "corrected_source": x["corrected_source"],
                                   "rule": _rule(cid, x["skill"]), "mistake": lib.name if lib else None},
                          "skill": x["skill"], "skill_name": self._skill_name(cid, x["skill"])})
        return {"cartridge": cid, "cards": cards, "without_correction": skipped,
                "note": "Made only from lines you wrote that Prepzy proved wrong."}
