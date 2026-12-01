"""On-screen practice: the way SAT, ACT, GRE and GMAT are actually taken.

The student picks a choice or types a number; grading is pure code (no model call, a few
microseconds). A wrong choice is not just "wrong": every distractor in our bank is a trap from
the mistake library, so the chosen letter (or typed value) identifies the misconception at once,
the same diagnosis the handwriting checker reaches, without any working.

Session modes
  adaptive   items chosen by IRT (ability.py) at ~70% expected success, weakest skills first
  section    the real exam's length and timer, blueprint mix of areas (SAT module 22 q in 35 min)
  mistakes   verified twins of the student's recent wrong answers (twins.py)
  skill      adaptive within one skill
  diagnostic Round 5 A1: the one continuous adaptive baseline (DIAGNOSTIC_LENGTH questions). Each pick takes a skill
             the set has covered least, then the existing adaptive pick inside that skill, so no new mastery model
             and no new grading: answers go through `answer` and the learning ledger unchanged.
"""

from __future__ import annotations

import json
import random
import re
import secrets
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

from prepzy_check import ability, diagnosis, misconceptions, plain_explanations
from prepzy_check.answers import same_value, to_value
from prepzy_check.cartridge import Cartridge, Question
from prepzy_check.db import Store
from prepzy_check.impact import BLUEPRINTS
from prepzy_check.twins import resolve as resolve_twin, twin_for

# (questions, seconds) of one real section, for test pace; see content/exam_specs.json
SECTION = {"sat_math": (22, 35 * 60), "act_math": (45, 50 * 60), "gre_quant": (12, 21 * 60),
           "gmat_quant": (21, 45 * 60), "gmat_di": (20, 45 * 60),
           "sat_rw": (27, 32 * 60), "gre_verbal": (12, 18 * 60), "gmat_verbal": (23, 45 * 60),
           "act_english": (50, 35 * 60), "lsat": (25, 35 * 60)}
PACE = {k: t / n for k, (n, t) in SECTION.items()}
DIAGNOSTIC_LENGTH = 12      # one continuous adaptive baseline of 12 questions (about a minute each: a design target)
DIAGNOSTIC_MIN_STOP = 5     # the student may stop after this many answers and see what was found
SINGLE = {"multiple_choice", "multiple_choice_one", "quantitative_comparison", "data_sufficiency"}
QC_CHOICES = {"A": "Quantity A is greater.", "B": "Quantity B is greater.",
              "C": "The two quantities are equal.",
              "D": "The relationship cannot be determined from the information given."}


# ---------------------------------------------------------------------- grading

MAX_ANSWER_SECONDS = 30 * 60      # brief C4: a longer gap is a closed tab or a sleeping device, not thinking time


def clean_seconds(seconds) -> float | None:
    """The client measures time per answer; the server keeps only plausible values (C4). Negative becomes 0, a
    non-number is unknown (None), and anything above MAX_ANSWER_SECONDS is unknown too, so pace analytics and the
    pace note never use it."""
    try:
        v = float(seconds)
    except (TypeError, ValueError):
        return None
    if v != v or v in (float("inf"), float("-inf")):
        return None
    if v < 0:
        return 0.0
    return None if v > MAX_ANSWER_SECONDS else round(v, 1)


@dataclass
class Grade:
    correct: bool
    correct_answer: str
    response: str
    misconception: str | None = None
    why: str | None = None
    corrected_step: str | None = None
    solution: list[str] = field(default_factory=list)
    faster_method: str | None = None
    drill: list[str] = field(default_factory=list)
    # how a misconception was named: None (a declared trap, or none named) or "verified_rule" (the diagnosis
    # overlay: a code-verified wrong rule for this item, contract B); either way one match is only "suspected"
    diagnosed_by: str | None = None


def _letters(response: str | list[str]) -> set[str]:
    if isinstance(response, list):
        return {str(r).strip().upper() for r in response if str(r).strip()}
    return {x for x in re.split(r"[\s,;]+", response.strip().upper()) if x}


def spr_equivalent(response: str, key) -> bool:
    """SAT student-produced response: the exact value, or a decimal that fills the grid
    (5 characters, 6 with a minus sign) by rounding or truncating."""
    value = to_value(response)
    if value is None:
        return False
    if same_value(value, key):
        return True
    text = response.strip()
    if not re.fullmatch(r"-?\d*\.\d+", text):
        return False
    room = (6 if text.startswith("-") else 5) - len(text.split(".")[0]) - 1
    if len(text.split(".")[1]) < room:
        return False                     # too few digits: 0.66 for 2/3 is not accepted
    k = float(key)
    scale = 10 ** room
    rounded = round(k * scale) / scale
    truncated = int(k * scale) / scale
    return abs(float(value) - rounded) < 1e-12 or abs(float(value) - truncated) < 1e-12


_TYPED_TRAP_FORMATS = {"word_completion", "word_order", "text_entry", "text_completion", "matching",
                       "multi_blank_choice", "passage_select"}


def _typed_key(fmt: str, response: str | list[str] | dict) -> str:
    """Canonical string of a typed response, so a wrong answer can be matched to a named trap."""
    norm = lambda x: " ".join(str(x).strip().casefold().split())      # noqa: E731
    if fmt in {"word_completion", "text_completion"}:
        parts = response if isinstance(response, list) else re.split(r"[|;\n]", str(response))
        return "|".join(norm(x) for x in parts)
    if fmt == "word_order":
        parts = response if isinstance(response, list) else str(response).split(",")
        return ",".join(str(x).strip() for x in parts if str(x).strip())
    if fmt in {"matching", "multi_blank_choice"}:
        if isinstance(response, dict):
            pairs = {str(k): str(v).upper() for k, v in response.items()}
        else:
            values = response if isinstance(response, list) else str(response).split(",")
            pairs = {}
            for entry in values:
                bits = str(entry).split(":", 1)
                if len(bits) == 2 and bits[0].strip() and bits[1].strip():
                    pairs[bits[0].strip()] = bits[1].strip().upper()
        return ",".join(f"{k}:{v}" for k, v in sorted(pairs.items()))
    return norm(response if isinstance(response, str) else ",".join(response))


def grade(question: Question, response: str | list[str]) -> Grade:
    fmt = question.answer_format
    shown = response if isinstance(response, str) else ",".join(response)
    base = dict(correct_answer=question.display_answer(), response=shown,
                solution=plain_explanations.solution(question), faster_method=question.faster_method)
    trap_index: int | None = None
    if fmt == "word_completion":
        expected = [str(x).strip().casefold() for x in question.answer.get("parts", [])]
        received = ([x.strip().casefold() for x in response] if isinstance(response, list)
                    else [x.strip().casefold() for x in re.split(r"[|;,\n]", response)])
        correct = bool(expected) and received == expected
    elif fmt == "word_order":
        expected_order = [str(x) for x in question.answer.get("order", [])]
        received_order = ([str(x).strip() for x in response] if isinstance(response, list)
                          else [x.strip() for x in response.split(",") if x.strip()])
        correct = bool(expected_order) and received_order == expected_order
    elif fmt in SINGLE or fmt == "multiple_choice_multi":
        chosen = _letters(response)
        correct = chosen == question.correct_choices and bool(chosen)
        if not correct:
            for i, t in enumerate(question.traps):
                # a select-two/select-all response is diagnosed by the first trap letter it contains
                if str(t.answer).upper() in chosen and (len(chosen) == 1 or fmt == "multiple_choice_multi"):
                    trap_index = i
                    break
    elif fmt == "text_entry":
        received = " ".join(str(shown).strip().casefold().split())
        accepted = [question.answer.get("text", ""), *question.answer.get("aliases", [])]
        correct = bool(received) and received in {" ".join(str(x).strip().casefold().split()) for x in accepted}
    elif fmt == "text_completion":
        expected = [" ".join(str(x).strip().casefold().split()) for x in question.answer.get("parts", [])]
        received = ([" ".join(str(x).strip().casefold().split()) for x in response]
                    if isinstance(response, list) else
                    [" ".join(x.strip().casefold().split()) for x in re.split(r"[|;\n]", str(response))])
        aliases = question.answer.get("aliases", [[] for _ in expected])
        correct = bool(expected) and len(expected) == len(received) and all(
            got in {want, *[" ".join(str(a).strip().casefold().split()) for a in aliases[i]]}
            for i, (want, got) in enumerate(zip(expected, received, strict=True)))
    elif fmt == "matching":
        if isinstance(response, dict):
            received_pairs = {str(k): str(v).upper() for k, v in response.items()}
        else:
            values = response if isinstance(response, list) else str(response).split(",")
            received_pairs = {}
            for entry in values:
                bits = str(entry).split(":", 1)
                if len(bits) == 2 and bits[0].strip() and bits[1].strip():
                    received_pairs[bits[0].strip()] = bits[1].strip().upper()
        expected_pairs = {str(k): str(v).upper() for k, v in question.answer.get("pairs", {}).items()}
        correct = bool(expected_pairs) and received_pairs == expected_pairs
    elif fmt == "multi_blank_choice":
        if isinstance(response, dict):
            received_blanks = {str(k): str(v).upper() for k, v in response.items()}
        else:
            values = response if isinstance(response, list) else str(response).split(",")
            received_blanks = {}
            for entry in values:
                bits = str(entry).split(":", 1)
                if len(bits) == 2 and bits[0].strip() and bits[1].strip():
                    received_blanks[bits[0].strip()] = bits[1].strip().upper()
        expected_blanks = {str(k): str(v).upper() for k, v in question.answer.get("blanks", {}).items()}
        correct = bool(expected_blanks) and received_blanks == expected_blanks
    elif fmt == "passage_select":
        selected = str(shown).strip()
        correct = bool(selected) and selected == str(question.answer.get("span_id", ""))
    else:
        key = to_value(question.correct_value or "")
        value = to_value(shown)
        if key is None:
            raise ValueError(f"{question.id}: no numeric key")
        if fmt == "student_produced_response":
            correct = spr_equivalent(shown, key)
        else:
            correct = value is not None and same_value(value, key, question.tolerance)
        if not correct and value is not None:
            for i, t in enumerate(question.traps):
                tv = to_value(str(t.answer))
                if tv is not None and same_value(value, tv, question.tolerance):
                    trap_index = i
                    break
    if not correct and trap_index is None and fmt in _TYPED_TRAP_FORMATS:
        got = _typed_key(fmt, response)
        for i, t in enumerate(question.traps):
            if got and got == _typed_key(fmt, str(t.answer)):
                trap_index = i
                break
    g = Grade(correct=correct, **base)
    if trap_index is not None:
        t = question.traps[trap_index]
        g.misconception, g.corrected_step = t.misconception, t.corrected_step
        g.why = plain_explanations.trap_why(question, t.answer, t.why)      # display text only (D37)
        m = misconceptions.get(t.misconception)
        g.drill = list(m.drill) if m else []
    if not correct and g.misconception is None:
        # no trap named it (no trap matched, or the matched trap names nothing): a verified rule may
        named = diagnosis.lookup(question.id, response)
        if named:
            m = misconceptions.get(named)
            g.misconception, g.diagnosed_by = named, "verified_rule"
            g.drill = list(m.drill) if m else []
    return g


def _listening_stimulus(stim: dict) -> dict:
    """With a hosted recording (`audio_url`) the transcript is not sent before review; the browser
    voices need the script, so without a URL the script travels with the item (the player hides it)."""
    if stim.get("type") == "ielts_listening" and stim.get("audio_url"):
        out = {k: v for k, v in stim.items() if k != "turns"}
        out["speakers"] = sorted({t["speaker"] for t in stim.get("turns", [])})
        return out
    return stim


def public(question: Question) -> dict:
    """What the student sees before answering: never the key, traps or solution."""
    choices = question.choices or (QC_CHOICES if question.answer_format ==
                                   "quantitative_comparison" else {})
    out = {"id": question.id, "question": question.question, "choices": choices,
           "answer_format": question.answer_format, "skill": question.skill, "task_type": question.task_type,
           "content_area": question.content_area, "difficulty": question.difficulty,
           "task_type": question.task_type,
           "multi": question.answer_format == "multiple_choice_multi"}
    if question.stimulus is not None:
        out["stimulus"] = _listening_stimulus(question.stimulus)
    if question.answer_format == "word_completion":
        out["response_count"] = len(question.answer.get("parts", []))
        out["response_hint"] = "Enter one missing letter group for each numbered gap, in order."
    elif question.answer_format == "word_order":
        out["response_hint"] = "Enter the tile IDs in sentence order."
        out["tile_ids"] = list(question.choices)
    elif question.answer_format == "text_entry":
        out["response_hint"] = "Enter the answer exactly as supported by the passage."
    elif question.answer_format == "text_completion":
        out["response_count"] = len(question.answer.get("parts", []))
        out["response_hint"] = "Complete each gap in order."
    elif question.answer_format == "matching":
        out["response_hint"] = "Match every numbered prompt to one option."
    elif question.answer_format == "multi_blank_choice":
        out["response_hint"] = "Choose one option for each blank."
    elif question.answer_format == "passage_select":
        out["response_hint"] = "Select the sentence or span that answers the question."
    return out


# ---------------------------------------------------------------------- engine

Observer = Callable[[str, bool, str | None, str], None]   # (skill, correct, misconception, qid)


class Practice:
    def __init__(self, store: Store, cartridges: dict[str, Cartridge]) -> None:
        self.db = store
        self.carts = cartridges

    # ---- estimates
    def _theta(self, student: str, scope: str) -> ability.Estimate:
        row = self.db.one("SELECT theta, n FROM ability WHERE student=? AND scope=?",
                          (student, scope))
        return ability.Estimate(row["theta"], row["n"]) if row else ability.Estimate(0.0, 0)

    def _item_b(self, cartridge: Cartridge) -> dict[str, tuple[float, int]]:
        rows = self.db.all("SELECT item_id, b, n FROM item_stats WHERE cartridge=?",
                           (cartridge.id,))
        return {r["item_id"]: (r["b"], r["n"]) for r in rows}

    @staticmethod
    def _c(q: Question) -> float:
        n = len(q.choices) or (4 if q.answer_format == "quantitative_comparison" else 0)
        if q.answer_format in {"multiple_choice_multi", "word_completion", "word_order", "matching",
                               "text_entry", "text_completion", "multi_blank_choice", "passage_select"}:
            return 0.0
        return ability.guess_floor(n)

    def _pulled(self, cartridge_id: str) -> set[str]:
        """Items taken out of circulation by a question report (reports.py)."""
        from prepzy_check.reports import pulled_set
        return pulled_set(self.db, cartridge_id)

    def _question(self, cartridge: Cartridge, item_id: str, *, serving: bool = False) -> Question:
        """The item with this id (bank item or regenerated twin). `serving=True` is for handing it
        out as a NEW item and fails closed (KeyError) when it is pulled or is a twin of a template
        with a pulled output; answering, grading or explaining an item already served passes the
        default and is never blocked."""
        if serving:
            from prepzy_check.reports import withheld
            if withheld(self._pulled(cartridge.id), item_id):
                raise KeyError(item_id)
        q = cartridge.questions.get(item_id) or resolve_twin(cartridge, item_id)
        if q is None:
            raise KeyError(item_id)
        return q

    # ---- sessions
    def start(self, student: str, cartridge_id: str, mode: str = "adaptive",
              length: int | None = None, skill: str | None = None,
              rng: random.Random | None = None, *, item_id: str | None = None,
              misconception: str | None = None) -> dict:
        cart = self.carts.get(cartridge_id)
        if cart is None:
            raise KeyError("unknown cartridge")
        if mode not in ("adaptive", "section", "mistakes", "skill", "targeted", "diagnostic"):
            raise ValueError("mode must be adaptive, section, mistakes, skill, targeted or diagnostic")
        if mode == "diagnostic":
            # one per exam section and account: an unfinished one resumes, a finished one is not repeated
            for row in self.db.all("SELECT id, finished FROM sessions WHERE student=? AND cartridge=? AND "
                                   "mode='diagnostic' ORDER BY started DESC", (student, cartridge_id)):
                st = self.state(student, row["id"])
                if not st["finished"]:
                    return st
            if self.db.one("SELECT 1 FROM sessions WHERE student=? AND cartridge=? AND mode='diagnostic'",
                           (student, cartridge_id)):
                raise ValueError("you have already done the diagnostic for this exam")
            length = DIAGNOSTIC_LENGTH
        if mode == "skill" and skill not in cart.skills:
            raise ValueError("unknown skill for this exam")
        if mode == "targeted":
            if not item_id:
                raise ValueError("a fresh twin question is required")
            q = resolve_twin(cart, item_id)
            try:
                self._question(cart, item_id, serving=True)     # pulled, or its template has a pulled output
            except KeyError:
                q = None
            if q is None:
                raise ValueError("targeted practice accepts only a generated twin question")
            if misconception and not any(t.misconception == misconception for t in q.traps):
                raise ValueError("the selected twin does not test this misconception")
            if not misconception and not q.traps:
                raise ValueError("the selected twin has no verified misconception mapping")
        rng = rng or random.Random()
        time_limit = None
        items: list[str] = []
        if mode == "section":
            length, time_limit = SECTION.get(cartridge_id, (20, 20 * 90))
            items = self._section_items(cart, student, length, rng)
        elif mode == "mistakes":
            items = self._mistake_twins(cart, student, length or 10)
            if not items:
                raise ValueError("no mistakes to review yet: practise first")
            length = len(items)
        elif mode == "targeted":
            items = [item_id]
            length = 1
        length = max(1, min(int(length or 10), 60))
        sid = secrets.token_urlsafe(12)
        with self.db.tx() as c:
            c.execute("INSERT INTO sessions(id, student, cartridge, mode, length, time_limit, "
                      "skill, items) VALUES (?,?,?,?,?,?,?,?)",
                      (sid, student, cartridge_id, mode, length, time_limit, skill,
                       json.dumps(items)))
            if mode == "targeted":
                c.execute("INSERT INTO targeted_mistake_sessions(session, student, cartridge, "
                          "misconception, twin_id) VALUES (?,?,?,?,?)",
                          (sid, student, cartridge_id, misconception, item_id))
                # v0.22.1 (E5): targeted practice is ordinary practice on a fresh twin. Its answers reach the
                # one misconception record (learning.py) as practice evidence; the legacy mistake_progress
                # machine is no longer written (kept, read by nothing, erased with the account).
        return self.state(student, sid)

    def _session(self, student: str, sid: str):
        row = self.db.one("SELECT * FROM sessions WHERE id=? AND student=?", (sid, student))
        if row is None:
            raise KeyError("unknown session")
        return row

    def _answered(self, sid: str) -> list[str]:
        return [r["item_id"] for r in self.db.all(
            "SELECT item_id FROM attempts WHERE session=? ORDER BY id", (sid,))]

    def _time_left(self, row) -> float | None:
        if not row["time_limit"]:
            return None
        started = datetime.fromisoformat(row["started"]).replace(tzinfo=timezone.utc)
        used = (datetime.now(timezone.utc) - started).total_seconds()
        return max(0.0, row["time_limit"] - used)

    def state(self, student: str, sid: str) -> dict:
        row = self._session(student, sid)
        done = self._answered(sid)
        left = self._time_left(row)
        finished = bool(row["finished"]) or len(done) >= row["length"] or left == 0.0
        return {"session_id": sid, "cartridge": row["cartridge"], "mode": row["mode"],
                "length": row["length"], "answered": len(done), "time_limit": row["time_limit"],
                "time_left": None if left is None else round(left), "finished": finished,
                "current": row["current"]}

    def next(self, student: str, sid: str, rng: random.Random | None = None) -> dict | None:
        st = self.state(student, sid)
        if st["finished"]:
            return None
        row = self._session(student, sid)
        cart = self.carts[row["cartridge"]]
        if row["current"] and row["current"] not in self._answered(sid):
            q = self._question(cart, row["current"])         # same item until answered
        else:
            planned = json.loads(row["items"])
            if planned:
                q = self._question(cart, planned[len(self._answered(sid))])
            elif row["mode"] == "diagnostic":
                q = self._diagnostic_pick(cart, student, sid, rng or random.Random())
                if q is None:
                    return None
            else:
                q = self._adaptive_pick(cart, student, sid, row["skill"], rng or random.Random())
                if q is None:                        # every item is pulled: serve nothing (fail closed)
                    return None
            with self.db.tx() as c:
                c.execute("UPDATE sessions SET current=? WHERE id=?", (q.id, sid))
        out = public(q)
        out.update(position=st["answered"] + 1, total=st["length"], time_left=st["time_left"])
        return out

    def _recent(self, student: str, days: int = 21) -> set[str]:
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        return {r["item_id"] for r in self.db.all(
            "SELECT item_id FROM attempts WHERE student=? AND at>=?", (student, since))}

    def _diagnostic_pick(self, cart: Cartridge, student: str, sid: str, rng: random.Random) -> Question | None:
        """Coverage first: a skill this set has asked about least (ties at random), then the ordinary adaptive pick
        within that skill. Skills with nothing left to serve are skipped; nothing pulled is ever served."""
        seen = self._recent(student) | set(self._answered(sid))
        pulled = self._pulled(cart.id)
        open_skills = sorted({q.skill for q in cart.questions.values() if q.id not in seen and q.id not in pulled})
        if not open_skills:
            return self._adaptive_pick(cart, student, sid, None, rng)
        asked: dict[str, int] = {}
        for r in self.db.all("SELECT skill FROM attempts WHERE session=?", (sid,)):
            asked[r["skill"]] = asked.get(r["skill"], 0) + 1
        fewest = min(asked.get(s_, 0) for s_ in open_skills)
        skill = rng.choice([s_ for s_ in open_skills if asked.get(s_, 0) == fewest])
        return self._adaptive_pick(cart, student, sid, skill, rng)

    def _adaptive_pick(self, cart: Cartridge, student: str, sid: str, skill: str | None,
                       rng: random.Random) -> Question | None:
        seen = self._recent(student) | set(self._answered(sid))
        stats = self._item_b(cart)
        pulled = self._pulled(cart.id)
        pool = [q for q in cart.questions.values() if q.id not in seen and q.id not in pulled]
        if skill:
            pool = [q for q in pool if q.skill == skill] or pool
        else:
            # weakest skills first: sample a skill weighted by expected miss rate on a medium item
            skills = sorted({q.skill for q in pool})
            weights = [1.05 - ability.p_correct(self._theta(student, f"skill:{s}").value, 0.0)
                       for s in skills]
            chosen = rng.choices(skills, weights=weights)[0]
            pool = [q for q in pool if q.skill == chosen]
        if not pool:
            pool = [q for q in cart.questions.values() if q.id not in pulled]
            if not pool:
                return None                          # never fall back to a pulled item
        theta = self._theta(student, f"skill:{pool[0].skill}" if skill or pool else
                            f"exam:{cart.id}").value
        cands = [(q.id, stats.get(q.id, (ability.PRIOR_B.get(q.difficulty or "medium", 0.0),))[0],
                  self._c(q)) for q in pool]
        return cart.questions[ability.choose(theta, cands, rng=rng)]

    def _section_items(self, cart: Cartridge, student: str, length: int,
                       rng: random.Random) -> list[str]:
        _, shares, _ = BLUEPRINTS.get(cart.id, (0, {}, ""))
        areas = list(cart.content_areas)
        shares = shares or {a: 1 / len(areas) for a in areas}
        seen = self._recent(student) | self._pulled(cart.id)
        picks: list[str] = []
        for area in areas:
            want = max(1, round(length * shares.get(area, 0)))
            pool = [q for q in cart.questions.values()
                    if q.content_area == area and q.id not in seen]
            # a real section rises in difficulty: easy, medium, hard in order within each area
            pool.sort(key=lambda q: ({"easy": 0, "medium": 1, "hard": 2}
                                     .get(q.difficulty or "medium", 1), rng.random()))
            step = max(1, len(pool) // max(1, want))
            picks += [q.id for q in pool[::step][:want]]
        rng.shuffle(picks)
        return picks[:length]

    def _mistake_twins(self, cart: Cartridge, student: str, limit: int) -> list[str]:
        rows = self.db.all("SELECT item_id, misconception FROM attempts WHERE student=? AND "
                           "cartridge=? AND correct=0 ORDER BY id DESC LIMIT 60",
                           (student, cart.id))
        out: list[str] = []
        pulled = self._pulled(cart.id)
        for r in rows:
            try:
                q = self._question(cart, r["item_id"])
            except KeyError:
                continue
            t = twin_for(cart, q, misconception=r["misconception"], attempt=len(out), pulled=pulled)
            if t is not None and t.id not in out:
                out.append(t.id)
            if len(out) >= limit:
                break
        return out

    def replay(self, student: str, sid: str, item_id: str, response: str | list[str]) -> dict | None:
        """Brief B6: the same answer to an already-answered item (a double click, a retried request) gets the first
        result back, marked replayed, and records nothing. A different answer raises "already answered" (409)."""
        row = self._session(student, sid)
        prior = self.db.one("SELECT * FROM attempts WHERE session=? AND item_id=? ORDER BY id LIMIT 1", (sid, item_id))
        if prior is None:
            return None
        cart = self.carts[row["cartridge"]]
        q = self._question(cart, item_id)
        g = grade(q, response)
        if g.response != prior["response"]:
            raise ValueError("already answered")
        out = asdict(g)
        out.update(attempt_id=int(prior["id"]), replayed=True, progress=self.state(student, sid))
        if g.misconception:
            t = twin_for(cart, q, misconception=g.misconception, pulled=self._pulled(cart.id))
            out["twin_id"] = t.id if t else None
        return out

    def active(self, student: str, limit: int = 10) -> list[dict]:
        """Brief C1: the student's unfinished practice sets, newest first, with progress (server-authoritative)."""
        rows = self.db.all("SELECT id FROM sessions WHERE student=? AND finished IS NULL ORDER BY started DESC LIMIT ?",
                           (student, limit * 3))
        out = []
        for r in rows:
            st = self.state(student, r["id"])
            if not st["finished"] and st["current"]:
                out.append({k: st[k] for k in ("session_id", "cartridge", "mode", "length", "answered", "time_left",
                                               "current")})
            if len(out) >= limit:
                break
        return out

    def answer(self, student: str, sid: str, item_id: str, response: str | list[str],
               seconds: float | None = None, observer: Observer | None = None) -> dict:
        seconds = clean_seconds(seconds)
        row = self._session(student, sid)
        if row["current"] != item_id:
            raise ValueError("answer the current question first")
        if item_id in self._answered(sid):
            raise ValueError("already answered")
        cart = self.carts[row["cartridge"]]
        q = self._question(cart, item_id)
        g = grade(q, response)
        attempt_id = self.record(student, cart, q, g, seconds, sid, observer)
        out = asdict(g)
        out["attempt_id"] = attempt_id
        if g.misconception:
            t = twin_for(cart, q, misconception=g.misconception, pulled=self._pulled(cart.id))
            out["twin_id"] = t.id if t else None
        pace = PACE.get(cart.id)
        if seconds is not None and pace and g.correct and seconds > 1.6 * pace:
            out["pace_note"] = (f"Right, in {seconds:.0f}s. Test pace is about {pace:.0f}s."
                                + (f" Faster: {q.faster_method}" if q.faster_method else ""))
        out["progress"] = self.state(student, sid)
        return out

    def record(self, student: str, cart: Cartridge, q: Question, g: Grade,
               seconds: float | None, sid: str | None, observer: Observer | None = None) -> int:
        """Store one graded attempt and move ability and item difficulty (shared by practice
        sessions, mock exams and custom tests)."""
        c = self._c(q)
        stats = self._item_b(cart).get(q.id)
        item = ability.Estimate(*(stats if stats else
                                  (ability.PRIOR_B.get(q.difficulty or "medium", 0.0), 0)))
        # the item's difficulty moves against the skill-level ability (the sharper estimate)
        skill_theta, new_item = ability.update(self._theta(student, f"skill:{q.skill}"), item,
                                               g.correct, c)
        exam_theta, _ = ability.update(self._theta(student, f"exam:{cart.id}"), item,
                                       g.correct, c)
        with self.db.tx() as conn:
            for scope, est in ((f"skill:{q.skill}", skill_theta), (f"exam:{cart.id}", exam_theta)):
                conn.execute("INSERT INTO ability(student, scope, theta, n) VALUES (?,?,?,?) "
                             "ON CONFLICT(student, scope) DO UPDATE SET theta=excluded.theta, "
                             "n=excluded.n", (student, scope, est.value, est.n))
            conn.execute("INSERT INTO item_stats(item_id, cartridge, b, n, correct) "
                         "VALUES (?,?,?,?,?) ON CONFLICT(item_id) DO UPDATE SET b=excluded.b, "
                         "n=excluded.n, correct=item_stats.correct+excluded.correct",
                         (q.id, cart.id, new_item.value, new_item.n, int(g.correct)))
            cur = conn.execute("INSERT INTO attempts(student, session, cartridge, item_id, skill, "
                               "correct, response, misconception, seconds) VALUES (?,?,?,?,?,?,?,?,?)",
                               (student, sid, cart.id, q.id, q.skill, int(g.correct), g.response,
                                g.misconception, seconds))
            attempt_id = int(cur.lastrowid)
        if observer is not None:
            observer(q.skill, g.correct, g.misconception, q.id)
        return attempt_id

    def summary(self, student: str, sid: str) -> dict:
        row = self._session(student, sid)
        rows = self.db.all("SELECT * FROM attempts WHERE session=? ORDER BY id", (sid,))
        cart = self.carts[row["cartridge"]]
        n = len(rows)
        right = sum(r["correct"] for r in rows)
        times = [r["seconds"] for r in rows if r["seconds"] is not None]
        by_skill: dict[str, list[int]] = {}
        for r in rows:
            by_skill.setdefault(r["skill"], []).append(r["correct"])
        mistakes = []
        for r in rows:
            if r["correct"]:
                continue
            m = misconceptions.get(r["misconception"])
            mistakes.append({"item_id": r["item_id"], "misconception": r["misconception"],
                             "name": m.name if m else None})
        if not row["finished"]:
            with self.db.tx() as conn:
                conn.execute("UPDATE sessions SET finished=datetime('now') WHERE id=?", (sid,))
        theta = self._theta(student, f"exam:{cart.id}")
        return {"session_id": sid, "mode": row["mode"], "answered": n, "correct": right,
                "accuracy": round(right / n, 3) if n else None,
                "avg_seconds": round(sum(times) / len(times), 1) if times else None,
                "pace_seconds": round(PACE.get(cart.id, 0)) or None,
                "skills": {s: {"answered": len(v), "correct": sum(v)} for s, v in by_skill.items()},
                "mistakes": mistakes,
                "ability": {"theta": round(theta.value, 2), "evidence": theta.n}}
