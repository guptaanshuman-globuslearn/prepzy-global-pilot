"""Where the points are: score impact, readiness and a daily plan.

Students ask two questions no answer key answers: "what is costing me the most points?" and
"am I ready?". This module answers both from the skill profile and each exam's blueprint, and
turns them into a short plan: fix these patterns (with verified twin questions), practise
these skills, recheck these mastered ones.

Blueprints: SAT shares come from the College Board's digital SAT Math specification
(operational questions per domain: Algebra 13-15, Advanced Math 13-15, PSDA 5-7, Geometry and
Trigonometry 5-7, of 40). ACT shares follow ACT's published reporting-category ranges and are
approximate for the enhanced test. GRE and GMAT do not publish per-area counts, so their areas
are weighted equally and marked as estimates. Readiness is a practice estimate with a range,
never a predicted official score.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from prepzy_check.cartridge import Cartridge
from prepzy_check.skill_profile import Profile

# (questions per test that count, {area: share}, source quality)
BLUEPRINTS: dict[str, tuple[int, dict[str, float], str]] = {
    "sat_math": (40, {"Algebra": 14 / 40, "Advanced Math": 14 / 40,
                      "Problem-Solving and Data Analysis": 6 / 40,
                      "Geometry and Trigonometry": 6 / 40}, "official"),
    # enhanced ACT (Design Framework 2026-02): Preparing for Higher Math ~80% (Number and
    # Quantity 10-12, Algebra 17-20, Functions 17-20, Geometry 17-20, Statistics and
    # Probability 12-15), Integrating Essential Skills ~20%. Range midpoints (content/
    # exam_specs.json); the cartridge covers all six areas, so no renormalisation is needed.
    "act_math": (41, {"Number and Quantity": 0.11, "Integrating Essential Skills": 0.20,
                      "Algebra": 0.185, "Functions": 0.185, "Geometry": 0.185,
                      "Statistics and Probability": 0.135}, "approximate"),
    "sat_rw": (50, {"Information and Ideas": 0.26, "Craft and Structure": 0.28,
                    "Expression of Ideas": 0.20, "Standard English Conventions": 0.26},
               "official"),
    "gre_quant": (27, {}, "estimate"),
    "gmat_quant": (21, {}, "estimate"),
    "gmat_di": (20, {}, "estimate"),
}
PRIOR = 0.25          # mastery assumed for a skill with no evidence yet


def _blueprint(cartridge: Cartridge) -> tuple[int, dict[str, float], str]:
    total, shares, quality = BLUEPRINTS.get(cartridge.id, (20, {}, "estimate"))
    if not shares:
        shares = {a: 1 / len(cartridge.content_areas) for a in cartridge.content_areas}
    return total, shares, quality


@dataclass(frozen=True)
class SkillImpact:
    skill: str
    name: str
    content_area: str
    mastery: float
    evidence: int
    questions_at_stake: float      # expected questions lost per test from this skill


def at_stake(cartridge: Cartridge, profile: Profile) -> list[SkillImpact]:
    total, shares, _ = _blueprint(cartridge)
    by_area: dict[str, list[str]] = {}
    for skill, meta in cartridge.skills.items():
        by_area.setdefault(meta["content_area"], []).append(skill)
    out = []
    for area, skills in by_area.items():
        per_skill = total * shares.get(area, 0.0) / len(skills)
        for skill in skills:
            state = profile.skills.get(skill)
            m = state.mastery if state else PRIOR
            out.append(SkillImpact(skill, cartridge.skills[skill]["name"], area, round(m, 3),
                                   state.observations if state else 0,
                                   round(per_skill * (1 - m), 2)))
    return sorted(out, key=lambda s: (-s.questions_at_stake, s.skill))


def readiness(cartridge: Cartridge, profile: Profile) -> dict[str, object]:
    """Expected share of questions right, as a range that narrows with evidence."""
    total, shares, quality = _blueprint(cartridge)
    impacts = at_stake(cartridge, profile)
    expected = sum(total * shares.get(i.content_area, 0) / max(1, sum(
        1 for j in impacts if j.content_area == i.content_area)) * i.mastery for i in impacts)
    p = expected / total
    evidence = sum(i.evidence for i in impacts)
    half = 1.96 * math.sqrt(p * (1 - p) / max(1, evidence)) + (0.15 if evidence < 20 else 0.0)
    lo, hi = max(0.0, p - half), min(1.0, p + half)
    return {"expected_share": round(p, 3), "range": [round(lo, 3), round(hi, 3)],
            "questions_per_test": total, "expected_correct": round(expected, 1),
            "evidence_checks": evidence, "blueprint": quality,
            "note": ("Practice estimate from your checks so far, not a predicted official "
                     "score." + (" Fewer than 20 checks: the range is wide on purpose."
                                 if evidence < 20 else ""))}
