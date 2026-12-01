"""v0.15 learner intelligence: cross-exam skill graph, goals, study plan and progress."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prepzy_check import intelligence as I
from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Learning

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def _attempts(db, student, cid, skill, results, days_ago=0, seconds=None):
    at = (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")
    with db.tx() as c:
        for ok in results:
            c.execute("INSERT INTO attempts(student, cartridge, item_id, skill, correct, seconds, at) "
                      "VALUES (?,?,?,?,?,?,?)", (student, cid, f"{cid}-x", skill, int(ok), seconds, at))


def test_every_quant_and_verbal_skill_is_on_the_graph_and_concepts_are_shared(carts):
    g = I.graph(carts)
    for cid in ("sat_math", "act_math", "gre_quant", "gmat_quant", "gmat_di", "gmat_verbal", "lsat",
                "sat_rw", "act_english", "act_science", "gre_verbal"):
        for skill in carts[cid].skills:
            assert I.concept_of(cid, skill) in I.CONCEPTS, (cid, skill)
    assert g["shared_across_exams"] >= 12
    percent = next(n for n in g["concepts"] if n["id"] == "quant.percent")
    assert {s["exam"] for s in percent["skills"]} >= {"SAT", "ACT", "GRE", "GMAT"}
    for c, meta in I.CONCEPTS.items():                        # prerequisite edges point at real nodes
        assert all(p in I.CONCEPTS for p in meta["prereq"]), c


def _approve(db, *mappings):
    for mp in mappings:
        I.ConceptMappings(db).review(mp, "approved", "sme-test")


def test_evidence_from_one_exam_carries_over_at_half_weight_and_is_labelled(carts):
    db = Store(":memory:")
    m = I.ConceptModel(db, carts)
    _attempts(db, "s", "gre_quant", "percent_change", [1] * 20)
    assert m.skill_estimates("s", "gmat_quant")["percents"].borrowed == 0        # nothing crosses unreviewed
    _approve(db, "gre_quant:percent_change")
    assert m.skill_estimates("s", "gmat_quant")["percents"].borrowed == 0        # both ends must be approved
    _approve(db, "gmat_quant:percents")
    est = m.skill_estimates("s", "gmat_quant")["percents"]
    assert est.own == 0 and est.borrowed == pytest.approx(10.0)
    assert est.mean > 0.8 and est.low > 0.5
    unrelated = m.skill_estimates("s", "gmat_quant")["number_properties"]
    assert unrelated.borrowed == 0 and unrelated.mean == pytest.approx(0.5)
    con = m.concepts("s")["quant.percent"]
    assert con["answers"] == 20 and con["exams"] == ["GRE"]


def test_old_answers_count_for_less(carts):
    db = Store(":memory:")
    m = I.ConceptModel(db, carts)
    _attempts(db, "s", "sat_math", "percentages", [0] * 10, days_ago=120)
    _attempts(db, "s", "sat_math", "percentages", [1] * 10, days_ago=0)
    assert m.skill_estimates("s", "sat_math")["percentages"].mean > 0.75


def test_goal_validation():
    g = I.Goals(Store(":memory:"))
    today = date(2026, 11, 9)
    with pytest.raises(I.GoalError):
        g.set("s", "sat", 1700, "2027-03-01", 6, today=today)          # off the scale
    with pytest.raises(I.GoalError):
        g.set("s", "sat", 1400, "2026-11-01", 6, today=today)          # in the past
    with pytest.raises(I.GoalError):
        g.set("s", "ielts", 7, None, 6, today=today)                   # no band until calibrated
    with pytest.raises(I.GoalError):
        g.set("s", "mcat", None, None, 6, today=today)
    assert g.set("s", "gmat", 685, "2027-02-01", 8, today=today)["exam"] == "gmat"
    assert g.set("s", "ielts", None, "2027-02-01", 8, today=today)["target"] is None


def test_plan_runs_to_the_test_date_with_phases_mocks_and_three_actions(carts):
    db = Store(":memory:")
    Learning(db, carts)                                              # creates the mistakes table
    goals = I.Goals(db)
    p = I.StudyPlanner(db, carts, I.ConceptModel(db, carts), goals)
    assert p.plan("s")["needs_goal"] is True
    today = date(2026, 11, 9)
    goals.set("s", "sat", 1400, (today + timedelta(weeks=10)).isoformat(), 7, today=today)
    _attempts(db, "s", "sat_math", "quadratics", [0, 0, 1, 0, 0, 0, 1, 0])
    plan = p.plan("s", today=today)
    assert len(plan["weeks"]) == 10
    phases = [w["phase"] for w in plan["weeks"]]
    assert phases[-1] == "taper" and "simulate" in phases and phases.index("simulate") > phases.index("build")
    assert any(w["full_mock"] for w in plan["weeks"])
    assert all(sum(w["minutes"].values()) == pytest.approx(420, abs=3) for w in plan["weeks"])
    assert 1 <= len(plan["today"]) <= 3 and all(a["link"].startswith("#") for a in plan["today"])
    assert plan["pace"]["label"] in {"already there", "comfortable", "stretch", "ambitious"}
    assert "heuristic" in plan["pace"]["note"]
    assert plan["current"]["note"].startswith("Practice estimate")
    top = plan["priorities"][0]
    assert {"mastery", "interval", "own_evidence", "borrowed_evidence"} <= set(top)


def test_weak_foundation_is_recommended_first(carts):
    db = Store(":memory:")
    Learning(db, carts)
    goals = I.Goals(db)
    p = I.StudyPlanner(db, carts, I.ConceptModel(db, carts), goals)
    goals.set("s", "gre", 320, (date.today() + timedelta(weeks=8)).isoformat(), 6)
    _attempts(db, "s", "gre_quant", "fractions_percents", [0] * 12)      # quant.percent is weak
    _approve(db, "gre_quant:fractions_percents", "gre_quant:data_interpretation")
    plan = p.plan("s")
    di = next(x for x in plan["priorities"] + p.priorities("s", "gre") if x["skill"] == "data_interpretation")
    assert "quant.percent" in di["foundation_first"]


def test_progress_claims_improvement_only_when_the_interval_excludes_zero(carts):
    db = Store(":memory:")
    Learning(db, carts)
    pr = I.Progress(db, carts)
    _attempts(db, "a", "sat_math", "linear_functions", [0] * 25 + [1] * 5, days_ago=20, seconds=200)
    _attempts(db, "a", "sat_math", "linear_functions", [1] * 28 + [0] * 2, days_ago=1, seconds=60)
    rep = pr.report("a", ["sat_math"])
    assert rep["improvement"]["verdict"] == "improved" and rep["improvement"]["interval"][0] > 0
    assert any(w["answered"] for w in rep["weekly"]) and rep["total"]["interval"][0] < rep["total"]["accuracy"]
    assert rep["pace"][0]["cartridge"] == "sat_math"
    _attempts(db, "b", "sat_math", "linear_functions", [1, 0] * 25)
    assert I.Progress(db, carts).report("b", ["sat_math"])["improvement"]["verdict"] == "not yet clear"


def test_wilson_and_difference_intervals():
    lo, hi = I.wilson(0, 40)
    assert lo == 0 and 0.08 < hi < 0.1
    d, lo, hi = I.diff_interval(10, 50, 40, 50)
    assert d == pytest.approx(0.6) and 0 < lo < d < hi


def test_api_goal_plan_progress_and_graph(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "y" * 32)
    c = TestClient(create_app(serve_web=False, db=Store(":memory:")))
    tok = c.post("/v1/auth/signup", json={"email": "g@b.co", "password": "longpass1",
                                          "country": "IN", "exam": "gmat_quant"}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert c.get("/v1/study-plan").status_code == 401
    assert c.get("/v1/study-plan", headers=h).json()["needs_goal"] is True
    bad = c.put("/v1/goals", headers=h, json={"exam": "gmat", "target": 900, "hours_per_week": 6})
    assert bad.status_code == 422
    when = (date.today() + timedelta(weeks=6)).isoformat()
    ok = c.put("/v1/goals", headers=h, json={"exam": "gmat", "target": 655, "test_date": when, "hours_per_week": 9})
    assert ok.status_code == 200 and ok.json()["goal"]["target"] == 655
    plan = c.get("/v1/study-plan", headers=h).json()
    assert plan["exam"] == "GMAT" and len(plan["weeks"]) == 6
    assert c.get("/v1/progress?exam=gmat", headers=h).status_code == 200
    assert c.get("/v1/progress?exam=nope", headers=h).status_code == 404
    assert c.get("/v1/skill-graph").json()["shared_across_exams"] >= 12
    assert c.get("/v1/intelligence/concepts", headers=h).json()["concepts"] == []
    export = c.get("/v1/me/export", headers=h)
    assert export.status_code == 200 and "goals" in export.text


def test_a_rejected_or_changed_mapping_stops_evidence_crossing(carts, monkeypatch):
    db = Store(":memory:")
    m = I.ConceptModel(db, carts)
    _attempts(db, "s", "gre_quant", "percent_change", [1] * 20)
    _approve(db, "gre_quant:percent_change", "gmat_quant:percents")
    assert m.skill_estimates("s", "gmat_quant")["percents"].borrowed > 0
    with pytest.raises(ValueError):
        I.ConceptMappings(db).review("gmat_quant:percents", "rejected", "sme-test")          # a reason is required
    I.ConceptMappings(db).review("gmat_quant:percents", "rejected", "sme-test", "GMAT percents include mixtures")
    assert m.skill_estimates("s", "gmat_quant")["percents"].borrowed == 0
    _approve(db, "gmat_quant:percents")
    monkeypatch.setitem(I._MAP, "gmat_quant:percents", "quant.ratio")                     # the map changed
    listing = {r["mapping"]: r for r in I.ConceptMappings(db).listing(carts)}
    assert listing["gmat_quant:percents"]["status"] == "stale"
    assert m.skill_estimates("s", "gmat_quant")["percents"].borrowed == 0
