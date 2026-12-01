"""Solve it step by step: a guided solve of one bank question (v0.22.1).

Adapted from the Prepzy.ai doubt solver (Dashboard_Chat_Doubt_Solver_Logic, Part B: a stored solution, help that
escalates with each "stuck", the full solution at level 5), with the rules that make Prepzy's SAT, GRE and GMAT
maths different:

  * The solution is the bank's stored, verified one; no model writes it.
  * The student's own lines are judged by the code-only checker (proof, known trap, or "take another look"); no
    model classifies whether the student is progressing. Progress is what the checker can prove.
  * Help escalates only when the student asks: 1 the key idea, 2 the method, 3 and 4 one more solution step each,
    5 the full solution. The help used is recorded.
  * A guided solve is never evidence of mastery: it is logged as a 'guided' event (not an attempt), and the question
    counts as seen, so it is never served later as an independent twin, review or transfer question.
  * Sessions are durable (the Prepzy.ai sessions lived in memory and were lost on restart).
"""

from __future__ import annotations

import json
import secrets
from typing import Any, Callable

MAX_LEVEL = 5
MAX_TURNS = 60
LEVEL_NAMES = {1: "key idea", 2: "method", 3: "next step", 4: "next step", 5: "full solution"}


def solution_steps(q) -> list[str]:
    """The verified solution without its final 'Answer:' line."""
    return [s for s in q.solution if not s.strip().lower().startswith("answer:")]


class Guided:
    def __init__(self, store, cartridges: dict, checker: Callable[[str, str, str], Any], learning=None,
                 key_idea: Callable[[str], str | None] | None = None) -> None:
        self.db, self.carts, self.checker, self.learning = store, cartridges, checker, learning
        self.key_idea = key_idea or (lambda skill: None)

    # ------------------------------------------------------------------ sessions
    def _question(self, cartridge: str, item_id: str):
        cart = self.carts.get(cartridge)
        q = cart.questions.get(item_id) if cart else None
        if q is None:
            raise KeyError("that question is not in the bank")
        return q

    def _row(self, student: str, sid: str) -> dict:
        row = self.db.one("SELECT * FROM guided_sessions WHERE id=? AND student=?", (sid, student))
        if row is None:
            raise KeyError("unknown guided session")
        return dict(row)

    def start(self, student: str, cartridge: str, item_id: str) -> dict:
        """Open (or resume) a guided solve of a bank question."""
        q = self._question(cartridge, item_id)
        row = self.db.one("SELECT id FROM guided_sessions WHERE student=? AND cartridge=? AND item_id=? AND "
                          "status='open' ORDER BY created DESC LIMIT 1", (student, cartridge, item_id))
        if row is not None:
            return self.view(student, row["id"])
        sid = "gs_" + secrets.token_hex(8)
        opening = [{"who": "prepzy", "kind": "start",
                    "text": "Write your working one step per line and press Check my steps. Prepzy checks each line "
                            "with code and tells you the first one it can prove wrong. Ask for a hint whenever you "
                            "are stuck; each hint gives a little more."
                            + ("" if self.steps_checkable(q) else " On this question Prepzy can check your final "
                               "answer, but not each line.")}]
        with self.db.tx() as c:
            c.execute("INSERT INTO guided_sessions(id, student, cartridge, item_id, turns) VALUES (?,?,?,?,?)",
                      (sid, student, cartridge, item_id, json.dumps(opening)))
            if self.learning is not None:      # the question is now seen: never later used as independent evidence
                self.learning._event(c, student, cartridge, "served:guided", skill=q.skill, item_id=q.id,
                                     **self.learning._versions(q))
        return self.view(student, sid)

    @staticmethod
    def steps_checkable(q) -> bool:
        return bool(q.givens and q.key_values)

    def view(self, student: str, sid: str) -> dict:
        row = self._row(student, sid)
        q = self._question(row["cartridge"], row["item_id"])
        done = row["status"] != "open"
        return {"id": sid, "cartridge": row["cartridge"], "item_id": row["item_id"], "status": row["status"],
                "question": {"id": q.id, "question": q.question, "choices": q.choices, "skill": q.skill,
                             "answer_format": q.answer_format, "stimulus": q.stimulus},
                "steps_checkable": self.steps_checkable(q), "help_level": min(row["stuck"], MAX_LEVEL),
                "working": row["working"], "turns": json.loads(row["turns"]),
                "solution": list(q.solution) if done else None,
                "faster_method": q.faster_method if done else None}

    def _save(self, row: dict, turns: list, **fields) -> None:
        fields["turns"] = json.dumps(turns[-MAX_TURNS:])
        sets = ", ".join(f"{k}=?" for k in fields)
        with self.db.tx() as c:
            c.execute(f"UPDATE guided_sessions SET {sets}, updated=datetime('now') WHERE id=?",
                      (*fields.values(), row["id"]))

    def _close(self, row: dict, q, outcome: str) -> None:
        if self.learning is None:
            return
        with self.db.tx() as c:
            self.learning._event(c, row["student"], row["cartridge"], "guided", skill=q.skill, item_id=q.id,
                                 independent=False, detail={"outcome": outcome,
                                                            "help_level": min(row["stuck"], MAX_LEVEL)},
                                 idem=f"guided:{row['id']}")

    # ------------------------------------------------------------------ the three actions
    def step(self, student: str, sid: str, working: str) -> dict:
        """Check the working so far with code and say what can be proved."""
        row = self._row(student, sid)
        if row["status"] != "open":
            return self.view(student, sid)
        q = self._question(row["cartridge"], row["item_id"])
        working = (working or "").strip()[:6000]
        if not working:
            raise ValueError("write at least one step")
        turns = json.loads(row["turns"])
        turns.append({"who": "student", "kind": "working", "text": working})
        r = self.checker(row["cartridge"], q.id, working)
        lines = [ln for ln in working.splitlines() if ln.strip()]
        fw = getattr(r, "first_wrong_step", None) if r is not None else None
        status = row["status"]
        if r is None:
            msg, kind = "Prepzy could not check this right now. Try again in a moment.", "error"
        elif fw is not None and getattr(fw, "basis", None) in ("proof", "known_trap"):
            from prepzy_check import misconceptions
            m = misconceptions.get(r.misconception) if r.misconception else None
            name = f" This looks like: {m.name.lower()}." if m else ""
            msg = (f"Line {fw.line_number} does not follow from what comes before it: "
                   f"“{lines[fw.line_number - 1] if 0 < fw.line_number <= len(lines) else fw.text}”.{name} "
                   "Fix that line and check again, or ask for a hint.")
            kind = "wrong"
        elif r.verdict == "correct":
            msg, kind, status = "That is right, and every step checks out. Compare it with the worked solution below.", \
                "solved", "solved"
        elif r.verdict == "incorrect":
            msg = ("Your answer is not right, but Prepzy cannot prove which line went wrong. Take another look at "
                   "each step, or ask for a hint.")
            kind = "look_again"
        else:
            unchecked = [i + 1 for i, ln in enumerate(getattr(r, "lines", []) or [])
                         if getattr(ln, "status", None) == "unchecked"]
            if unchecked and self.steps_checkable(q):
                msg = (f"Prepzy cannot check line {unchecked[0]} as written. Try writing it as an equation with "
                       "the numbers from the question.")
                kind = "look_again"
            else:
                msg = "Every line so far checks out. What comes next?" if self.steps_checkable(q) else \
                    "Keep going; Prepzy will check your final answer."
                kind = "progress"
        turns.append({"who": "prepzy", "kind": kind, "text": msg})
        self._save(row, turns, working=working, status=status)
        if status == "solved":
            self._close({**row, "status": status}, q, "solved")
        return self.view(student, sid)

    def hint(self, student: str, sid: str) -> dict:
        """One more level of help: key idea, method, next step, next step, full solution."""
        row = self._row(student, sid)
        if row["status"] != "open":
            return self.view(student, sid)
        q = self._question(row["cartridge"], row["item_id"])
        stuck = row["stuck"] + 1
        level = min(stuck, MAX_LEVEL)
        steps = solution_steps(q)
        revealed, status = row["revealed"], row["status"]
        turns = json.loads(row["turns"])
        turns.append({"who": "student", "kind": "stuck", "text": "I'm stuck"})
        if level == 1:
            text = self.key_idea(q.skill) or "Write down what the question gives you and what it asks you to find."
            text = "Key idea: " + text
        elif level == 2:
            text = "Method: " + (q.faster_method or (steps[0] if steps else "set up an equation from the question."))
        elif level < MAX_LEVEL and revealed < len(steps):
            text = f"Next step: {steps[revealed]}"
            revealed += 1
        else:
            return self.reveal(student, sid, stuck=stuck)
        turns.append({"who": "prepzy", "kind": f"hint{level}", "text": text})
        self._save(row, turns, stuck=stuck, revealed=revealed, status=status)
        return self.view(student, sid)

    def reveal(self, student: str, sid: str, stuck: int | None = None) -> dict:
        """The full worked solution; the session ends without counting as solved by the student."""
        row = self._row(student, sid)
        if row["status"] != "open":
            return self.view(student, sid)
        q = self._question(row["cartridge"], row["item_id"])
        turns = json.loads(row["turns"])
        turns.append({"who": "prepzy", "kind": "solution", "text": "Here is the full worked solution."})
        stuck = MAX_LEVEL if stuck is None else max(stuck, MAX_LEVEL)
        self._save(row, turns, stuck=stuck, status="revealed")
        self._close({**row, "stuck": stuck}, q, "revealed")
        return self.view(student, sid)
