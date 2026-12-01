"""v0.8 student features: verified twins, score impact, readiness, daily plan."""

from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.checker import Checker, CheckRequest
from prepzy_check.impact import at_stake, readiness
from prepzy_check.skill_profile import Profile, ProfileStore, SkillState
from prepzy_check.twins import resolve, twin_for


def test_twin_sets_the_same_trap_and_the_checker_catches_it(cartridges):
    sat = cartridges["sat_math"]
    q = sat.questions["sat-psd-001"]                        # the jacket question
    t = twin_for(sat, q, misconception="pct.wrong_base")
    assert t is not None and t.question != q.question and t.skill == q.skill
    trap = next(x for x in t.traps if x.misconception == "pct.wrong_base")
    assert resolve(sat, t.id).question == t.question          # stateless: same id, same item
    assert twin_for(sat, q, misconception="pct.wrong_base", attempt=1).id != t.id
    # fall into the same trap on the twin: the checker names the same misconception
    sale = next(int(n) for n in t.question.replace("$", " ").split() if n.isdigit())
    pct = int(t.question.split("%")[0].split()[-1])
    part = sale * pct / 100
    working = f"{pct}% of {sale} = {part:g}\n{sale} + {part:g} = {sale + part:g}\nAnswer: {trap.answer}"
    r = Checker({"sat_math": sat}).check(CheckRequest(cartridge="sat_math", question_id=t.id,
                                                      working_text=working))
    assert r.verdict == "incorrect" and r.misconception == "pct.wrong_base"


def test_score_impact_uses_the_sat_blueprint(cartridges):
    sat = cartridges["sat_math"]
    weak_algebra = Profile("k", {"linear_equations_one_variable": SkillState(0.05, 12)})
    top = at_stake(sat, weak_algebra)[0]
    assert top.skill == "linear_equations_one_variable" and top.questions_at_stake > 2
    r = readiness(sat, Profile("k"))
    assert r["range"][1] - r["range"][0] > 0.3 and "not a predicted official score" in r["note"]


def test_plan_endpoint_turns_mistakes_into_twins(tmp_path):
    store = ProfileStore(tmp_path, b"0123456789abcdef-secret")
    client = TestClient(create_app(store=store, serve_web=False))
    signup = client.post("/v1/auth/signup", json={"email": "student@example.test", "password": "CorrectHorse9!"}).json()
    h = {"Authorization": "Bearer " + signup["token"]}
    client.post("/v1/check", headers=h, json={
        "cartridge": "sat_math", "question_id": "sat-psd-001",
        "working": "20% of 40 = 8\n40 + 8 = 48\nAnswer: B"})
    plan = client.get("/v1/plan", params={"cartridge_id": "sat_math"}, headers=h).json()
    fix = plan["fix_my_mistakes"][0]
    assert fix["misconception"] == "pct.wrong_base" and fix["twin_question_id"].startswith("twin-")
    assert plan["worth_most_points"] and plan["readiness"]["blueprint"] == "official"
    tw = client.get("/v1/twin", params={"cartridge_id": "sat_math", "question_id": "sat-psd-001",
                                        "misconception": "pct.wrong_base"}).json()
    assert tw["id"].startswith("twin-") and "answer" not in tw     # key never leaves the server
