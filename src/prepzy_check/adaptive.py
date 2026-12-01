"""Closed-loop practice selection with mastery, retention and transfer signals."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

from prepzy_check.cartridge import Cartridge, Question
from prepzy_check.skill_profile import Profile


@dataclass(frozen=True)
class Recommendation:
    question: Question
    reason: str
    target_skill: str
    target_mastery: float
    priority: float
    mode: str = "practice"  # repair | retention | transfer | practice


_DIFFICULTY = {"easy": 0.0, "medium": 0.5, "hard": 1.0}


def _target_difficulty(mastery: float) -> float:
    if mastery < 0.35:
        return 0.0
    if mastery < 0.60:
        return 0.5
    return 1.0


def _question_difficulty(q: Question) -> float:
    return _DIFFICULTY.get((q.difficulty or "medium").lower(), 0.5)


def _recent_ids(profile: Profile, limit: int = 20) -> set[str]:
    return {str(h.get("question_id")) for h in profile.history[-limit:] if h.get("question_id")}


def _age_days(history: list[dict], question_id: str) -> float | None:
    for h in reversed(history):
        if h.get("question_id") == question_id and h.get("observed_at"):
            try:
                then = datetime.fromisoformat(h["observed_at"])
                return max(0.0, (datetime.now(timezone.utc) - then).total_seconds() / 86400)
            except ValueError:
                return None
    return None


def _mode(mastery: float, age: float | None, misconception_match: bool) -> str:
    if misconception_match and mastery < 0.65:
        return "repair"
    if age is not None and age >= 7 and mastery >= 0.60:
        return "retention"
    if mastery >= 0.70:
        return "transfer"
    return "practice"


def _recent_errors(history: list[dict], window: int = 20) -> dict[str, int]:
    """Wrong answers per skill in the last `window` observations."""
    out: dict[str, int] = {}
    for h in history[-window:]:
        if h.get("skill") and h.get("verdict") == "incorrect":
            out[h["skill"]] = out.get(h["skill"], 0) + 1
    return out


def _skill_age_days(history: list[dict]) -> dict[str, float]:
    """Days since the skill was last seen (any question)."""
    now, out = datetime.now(timezone.utc), {}
    for h in reversed(history):
        s, at = h.get("skill"), h.get("observed_at")
        if not s or s in out or not at:
            continue
        try:
            out[s] = max(0.0, (now - datetime.fromisoformat(at)).total_seconds() / 86400)
        except ValueError:
            continue
    return out


def _repair_weight(misconception: str, count: int, outcomes: dict[str, dict] | None) -> float:
    """How strongly a trap on this misconception should pull. Frequency raises it (log-scaled, capped); a repair that
    held at the delayed review lowers it; a failed delayed review raises it again."""
    import math
    w = min(1.5, 0.6 + 0.4 * math.log2(1 + max(0, count)))
    o = (outcomes or {}).get(misconception) or {}
    if o.get("review_passed") is True:
        w *= 0.3                       # fixed and held: keep an eye on it, no more
    elif o.get("review_passed") is False:
        w *= 1.4                       # came back after the delay: repair again first
    elif o.get("repaired"):
        w *= 0.7                       # fixed once, the delayed review is still to come
    return w


def recommend(cartridge: Cartridge, profile: Profile, *, limit: int = 5,
               skill: str | None = None, exclude: set[str] | None = None,
               outcomes: dict[str, dict] | None = None) -> list[Recommendation]:
    """`exclude` is the caller's pulled set (reports.pulled_set): those items are never recommended.

    T2 (freeze brief): the ranking also weighs recent errors on the skill, how often each misconception occurred,
    whether its repair succeeded and held at the delayed review (`outcomes`: misconception -> {"repaired": bool,
    "review_passed": bool | None}, from the learning ledger; optional), and time since the skill was last seen
    (spacing for skills already above 60% mastery). Mastery and difficulty fit stay the main terms."""
    if limit < 1:
        raise ValueError("limit must be >= 1")
    exclude = exclude or set()
    available = [q for q in cartridge.questions.values() if q.id not in exclude]
    if not available:
        return []

    skills = {skill} if skill else set(profile.skills)
    if not skills:
        skills = set(cartridge.skills)

    def mastery_for(s: str) -> float:
        state = profile.skills.get(s)
        return state.mastery if state else 0.25

    target_skills = sorted(skills, key=lambda s: (mastery_for(s), s))
    weakest = target_skills[0]
    recent = _recent_ids(profile)
    recurring = set(profile.misconceptions)
    errors = _recent_errors(profile.history)
    skill_age = _skill_age_days(profile.history)
    ranked: list[Recommendation] = []

    for q in available:
        if q.skill not in skills or q.id in recent:
            continue
        mastery = mastery_for(q.skill)
        age = _age_days(profile.history, q.id)
        matched = [t.misconception for t in q.traps if t.misconception and t.misconception in recurring]
        repair_w = max((_repair_weight(m, profile.misconceptions.get(m, 0), outcomes) for m in matched), default=0.0)
        misconception_match = repair_w >= 0.5
        difficulty_fit = 1.0 - abs(_question_difficulty(q) - _target_difficulty(mastery))
        novelty = 0.25
        weak_skill_bonus = 0.35 if q.skill == weakest else 0.0
        retention_bonus = min(0.5, (age or 0.0) / 14.0) if mastery >= 0.60 else 0.0
        transfer_bonus = 0.15 if mastery >= 0.70 and q.difficulty == "hard" else 0.0
        repair_bonus = repair_w
        error_bonus = min(0.45, 0.15 * errors.get(q.skill, 0))
        sa = skill_age.get(q.skill)
        spacing_bonus = min(0.3, sa / 21.0) if (sa is not None and mastery >= 0.60) else 0.0
        priority = ((1.0 - mastery) * 1.2 + difficulty_fit * 0.7 + novelty + weak_skill_bonus
                    + retention_bonus + transfer_bonus + repair_bonus + error_bonus + spacing_bonus)
        mode = _mode(mastery, age, misconception_match)
        reason = {
            "repair": "repairs a recurring mistake before it becomes a habit",
            "retention": "rechecks a mastered skill after a retention interval",
            "transfer": "tests whether the skill transfers to a harder problem",
            "practice": "targets a weak skill at an appropriate difficulty",
        }[mode]
        ranked.append(Recommendation(q, reason, q.skill, mastery, priority, mode))

    ranked.sort(key=lambda r: (-r.priority, r.question.id))
    return ranked[:limit]
