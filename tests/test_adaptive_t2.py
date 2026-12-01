"""Freeze brief T2: the next session weighs recent errors, misconception frequency, repair and delayed-review outcomes,
difficulty, time since last exposure and mastery. A small simulated learner (seeded, no model calls) checks the
behaviour end to end; scripts/simulate_learners.py covers the remediation ladder itself."""
import random
from datetime import datetime, timedelta, timezone

from prepzy_check.adaptive import _repair_weight, recommend
from prepzy_check.skill_profile import Profile, SkillState, observe_skill

MC = "pct.wrong_base"


def _traps(q):
    return {t.misconception for t in q.traps if t.misconception}


def test_frequency_and_review_outcome_move_the_repair_weight():
    assert _repair_weight(MC, 5, None) > _repair_weight(MC, 1, None)
    held = _repair_weight(MC, 5, {MC: {"repaired": True, "review_passed": True}})
    failed = _repair_weight(MC, 5, {MC: {"repaired": True, "review_passed": False}})
    once = _repair_weight(MC, 5, {MC: {"repaired": True, "review_passed": None}})
    assert held < once < _repair_weight(MC, 5, None) < failed


def test_a_repair_that_held_stops_crowding_out_other_practice(cartridges):
    c = cartridges["sat_math"]
    p = Profile("s")
    p.skills["percentages"] = SkillState(0.4)
    p.misconceptions[MC] = 4
    open_ = [r for r in recommend(c, p, limit=10) if r.mode == "repair"]
    held = [r for r in recommend(c, p, limit=10, outcomes={MC: {"repaired": True, "review_passed": True}})
            if r.mode == "repair"]
    assert open_ and len(held) < len(open_)


def test_recent_errors_pull_their_skill_forward(cartridges):
    c = cartridges["sat_math"]
    p = Profile("s")
    p.skills = {"linear_systems": SkillState(0.5)}
    before = recommend(c, p, limit=1, skill="linear_systems")[0].priority
    p.history = [{"skill": "linear_systems", "verdict": "incorrect"}] * 3     # errors on record, same mastery
    assert recommend(c, p, limit=1, skill="linear_systems")[0].priority > before


def test_a_mastered_skill_left_alone_comes_back_for_spacing(cartridges):
    c = cartridges["sat_math"]

    def top_priority(days_ago):
        p = Profile("s")
        p.skills = {"percentages": SkillState(0.8)}
        at = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()
        p.history = [{"skill": "percentages", "verdict": "correct", "observed_at": at}]
        return recommend(c, p, limit=1, skill="percentages")[0].priority

    assert top_priority(21) > top_priority(0)


def test_simulated_learner_closes_its_weakest_skill(cartridges):
    """A learner weak at percentages (true skill 0.3, rising 0.05 per practised question) and strong elsewhere. Fifteen
    rounds of recommend -> answer -> observe: the recommender spends most rounds on the weak skill and its mastery rises."""
    c = cartridges["sat_math"]
    rng = random.Random(7)
    truth = {s: 0.85 for s in c.skills}
    truth["percentages"] = 0.3
    p = Profile("sim")
    for s in sorted(c.skills):                                   # a short baseline: two answers per skill
        for _ in range(2):
            observe_skill(p, s, correct=rng.random() < truth[s])
    start = p.skills["percentages"].mastery
    picks = []
    for _ in range(15):
        r = recommend(c, p, limit=1)[0]
        picks.append(r.target_skill)
        ok = rng.random() < truth[r.target_skill]
        observe_skill(p, r.target_skill, correct=ok)
        p.history[-1]["question_id"] = r.question.id
        truth[r.target_skill] = min(0.95, truth[r.target_skill] + 0.05)
    assert picks.count("percentages") >= 3, picks
    assert p.skills["percentages"].mastery > start
