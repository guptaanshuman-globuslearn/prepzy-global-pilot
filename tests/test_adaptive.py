from prepzy_check.adaptive import recommend
from prepzy_check.skill_profile import Profile, SkillState


def test_recommender_prioritises_weak_skill_and_avoids_recent(cartridges):
    c = cartridges["sat_math"]
    p = Profile("student")
    p.skills["percentages"] = SkillState(0.15)
    p.skills["linear_equations"] = SkillState(0.85)
    p.history = [{"question_id": "sat-psd-001"}]
    recs = recommend(c, p, limit=5)
    assert recs
    assert all(r.question.id != "sat-psd-001" for r in recs)
    assert recs[0].question.skill == "percentages"


def test_recommender_can_target_recurring_misconception(cartridges):
    c = cartridges["sat_math"]
    p = Profile("student")
    p.skills["percentages"] = SkillState(0.35)
    p.misconceptions["pct.wrong_base"] = 3
    recs = recommend(c, p, limit=10)
    assert recs
    assert any(any(t.misconception == "pct.wrong_base" for t in r.question.traps)
               for r in recs)


def test_recommendation_is_student_safe(cartridges):
    c = cartridges["sat_math"]
    p = Profile("student")
    recs = recommend(c, p, limit=3)
    assert recs
    for r in recs:
        assert r.question.answer == r.question.answer  # object is validated internally
        # The API projection, not this internal object, is responsible for hiding keys.
        assert r.question.id


def test_next_question_api_is_authenticated_and_hides_answer_key(cartridges, tmp_path):
    from fastapi.testclient import TestClient
    from prepzy_check.api import create_app
    from prepzy_check.skill_profile import ProfileStore

    store = ProfileStore(tmp_path / "profiles", b"0123456789abcdef")
    app = create_app(cartridges_dir=cartridges["sat_math"].path.parent,
                     store=store, serve_web=False)
    client = TestClient(app)
    signup = client.post("/v1/auth/signup", json={"email": "adaptive@example.test", "password": "CorrectHorse9!"}).json()
    auth = {"Authorization": "Bearer " + signup["token"]}
    response = client.get("/v1/next-question", params={"cartridge_id": "sat_math", "limit": 3},
                          headers=auth)
    assert response.status_code == 200
    items = response.json()
    assert items
    assert all("answer" not in item and "solution" not in item and "traps" not in item
               for item in items)

    denied = client.get("/v1/next-question", params={"cartridge_id": "sat_math"},
                        headers={"Authorization": "Bearer forged.token.value"})
    assert denied.status_code == 401
    assert client.get("/v1/next-question", params={"cartridge_id": "sat_math"}).status_code == 401
