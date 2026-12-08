"""The learner intelligence layer: one model of the student across every exam (v0.15).

Until v0.14 every cartridge kept its own picture of the student: a GRE student who switched to
the GMAT started from nothing, although percentages are percentages on both. This module adds:

  SkillGraph    every cartridge skill mapped to an exam-independent concept (quant.percent,
                verbal.argument.assumption, logic.conditional, ...), with prerequisite edges.
                Evidence on a concept in one exam informs every exam that tests it.
  ConceptModel  per-concept mastery from the student's own attempts: a Beta posterior with a
                95% interval, recency-weighted, and a per-skill estimate that borrows (at half
                weight) from the same concept in other exams. Borrowed evidence is labelled.
  Goals         the student's target: exam, target score, test date, hours per week.
  StudyPlanner  a week-by-week plan to the test date (diagnose, build, simulate, taper) and
                today's three actions, recomputed from fresh evidence on every request, so the
                plan adapts as the student practises.
  Progress      demonstrable progress: weekly accuracy with Wilson intervals, mistakes fixed
                and reopened (recurrence rate with its bound), mastery over time, mock
                estimates over time, pace against the real exam, and an "improved" claim only
                when the interval for the change excludes zero.

Honesty rules (same as the rest of the product): every rate carries its interval; borrowed
evidence is shown as borrowed; the pace label ("comfortable", "stretch", "ambitious") is a
documented heuristic until Prepzy has outcome data to calibrate it, and says so.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

from prepzy_check import ability
from prepzy_check.cartridge import Cartridge
from prepzy_check.db import Store
from prepzy_check.impact import BLUEPRINTS
from prepzy_check.scoring import half_up, snap_gmat_total

# --------------------------------------------------------------------------- the skill graph
CONCEPTS: dict[str, dict[str, Any]] = {
    "quant.arithmetic": {"name": "Fractions, decimals and arithmetic", "prereq": []},
    "quant.percent": {"name": "Percentages and percent change", "prereq": ["quant.arithmetic"]},
    "quant.ratio": {"name": "Ratios, rates and proportions", "prereq": ["quant.arithmetic"]},
    "quant.linear": {"name": "Linear equations, systems and inequalities", "prereq": ["quant.arithmetic"]},
    "quant.quadratic": {"name": "Quadratics and polynomials", "prereq": ["quant.linear"]},
    "quant.functions": {"name": "Functions and their graphs", "prereq": ["quant.linear"]},
    "quant.exponents": {"name": "Exponents, roots and exponential models", "prereq": ["quant.arithmetic"]},
    "quant.statistics": {"name": "Mean, median, spread and data summaries", "prereq": ["quant.arithmetic"]},
    "quant.probability": {"name": "Probability and counting", "prereq": ["quant.ratio"]},
    "quant.number_properties": {"name": "Integers, divisibility and primes", "prereq": ["quant.arithmetic"]},
    "quant.geometry": {"name": "Triangles, angles, solids and trigonometry", "prereq": ["quant.linear"]},
    "quant.circles": {"name": "Circles", "prereq": ["quant.geometry"]},
    "quant.word_problems": {"name": "Word problems and modelling", "prereq": ["quant.linear", "quant.ratio"]},
    "quant.data_interpretation": {"name": "Reading tables, charts and graphs", "prereq": ["quant.percent", "quant.statistics"]},
    "quant.data_sufficiency": {"name": "Data sufficiency reasoning", "prereq": ["quant.linear"]},
    "verbal.reading.main_idea": {"name": "Main idea and purpose", "prereq": []},
    "verbal.reading.detail": {"name": "Details and evidence in a text", "prereq": []},
    "verbal.reading.inference": {"name": "Inference", "prereq": ["verbal.reading.detail"]},
    "verbal.reading.structure": {"name": "Structure, tone and rhetoric", "prereq": ["verbal.reading.main_idea"]},
    "verbal.reading.comparative": {"name": "Comparing and synthesizing texts", "prereq": ["verbal.reading.main_idea"]},
    "verbal.vocabulary": {"name": "Words in context and vocabulary", "prereq": []},
    "verbal.argument.assumption": {"name": "Assumptions in arguments", "prereq": ["verbal.reading.main_idea"]},
    "verbal.argument.strengthen_weaken": {"name": "Strengthening and weakening arguments", "prereq": ["verbal.argument.assumption"]},
    "verbal.argument.flaw": {"name": "Reasoning flaws and method", "prereq": ["verbal.argument.assumption"]},
    "verbal.argument.paradox": {"name": "Explaining discrepancies and evaluating arguments", "prereq": ["verbal.argument.assumption"]},
    "verbal.grammar.agreement": {"name": "Agreement, pronouns and verb forms", "prereq": []},
    "verbal.grammar.boundaries": {"name": "Sentence boundaries and punctuation", "prereq": []},
    "verbal.grammar.modifiers": {"name": "Modifiers and parallel structure", "prereq": ["verbal.grammar.agreement"]},
    "verbal.writing.rhetoric": {"name": "Organization, transitions and style", "prereq": []},
    "logic.conditional": {"name": "Conditional reasoning", "prereq": []},
    "science.data": {"name": "Interpreting scientific data", "prereq": ["quant.data_interpretation"]},
    "science.investigation": {"name": "Experimental design", "prereq": ["science.data"]},
    "science.models": {"name": "Evaluating models and viewpoints", "prereq": ["science.investigation"]},
}

_MAP: dict[str, str] = {
    # SAT Math
    "sat_math:linear_equations_one_variable": "quant.linear", "sat_math:linear_systems": "quant.linear",
    "sat_math:linear_functions": "quant.functions", "sat_math:linear_inequalities": "quant.linear",
    "sat_math:quadratics": "quant.quadratic", "sat_math:exponential_equations": "quant.exponents",
    "sat_math:nonlinear_functions": "quant.functions", "sat_math:equivalent_expressions": "quant.quadratic",
    "sat_math:percentages": "quant.percent", "sat_math:ratios_rates": "quant.ratio",
    "sat_math:center_spread": "quant.statistics", "sat_math:probability": "quant.probability",
    "sat_math:right_triangles": "quant.geometry", "sat_math:trigonometry": "quant.geometry",
    "sat_math:circles": "quant.circles", "sat_math:lines_angles": "quant.geometry",
    "sat_math:linear_equations_two_variables": "quant.linear", "sat_math:two_variable_data": "quant.statistics",
    "sat_math:inference_margin_of_error": "quant.statistics", "sat_math:statistical_claims": "quant.statistics",
    "sat_math:area_volume": "quant.geometry",
    # ACT Math
    "act_math:linear_equations": "quant.linear", "act_math:quadratics": "quant.quadratic",
    "act_math:functions": "quant.functions", "act_math:right_triangles": "quant.geometry",
    "act_math:statistics": "quant.statistics", "act_math:percentages": "quant.percent",
    "act_math:probability": "quant.probability", "act_math:area_volume": "quant.geometry",
    "act_math:number_quantity": "quant.exponents",
    # GRE Quant
    "gre_quant:fractions_percents": "quant.percent", "gre_quant:integers_divisibility": "quant.number_properties",
    "gre_quant:percent_change": "quant.percent", "gre_quant:primes_factors": "quant.number_properties",
    "gre_quant:algebraic_comparison": "quant.linear", "gre_quant:linear_equations": "quant.linear",
    "gre_quant:ratios_algebra": "quant.ratio", "gre_quant:quadratic_equations": "quant.quadratic",
    "gre_quant:circles": "quant.circles", "gre_quant:triangles": "quant.geometry", "gre_quant:solids": "quant.geometry",
    "gre_quant:quadrilaterals": "quant.geometry", "gre_quant:averages": "quant.statistics",
    "gre_quant:median_mode_range": "quant.statistics", "gre_quant:probability": "quant.probability",
    "gre_quant:statistics_sets": "quant.statistics", "gre_quant:word_problems_arithmetic": "quant.word_problems",
    "gre_quant:data_interpretation": "quant.data_interpretation",
    # GMAT
    "gmat_quant:percents": "quant.percent", "gmat_quant:ratios_rates": "quant.ratio",
    "gmat_quant:statistics": "quant.statistics", "gmat_quant:number_properties": "quant.number_properties",
    "gmat_quant:equations_inequalities": "quant.linear", "gmat_quant:exponents_roots": "quant.exponents",
    "gmat_quant:word_problems": "quant.word_problems",
    "gmat_di:ds_algebra": "quant.data_sufficiency", "gmat_di:ds_arithmetic": "quant.data_sufficiency",
    "gmat_di:di_table_analysis": "quant.data_interpretation", "gmat_di:di_graphics": "quant.data_interpretation",
    "gmat_di:di_two_part": "quant.linear", "gmat_di:di_msr": "quant.data_interpretation",
    "gmat_verbal:gmat.verbal.rc.main_idea": "verbal.reading.main_idea", "gmat_verbal:gmat.verbal.rc.detail": "verbal.reading.detail",
    "gmat_verbal:gmat.verbal.rc.inference": "verbal.reading.inference", "gmat_verbal:gmat.verbal.rc.structure": "verbal.reading.structure",
    "gmat_verbal:gmat.verbal.rc.application": "verbal.reading.inference",
    "gmat_verbal:gmat.verbal.cr.assumption": "verbal.argument.assumption",
    "gmat_verbal:gmat.verbal.cr.strengthen": "verbal.argument.strengthen_weaken",
    "gmat_verbal:gmat.verbal.cr.weaken": "verbal.argument.strengthen_weaken",
    "gmat_verbal:gmat.verbal.cr.evaluate": "verbal.argument.paradox", "gmat_verbal:gmat.verbal.cr.flaw": "verbal.argument.flaw",
    "gmat_verbal:gmat.verbal.cr.method": "verbal.argument.flaw", "gmat_verbal:gmat.verbal.cr.paradox": "verbal.argument.paradox",
    # LSAT
    "lsat:conditional_reasoning": "logic.conditional", "lsat:conditional_translation": "logic.conditional",
    "lsat:necessary_sufficient": "logic.conditional", "lsat:argument_form": "verbal.argument.flaw",
    "lsat:lsat.lr.assumption": "verbal.argument.assumption", "lsat:lsat.lr.strengthen": "verbal.argument.strengthen_weaken",
    "lsat:lsat.lr.weaken": "verbal.argument.strengthen_weaken", "lsat:lsat.lr.flaw": "verbal.argument.flaw",
    "lsat:lsat.lr.main_point": "verbal.reading.main_idea",
    "lsat:lsat.lr.sufficient_assumption": "verbal.argument.assumption", "lsat:lsat.lr.principle": "verbal.argument.flaw",
    "lsat:lsat.lr.parallel_flaw": "verbal.argument.flaw", "lsat:lsat.lr.method": "verbal.argument.flaw",
    "lsat:lsat.lr.inference": "verbal.reading.inference", "lsat:lsat.lr.strongly_supported": "verbal.reading.inference",
    "lsat:lsat.lr.paradox": "verbal.argument.paradox", "lsat:lsat.lr.role": "verbal.reading.structure",
    "lsat:lsat.lr.parallel": "verbal.argument.flaw", "lsat:lsat.lr.evaluate": "verbal.argument.strengthen_weaken",
    "lsat:lsat.rc.main_point": "verbal.reading.main_idea", "lsat:lsat.rc.detail": "verbal.reading.detail",
    "lsat:lsat.rc.inference": "verbal.reading.inference", "lsat:lsat.rc.structure": "verbal.reading.structure",
    "lsat:lsat.rc.attitude": "verbal.reading.structure", "lsat:lsat.rc.application": "verbal.reading.inference",
    "lsat:lsat.rc.reasoning": "verbal.argument.strengthen_weaken", "lsat:lsat.rc.words": "verbal.vocabulary",
    "lsat:lsat.rc.comparative": "verbal.reading.comparative", "lsat:lsat.rc.agreement": "verbal.reading.comparative",
    # GRE Verbal
    "gre_verbal:gre.verbal.reading_comprehension": "verbal.reading.inference",
    "gre_verbal:gre.verbal.text_completion": "verbal.vocabulary", "gre_verbal:gre.verbal.sentence_equivalence": "verbal.vocabulary",
    # SAT Reading and Writing
    "sat_rw:sat.rw.subject_verb_agreement": "verbal.grammar.agreement", "sat_rw:sat.rw.sentence_boundaries": "verbal.grammar.boundaries",
    "sat_rw:sat.rw.verb_tense": "verbal.grammar.agreement", "sat_rw:sat.rw.pronoun_agreement": "verbal.grammar.agreement",
    "sat_rw:sat.rw.modifier_placement": "verbal.grammar.modifiers", "sat_rw:sat.rw.info_ideas": "verbal.reading.detail",
    "sat_rw:sat.rw.central_ideas": "verbal.reading.main_idea", "sat_rw:sat.rw.command_evidence_text": "verbal.reading.detail",
    "sat_rw:sat.rw.command_evidence_quant": "quant.data_interpretation", "sat_rw:sat.rw.inferences": "verbal.reading.inference",
    "sat_rw:sat.rw.words_context": "verbal.vocabulary", "sat_rw:sat.rw.text_structure": "verbal.reading.structure",
    "sat_rw:sat.rw.cross_text": "verbal.reading.comparative", "sat_rw:sat.rw.rhetorical_synthesis": "verbal.writing.rhetoric",
    "sat_rw:sat.rw.transitions": "verbal.writing.rhetoric", "sat_rw:sat.rw.punctuation": "verbal.grammar.boundaries",
    # ACT English, Reading, Science
    "act_english:act.english.topic_development": "verbal.writing.rhetoric", "act_english:act.english.organization": "verbal.writing.rhetoric",
    "act_english:act.english.precision_concision": "verbal.writing.rhetoric", "act_english:act.english.style_tone": "verbal.writing.rhetoric",
    "act_english:act.english.sentence_formation": "verbal.grammar.boundaries", "act_english:act.english.punctuation": "verbal.grammar.boundaries",
    "act_english:act.english.usage": "verbal.grammar.agreement", "act_english:act.reading.key_ideas": "verbal.reading.main_idea",
    "act_english:act.reading.craft_structure": "verbal.reading.structure", "act_english:act.reading.integration": "verbal.reading.comparative",
    "act_science:act.science.data_representation": "science.data", "act_science:act.science.research_summaries": "science.investigation",
    "act_science:act.science.conflicting_viewpoints": "science.models",
}

# The exams a goal can name: which cartridges make up the scored test, and how its total is formed. Prepzy is
# maths-only, so each exam is its maths section and a goal is on that section's own scale.
EXAMS: dict[str, dict[str, Any]] = {
    "sat": {"name": "SAT", "sections": ["sat_math"], "scale": (200, 800), "total": "sum", "full": None},
    "gre": {"name": "GRE", "sections": ["gre_quant"], "scale": (130, 170), "total": "single", "full": None},
    "gmat": {"name": "GMAT", "sections": ["gmat_quant"], "scale": (60, 90), "total": "single", "full": None},
}
SECTION_SCALE = {"sat_math": (200, 800, 500, 100), "gre_quant": (130, 170, 150, 6), "gmat_quant": (60, 90, 75, 5)}
BORROW = 0.5           # weight of evidence borrowed from the same concept in another exam
HALF_LIFE_DAYS = 30.0  # older answers count for less


def concept_of(cartridge_id: str, skill: str) -> str:
    """The exam-independent concept a cartridge skill tests (exam-specific if unmapped)."""
    return _MAP.get(f"{cartridge_id}:{skill}", f"{cartridge_id}.{skill}")


def concept_name(cid: str) -> str:
    return CONCEPTS.get(cid, {}).get("name", cid.split(".", 1)[-1].replace("_", " "))


def graph(cartridges: dict[str, Cartridge]) -> dict[str, Any]:
    """The skill graph as data: concepts, their prerequisite edges and the exams' skills on each."""
    nodes: dict[str, dict[str, Any]] = {}
    for cid, cart in cartridges.items():
        for skill, meta in cart.skills.items():
            c = concept_of(cid, skill)
            node = nodes.setdefault(c, {"id": c, "name": concept_name(c),
                                        "prereq": CONCEPTS.get(c, {}).get("prereq", []), "skills": []})
            node["skills"].append({"cartridge": cid, "exam": cart.exam, "skill": skill, "name": meta["name"]})
    shared = sum(1 for n in nodes.values() if len({s["exam"] for s in n["skills"]}) > 1)
    return {"concepts": sorted(nodes.values(), key=lambda n: n["id"]), "shared_across_exams": shared}


# --------------------------------------------------------------------------- statistics
def wilson(k: float, n: float, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def diff_interval(k1: int, n1: int, k2: int, n2: int, z: float = 1.96) -> tuple[float, float, float]:
    """Difference p2 - p1 with Newcombe's hybrid-score 95% interval."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(k1, n1, z)
    l2, u2 = wilson(k2, n2, z)
    d = p2 - p1
    lo = d - math.sqrt((p2 - l2) ** 2 + (u1 - p1) ** 2)
    hi = d + math.sqrt((u2 - p2) ** 2 + (p1 - l1) ** 2)
    return d, lo, hi


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _age_days(at: str, now: datetime) -> float:
    t = datetime.fromisoformat(at.replace(" ", "T"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return max(0.0, (now - t).total_seconds() / 86400)


@dataclass(frozen=True)
class Estimate:
    mean: float
    low: float
    high: float
    evidence: float           # effective number of answers
    own: float                # of which from this exam's own skill
    borrowed: float           # of which borrowed from the same concept elsewhere

    def as_dict(self) -> dict[str, Any]:
        return {"mastery": round(self.mean, 3), "interval": [round(self.low, 3), round(self.high, 3)],
                "evidence": round(self.evidence, 1), "own_evidence": round(self.own, 1),
                "borrowed_evidence": round(self.borrowed, 1)}


class ConceptMappings:
    """SME sign-off for cross-exam concept mappings (v0.22.1, Round 2; migration 0019).

    A mapping is one entry of _MAP: "<cartridge>:<skill>" -> concept. Evidence crosses exams only through
    mappings whose LATEST review approved exactly the concept the map names today; an unreviewed, rejected or
    since-changed mapping keeps its skill's evidence inside its own exam."""

    def __init__(self, store: Store) -> None:
        self.db = store

    @staticmethod
    def mapped() -> dict[str, str]:
        return dict(_MAP)

    def _latest(self) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for r in self.db.all("SELECT id, mapping, concept, decision, reviewer, note, at FROM concept_mapping_reviews "
                             "ORDER BY id"):
            out[r["mapping"]] = dict(r)
        return out

    def approved(self) -> set[str]:
        return {m for m, r in self._latest().items()
                if r["decision"] == "approved" and _MAP.get(m) == r["concept"]}

    def listing(self, cartridges: dict[str, Cartridge]) -> list[dict[str, Any]]:
        latest = self._latest()
        rows = []
        for m, concept in sorted(_MAP.items()):
            cid, skill = m.split(":", 1)
            cart = cartridges.get(cid)
            if cart is None or skill not in cart.skills:
                continue
            r = latest.get(m)
            stale = r is not None and r["concept"] != concept
            status = "unreviewed" if r is None else "stale" if stale else r["decision"]
            shared = sorted({k.split(":", 1)[0] for k, c in _MAP.items() if c == concept and k != m})
            rows.append({"mapping": m, "cartridge": cid, "exam": cart.exam, "skill": skill,
                         "skill_name": cart.skills[skill]["name"], "concept": concept, "concept_name": concept_name(concept),
                         "shared_with": shared, "status": status,
                         "review": None if r is None else {k: r[k] for k in ("decision", "concept", "reviewer", "note", "at")}})
        return rows

    def review(self, mapping: str, decision: str, reviewer: str, note: str | None = None) -> dict[str, Any]:
        if mapping not in _MAP:
            raise KeyError(mapping)
        if decision not in ("approved", "rejected"):
            raise ValueError("decision must be approved or rejected")
        note = (note or "").strip()[:500] or None
        if decision == "rejected" and not note:
            raise ValueError("say why the mapping is rejected")
        with self.db.tx() as c:
            c.execute("INSERT INTO concept_mapping_reviews (mapping, concept, decision, reviewer, note) "
                      "VALUES (?,?,?,?,?)", (mapping, _MAP[mapping], decision, reviewer, note))
        return {"mapping": mapping, "concept": _MAP[mapping], "decision": decision}


class ConceptModel:
    """Mastery per concept and per skill from the attempts log (no separate state to drift).

    Cross-exam pooling and borrowing go only through SME-approved mappings (ConceptMappings): an unapproved skill
    is its own exam-specific concept, so it neither lends nor borrows evidence."""

    def __init__(self, store: Store, cartridges: dict[str, Cartridge],
                 mappings: ConceptMappings | None = None) -> None:
        self.db, self.carts = store, cartridges
        self.mappings = mappings or ConceptMappings(store)

    def _concept_fn(self):
        """concept_of restricted to approved mappings (an unapproved skill is its own exam-specific concept)."""
        ok = self.mappings.approved()
        return lambda cid, skill: concept_of(cid, skill) if f"{cid}:{skill}" in ok else f"{cid}.{skill}"

    def _tallies(self, student: str, now: datetime | None = None) -> dict[tuple[str, str], list[float]]:
        """{(cartridge, skill): [weighted correct, weighted answers, raw answers]}"""
        now = now or _now()
        out: dict[tuple[str, str], list[float]] = {}
        for r in self.db.all("SELECT cartridge, skill, correct, at FROM attempts WHERE student=? "
                             "AND skill IS NOT NULL AND cartridge IS NOT NULL", (student,)):
            w = 0.5 ** (_age_days(r["at"], now) / HALF_LIFE_DAYS)
            t = out.setdefault((r["cartridge"], r["skill"]), [0.0, 0.0, 0.0])
            t[0] += w * r["correct"]
            t[1] += w
            t[2] += 1
        return out

    @staticmethod
    def _beta(k: float, n: float) -> tuple[float, float, float]:
        a, b = 1 + k, 1 + (n - k)                  # uniform prior
        mean = a / (a + b)
        lo, hi = wilson(k, n) if n > 0 else (0.0, 1.0)
        return mean, lo, hi

    def concepts(self, student: str) -> dict[str, dict[str, Any]]:
        concept_of = self._concept_fn()               # noqa: F811  (approved mappings only)
        by: dict[str, list[float]] = {}
        exams: dict[str, set[str]] = {}
        for (cid, skill), (k, n, raw) in self._tallies(student).items():
            c = concept_of(cid, skill)
            t = by.setdefault(c, [0.0, 0.0, 0.0])
            t[0] += k
            t[1] += n
            t[2] += raw
            if cid in self.carts:
                exams.setdefault(c, set()).add(self.carts[cid].exam)
        out = {}
        for c, (k, n, raw) in by.items():
            mean, lo, hi = self._beta(k, n)
            out[c] = {"concept": c, "name": concept_name(c), "mastery": round(mean, 3),
                      "interval": [round(lo, 3), round(hi, 3)], "answers": int(raw),
                      "exams": sorted(exams.get(c, set()))}
        return out

    def skill_estimates(self, student: str, cartridge_id: str) -> dict[str, Estimate]:
        """Per skill of one cartridge: its own evidence plus BORROW × the same concept's
        evidence from other cartridges (a GRE percent answer counts half for GMAT percents)."""
        cart = self.carts[cartridge_id]
        concept_of = self._concept_fn()               # noqa: F811  (approved mappings only)
        tall = self._tallies(student)
        by_concept: dict[str, list[float]] = {}
        for (cid, skill), (k, n, _) in tall.items():
            if cid == cartridge_id:
                continue
            c = concept_of(cid, skill)
            t = by_concept.setdefault(c, [0.0, 0.0])
            t[0] += k
            t[1] += n
        out = {}
        for skill in cart.skills:
            k, n, _ = tall.get((cartridge_id, skill), [0.0, 0.0, 0.0])
            bk, bn = by_concept.get(concept_of(cartridge_id, skill), [0.0, 0.0])
            K, N = k + BORROW * bk, n + BORROW * bn
            mean, lo, hi = self._beta(K, N)
            out[skill] = Estimate(mean, lo, hi, N, n, BORROW * bn)
        return out


# --------------------------------------------------------------------------- goals
GOALS_SCHEMA = ("CREATE TABLE IF NOT EXISTS goals (student TEXT PRIMARY KEY, exam TEXT NOT NULL, "
                "target REAL, test_date TEXT, hours_per_week REAL NOT NULL DEFAULT 6, "
                "updated TEXT NOT NULL DEFAULT (datetime('now')))")


EXAM_GOALS_SCHEMA = ("CREATE TABLE IF NOT EXISTS exam_goals (student TEXT NOT NULL, exam TEXT NOT NULL, target REAL, "
                     "test_date TEXT, hours_per_week REAL NOT NULL DEFAULT 6, "
                     "updated TEXT NOT NULL DEFAULT (datetime('now')), PRIMARY KEY (student, exam))")


def goal_exam(name: str | None) -> str | None:
    """A goal's exam key ('sat') from either the key itself or a section cartridge on the profile ('sat_math')."""
    if not name:
        return None
    if name in EXAMS:
        return name
    return next((k for k, v in EXAMS.items() if name in v["sections"]), None)


class GoalError(ValueError):
    pass


class Goals:
    def __init__(self, store: Store) -> None:
        self.db = store
        with self.db.tx() as c:
            c.execute(GOALS_SCHEMA)
            c.execute(EXAM_GOALS_SCHEMA)       # migration 0040 creates it too; kept here for bare test stores

    def get(self, student: str, exam: str | None = None) -> dict[str, Any] | None:
        """The goal for `exam`, or the active goal (the exam the student last set a goal for) when no exam is given.
        A goal set for one exam never answers for another: a GRE plan never inherits the SAT date."""
        if exam is None:
            row = self.db.one("SELECT exam, target, test_date, hours_per_week, updated FROM goals WHERE student=?",
                              (student,))
            return dict(row) if row else None
        row = self.db.one("SELECT exam, target, test_date, hours_per_week, updated FROM exam_goals "
                          "WHERE student=? AND exam=?", (student, exam))
        return dict(row) if row else None

    def all(self, student: str) -> dict[str, dict[str, Any]]:
        return {r["exam"]: dict(r) for r in self.db.all(
            "SELECT exam, target, test_date, hours_per_week, updated FROM exam_goals WHERE student=?", (student,))}

    def set(self, student: str, exam: str, target: float | None, test_date: str | None,
            hours_per_week: float, today: date | None = None) -> dict[str, Any]:
        spec = EXAMS.get(exam)
        if spec is None:
            raise GoalError("unknown exam")
        if target is not None:
            if spec["scale"] is None:
                raise GoalError(f"{spec['name']} practice is not converted to a band yet, so a target score cannot be tracked")
            lo, hi = spec["scale"]
            if not lo <= float(target) <= hi:
                raise GoalError(f"target must be between {lo} and {hi}")
        if test_date is not None:
            try:
                d = date.fromisoformat(test_date)
            except ValueError as exc:
                raise GoalError("test date must be YYYY-MM-DD") from exc
            if d <= (today or date.today()):
                raise GoalError("test date must be in the future")
            if d > (today or date.today()) + timedelta(days=730):
                raise GoalError("test date must be within two years")
        if not 1 <= float(hours_per_week) <= 60:
            raise GoalError("hours per week must be between 1 and 60")
        with self.db.tx() as c:
            c.execute("INSERT INTO goals(student, exam, target, test_date, hours_per_week, updated) "
                      "VALUES (?,?,?,?,?,datetime('now')) ON CONFLICT(student) DO UPDATE SET exam=excluded.exam, "
                      "target=excluded.target, test_date=excluded.test_date, "
                      "hours_per_week=excluded.hours_per_week, updated=excluded.updated",
                      (student, exam, target, test_date, float(hours_per_week)))
            c.execute("INSERT INTO exam_goals(student, exam, target, test_date, hours_per_week, updated) "
                      "VALUES (?,?,?,?,?,datetime('now')) ON CONFLICT(student, exam) DO UPDATE SET "
                      "target=excluded.target, test_date=excluded.test_date, "
                      "hours_per_week=excluded.hours_per_week, updated=excluded.updated",
                      (student, exam, target, test_date, float(hours_per_week)))
        return self.get(student) or {}


# --------------------------------------------------------------------------- planning
PHASES = ("diagnose", "build", "simulate", "taper")


def _theta_to_scale(theta: float, scale: tuple) -> float:
    lo, hi, mid, per = scale
    return min(hi, max(lo, mid + per * theta))


class StudyPlanner:
    def __init__(self, store: Store, cartridges: dict[str, Cartridge], model: ConceptModel, goals: Goals) -> None:
        self.db, self.carts, self.model, self.goals = store, cartridges, model, goals

    # -------------------------------------------------- where the student is now
    def current(self, student: str, exam: str) -> dict[str, Any]:
        spec = EXAMS[exam]
        if spec["full"] and self._has("mocks"):
            row = self.db.one("SELECT id FROM mocks WHERE student=? AND cartridge=? AND finished IS NOT NULL "
                              "ORDER BY finished DESC LIMIT 1", (student, spec["full"]))
            if row is not None:
                state = json.loads(self.db.one("SELECT state FROM mocks WHERE id=?", (row["id"],))["state"])
                total = state.get("score_cache")
                if total:
                    return {"source": "full_mock", "mock_id": row["id"], **total}
        if spec["scale"] is None:
            return {"source": "none", "estimate": None, "range": None,
                    "note": f"{spec['name']} practice is not converted to a band until calibrated."}
        parts, ses, answers = [], [], 0
        for cid in spec["sections"]:
            r = self.db.one("SELECT theta, n FROM ability WHERE student=? AND scope=?", (student, f"exam:{cid}"))
            theta, n = (r["theta"], r["n"]) if r else (0.0, 0)
            answers += n
            sc = SECTION_SCALE.get(cid)
            if sc is None:
                continue
            se = 1 / math.sqrt(1 + 0.25 * n)      # rough: about 0.25 Fisher information per answer
            parts.append((_theta_to_scale(theta, sc), sc, se))
            ses.append(se)
        if not parts:
            return {"source": "none", "estimate": None, "range": None}
        if spec["total"] == "sum":
            est = sum(p[0] for p in parts)
            half = 1.96 * math.sqrt(sum((p[1][3] * p[2]) ** 2 for p in parts))
        elif spec["total"] in ("mean", "single"):
            est = sum(p[0] for p in parts) / len(parts)
            half = 1.96 * math.sqrt(sum((p[1][3] * p[2]) ** 2 for p in parts)) / len(parts)
        else:                                       # gmat: three 60-90 sections -> 205-805
            mean = sum(p[0] for p in parts) / len(parts)
            est = 205 + (mean - 60) * 20
            half = 1.96 * 20 * math.sqrt(sum((p[1][3] * p[2]) ** 2 for p in parts)) / len(parts)
        lo, hi = spec["scale"]
        rnd = 10 if spec["total"] == "sum" and hi > 400 else 1
        if spec["total"] == "gmat":
            r = snap_gmat_total                   # GMAT totals end in 5 (205, 215, ... 805)
        else:
            r = lambda v: min(hi, max(lo, half_up(v / rnd) * rnd))  # noqa: E731
        return {"source": "practice" if answers else "prior", "estimate": r(est), "range": [r(est - half), r(est + half)],
                "answers": answers,
                "note": "Practice estimate from your answers so far, not an official score."
                        + (" No answers yet: this is the starting assumption." if not answers else "")}

    # -------------------------------------------------- what matters most
    def priorities(self, student: str, exam: str) -> list[dict[str, Any]]:
        out = []
        cons = self.model.concepts(student)
        concept_of = self.model._concept_fn()          # noqa: F811  (prerequisites only via approved mappings)
        for cid in EXAMS[exam]["sections"] + EXAMS[exam].get("extra", []):
            cart = self.carts.get(cid)
            if cart is None:
                continue
            _, shares, _ = BLUEPRINTS.get(cid, (0, {}, ""))
            areas = list(cart.content_areas)
            if not shares:
                shares = {a: 1 / len(areas) for a in areas}
            per_area = {a: sum(1 for m in cart.skills.values() if m["content_area"] == a) for a in areas}
            est = self.model.skill_estimates(student, cid)
            n_sections = len(EXAMS[exam]["sections"])
            for skill, meta in cart.skills.items():
                if not any(q.skill == skill for q in cart.questions.values()):
                    continue
                weight = shares.get(meta["content_area"], 0) / max(1, per_area.get(meta["content_area"], 1)) / n_sections
                e = est[skill]
                concept = concept_of(cid, skill)
                blocked = [p for p in CONCEPTS.get(concept, {}).get("prereq", [])
                           if cons.get(p, {}).get("mastery", 1.0) < 0.6 and cons.get(p, {}).get("answers", 0) >= 5]
                out.append({"cartridge": cid, "skill": skill, "name": meta["name"], "area": meta["content_area"],
                            "concept": concept, "concept_name": concept_name(concept),
                            "gain": round(weight * (1 - e.mean), 4), **e.as_dict(),
                            "uncertain": e.high - e.low > 0.35, "foundation_first": blocked})
        out.sort(key=lambda x: -x["gain"])
        return out

    # -------------------------------------------------- the plan
    def exam_of(self, student: str) -> str | None:
        """The exam the student is working on now: the one on their profile, else the one they last set a goal for."""
        row = self.db.one("SELECT exam FROM accounts WHERE id=?", (student,)) if self._has("accounts") else None
        ex = goal_exam(row["exam"]) if row is not None else None
        if ex:
            return ex
        g = self.goals.get(student)
        return g["exam"] if g else None

    def plan(self, student: str, today: date | None = None, from_learning=None,
             exam: str | None = None) -> dict[str, Any]:
        exam = goal_exam(exam) or self.exam_of(student)
        goal = self.goals.get(student, exam) if exam else None
        if goal is None:
            return {"goal": None, "needs_goal": True, "exam_id": exam,
                    "exam": EXAMS[exam]["name"] if exam else None,
                    "message": (f"Set your {EXAMS[exam]['name']} test date, target score and weekly hours to get a plan."
                                if exam else "Set your exam, target score, test date and weekly hours to get a plan.")}
        today = today or date.today()
        exam = goal["exam"]
        spec = EXAMS[exam]
        cur = self.current(student, exam)
        prio = self.priorities(student, exam)
        test = date.fromisoformat(goal["test_date"]) if goal.get("test_date") else today + timedelta(weeks=12)
        real_days = (test - today).days
        passed = bool(goal.get("test_date")) and real_days < 0
        days = max(1, real_days)                      # the schedule below needs at least one day
        weeks = max(1, math.ceil(days / 7))
        minutes_week = round(goal["hours_per_week"] * 60)
        pace = None
        if goal.get("target") is not None and cur.get("estimate") is not None and spec["scale"]:
            lo, hi = spec["scale"]
            gap = goal["target"] - cur["estimate"]
            per_week = gap / weeks
            frac = per_week / (hi - lo)
            label = ("already there" if gap <= 0 else "comfortable" if frac <= 0.005 else
                     "stretch" if frac <= 0.012 else "ambitious")
            pace = {"gap": round(gap, 1), "weeks": weeks, "per_week": round(per_week, 1), "label": label,
                    "note": "Pace labels are a planning heuristic (points needed per week as a share of the "
                            "score range), not a prediction; they will be calibrated against real outcomes."}
        n_diag = sum(1 for p in prio if p["evidence"] < 5)
        diagnose_weeks = 1 if n_diag > len(prio) / 2 and weeks > 3 else 0
        taper = 1 if weeks >= 3 else 0
        simulate_from = max(diagnose_weeks, weeks - max(1, round(weeks * 0.3)) - taper)
        plan_weeks = []
        focus = [p for p in prio if p["mastery"] < 0.85]
        if not focus:
            focus = prio
        for w in range(min(weeks, 26)):
            phase = ("diagnose" if w < diagnose_weeks else "taper" if w >= weeks - taper and taper else
                     "simulate" if w >= simulate_from else "build")
            if phase == "diagnose":
                split = {"adaptive practice": .7, "fix mistakes": .2, "review": .1}
            elif phase == "build":
                split = {"weak skills": .5, "fix mistakes": .25, "review": .15, "timed sets": .1}
            elif phase == "simulate":
                split = {"full-length simulation": .4, "fix mistakes": .25, "weak skills": .25, "review": .1}
            else:
                split = {"light review": .5, "fix mistakes": .3, "rest and logistics": .2}
            start = today + timedelta(weeks=w)
            week_focus = [f"{x['name']} ({self.carts[x['cartridge']].exam})" for x in focus[(w * 2) % max(1, len(focus)):][:3]] \
                if phase in ("build", "simulate") else []
            mock = spec["full"] is not None and phase == "simulate" and (weeks - taper - w) % 2 == 1 or \
                (phase == "taper" and spec["full"] is not None and days > 6)
            plan_weeks.append({"week": w + 1, "starts": start.isoformat(), "phase": phase,
                               "minutes": {k: round(minutes_week * v) for k, v in split.items()},
                               "focus": week_focus, "full_mock": bool(mock)})
        actions = self.today(student, exam, prio, from_learning)
        return {"goal": goal, "exam": spec["name"], "exam_id": exam, "current": cur, "pace": pace,
                "days_to_test": max(0, real_days), "test_date_passed": passed,
                **({"message": "Your test date has passed. Set a new date in your goal to get a plan for your next test; "
                               "until then this is a one-week review."} if passed else {}),
                "weeks": plan_weeks, "priorities": prio[:8], "today": actions,
                "adapts": "The plan is recomputed from your latest answers every time you open it."}

    def today(self, student: str, exam: str, prio: list[dict[str, Any]], from_learning=None) -> list[dict[str, Any]]:
        acts: list[dict[str, Any]] = []
        due = 0
        for cid in EXAMS[exam]["sections"] + EXAMS[exam].get("extra", []):
            row = self.db.one("SELECT COUNT(*) n FROM mistakes WHERE student=? AND cartridge=? AND state IN "
                              "('detected','diagnosed','practising','reopened','review_due')", (student, cid)) \
                if self._has("mistakes") else None
            due += row["n"] if row else 0
        if due:
            acts.append({"kind": "fix", "title": f"Fix {min(due, 3)} of your {due} open mistakes",
                         "why": "A named mistake is worth fixing before it repeats on test day.",
                         "minutes": 15, "link": "#fix"})
        for p in prio:
            if p["foundation_first"]:
                f = p["foundation_first"][0]
                acts.append({"kind": "foundation", "title": f"Shore up {concept_name(f)} first",
                             "why": f"{p['name']} builds on it, and your answers show it is not secure yet.",
                             "minutes": 15, "link": f"#practice/{p['cartridge']}"})
                break
        for p in prio[:3]:
            if len(acts) >= 3:
                break
            tag = "Find your level in" if p["evidence"] < 5 else "Practise"
            acts.append({"kind": "practice", "title": f"{tag} {p['name']}",
                         "why": (f"Worth the most points for you right now (mastery {round(p['mastery'] * 100)}%, "
                                 f"interval {round(p['interval'][0] * 100)}–{round(p['interval'][1] * 100)}%)."
                                 + (" Includes evidence carried over from another exam." if p["borrowed_evidence"] else "")),
                         "minutes": 20, "link": f"#practice/{p['cartridge']}/{p['skill']}"})
        return acts[:3]

    def _has(self, table: str) -> bool:
        return self.db.one("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)) is not None


# --------------------------------------------------------------------------- progress
class Progress:
    def __init__(self, store: Store, cartridges: dict[str, Cartridge]) -> None:
        self.db, self.carts = store, cartridges

    def report(self, student: str, cartridges: list[str] | None = None, weeks: int = 12,
               now: datetime | None = None) -> dict[str, Any]:
        now = now or _now()
        cids = cartridges or sorted(self.carts)
        marks = ",".join("?" * len(cids))
        rows = self.db.all(f"SELECT cartridge, correct, seconds, at FROM attempts WHERE student=? AND cartridge IN ({marks}) "
                           "ORDER BY id", (student, *cids))
        start = (now - timedelta(weeks=weeks)).date()
        start -= timedelta(days=start.weekday())
        series = []
        for w in range(weeks + 1):
            ws = start + timedelta(weeks=w)
            we = ws + timedelta(days=7)
            sub = [r for r in rows if ws.isoformat() <= r["at"][:10] < we.isoformat()]
            k, n = sum(r["correct"] for r in sub), len(sub)
            lo, hi = wilson(k, n)
            series.append({"week": ws.isoformat(), "answered": n, "correct": k,
                           "accuracy": round(k / n, 3) if n else None,
                           "interval": [round(lo, 3), round(hi, 3)] if n else None})
        improvement = None
        if len(rows) >= 40:
            m = min(50, len(rows) // 2)
            first, last = rows[:m], rows[-m:]
            k1, k2 = sum(r["correct"] for r in first), sum(r["correct"] for r in last)
            d, lo, hi = diff_interval(k1, m, k2, m)
            improvement = {"first": {"correct": k1, "of": m}, "latest": {"correct": k2, "of": m},
                           "change": round(d, 3), "interval": [round(lo, 3), round(hi, 3)],
                           "verdict": "improved" if lo > 0 else "declined" if hi < 0 else "not yet clear",
                           "note": "Compares your first and latest answers; question difficulty can differ, so "
                                   "mock estimates below are the better yardstick."}
        mistakes = {"open": 0, "mastered": 0, "reopened": 0, "recurrence": None}
        if self.db.one("SELECT name FROM sqlite_master WHERE type='table' AND name='mistakes'"):
            agg = self.db.one(f"SELECT SUM(CASE WHEN state IN ('detected','diagnosed','practising','reopened','review_due') "
                              f"THEN 1 ELSE 0 END) o, SUM(CASE WHEN mastered_at IS NOT NULL THEN 1 ELSE 0 END) m, "
                              f"SUM(reopened) r FROM mistakes WHERE student=? "
                              f"AND cartridge IN ({marks})", (student, *cids))
            o, mm, rr = int(agg["o"] or 0), int(agg["m"] or 0), int(agg["r"] or 0)
            mistakes.update(open=o, mastered=mm, reopened=rr)
            ever = mm + rr
            if ever:
                lo, hi = wilson(rr, ever)
                mistakes["recurrence"] = {"rate": round(rr / ever, 3), "interval": [round(lo, 3), round(hi, 3)],
                                          "of": ever}
            timeline = self.db.all(f"SELECT substr(mastered_at,1,10) d, COUNT(*) n FROM mistakes WHERE student=? "
                                   f"AND mastered_at IS NOT NULL AND cartridge IN ({marks}) GROUP BY d ORDER BY d",
                                   (student, *cids))
            total = 0
            mistakes["mastered_over_time"] = []
            for t in timeline:
                total += t["n"]
                mistakes["mastered_over_time"].append({"date": t["d"], "total": total})
        mocks = []
        has_mocks = self.db.one("SELECT name FROM sqlite_master WHERE type='table' AND name='mocks'")
        for r in (self.db.all("SELECT id, cartridge, kind, finished, state FROM mocks WHERE student=? AND finished "
                              "IS NOT NULL ORDER BY finished", (student,)) if has_mocks else []):
            st = json.loads(r["state"])
            cached = st.get("score_cache")
            if cached:
                mocks.append({"id": r["id"], "exam": r["cartridge"], "kind": r["kind"], "date": r["finished"][:10],
                              "estimate": cached.get("estimate"), "range": cached.get("range")})
        from prepzy_check.practice import PACE
        pace = []
        for cid in cids:
            secs = sorted(r["seconds"] for r in rows if r["cartridge"] == cid and r["seconds"])
            if len(secs) >= 5 and cid in PACE:
                med = secs[len(secs) // 2]
                pace.append({"cartridge": cid, "median_seconds": round(med, 1), "exam_pace_seconds": round(PACE[cid], 1),
                             "verdict": "faster than test pace" if med < 0.9 * PACE[cid] else
                             "slower than test pace" if med > 1.1 * PACE[cid] else "on test pace"})
        k, n = sum(r["correct"] for r in rows), len(rows)
        lo, hi = wilson(k, n)
        return {"total": {"answered": n, "correct": k, "accuracy": round(k / n, 3) if n else None,
                          "interval": [round(lo, 3), round(hi, 3)] if n else None},
                "weekly": series, "improvement": improvement, "mistakes": mistakes, "mocks": mocks, "pace": pace,
                "note": "Every rate is shown with its 95% interval; small samples have wide intervals."}
