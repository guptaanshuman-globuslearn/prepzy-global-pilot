"""Full mock exams and custom tests that behave like the real computer-based tests.

Formats follow content/exam_specs.json (official sources, checked 2026-11-09; see
docs/35_EXAM_FORMATS_V014.md). tests/test_exam_specs.py keeps FORMATS, CHOICES and SCALES in
step with that file.
  SAT Math    two modules, 22 questions in 35 minutes each (20 scored + 2 unscored pretest);
              module 2 is routed easier or harder from module 1; free navigation, mark for
              review, built-in graphing calculator, reference sheet; four answer options
  SAT R&W     two modules, 27 questions in 32 minutes each (25 + 2 pretest), module-adaptive
  ACT Math    enhanced ACT: one section, 45 questions (41 scored) in 50 minutes, linear, four
              options, calculator allowed
  GRE Quant   12 questions in 21 minutes, then 15 in 26; section 2 routed from section 1;
              free navigation, mark and review, basic on-screen calculator
  GRE Verbal  12 questions in 18 minutes, then 15 in 23; section-adaptive
  GMAT        Quant 21 / Verbal 23 / Data Insights 20 questions, 45 minutes each, adaptive
              question by question, answered in order with bookmarks, then review where up to
              3 answers may be changed; calculator in Data Insights only
  LSAT        Logical Reasoning sections of about 25 questions (5 options) in 35 minutes;
              linear, free navigation within a section

Answers are revealed only when the whole mock is finished, as on test day. The score is a
practice estimate from item response theory with its error band, never an official score.
Embedded unscored (pretest/field-test) questions are not simulated: every mock item counts.

Custom tests use the same player: the student chooses skills, length, difficulty, timing and
whether to include their own mistakes.

v0.15 adds full-length practice simulations (FULL_EXAMS) whose sections draw on different
cartridges (a full SAT is two Reading and Writing modules from sat_rw, a 10-minute break, then
two Math modules from sat_math), question sets that are always served together (a reading
passage, a Multi-Source Reasoning set, a data-interpretation set), and a server-side pause
between sections: the next section's clock starts only when the student presses Start, so
reloading the break screen can no longer start it.
"""

from __future__ import annotations

import json
import math
import random
import re
import secrets
import time
import threading
from collections import Counter
from functools import wraps
from dataclasses import asdict
from datetime import datetime, timezone

from prepzy_check import ability, misconceptions, plain_explanations
from prepzy_check.cartridge import Cartridge, Question
from prepzy_check.db import Store
from prepzy_check.impact import BLUEPRINTS
from prepzy_check.practice import PACE, Observer, Practice, grade, public
from prepzy_check.reports import WITHDRAWN_NOTE, withheld
from prepzy_check.scoring import half_up, snap_gmat_total
from prepzy_check.toefl_ms import FORM as TOEFL_FORM, LISTENING_RANGES, READING_RANGES, audio_payload
from prepzy_check.twins import resolve as resolve_twin, twin_for

# (name, questions, seconds, navigation, routed, review_edits, tools)
FORMATS: dict[str, list[tuple]] = {
    "sat_math": [("Module 1", 22, 35 * 60, "free", False, None, ["calculator", "reference"]),
                 ("Module 2", 22, 35 * 60, "free", True, None, ["calculator", "reference"])],
    "act_math": [("Mathematics", 45, 50 * 60, "free", False, None, ["calculator"])],
    "gre_quant": [("Section 1", 12, 21 * 60, "free", False, None, ["calculator"]),
                  ("Section 2", 15, 26 * 60, "free", True, None, ["calculator"])],
    "gmat_quant": [("Quantitative Reasoning", 21, 45 * 60, "sequential", False, 3, [])],
    "gmat_di": [("Data Insights", 20, 45 * 60, "sequential", False, 3, ["calculator"])],
    # Verbal-only section mocks: score is deliberately not converted to an exam scale.
    "sat_rw": [("Module 1", 27, 32 * 60, "free", False, None, []),
               ("Module 2", 27, 32 * 60, "free", True, None, [])],
    "gre_verbal": [("Section 1", 12, 18 * 60, "free", False, None, []),
                   ("Section 2", 15, 23 * 60, "free", True, None, [])],
    "gmat_verbal": [("Verbal Reasoning", 23, 45 * 60, "sequential", False, 3, [])],
    "lsat": [("Logical Reasoning 1", 25, 35 * 60, "free", False, None, []),
             ("Logical Reasoning 2", 25, 35 * 60, "free", False, None, [])],
}
# Release checklist B7: where Prepzy's on-screen calculator differs from the real exam's, say so wherever it is
# offered. Our calculator is basic; the digital SAT has a built-in Desmos graphing calculator. web/app.html keeps the
# same wording in CALC_NOTE (tests/test_b7_b8_mock_tools.py checks both).
EXTRA_TIME = (1.25, 1.5, 2.0)                  # UX audit A9: allowed extra-time factors for mocks
CALCULATOR_NOTE: dict[str, str] = {
    "sat_math": "Basic calculator and a practice graphing panel; the real test has Desmos.",
}
# Backlog 2.1: exams whose calculator sections also get the practice graphing panel in the exam player (SAT only:
# the GRE's calculator is basic and GMAT Quant has none). Desmos is not embedded; that is the owner's licence call.
GRAPHING_PANEL: frozenset[str] = frozenset({"sat_math"})
# What a mock leaves out of the real exam, shown next to the format so no student mistakes a
# partial simulation for the whole test.
COVERAGE: dict[str, str] = {
    "sat_math": "Math section only. Real modules include 2 unscored pretest questions each.",
    "sat_rw": "Reading and Writing section only; no scaled score. Real modules include 2 "
              "unscored pretest questions each.",
    "act_math": "Math only. The real section has 4 unscored field-test questions.",
    "gre_quant": "Quantitative Reasoning only; no Analytical Writing or unscored section.",
    "gre_verbal": "Verbal Reasoning only; no scaled score.",
    "gmat_quant": "Quantitative Reasoning only.",
    "gmat_verbal": "Verbal Reasoning only; no scaled score. Passages may be split across "
                   "non-adjacent questions.",
    "gmat_di": "All five Data Insights question types: Data Sufficiency, Table Analysis, Graphics "
               "Interpretation, Two-Part Analysis and Multi-Source Reasoning (sets served whole).",
    "lsat": "Two Logical Reasoning sections only; no scaled score. Reading Comprehension and the "
            "intermission are in the full LSAT simulation.",
}
# Answer options per real-exam question; a mock never serves an item with a different count.
CHOICES: dict[str, dict[str, int]] = {
    "sat_math": {"multiple_choice": 4},
    "sat_rw": {"multiple_choice_one": 4},
    "act_math": {"multiple_choice": 4},
    "gre_quant": {"quantitative_comparison": 4, "multiple_choice_one": 5},
    "gre_verbal": {"multiple_choice_one": 5},
    "gmat_quant": {"multiple_choice_one": 5},
    "gmat_verbal": {"multiple_choice_one": 5},
    "gmat_di": {"data_sufficiency": 5},
    "lsat": {"multiple_choice_one": 5},
}
SCALES = {  # (low, high, centre, per-logit, rounding) for the practice estimate
    "sat_math": (200, 800, 500, 100, 10), "act_math": (1, 36, 20, 5, 1),
    "gre_quant": (130, 170, 150, 6, 1), "gmat_quant": (60, 90, 75, 5, 1),
    "gmat_di": (60, 90, 75, 5, 1)}
# Full-length practice simulations. Each section names its cartridge and, where one cartridge
# holds two exam sections (ACT English and ACT Reading live in act_english), the content areas
# that belong to it. `stream` ties routed modules to the module that routes them; `break_after`
# is the scheduled break that follows the section on test day, in seconds.
# (name, cartridge, areas, stream, questions, seconds, navigation, routed, review_edits, tools,
#  break_after)
_ACT_ENGLISH = ["Production of Writing", "Knowledge of Language", "Conventions of Standard English"]
_ACT_READING = ["Reading: Key Ideas and Details", "Reading: Craft and Structure",
                "Reading: Integration of Knowledge and Ideas"]
FULL_EXAMS: dict[str, dict] = {
    "sat_full": {"exam": "SAT", "name": "Full SAT practice test", "spec": ["sat.rw", "sat.math"],
                 "total": "sum", "sections": [
        ("Reading and Writing: Module 1", "sat_rw", None, "rw", 27, 32 * 60, "free", False, None, [], 0),
        ("Reading and Writing: Module 2", "sat_rw", None, "rw", 27, 32 * 60, "free", True, None, [], 10 * 60),
        ("Math: Module 1", "sat_math", None, "math", 22, 35 * 60, "free", False, None, ["calculator", "reference"], 0),
        ("Math: Module 2", "sat_math", None, "math", 22, 35 * 60, "free", True, None, ["calculator", "reference"], 0)],
                 "coverage": "Practice simulation of the digital SAT: both sections, routed modules and "
                             "the 10-minute break. Real modules include 2 unscored pretest questions each; "
                             "every question here counts."},
    "act_full": {"exam": "ACT", "name": "Full ACT practice test", "spec": ["act.english", "act.math", "act.reading", "act.science"],
                 "total": "mean_core", "sections": [
        ("English", "act_english", _ACT_ENGLISH, "english", 50, 35 * 60, "free", False, None, [], 0),
        ("Mathematics", "act_math", None, "math", 45, 50 * 60, "free", False, None, ["calculator"], 10 * 60),
        ("Reading", "act_english", _ACT_READING, "reading", 36, 40 * 60, "free", False, None, [], 0),
        ("Science (optional)", "act_science", None, "science", 40, 40 * 60, "free", False, None, [], 0)],
                 "optional": ["Science (optional)"],
                 "coverage": "Practice simulation of the enhanced ACT: English, Mathematics, Reading and the "
                             "optional Science section. The composite is the mean of English, Math and Reading, "
                             "as on the real test; Writing is practised in the writing workspace. Real sections "
                             "include unscored field-test questions; every question here counts."},
    "gre_full": {"exam": "GRE", "name": "Full GRE practice test (Verbal and Quant)", "spec": ["gre.verbal", "gre.quant"],
                 "total": "sum", "sections": [
        ("Verbal Reasoning: Section 1", "gre_verbal", None, "verbal", 12, 18 * 60, "free", False, None, [], 0),
        ("Quantitative Reasoning: Section 1", "gre_quant", None, "quant", 12, 21 * 60, "free", False, None, ["calculator"], 0),
        ("Verbal Reasoning: Section 2", "gre_verbal", None, "verbal", 15, 23 * 60, "free", True, None, [], 0),
        ("Quantitative Reasoning: Section 2", "gre_quant", None, "quant", 15, 26 * 60, "free", True, None, ["calculator"], 0)],
                 "coverage": "Practice simulation of the shorter GRE's scored Verbal and Quant sections. The "
                             "Analyze an Issue task is practised in the writing workspace; section order on test "
                             "day varies."},
    "gmat_full": {"exam": "GMAT", "name": "Full GMAT practice test", "spec": ["gmat.quant", "gmat.verbal", "gmat.di"],
                  "total": "gmat", "choose_order": True, "sections": [
        ("Quantitative Reasoning", "gmat_quant", None, "quant", 21, 45 * 60, "sequential", False, 3, [], 0),
        ("Verbal Reasoning", "gmat_verbal", None, "verbal", 23, 45 * 60, "sequential", False, 3, [], 10 * 60),
        ("Data Insights", "gmat_di", None, "di", 20, 45 * 60, "sequential", False, 3, ["calculator"], 0)],
                  "coverage": "Practice simulation of the GMAT exam: three sections answered in order with "
                              "bookmarks and up to 3 answer changes each, and the optional 10-minute break. As on "
                              "test day you choose the section order, and take the break after the first or "
                              "second section (mba.com/exams/gmat-exam/about/exam-structure, checked 2026-11-09)."},
    "lsat_full": {"exam": "LSAT", "name": "Full LSAT practice test", "spec": ["lsat.lr", "lsat.rc"],
                  "total": "lsat", "sections": [
        ("Logical Reasoning 1", "lsat", ["Logical Reasoning"], "lr", 25, 35 * 60, "free", False, None, [], 0),
        ("Reading Comprehension", "lsat", ["Reading Comprehension"], "rc", 27, 35 * 60, "free", False, None, [], 10 * 60),
        ("Logical Reasoning 2", "lsat", ["Logical Reasoning"], "lr", 25, 35 * 60, "free", False, None, [], 0)],
                  "coverage": "Practice simulation of the LSAT's scored sections with the 10-minute "
                              "intermission. The unscored variable section is not simulated; Argumentative "
                              "Writing is practised in the writing workspace."},
}
# IELTS full tests are fixed forms: one authored test (all four Listening parts, or all three
# Reading passages) served whole and in order, never a random mix. `forms` names the cartridge and
# content area the test ids come from; the score is raw out of 40, because no official raw-to-band
# table could be verified from ielts.org (see docs/40_IELTS_V016.md).
IELTS_BAND_NOTE = ("Indicative band unavailable: ielts.org publishes only approximate benchmark marks and says "
                   "exact cut-offs vary between test versions, so Prepzy shows the raw score out of 40.")
FULL_EXAMS["ielts_listening_full"] = {
    "exam": "IELTS", "name": "Full IELTS Listening practice test", "spec": ["ielts.listening"],
    "total": "raw", "forms": {"cartridge": "ielts_english", "area": "Listening"}, "plays": 1,
    "sections": [("Listening", "ielts_english", ["Listening"], "listening", 40, 30 * 60, "free", False,
                  None, [], 0)],
    "coverage": "Practice simulation of IELTS Listening: four parts, 40 questions, 30 minutes, each part "
                "played once in exam mode with a short pause between parts. The voices are your browser's "
                "built-in speech voices reading original scripts, so it is practice audio, not a studio "
                "recording. Result is a raw score out of 40; no band is claimed."}
FULL_EXAMS["ielts_reading_full"] = {
    "exam": "IELTS", "name": "Full IELTS Academic Reading practice test", "spec": ["ielts.reading.academic"],
    "total": "raw", "forms": {"cartridge": "ielts_english", "area": "Reading"},
    "sections": [("Reading", "ielts_english", ["Reading"], "reading", 40, 60 * 60, "free", False,
                  None, [], 0)],
    "coverage": "Practice simulation of IELTS Academic Reading: three passages, 40 questions, 60 minutes, "
                "no extra transfer time. Result is a raw score out of 40; no band is claimed."}
# General Training Reading: same cartridge and content area, told apart by evidence.variant
# ("general_training"; the Academic rows carry no variant). Three sections of 14, 13 and 13 questions.
FULL_EXAMS["ielts_gt_reading_full"] = {
    "exam": "IELTS", "name": "Full IELTS General Training Reading practice test", "spec": ["ielts.reading.general"],
    "total": "raw", "forms": {"cartridge": "ielts_english", "area": "Reading", "variant": "general_training"},
    "sections": [("Reading", "ielts_english", ["Reading"], "reading", 40, 60 * 60, "free", False,
                  None, [], 0)],
    "coverage": "Practice simulation of IELTS General Training Reading: three sections (everyday texts, "
                "work-related texts, one longer text), 40 questions, 60 minutes, no extra transfer time. "
                "Result is a raw score out of 40; no band is claimed."}
# Practice-estimate scales for the sections of a full simulation (low, high, centre, per-logit,
# rounding). Verbal pools are not calibrated against official forms, so a full simulation shows
# its band next to the estimate and the same "not an official score" note as every mock.
FULL_SCALES = {
    "sat_rw": (200, 800, 500, 100, 10), "sat_math": (200, 800, 500, 100, 10),
    "act_english": (1, 36, 20, 5, 1), "act_math": (1, 36, 20, 5, 1),
    "act_reading": (1, 36, 20, 5, 1), "act_science": (1, 36, 20, 5, 1),
    "gre_verbal": (130, 170, 150, 6, 1), "gre_quant": (130, 170, 150, 6, 1),
    "gmat_quant": (60, 90, 75, 5, 1), "gmat_verbal": (60, 90, 75, 5, 1), "gmat_di": (60, 90, 75, 5, 1),
    "lsat": (120, 180, 150, 10, 1),
}
# How one section of a full simulation is composed beyond "n items by blueprint and difficulty".
#   sets/pairs  Reading Comprehension: this many passage sets (a set is served whole), exactly `pairs`
#               of them a comparative-reading pair ("Passage A ... Passage B"), summing to the
#               section's question count
#   prose       Logical Reasoning: this many items are prose arguments, the rest truth-table-proven
#               formal-logic items (real LSAT items are prose; the formal items are extra practice)
# Choosing the composition, not just a count, is what lets three full tests be assembled without
# a repeated passage or argument (docs/43_CONTENT_DEPTH_V016.md).
SECTION_PLANS = {
    ("lsat_full", "rc"): {"sets": 4, "pairs": 1},
    ("lsat_full", "lr"): {"prose": 15},
}
# A single-section mock of a cartridge that also holds another section's items
MOCK_AREAS = {"lsat": ["Logical Reasoning"]}
ROUTE_UP = 0.60          # module/section 1 accuracy at or above this routes to the harder form
# TOEFL iBT (January 2026) multistage practice: a router module, then an easier or a harder second
# module chosen from the router's raw accuracy. Item counts per task type follow
# content/exam_specs.json; module minutes are placeholders ("to be verified": the 2026 blueprint
# and the test overview disagree, see docs/35 and docs/41). The routing threshold is this product's
# own assumption (ETS does not publish one). No band is estimated: the item pool is not calibrated.
TOEFL_MOCKS: dict[str, dict] = {
    "reading": {
        "name": "TOEFL Reading (multistage)", "area": "Reading",
        "tasks": ["complete_the_words", "read_in_daily_life", "read_an_academic_passage"],
        "ranges": READING_RANGES, "forward": False,
        "stages": [("Reading: router module", 9 * 60), ("Reading: second module", 21 * 60)]},
    "listening": {
        "name": "TOEFL Listening (multistage)", "area": "Listening",
        "tasks": ["listen_and_choose_a_response", "listen_to_a_conversation", "listen_to_an_announcement",
                  "listen_to_an_academic_talk"],
        "ranges": LISTENING_RANGES, "forward": True,
        "stages": [("Listening: router module", 10 * 60), ("Listening: second module", 19 * 60)]},
    "writing": {
        "name": "TOEFL Build a Sentence (set of 10)", "area": "Writing", "tasks": ["build_sentence"],
        "ranges": {"build_sentence": (10, 10)}, "forward": False, "stages": [("Writing: Build a Sentence", None)]},
}
TOEFL_COVERAGE = ("Practice simulation of the TOEFL iBT (from January 2026) multistage sections: a router "
                  "module, then an easier or a harder second module. Raw counts only: the band estimate is "
                  "unavailable until calibrated. Module minutes are placeholders (to be verified); unscored "
                  "field-test items are not simulated; Speaking is practised on the Speaking page and the "
                  "Email and Academic Discussion tasks in the writing workspace.")
TOEFL_NO_BAND = ("Band estimate unavailable until calibrated. These are raw counts from original practice "
                 "items, not a TOEFL score; the 1-6 band scale needs a calibrated item pool.")


def toefl_raw(q: Question, response) -> tuple[int, int]:
    """(raw points earned, raw points available): a Complete the Words paragraph is ten items."""
    if q.answer_format == "word_completion":
        expected = [str(x).strip().casefold() for x in q.answer.get("parts", [])]
        got = ([str(x).strip().casefold() for x in response] if isinstance(response, list)
               else [x.strip().casefold() for x in re.split(r"[|;,\n]", str(response or ""))])
        return sum(1 for i, e in enumerate(expected) if i < len(got) and got[i] == e), len(expected)
    ok = response not in (None, "", []) and grade(q, response).correct
    return int(bool(ok)), 1


def toefl_module_ids(cart: Cartridge, section: str, module: str | None) -> list[str]:
    """Ids of one module of Form A in test order: task type, then whole sets, then position in set."""
    spec = TOEFL_MOCKS[section]
    order = {t: i for i, t in enumerate(spec["tasks"])}
    qs = [q for q in cart.questions.values()
          if (q.provenance or {}).get("form") == TOEFL_FORM and q.task_type in order
          and q.content_area == spec["area"] and (module is None or (q.provenance or {}).get("module") == module)]
    qs.sort(key=lambda q: (order[q.task_type], q.set_id or q.id, q.set_pos, q.id))
    return [q.id for q in qs]
LEVEL = {"easy": 0, "medium": 1, "hard": 2}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _secs_since(iso: str) -> float:
    return (datetime.now(timezone.utc) - datetime.fromisoformat(iso)).total_seconds()


def exam_shaped(cartridge_id: str, q: Question) -> bool:
    """True when the item has the real exam's number of answer options for its format."""
    want = CHOICES.get(cartridge_id, {}).get(q.answer_format)
    return want is None or len(q.choices or {}) == want


class MockError(ValueError):
    pass


LOCK_LEASE_SECONDS = 30.0      # a crashed worker's claim is taken over after this long
LOCK_WAIT_SECONDS = 10.0       # how long a request waits for another request on the same exam


def _exclusive(method):
    """Run a Mocks method that reads, changes and saves one exam's state as a unit.

    The exam state is one JSON document, loaded, edited and written back. Two requests for the same
    exam in flight together (an answer and a flag, a double tap, a retry) each loaded the same old
    state and the second write erased the first. Two layers make each call atomic:

      1. an in-process re-entrant lock per exam id (cheap, and lets view() call submit_section());
      2. a claim row in `mock_locks` (migration 0011), so workers in OTHER processes or containers
         (several ECS tasks on one database) wait too. The claim is one INSERT on a primary key, which
         both SQLite and PostgreSQL make atomic; it carries an expiry so a crashed worker cannot hold
         an exam for ever. tests/test_v19_mock_concurrency.py drives two Stores on one database."""
    @wraps(method)
    def wrapper(self, student, mid, *args, **kwargs):
        with self._locks[hash(mid) % len(self._locks)]:
            held = self._held
            if held.get(mid):                       # nested call inside the same request
                held[mid] += 1
                try:
                    return method(self, student, mid, *args, **kwargs)
                finally:
                    held[mid] -= 1
            self._claim(mid)
            held[mid] = 1
            try:
                return method(self, student, mid, *args, **kwargs)
            finally:
                held.pop(mid, None)
                self._release(mid)
    return wrapper


class Mocks:
    def __init__(self, store: Store, cartridges: dict[str, Cartridge], practice: Practice) -> None:
        self.db, self.carts, self.practice = store, cartridges, practice
        self._locks = [threading.RLock() for _ in range(64)]
        self._held: dict[str, int] = {}             # exam id -> nesting depth (guarded by the stripe lock)
        self._owner = secrets.token_hex(8)
        with self.db.tx() as c:
            c.execute("CREATE TABLE IF NOT EXISTS mocks (id TEXT PRIMARY KEY, student TEXT NOT "
                      "NULL, cartridge TEXT NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL, "
                      "created TEXT NOT NULL DEFAULT (datetime('now')), finished TEXT)")

    # ------------------------------------------------------------------ cross-process claim
    def _claim(self, mid: str) -> None:
        deadline = time.monotonic() + LOCK_WAIT_SECONDS
        while True:
            now = time.time()
            with self.db.tx() as c:
                c.execute("DELETE FROM mock_locks WHERE mock_id=? AND expires < ?", (mid, now))
                free = c.execute("SELECT 1 FROM mock_locks WHERE mock_id=?", (mid,)).fetchone() is None
                if free:
                    c.execute("INSERT INTO mock_locks(mock_id, owner, expires) VALUES (?,?,?)",
                              (mid, self._owner, now + LOCK_LEASE_SECONDS))
                    return
            if time.monotonic() > deadline:
                raise MockError("this exam is busy in another window; try again in a moment")
            time.sleep(0.02)

    def _release(self, mid: str) -> None:
        try:
            with self.db.tx() as c:
                c.execute("DELETE FROM mock_locks WHERE mock_id=? AND owner=?", (mid, self._owner))
        except Exception:                           # the lease expires on its own
            pass

    # ------------------------------------------------------------------ storage
    def _load(self, student: str, mid: str) -> dict:
        row = self.db.one("SELECT state FROM mocks WHERE id=? AND student=?", (mid, student))
        if row is None:
            raise KeyError("unknown exam")
        return json.loads(row["state"])

    def _save(self, mid: str, state: dict, finished: bool = False) -> None:
        with self.db.tx() as c:
            c.execute("UPDATE mocks SET state=?, finished=CASE WHEN ?=1 THEN datetime('now') "
                      "ELSE finished END WHERE id=?", (json.dumps(state), int(finished), mid))

    def _q(self, cart: Cartridge, qid: str) -> Question:
        q = cart.questions.get(qid) or resolve_twin(cart, qid)
        if q is None:
            raise KeyError(qid)
        return q

    # ------------------------------------------------------------------ pulled items (reports.py)
    def _drop_pulled(self, cart: Cartridge, ids: list[str]) -> tuple[list[str], list[dict]]:
        """A fixed form's items for a NEW attempt or module: pulled items are left out and listed as
        withdrawn (with their number on the form) so the result can say the form was shortened.
        Fixed forms declare no validated alternates, so nothing is substituted."""
        pulled = self.practice._pulled(cart.id)
        keep, gone = [], []
        for pos, qid in enumerate(ids, 1):
            if withheld(pulled, qid):
                gone.append({"id": qid, "number": (self._q(cart, qid).evidence or {}).get("n", pos)})
            else:
                keep.append(qid)
        return keep, gone

    @staticmethod
    def _void(sec: dict) -> set[str]:
        """Items of a submitted section that were pulled before it was submitted: not scored."""
        return set(sec.get("void") or ())

    @staticmethod
    def _withdrawn_count(state: dict) -> int:
        return sum(len(sec.get("withdrawn") or ()) + len(sec.get("void") or ()) for sec in state["sections"])

    # ------------------------------------------------------------------ item selection
    def _pool(self, cart: Cartridge, student: str, skills: set[str] | None = None,
              areas: list[str] | None = None, avoid: set[str] | None = None, need: int = 0) -> list[Question]:
        """Items a section may draw from, preferring ones this student has not met.

        Tiers, first one big enough wins: (0) not practised in the last 30 days and not in `avoid`
        (items already placed in the student's earlier full tests), (1) not in `avoid`, (2) not
        practised recently, (3) everything. A set is never split: if any member is excluded the whole
        set is, so a heavy user degrades to repeats gradually instead of all at once."""
        seen = self.practice._recent(student, days=30)
        avoid = avoid or set()
        pulled = self.practice._pulled(cart.id)             # reported and taken out (reports.py)
        fits = [q for q in cart.questions.values() if exam_shaped(cart.id, q) and q.id not in pulled
                and (not skills or q.skill in skills) and (not areas or q.content_area in areas)]

        def without(banned: set[str]) -> list[Question]:
            bad_sets = {q.set_id for q in fits if q.set_id and q.id in banned}
            return [q for q in fits if q.id not in banned and not (q.set_id and q.set_id in bad_sets)]

        for banned in (seen | avoid, avoid, seen):
            pool = without(banned)
            if len(pool) >= max(10, need):
                return pool
        return fits

    @staticmethod
    def _is_pair(unit: list[Question]) -> bool:
        return unit[0].set_id is not None and str((unit[0].stimulus or {}).get("passage", "")).startswith("Passage A")

    def _served(self, student: str, exam_id: str, exclude: str | None = None) -> set[str]:
        """Every item id in this student's other full tests of this exam, finished or not.

        `exclude` is the test being built, so a section that is drawn when the student reaches it (a
        routed or one-at-a-time section) also avoids tests that were created after this one."""
        out: set[str] = set()
        for row in self.db.all("SELECT state FROM mocks WHERE student=? AND cartridge=? AND kind='full' "
                               "AND id<>?", (student, exam_id, exclude or "")):
            for sec in json.loads(row["state"]).get("sections", []):
                out.update(sec.get("items", []))
        return out

    def _avoid(self, state: dict, student: str, mid: str) -> set[str]:
        """Items to keep out of a section drawn mid-test: the student's other full tests of this exam."""
        return self._served(student, state["cartridge"], exclude=mid) if state.get("kind") == "full" else set()

    @staticmethod
    def _ordered(ids: list[str], pool: list[Question], rng: random.Random) -> list[str]:
        """Easier items first, sets together (the order a plain `_pick` leaves)."""
        rank = {q.id: LEVEL.get(q.difficulty or "medium", 1) for q in pool}
        set_of = {q.id: q.set_id for q in pool if q.set_id}
        blocks: list[list[str]] = []
        for qid in ids:
            if blocks and set_of.get(qid) and set_of.get(qid) == set_of.get(blocks[-1][0]):
                blocks[-1].append(qid)
            else:
                blocks.append([qid])
        keyed = [(sum(rank.get(i, 1) for i in b) / len(b), rng.random(), b) for b in blocks]
        keyed.sort(key=lambda k: (k[0], k[1]))
        return [i for _, _, b in keyed for i in b]

    def _pick_sets(self, pool: list[Question], n: int, plan: dict, taken: set[str],
                   rng: random.Random) -> list[str]:
        """`plan["sets"]` whole passage sets, `plan["pairs"]` of them comparative pairs, with exactly n questions.

        Returns [] when no such combination exists in the pool (the caller falls back to a plain pick)."""
        units = _units(pool, taken)
        pairs = [u for u in units if len(u) > 1 and self._is_pair(u)]
        singles = [u for u in units if len(u) > 1 and not self._is_pair(u)]
        rng.shuffle(pairs)
        rng.shuffle(singles)
        want_pairs, want_sets = plan.get("pairs", 0), plan["sets"]
        if len(pairs) < want_pairs or len(singles) < want_sets - want_pairs:
            return []
        from itertools import combinations
        for pc in combinations(pairs, want_pairs):
            for sc in combinations(singles, want_sets - want_pairs):
                chosen = [*pc, *sc]
                if sum(len(u) for u in chosen) == n:
                    ids = [q.id for u in chosen for q in u]
                    taken.update(ids)
                    return self._ordered(ids, pool, rng)
        return []

    def _pick_prose_first(self, cart: Cartridge, pool: list[Question], n: int, prose: int,
                          mix: dict[str, float], taken: set[str], rng: random.Random) -> list[str]:
        """`prose` prose arguments (a stimulus passage) and the rest formal-logic items, easier first."""
        is_prose = {q.id for q in pool if (q.stimulus or {}).get("type") == "passage"}
        first = self._pick(cart, [q for q in pool if q.id in is_prose], min(prose, n), mix, taken, rng)
        rest = self._pick(cart, [q for q in pool if q.id not in is_prose], n - len(first), mix, taken, rng)
        out = first + rest
        if len(out) < n:                                   # formal items ran out: top up with prose
            out += self._pick(cart, [q for q in pool if q.id in is_prose], n - len(out), mix, taken, rng)
        return self._ordered(out, pool, rng)

    def _pick(self, cart: Cartridge, pool: list[Question], n: int, mix: dict[str, float],
              taken: set[str], rng: random.Random) -> list[str]:
        """n items by blueprint area share and difficulty mix, avoiding `taken`.

        Items that share a `set_id` (a passage, a Multi-Source Reasoning set, a data set) are one
        unit: the whole set is served, in order, or none of it."""
        _, shares, _ = BLUEPRINTS.get(cart.id, (0, {}, ""))
        units = _units(pool, taken)
        areas = sorted({u[0].content_area for u in units})
        if not areas:
            return []
        shares = {a: shares.get(a, 0) for a in areas} if shares else {}
        if not shares or sum(shares.values()) == 0:
            shares = {a: 1 / len(areas) for a in areas}
        total = sum(shares.values())
        chosen: list[list[Question]] = []
        used = 0

        def take(u: list[Question]) -> bool:
            nonlocal used
            if used + len(u) > n or any(q.id in taken for q in u):
                return False
            chosen.append(u)
            used += len(u)
            taken.update(q.id for q in u)
            return True

        for area in areas:
            want = round(n * shares[area] / total)
            for lv, frac in mix.items():
                cands = [u for u in units if u[0].content_area == area
                         and _unit_level(u) == lv and not any(q.id in taken for q in u)]
                rng.shuffle(cands)
                budget = round(want * frac)
                for u in cands:
                    if budget <= 0:
                        break
                    if len(u) > 1 and len(u) > budget + 2:
                        continue
                    if take(u):
                        budget -= len(u)
        rest = [u for u in units if not any(q.id in taken for q in u)]
        rng.shuffle(rest)
        rest.sort(key=len)                     # top up with single items before whole sets
        for u in rest:
            if used >= n:
                break
            take(u)
        # still short and a whole set is waiting: give back single items to make room for it,
        # then top up again (an ACT Reading section is four passages, not three and some extras)
        spare_sets = [u for u in units if len(u) > 1 and not any(q.id in taken for q in u)]
        for u in sorted(spare_sets, key=len, reverse=True):
            if used >= n:
                break
            singles = [c for c in chosen if len(c) == 1]
            need = used + len(u) - n
            if need <= len(singles) and len(u) > n - used:
                for c in singles[::-1][:max(0, need)]:
                    chosen.remove(c)
                    used -= 1
                    taken.discard(c[0].id)
                take(u)
                for v in rest:
                    if used >= n:
                        break
                    if len(v) == 1:
                        take(v)
        if used < n:                           # all-set sections (ACT Science): swap one set for a size that fits
            spare = [u for u in units if len(u) > 1 and not any(q.id in taken for q in u)]
            for c in sorted(chosen, key=len):
                fit = next((u for u in spare if used - len(c) + len(u) == n), None)
                if fit is not None and len(c) > 1:
                    chosen.remove(c)
                    for q in c:
                        taken.discard(q.id)
                    chosen.append(fit)
                    taken.update(q.id for q in fit)
                    used = n
                    break
        out = [q.id for u in chosen for q in u][:n]
        if cart.id == "gre_quant":
            out = self._gre_format_mix(pool, out, n, taken, rng)
        # sections open easier and build up, as real forms tend to; a set stays together
        rank = {q.id: LEVEL.get(q.difficulty or "medium", 1) for q in pool}
        set_of = {q.id: q.set_id for q in pool if q.set_id}
        blocks: list[list[str]] = []
        for qid in out:
            if blocks and set_of.get(qid) and set_of.get(qid) == set_of.get(blocks[-1][0]):
                blocks[-1].append(qid)
            else:
                blocks.append([qid])
        keyed = [(sum(rank.get(i, 1) for i in b) / len(b), rng.random(), b) for b in blocks]
        keyed.sort(key=lambda k: (k[0], k[1]))
        return [i for _, _, b in keyed for i in b]

    @staticmethod
    def _gre_format_mix(pool: list[Question], out: list[str], n: int, taken: set[str],
                        rng: random.Random) -> list[str]:
        """Real GRE Quant sections carry about 4-5 Quantitative Comparison and 1-2
        multiple-answer questions (12-question section: 4 and 1; 15-question: 5 and 2).
        Swap items in or out to hit that mix when the bank has enough of each."""
        want = {"quantitative_comparison": 4 if n <= 12 else 5,
                "multiple_choice_multi": 1 if n <= 12 else 2}
        fmt = {q.id: q.answer_format for q in pool}
        out = list(out)
        for f, k in want.items():
            have = [i for i in out if fmt.get(i) == f]
            spare = [q.id for q in pool if q.answer_format == f and q.id not in taken
                     and q.id not in out and not q.set_id]
            rng.shuffle(spare)
            in_set = {q.id for q in pool if q.set_id}
            others = [i for i in out if fmt.get(i) not in want and i not in in_set]
            while len(have) < k and spare and others:
                drop, add = others.pop(), spare.pop()
                out[out.index(drop)] = add
                have.append(add)
                taken.add(add)
            while len(have) > k + 1 and spare is not None:
                extra = have.pop()
                if extra in in_set:
                    break
                repl = next((q.id for q in pool if q.answer_format not in want and not q.set_id
                             and q.id not in taken and q.id not in out), None)
                if repl is None:
                    break
                out[out.index(extra)] = repl
                taken.add(repl)
        return out

    # ------------------------------------------------------------------ create
    @staticmethod
    def _section(name, n, secs, nav, routed, edits, tools, *, cartridge=None, areas=None,
                 stream=None, break_after=0, items=None) -> dict:
        return {"name": name, "n": n, "time_limit": secs, "nav": nav, "routed": routed,
                "edits_left": edits, "tools": tools, "items": items or [], "answers": {},
                "flags": [], "seconds": {}, "started": None, "submitted": None, "route": None,
                "phase": "answer", "cartridge": cartridge, "areas": areas, "stream": stream,
                "break_after": break_after, "queue": []}

    def create_mock(self, student: str, cartridge_id: str, rng: random.Random | None = None) -> dict:
        cart = self.carts.get(cartridge_id)
        if cart is None or cartridge_id not in FORMATS:
            raise MockError("no mock format for this exam")
        rng = rng or random.Random()
        areas = MOCK_AREAS.get(cartridge_id)
        pool = self._pool(cart, student, areas=areas)
        taken: set[str] = set()
        sections = []
        for i, (name, n, secs, nav, routed, edits, tools) in enumerate(FORMATS[cartridge_id]):
            items = [] if (routed or nav == "sequential") else \
                self._pick(cart, pool, n, {"easy": .3, "medium": .45, "hard": .25}, taken, rng)
            sections.append(self._section(name, n, secs, nav, routed, edits, tools, areas=areas,
                                          cartridge=cartridge_id, stream="main", items=items))
        return self._create(student, cart.id, "mock", sections, {"seed": rng.random()})

    def forms(self, exam_id: str) -> list[str]:
        """Complete fixed forms (authored test ids with all their questions) for an IELTS full test."""
        f = FULL_EXAMS[exam_id].get("forms")
        cart = self.carts.get(f["cartridge"]) if f else None
        if cart is None:
            return []
        want = FULL_EXAMS[exam_id]["sections"][0][4]
        by: dict[str, int] = {}
        for q in cart.questions.values():
            t = (q.evidence or {}).get("test")
            if t and q.content_area == f["area"] and (q.evidence or {}).get("variant") == f.get("variant"):
                by[t] = by.get(t, 0) + 1
        return sorted(t for t, n in by.items() if n == want)

    def _form_items(self, exam_id: str, form: str) -> list[str]:
        f = FULL_EXAMS[exam_id]["forms"]
        cart = self.carts[f["cartridge"]]
        qs = [q for q in cart.questions.values() if (q.evidence or {}).get("test") == form
              and q.content_area == f["area"] and (q.evidence or {}).get("variant") == f.get("variant")]
        return [q.id for q in sorted(qs, key=lambda q: q.evidence["n"])]

    def full_availability(self, exam_id: str) -> dict:
        """Whether every section of a full simulation can be filled with exam-shaped items."""
        spec = FULL_EXAMS.get(exam_id)
        if spec is None:
            raise MockError("no full-length format for this exam")
        if spec.get("forms"):
            n = spec["sections"][0][4]
            ok = bool(self.forms(exam_id))
            return {"available": ok, "forms": self.forms(exam_id),
                    "missing": [] if ok else [{"cartridge": spec["forms"]["cartridge"],
                                               "areas": [spec["forms"]["area"]], "need": n, "have": 0}]}
        missing = []
        tests = 99                                  # how many tests with no shared item the bank can fill
        need: dict[tuple, int] = {}
        for (name, cid, areas, stream, n, *_rest) in spec["sections"]:
            key = (cid, tuple(areas or ()))
            need[key] = need.get(key, 0) + n
        for (cid, areas), n in need.items():
            cart = self.carts.get(cid)
            have = 0 if cart is None else sum(
                1 for q in cart.questions.values() if exam_shaped(cid, q)
                and (not areas or q.content_area in areas))
            tests = min(tests, have // n) if n else tests
            if have < n:
                missing.append({"cartridge": cid, "areas": list(areas) or None, "need": n,
                                "have": have})
        return {"available": not missing, "missing": missing, "tests": tests}

    def create_full(self, student: str, exam_id: str, *, include_optional: bool = True,
                    order: list[str] | None = None, break_after: str | None = None,
                    rng: random.Random | None = None, form: str | None = None) -> dict:
        spec = FULL_EXAMS.get(exam_id)
        if spec is None:
            raise MockError("no full-length format for this exam")
        plan = list(spec["sections"])
        if order is not None or break_after is not None:
            if not spec.get("choose_order"):
                raise MockError("this exam has a fixed section order")
            keys = [x[3] for x in plan]
            if order is not None:
                if sorted(order) != sorted(keys):          # must be exactly a permutation: fail closed
                    raise MockError(f"order must list each section once: {', '.join(keys)}")
                plan = [next(x for x in plan if x[3] == k) for k in order]
            # the one optional break follows the first or the second section (default: the second)
            if break_after not in (None, "first", "second"):
                raise MockError("break_after must be first or second")
            pause = max(x[10] for x in plan)
            at = 0 if break_after == "first" else 1
            plan = [x[:10] + (pause if i == at else 0,) for i, x in enumerate(plan)]
        if not self.full_availability(exam_id)["available"]:
            raise MockError("this full-length test is not available yet: the bank is too small")
        rng = rng or random.Random()
        taken: set[str] = set()
        avoid = self._served(student, exam_id)    # later tests never reuse an earlier test's items while the bank lasts
        sections = []
        chosen_form = None
        if spec.get("forms"):
            avail = self.forms(exam_id)
            if form is not None and form not in avail:
                raise MockError("unknown test form")
            seen = self.practice._recent(student, days=30)
            pulled = self.practice._pulled(spec["forms"]["cartridge"])
            fresh = [f for f in avail if not any(i in seen for i in self._form_items(exam_id, f))]
            whole = [f for f in avail if not any(i in pulled for i in self._form_items(exam_id, f))]
            # an unseen form first, and among those one with nothing withdrawn
            prefer = [f for f in fresh if f in whole] or fresh or whole or avail
            chosen_form = form or rng.choice(prefer)
        for (name, cid, areas, stream, n, secs, nav, routed, edits, tools, brk) in plan:
            if not include_optional and name in spec.get("optional", []):
                continue
            items = []
            gone: list[dict] = []
            if chosen_form:
                full_ids = self._form_items(exam_id, chosen_form)
                items, gone = self._drop_pulled(self.carts[cid], full_ids)
                if not items:
                    raise MockError("this test form is withdrawn for checking")
                n = len(items)
            elif not (routed or nav == "sequential"):
                cart = self.carts[cid]
                mix = {"easy": .3, "medium": .45, "hard": .25}
                pool = self._pool(cart, student, areas=areas, avoid=avoid | taken, need=n)
                plan = SECTION_PLANS.get((exam_id, stream), {})
                if "sets" in plan:
                    items = self._pick_sets(pool, n, plan, taken, rng)
                elif "prose" in plan:
                    items = self._pick_prose_first(cart, pool, n, plan["prose"], mix, taken, rng)
                if not items:
                    items = self._pick(cart, pool, n, mix, taken, rng)
                n = min(n, len(items)) or n         # whole sets may leave a section a question short
            sections.append(self._section(name, n, secs, nav, routed, edits, tools, cartridge=cid,
                                          areas=areas, stream=stream, break_after=brk,
                                          items=items))
            if chosen_form:
                sections[-1].update(withdrawn=gone, full_n=len(full_ids))
        if sections:
            sections[-1]["break_after"] = 0
        meta = {"seed": rng.random(), "exam": spec["exam"], "total": spec["total"]}
        if chosen_form:
            meta["form"] = chosen_form
            meta["plays"] = spec.get("plays")
        return self._create(student, exam_id, "full", sections, meta)

    # ------------------------------------------------------------------ TOEFL multistage
    def toefl_availability(self) -> dict:
        """Per section and per path (easier / harder): raw items by task type against the verified range."""
        cart = self.carts.get("toefl_english")
        out: dict[str, dict] = {}
        for key, spec in TOEFL_MOCKS.items():
            paths = {}
            for path, second in (("easier", "lower"), ("harder", "upper")):
                mods = [None] if key == "writing" else ["router", second]
                by_task: Counter = Counter()
                for m in mods:
                    for qid in ([] if cart is None else toefl_module_ids(cart, key, m)):
                        q = cart.questions[qid]
                        by_task[q.task_type] += toefl_raw(q, None)[1]
                ok = all(spec["ranges"][t][0] <= by_task.get(t, 0) <= spec["ranges"][t][1] for t in spec["tasks"])
                paths[path] = {"raw_by_task": dict(by_task), "raw_total": sum(by_task.values()), "in_range": ok}
            out[key] = {"name": spec["name"], "available": all(p["in_range"] for p in paths.values()),
                        "paths": paths, "stages": [{"name": n, "minutes": None if t is None else t // 60}
                                                   for n, t in spec["stages"]],
                        "timing": "to be verified", "coverage": TOEFL_COVERAGE}
        return out

    def create_toefl(self, student: str, section: str, rng: random.Random | None = None) -> dict:
        spec = TOEFL_MOCKS.get(section)
        cart = self.carts.get("toefl_english")
        if spec is None or cart is None:
            raise MockError("unknown TOEFL section")
        if not self.toefl_availability()[section]["available"]:
            raise MockError("this TOEFL practice section is not available yet: the bank is too small")
        sections = []
        raw = lambda ids: sum(toefl_raw(self._q(cart, i), None)[1] for i in ids)  # noqa: E731
        if section == "writing":
            full_ids = toefl_module_ids(cart, section, None)
            ids, gone = self._drop_pulled(cart, full_ids)
            sec = self._section("Writing: Build a Sentence", len(ids), None, "free", False, None, [],
                                cartridge=cart.id, stream=section, items=ids)
            sec.update(toefl=section, raw_total=raw(ids), withdrawn=gone, full_raw_total=raw(full_ids))
            sections.append(sec)
        else:
            (n1, t1), (n2, t2) = spec["stages"]
            full_router = toefl_module_ids(cart, section, "router")
            router, gone = self._drop_pulled(cart, full_router)
            s1 = self._section(n1, len(router), t1, "free", False, None, [], cartridge=cart.id,
                               stream=section, items=router)
            s1.update(toefl=section, forward=spec["forward"], raw_total=raw(router), withdrawn=gone,
                      full_raw_total=raw(full_router))
            s2 = self._section(n2, 0, t2, "free", True, None, [], cartridge=cart.id, stream=section,
                               break_after=0)
            s2.update(toefl=section, forward=spec["forward"],
                      modules={"easier": toefl_module_ids(cart, section, "lower"),
                               "harder": toefl_module_ids(cart, section, "upper")})
            sections += [s1, s2]
        return self._create(student, "toefl_english", "toefl", sections,
                            {"section": section, "form": TOEFL_FORM, "route_up": ROUTE_UP})

    def play(self, student: str, mid: str, audio_id: str) -> dict:
        """Release one recording's script for browser speech synthesis, once. Reloading the page or
        asking again does not replay it: that is what test conditions mean."""
        state = self._load(student, mid)
        if state["finished"] or state.get("pause"):
            raise MockError("there is no open section")
        sec = self._ensure_started(state, student, mid)
        if not sec.get("toefl") or sec["toefl"] == "reading":
            raise MockError("this section has no recordings")
        cart = self.cart_of(state, sec)
        for qid in sec["items"]:
            q = self._q(cart, qid)
            stim = q.stimulus or {}
            if stim.get("audio_id") == audio_id:
                if audio_id in sec.setdefault("played", []):
                    raise MockError("this recording has already been played; it plays once")
                sec["played"].append(audio_id)
                self._save(mid, state)
                return audio_payload(q)
        raise MockError("that recording is not in the current section")

    def create_custom(self, student: str, cartridge_id: str, *, skills: list[str] | None = None,
                      length: int = 15, difficulty: str = "mixed", minutes: int | None = None,
                      include_mistakes: bool = False, rng: random.Random | None = None) -> dict:
        cart = self.carts.get(cartridge_id)
        if cart is None:
            raise MockError("unknown exam")
        bad = [s for s in skills or [] if s not in cart.skills]
        if bad:
            raise MockError(f"unknown skills: {', '.join(bad)}")
        length = max(3, min(int(length), 60))
        rng = rng or random.Random()
        mix = {"easy": {"easy": 1.0}, "medium": {"medium": 1.0}, "hard": {"hard": 1.0},
               "mixed": {"easy": .3, "medium": .4, "hard": .3}}.get(difficulty)
        if mix is None:
            raise MockError("difficulty must be easy, medium, hard or mixed")
        items: list[str] = []
        if include_mistakes:
            items = self.practice._mistake_twins(cart, student, max(1, length // 3))
        pool = self._pool(cart, student, set(skills) if skills else None)
        items += self._pick(cart, pool, length - len(items), mix, set(items), rng)
        secs = minutes * 60 if minutes else (round(PACE.get(cart.id, 90) * len(items))
                                             if minutes is None else None)
        section = self._section("Custom test", len(items), secs, "free", False, None,
                                ["calculator"], cartridge=cart.id, stream="main", items=items)
        return self._create(student, cart.id, "custom", [section],
                            {"skills": skills, "difficulty": difficulty})

    def _create(self, student: str, exam_id: str, kind: str, sections: list, spec: dict) -> dict:
        mid = "mx_" + secrets.token_hex(8)
        state = {"cartridge": exam_id, "kind": kind, "spec": spec, "sections": sections,
                 "current": 0, "finished": False, "pause": None}
        with self.db.tx() as c:
            c.execute("INSERT INTO mocks(id, student, cartridge, kind, state) VALUES (?,?,?,?,?)",
                      (mid, student, exam_id, kind, json.dumps(state)))
        return self.view(student, mid)

    # ------------------------------------------------------------------ the player
    def cart_of(self, state: dict, sec: dict) -> Cartridge:
        """The cartridge a section draws on (a full simulation mixes several)."""
        return self.carts[sec.get("cartridge") or state["cartridge"]]

    def item(self, state: dict, qid: str) -> tuple[Cartridge, Question]:
        for sec in state["sections"]:
            if qid in sec["items"]:
                cart = self.cart_of(state, sec)
                return cart, self._q(cart, qid)
        raise KeyError(qid)

    def _ensure_started(self, state: dict, student: str, mid: str) -> dict:
        sec = state["sections"][state["current"]]
        cart = self.cart_of(state, sec)
        if sec["started"] is None:
            sec["started"] = _now()
            if sec.get("modules") and not sec["items"]:
                prev = next(s for s in reversed(state["sections"][:state["current"]])
                            if s.get("stream") == sec.get("stream"))
                sec["route"] = "harder" if prev.get("accuracy", 0) >= ROUTE_UP else "easier"
                full_ids = list(sec["modules"][sec["route"]])
                # the second module is new to the student when it starts: leave out what is pulled now
                sec["items"], sec["withdrawn"] = self._drop_pulled(cart, full_ids)
                sec["n"] = len(sec["items"])
                sec["raw_total"] = sum(toefl_raw(self._q(cart, i), None)[1] for i in sec["items"])
                sec["full_raw_total"] = sum(toefl_raw(self._q(cart, i), None)[1] for i in full_ids)
            elif sec["routed"] and not sec["items"]:
                stream = sec.get("stream")
                prev = next((s for s in reversed(state["sections"][:state["current"]])
                             if stream is None or s.get("stream") == stream),
                            state["sections"][state["current"] - 1])
                acc = prev.get("accuracy", 0)
                sec["route"] = "harder" if acc >= ROUTE_UP else "easier"
                mix = ({"easy": .1, "medium": .45, "hard": .45} if sec["route"] == "harder"
                       else {"easy": .5, "medium": .4, "hard": .1})
                taken = {i for s in state["sections"] for i in s["items"]}
                pool = self._pool(cart, student, areas=sec.get("areas"), need=sec["n"],
                                  avoid=self._avoid(state, student, mid) | taken)
                sec["items"] = self._pick(cart, pool, sec["n"], mix, taken,
                                          random.Random(f"{mid}-{state['current']}"))
                sec["n"] = min(sec["n"], len(sec["items"])) or sec["n"]
            if sec["nav"] == "sequential" and not sec["items"]:
                sec["items"] = [self._next_adaptive(cart, student, state, sec, mid)]
            self._save(mid, state)
        return sec

    def _next_adaptive(self, cart: Cartridge, student: str, state: dict, sec: dict,
                       mid: str) -> str:
        """GMAT-style: the next item targets the ability shown so far in this section. A
        question set (Multi-Source Reasoning) is served whole: its other questions queue up."""
        if sec.get("queue"):
            return sec["queue"].pop(0)
        theta = self.practice._theta(student, f"exam:{cart.id}").value
        for qid in sec["items"]:
            if qid in sec["answers"]:
                q = self._q(cart, qid)
                ok = grade(q, sec["answers"][qid]).correct
                theta += (0.6 if ok else -0.6) / math.sqrt(1 + len(sec["answers"]))
        taken = {i for s in state["sections"] for i in s["items"]}
        left = sec["n"] - len(sec["items"])
        pool = self._pool(cart, student, areas=sec.get("areas"), need=sec["n"],
                          avoid=self._avoid(state, student, mid) | taken)
        sizes: dict[str, int] = {}
        for q in pool:
            if q.set_id:
                sizes[q.set_id] = sizes.get(q.set_id, 0) + 1
        stats = self.practice._item_b(cart)
        eligible = [q for q in pool if q.id not in taken
                    and (not q.set_id or (q.set_pos == 1 and sizes[q.set_id] <= left))]
        # content balancing: the next question comes from the area furthest below its share, so
        # an adaptive section still covers every question type (all five in Data Insights)
        _, shares, _ = BLUEPRINTS.get(cart.id, (0, {}, ""))
        areas = sorted({q.content_area for q in eligible})
        if areas:
            have = Counter(self._q(cart, i).content_area for i in sec["items"])
            share = {a: (shares.get(a) or 1 / len(areas)) for a in areas}
            want = min(areas, key=lambda a: (have.get(a, 0) / share[a], a))
            eligible = [q for q in eligible if q.content_area == want] or eligible
        cands = [(q.id, stats.get(q.id, (ability.PRIOR_B.get(q.difficulty or "medium", 0),))[0],
                  self.practice._c(q)) for q in eligible]
        # a test measures best at ~50% success, unlike practice (70%)
        best = sorted(cands, key=lambda c: abs(c[1] - ability.target_b(theta, c[2], 0.5)))[:3]
        pick = random.Random(f"{mid}-{len(sec['items'])}").choice(best)[0]
        first = next(q for q in pool if q.id == pick)
        if first.set_id:
            sec["queue"] = [q.id for q in sorted((q for q in pool if q.set_id == first.set_id
                                                  and q.id != pick), key=lambda q: q.set_pos)]
        return pick

    def set_extra_time(self, student: str, mid: str, factor: float) -> dict:
        """UX audit A9 (WCAG 2.2.1): extra time for a student with an accommodation. Every timed section's limit is
        multiplied; the factor is kept on the mock and shown with its results, which are then not standard timing."""
        if factor not in EXTRA_TIME:
            raise MockError("extra time is 1.25, 1.5 or 2 times")
        state = self._load(student, mid)
        if state.get("extra_time", 1.0) != 1.0 or any(s["submitted"] for s in state["sections"]):
            raise MockError("extra time is set when the test starts")
        for sec in state["sections"]:
            if sec["time_limit"]:
                sec["time_limit"] = round(sec["time_limit"] * factor)
        state["extra_time"] = factor
        self._save(mid, state)
        return self.view(student, mid)

    def _pause_view(self, mid: str, state: dict) -> dict:
        p = state["pause"]
        nxt = state["sections"][state["current"]]
        left = None
        if p.get("break_seconds"):
            left = max(0, round(p["break_seconds"] - _secs_since(p["since"])))
        return {"id": mid, "kind": state["kind"], "cartridge": state["cartridge"],
                "extra_time": state.get("extra_time", 1.0),
                "finished": False, "on_break": True, "section": None,
                "break": {"after": p["after"], "next": nxt["name"], "timed_out": p.get("timed_out", False),
                          "index": state["current"], "count": len(state["sections"]),
                          "scheduled_seconds": p.get("break_seconds") or 0,
                          "scheduled_left": left, "optional": p.get("optional", False)}}

    @_exclusive
    def view(self, student: str, mid: str) -> dict:
        state = self._load(student, mid)
        if state["finished"]:
            return {"id": mid, "finished": True, "kind": state["kind"]}
        if state.get("pause"):
            return self._pause_view(mid, state)       # the next clock has not started
        sec = self._ensure_started(state, student, mid)
        cart = self.cart_of(state, sec)
        left = None
        if sec["time_limit"]:
            left = max(0, round(sec["time_limit"] - _secs_since(sec["started"])))
            if left == 0 and not sec["submitted"]:
                self.submit_section(student, mid, timed_out=True)
                return self.view(student, mid)
        items = [public(self._q(cart, i)) for i in sec["items"]]
        if sec["nav"] == "sequential" and sec["phase"] == "answer":
            items = items[-1:]                              # only the current question
        return {"id": mid, "kind": state["kind"], "exam": cart.exam, "cartridge": state["cartridge"],
                "extra_time": state.get("extra_time", 1.0),
                "section_cartridge": cart.id, "finished": False, "on_break": False, "section": {
                    "index": state["current"], "count": len(state["sections"]),
                    "name": sec["name"], "n": sec["n"], "nav": sec["nav"],
                    "phase": sec["phase"], "edits_left": sec["edits_left"],
                    "route": sec.get("route"), "tools": sec["tools"], "time_left": left,
                    "calculator_note": CALCULATOR_NOTE.get(cart.id) if "calculator" in sec["tools"] else None,
                    "graphing": cart.id in GRAPHING_PANEL and "calculator" in sec["tools"],
                    "answered": len(sec["answers"]),
                    "answers": sec["answers"], "flags": sec["flags"], "items": items,
                    "all_ids": sec["items"], "forward": bool(sec.get("forward")),
                    "withdrawn": [{"number": w["number"]} for w in sec.get("withdrawn") or ()],
                    "withdrawn_note": WITHDRAWN_NOTE if sec.get("withdrawn") else None,
                    "plays": {"limit": state["spec"].get("plays"), "used": sec.get("plays", {})},
                    "toefl": ({"section": sec["toefl"], "raw_total": sec.get("raw_total"),
                               "played": sec.get("played", []), "play_once": True,
                               "note": TOEFL_NO_BAND} if sec.get("toefl") else None)}}

    def play_part(self, student: str, mid: str, part: int) -> dict:
        """Count one playback of a Listening part. Exam mode (a full simulation) allows exactly one
        play per part, enforced here so reloading the page cannot replay a recording; custom and
        practice sessions are not counted."""
        state = self._load(student, mid)
        if state["finished"]:
            raise MockError("this exam is finished")
        limit = state["spec"].get("plays")
        sec = state["sections"][state["current"]]
        if not limit or state.get("pause") or sec["submitted"]:
            return {"allowed": True, "limit": limit, "plays": 0}
        plays = sec.setdefault("plays", {})
        key = str(int(part))
        if plays.get(key, 0) >= limit:
            raise MockError("this recording has already been played: in the exam each part is heard once")
        plays[key] = plays.get(key, 0) + 1
        self._save(mid, state)
        return {"allowed": True, "limit": limit, "plays": plays[key]}

    @_exclusive
    def start_next(self, student: str, mid: str, *, skip: bool = False) -> dict:
        """End the pause between sections and start the next section's clock (or, for an
        optional section such as ACT Science, skip it)."""
        state = self._load(student, mid)
        if state["finished"]:
            raise MockError("this exam is finished")
        p = state.get("pause")
        if not p:
            return self.view(student, mid)
        if skip:
            if not p.get("optional"):
                raise MockError("only an optional section can be skipped")
            state["sections"][state["current"]]["skipped"] = True
            state["pause"] = None
            if state["current"] == len(state["sections"]) - 1:
                state["finished"] = True
                self._save(mid, state, finished=True)
                self._record_all(student, mid, state, None)
                return {"id": mid, "finished": True, "kind": state["kind"]}
            state["current"] += 1
            nxt = state["sections"][state["current"]]
            state["pause"] = {"after": p["after"], "since": _now(), "break_seconds": 0,
                              "optional": nxt["name"] in FULL_EXAMS.get(state["cartridge"], {}).get("optional", [])}
            self._save(mid, state)
            return self.view(student, mid)
        state["pause"] = None
        self._save(mid, state)
        return self.view(student, mid)

    @_exclusive
    def answer(self, student: str, mid: str, qid: str, response: str | list[str] | None,
               seconds: float | None = None, flag: bool | None = None) -> dict:
        state = self._load(student, mid)
        if state["finished"]:
            raise MockError("this exam is finished")
        if state.get("pause"):
            raise MockError("start the next section first")
        sec = self._ensure_started(state, student, mid)
        cart = self.cart_of(state, sec)
        if sec["time_limit"] and _secs_since(sec["started"]) >= sec["time_limit"]:
            # the buzzer has gone: the section is submitted as timed out and this answer is not
            # counted. (It used to be saved first and the section submitted afterwards, so one
            # answer sent after the time limit still scored.)
            self.submit_section(student, mid, timed_out=True)
            raise MockError("time is up: the section was submitted and this answer was not counted")
        if qid not in sec["items"]:
            raise MockError("that question is not in the current section")
        if flag is not None:
            sec["flags"] = sorted(set(sec["flags"]) - {qid} | ({qid} if flag else set()))
        if response is not None and response != "" and response != []:
            if sec.get("forward") and qid in sec["answers"] and sec["answers"][qid] != response:
                raise MockError("answers cannot be changed in this section")
            if sec["nav"] == "sequential":
                if sec["phase"] == "answer" and qid != sec["items"][-1]:
                    raise MockError("answer the current question; review comes at the end")
                if sec["phase"] == "review":
                    if qid in sec["answers"] and sec["answers"][qid] != response:
                        if not sec["edits_left"]:
                            raise MockError("no answer changes left")
                        sec["edits_left"] -= 1
            sec["answers"][qid] = response
            if seconds is not None:
                sec["seconds"][qid] = round(sec["seconds"].get(qid, 0) + float(seconds), 1)
            if (sec["nav"] == "sequential" and sec["phase"] == "answer"
                    and qid == sec["items"][-1]):
                if len(sec["items"]) < sec["n"]:
                    sec["items"].append(self._next_adaptive(cart, student, state, sec, mid))
                else:
                    sec["phase"] = "review"
        self._save(mid, state)
        return self.view(student, mid)

    @_exclusive
    def submit_section(self, student: str, mid: str, timed_out: bool = False,
                       observer: Observer | None = None) -> dict:
        state = self._load(student, mid)
        if state["finished"]:
            raise MockError("this exam is finished")
        if state.get("pause"):
            raise MockError("start the next section first")
        sec = state["sections"][state["current"]]
        cart = self.cart_of(state, sec)
        if sec["started"] is None:
            raise MockError("open the section first")
        # the clock is the server's: a submit that arrives at the limit is a timed-out section even
        # when the client (counting down its own timer) is the one that sent it. view() rounds the
        # time left to a whole second, so a submit one second early still counts as the buzzer.
        if sec["time_limit"] and _secs_since(sec["started"]) >= sec["time_limit"] - 1:
            timed_out = True
        sec["submitted"], sec["timed_out"] = _now(), timed_out
        # an item pulled while this section was open stays on screen (a test in progress keeps its
        # items) but is voided now: not scored, not in the accuracy that routes the next module
        pulled = self.practice._pulled(cart.id)
        sec["void"] = sorted(i for i in sec["items"] if withheld(pulled, i))
        void = set(sec["void"])
        if sec.get("toefl"):
            right = sum(toefl_raw(self._q(cart, q), a)[0] for q, a in sec["answers"].items() if q not in void)
            lost = sum(toefl_raw(self._q(cart, q), None)[1] for q in void)
            sec["accuracy"] = right / max(1, (sec.get("raw_total") or sec["n"]) - lost)
        else:
            right = sum(grade(self._q(cart, q), a).correct for q, a in sec["answers"].items() if q not in void)
            sec["accuracy"] = right / max(1, sec["n"] - len(void & set(sec["items"])))
        last = state["current"] == len(state["sections"]) - 1
        if last:
            state["finished"] = True
            self._save(mid, state, finished=True)
            self._record_all(student, mid, state, observer)
        else:
            state["current"] += 1
            nxt = state["sections"][state["current"]]
            state["pause"] = {"after": sec["name"], "since": _now(), "timed_out": timed_out,
                              "break_seconds": sec.get("break_after") or 0,
                              "optional": nxt["name"] in FULL_EXAMS.get(state["cartridge"], {}).get("optional", [])}
            self._save(mid, state)
        return {"finished": last, "next_section": None if last else
                state["sections"][state["current"]]["name"],
                "break_seconds": 0 if last else sec.get("break_after") or 0}

    def _record_all(self, student: str, mid: str, state: dict, observer: Observer | None) -> None:
        for sec in state["sections"]:
            cart = self.cart_of(state, sec)
            void = self._void(sec)
            for qid in sec["items"]:
                if qid in sec["answers"] and qid not in void:       # a voided item is not evidence
                    q = self._q(cart, qid)
                    self.practice.record(student, cart, q, grade(q, sec["answers"][qid]),
                                         sec["seconds"].get(qid), mid, observer)

    # ------------------------------------------------------------------ results
    def _estimate(self, cart: Cartridge, responses: list[tuple[Question, bool]],
                  scale: tuple | None = None) -> dict | None:
        """MAP ability over this exam's responses (normal prior), with its standard error."""
        scale = scale or SCALES.get(cart.id)
        if not responses or scale is None:
            return None
        stats = self.practice._item_b(cart)
        items = [(stats.get(q.id, (ability.PRIOR_B.get(q.difficulty or "medium", 0),))[0],
                  self.practice._c(q), ok) for q, ok in responses]
        best, best_ll = 0.0, -1e18
        for k in range(-400, 401, 4):
            t = k / 100
            ll = -t * t / 2
            for b, c, ok in items:
                p = min(1 - 1e-9, max(1e-9, ability.p_correct(t, b, c)))
                ll += math.log(p if ok else 1 - p)
            if ll > best_ll:
                best, best_ll = t, ll
        info = 1.0
        for b, c, _ in items:
            p = ability.p_correct(best, b, c)
            q = 1 / (1 + math.exp(-(best - b)))
            info += ((1 - c) * q * (1 - q)) ** 2 / max(1e-9, p * (1 - p))
        se = 1 / math.sqrt(info)
        lo, hi, mid, per, rnd = scale
        to_scale = lambda t: min(hi, max(lo, round((mid + per * t) / rnd) * rnd))  # noqa: E731
        return {"estimate": to_scale(best), "range": [to_scale(best - 1.96 * se),
                                                      to_scale(best + 1.96 * se)],
                "scale": [lo, hi], "theta": round(best, 2), "se": round(se, 2),
                "note": "Practice estimate from your answers so far, not an official score."}

    @staticmethod
    def _score_key(sec: dict) -> str:
        cid = sec.get("cartridge") or ""
        if cid == "act_english":
            return "act_reading" if (sec.get("areas") or [""])[0].startswith("Reading") else "act_english"
        return cid

    def _full_score(self, state: dict, by_key: dict[str, tuple[Cartridge, list]]) -> dict:
        """Section estimates and the exam total, combined the way the real exam combines them."""
        parts = {}
        for key, (cart, responses) in by_key.items():
            est = self._estimate(cart, responses, FULL_SCALES.get(key))
            if est:
                parts[key] = est
        rule = state["spec"].get("total")
        total = None
        if rule == "raw":
            responses = [r for _k, (_c, rs) in by_key.items() for r in rs]
            by_part: dict[int, list[int]] = {}
            for q, ok in responses:
                by_part.setdefault((q.stimulus or {}).get("part", 0), []).append(int(ok))
            out = {"sections": {}, "total": None,
                   "raw": {"correct": sum(int(ok) for _q, ok in responses), "of": len(responses),
                           "by_part": [{"part": k, "correct": sum(v), "of": len(v)}
                                       for k, v in sorted(by_part.items())]},
                   "band": None, "band_note": IELTS_BAND_NOTE, "form": state["spec"].get("form"),
                   "note": "Raw score out of 40 from answer keys checked by code. Not an official IELTS result.",
                   "shortened": False}
            gone = self._withdrawn_count(state)
            if gone:
                full = sum(sec.get("full_n") or sec["n"] for sec in state["sections"])
                # a shortened raw score is never put on the full form's scale (no band, no x/40)
                out.update(shortened=True, withdrawn=gone, full_length=full,
                           note=f"Shortened form: raw score out of {len(responses)}, not {full}. {gone} "
                                f"question{'s were' if gone != 1 else ' was'} withdrawn for checking after "
                                "students reported a problem and not scored. This raw score is not comparable "
                                f"with a full {full}-question score and no band is given. Answer keys checked "
                                "by code. Not an official IELTS result.")
            return out
        if rule == "sum" and parts:
            lo = sum(p["scale"][0] for p in parts.values())
            hi = sum(p["scale"][1] for p in parts.values())
            se = math.sqrt(sum(((p["range"][1] - p["range"][0]) / 3.92) ** 2 for p in parts.values()))
            est = sum(p["estimate"] for p in parts.values())
            total = {"estimate": est, "range": [max(lo, round(est - 1.96 * se)), min(hi, round(est + 1.96 * se))],
                     "scale": [lo, hi]}
        elif rule == "mean_core":
            core = [parts[k] for k in ("act_english", "act_math", "act_reading") if k in parts]
            if len(core) == 3:
                est = half_up(sum(p["estimate"] for p in core) / 3)
                se = math.sqrt(sum(((p["range"][1] - p["range"][0]) / 3.92) ** 2 for p in core)) / 3
                total = {"estimate": est, "range": [max(1, round(est - 1.96 * se)), min(36, round(est + 1.96 * se))],
                         "scale": [1, 36]}
        elif rule == "gmat" and len(parts) == 3:
            # GMAT totals run 205-805 in steps of 10 from the three section scores; GMAC does not
            # publish the conversion, so the practice total is a linear map of the mean section.
            mean = sum(p["estimate"] for p in parts.values()) / 3
            se = math.sqrt(sum(((p["range"][1] - p["range"][0]) / 3.92) ** 2 for p in parts.values())) / 3
            to = lambda m: snap_gmat_total(205 + (m - 60) * 20)  # noqa: E731
            total = {"estimate": to(mean), "range": [to(mean - 1.96 * se), to(mean + 1.96 * se)],
                     "scale": [205, 805]}
        elif rule == "lsat":
            responses = [r for k, (c, rs) in by_key.items() for r in rs]
            cart = next(iter(by_key.values()))[0] if by_key else None
            if cart and responses:
                total = self._estimate(cart, responses, FULL_SCALES["lsat"])
                parts = {}
        out = {"sections": parts, "total": total,
               "note": "Practice estimate from your answers so far, not an official score. "
                       "Item difficulties are estimated from Prepzy practice data, not official forms."}
        return out

    def _toefl_results(self, state: dict, sections: list[dict]) -> dict:
        """Raw counts per section and per task type. Never a band: the pool is uncalibrated."""
        out: dict = {"band_estimate": None, "note": TOEFL_NO_BAND, "form": state["spec"].get("form"),
                     "section": state["spec"].get("section"), "stages": [], "shortened": False}
        gone = self._withdrawn_count(state)
        if gone:
            out.update(shortened=True, withdrawn=gone,
                       note=f"Shortened form: {gone} item{'s were' if gone != 1 else ' was'} withdrawn for "
                            "checking after students reported a problem and not scored, so these raw counts "
                            "are out of fewer points than Form A and are not comparable with a full form. "
                            + TOEFL_NO_BAND)
        for sec, row in zip(state["sections"], sections):
            cart = self.cart_of(state, sec)
            by_task: dict[str, list[int]] = {}
            void = self._void(sec)
            for qid in sec["items"]:
                if qid in void:
                    continue
                q = self._q(cart, qid)
                got, of = toefl_raw(q, sec["answers"].get(qid))
                tally = by_task.setdefault(q.task_type, [0, 0])
                tally[0] += got
                tally[1] += of
            right = sum(v[0] for v in by_task.values())
            total = sum(v[1] for v in by_task.values())
            row["correct"], row["of"] = right, total          # raw items, not screens
            out["stages"].append({"name": sec["name"], "route": sec.get("route"), "correct": right,
                                  "of": total, "full_of": sec.get("full_raw_total"),
                                  "withdrawn": len(sec.get("withdrawn") or ()) + len(void), "by_task": {k: {"correct": v[0], "of": v[1]}
                                                           for k, v in by_task.items()}})
        return out

    @_exclusive
    def results(self, student: str, mid: str) -> dict:
        state = self._load(student, mid)
        if not state["finished"]:
            raise MockError("finish the exam to see results")
        first = self.cart_of(state, state["sections"][0])
        review, responses, sections = [], [], []
        by_key: dict[str, tuple[Cartridge, list]] = {}
        attempt_rows = self.db.all("SELECT id, item_id FROM attempts WHERE student=? AND session=?",
                                   (student, mid))
        attempt_ids = {r["item_id"]: int(r["id"]) for r in attempt_rows}
        by_skill: dict[str, list[int]] = {}
        names: dict[str, str] = {}
        flagged_right = slow = rushed_wrong = 0
        for sec in state["sections"]:
            cart = self.cart_of(state, sec)
            if sec.get("skipped"):
                sections.append({"name": sec["name"], "correct": 0, "of": 0, "skipped": True,
                                 "route": None, "timed_out": False, "cartridge": cart.id})
                continue
            pace = PACE.get(cart.id, 90)
            n_right = 0
            void = self._void(sec)
            pulled = self.practice._pulled(cart.id)
            for qid in sec["items"]:
                q = self._q(cart, qid)
                resp = sec["answers"].get(qid)
                if qid in void:
                    # pulled before the section was submitted: shown, never scored or keyed
                    review.append({"id": qid, "cartridge": cart.id, "attempt_id": None,
                                   "section": sec["name"], "question": q.question,
                                   "choices": public(q)["choices"], "stimulus": _review_stimulus(q),
                                   "skill": q.skill, "skill_name": cart.skills[q.skill]["name"],
                                   "your_answer": resp, "answer_format": q.answer_format,
                                   "correct": None, "withdrawn": True, "correct_answer": "not scored",
                                   "why": WITHDRAWN_NOTE, "seconds": sec["seconds"].get(qid),
                                   "flagged": qid in sec["flags"], "solution": [], "faster_method": None,
                                   "twin_id": None})
                    continue
                g = grade(q, resp) if resp not in (None, "", []) else None
                ok = bool(g and g.correct)
                n_right += ok
                responses.append((q, ok))
                by_key.setdefault(self._score_key(sec), (cart, []))[1].append((q, ok))
                by_skill.setdefault(q.skill, []).append(int(ok))
                names[q.skill] = cart.skills[q.skill]["name"]
                secs = sec["seconds"].get(qid)
                flagged = qid in sec["flags"]
                flagged_right += flagged and ok
                slow += bool(secs and secs > 2 * pace)
                rushed_wrong += bool(secs and secs < 0.35 * pace and not ok)
                entry = {"id": qid, "cartridge": cart.id, "attempt_id": attempt_ids.get(qid),
                         "section": sec["name"], "question": q.question,
                         "choices": public(q)["choices"], "stimulus": _review_stimulus(q), "skill": q.skill,
                         "skill_name": cart.skills[q.skill]["name"], "your_answer": resp,
                         "answer_format": q.answer_format,
                         "correct": ok, "correct_answer": q.display_answer(), "seconds": secs,
                         "flagged": flagged, "solution": plain_explanations.solution(q),
                         "faster_method": q.faster_method}
                if (q.evidence or {}).get("transcript"):          # the exam is over: show what was said
                    entry["transcript"] = q.evidence["transcript"]
                if g and not ok:
                    entry.update(misconception=g.misconception, why=g.why,
                                 corrected_step=g.corrected_step)
                    t = twin_for(cart, q, misconception=g.misconception, pulled=pulled)
                    entry["twin_id"] = t.id if t else None
                review.append(entry)
            sections.append({"name": sec["name"], "correct": n_right,
                             "of": sec["n"] - len(void & set(sec["items"])),
                             "route": sec.get("route"), "timed_out": sec.get("timed_out", False),
                             "cartridge": cart.id,
                             "withdrawn": len(sec.get("withdrawn") or ()) + len(void)})
        mistakes = {}
        for e in review:
            if e.get("misconception"):
                m = misconceptions.get(e["misconception"])
                mistakes.setdefault(e["misconception"], {"name": m.name if m else
                                                         e["misconception"], "count": 0,
                                                         "stage": m.stage if m else None})
                mistakes[e["misconception"]]["count"] += 1
        skills = sorted(({"skill": s, "name": names[s], "correct": sum(v),
                          "of": len(v)} for s, v in by_skill.items()),
                        key=lambda x: x["correct"] / x["of"])
        habits = []
        if flagged_right >= 2:
            habits.append(f"You marked {flagged_right} questions you got right: trust your "
                          "first answer more and spend review time elsewhere.")
        if rushed_wrong >= 2:
            habits.append(f"{rushed_wrong} quick answers were wrong: slow down on the setup "
                          "line before choosing.")
        if slow >= 3:
            habits.append(f"{slow} questions took over twice the test pace: guess, mark and "
                          "come back rather than sink time.")
        toefl = None
        if state["kind"] == "toefl":
            toefl = self._toefl_results(state, sections)
        score = None
        if state["kind"] == "mock":
            score = self._estimate(first, responses)
        elif state["kind"] == "full":
            score = self._full_score(state, by_key)
        headline = (score or {}).get("total") if state["kind"] == "full" else score
        if headline and not state.get("score_cache"):
            # progress and the study planner read the headline estimate without re-scoring
            state["score_cache"] = {k: headline[k] for k in ("estimate", "range", "scale") if k in headline}
            self._save(mid, state)              # keeps the original finish time
        return {"id": mid, "kind": state["kind"], "exam": first.exam if state["kind"] != "full"
                else state["spec"].get("exam"), "cartridge": state["cartridge"],
                "score": score, "toefl": toefl, "sections": sections, "skills": skills,
                "extra_time": state.get("extra_time", 1.0),
                "mistake_patterns": sorted(mistakes.items(), key=lambda kv: -kv[1]["count"]),
                "habits": habits, "review": review, "withdrawn": self._withdrawn_count(state),
                "withdrawn_note": WITHDRAWN_NOTE if self._withdrawn_count(state) else None}


def _review_stimulus(q: Question) -> dict | None:
    """After the exam the full Listening script is shown as the transcript, even when a hosted
    recording kept the script out of the item the student saw during the test."""
    if (q.stimulus or {}).get("type") == "ielts_listening":
        return q.stimulus
    return public(q).get("stimulus")


# ---------------------------------------------------------------------- question sets

def _units(pool: list[Question], taken: set[str]) -> list[list[Question]]:
    """The pool as servable units: a single question, or a whole question set in order."""
    sets: dict[str, list[Question]] = {}
    out: list[list[Question]] = []
    for q in pool:
        if q.id in taken:
            continue
        if q.set_id:
            if q.set_id not in sets:
                sets[q.set_id] = []
                out.append(sets[q.set_id])
            sets[q.set_id].append(q)
        else:
            out.append([q])
    for members in sets.values():
        members.sort(key=lambda q: q.set_pos)
    return out


def _unit_level(unit: list[Question]) -> str:
    if len(unit) == 1:
        return unit[0].difficulty or "medium"
    mean = sum(LEVEL.get(q.difficulty or "medium", 1) for q in unit) / len(unit)
    return "easy" if mean < 0.67 else "hard" if mean > 1.33 else "medium"


def _sets_ok(pool: list[Question], fits: list[Question]) -> bool:
    """A pool filtered by 'recently seen' must not break sets apart: if it holds only some of a
    set's questions, fall back to the full pool."""
    have: dict[str, int] = {}
    full: dict[str, int] = {}
    for q in fits:
        if q.set_id:
            full[q.set_id] = full.get(q.set_id, 0) + 1
    for q in pool:
        if q.set_id:
            have[q.set_id] = have.get(q.set_id, 0) + 1
    return all(have[k] == full[k] for k in have)
