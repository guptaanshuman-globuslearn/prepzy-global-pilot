"""v0.8 security regressions: holes found in the v0.7 review."""

from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.skill_profile import ProfileStore


def _client(tmp_path):
    store = ProfileStore(tmp_path, b"0123456789abcdef-secret")
    return TestClient(create_app(store=store, serve_web=False)), store


def _bearer(client, email="student@example.test"):
    response = client.post("/v1/auth/signup", json={"email": email, "password": "CorrectHorse9!"})
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["token"]}


def test_global_endpoints_require_registered_bearer_and_grade_server_side(tmp_path):
    client, _ = _client(tmp_path)
    body = {"cartridge": "sat_math", "question_id": "sat-psd-001",
            "response": "C"}
    assert client.post("/v1/global/observe", json=body).status_code == 401
    assert client.post("/v1/global/observe", json=body,
                       headers={"Authorization": "Bearer forged.token.value"}).status_code == 401
    alice = _bearer(client)
    r = client.post("/v1/global/observe", json=body, headers=alice)
    assert r.status_code == 200 and r.json()["correct"] is True
    wrong = dict(body, response="A")
    r = client.post("/v1/global/observe", json=wrong, headers=alice)
    assert r.status_code == 200 and r.json()["correct"] is False
    assert client.get("/v1/global/next-skill", params={"skills": "a,b"}).status_code == 401
    assert client.get("/v1/global/next-skill", params={"skills": "a,b"},
                      headers={"Authorization": "Bearer forged.token.value"}).status_code == 401


def test_objective_score_ignores_client_correct_flags_and_requires_bearer(tmp_path):
    client, _ = _client(tmp_path)
    forged_payload = {"cartridge": "sat_rw", "items": [
        {"id": "sat-rw-grammar-001", "response": "A", "expected": "A", "correct": True}
    ]}
    assert client.post("/v1/english/objective-score", json=forged_payload).status_code == 401
    assert client.post("/v1/english/objective-score", json=forged_payload,
                       headers={"Authorization": "Bearer forged.token.value"}).status_code == 401
    auth = _bearer(client)
    # Determine the answer from the server cartridge, then submit a wrong response while
    # forging client-side expected/correct fields. The server must ignore those fields.
    from prepzy_check.cartridge import load_all
    q = load_all("cartridges", include_unserved=True)["sat_rw"].questions["sat-rw-grammar-001"]
    correct = next(iter(q.correct_choices))
    wrong = next(k for k in q.choices if k != correct)
    forged_payload["items"][0]["response"] = wrong
    forged_payload["items"][0]["expected"] = wrong
    r = client.post("/v1/english/objective-score", json=forged_payload, headers=auth)
    assert r.status_code == 200 and r.json()["raw_score"] == 0
    assert r.json()["reported_score"] is None


def test_english_speaking_validation_requires_bearer(tmp_path):
    client, _ = _client(tmp_path)
    payload = {"task": "toefl_take_interview", "media_type": "audio/wav",
               "duration_seconds": 25, "sample_rate_hz": 16000, "channels": 1,
               "transcript": "A sufficiently long sample transcript.",
               "transcript_confidence": 0.9, "speech_quality": 0.9, "silence_ratio": 0.1}
    assert client.post("/v1/english/speaking/validate", json=payload).status_code == 401
    assert client.post("/v1/english/speaking/validate", json=payload,
                       headers={"Authorization": "Bearer forged.token.value"}).status_code == 401
    assert client.post("/v1/english/speaking/validate", json=payload,
                       headers=_bearer(client)).status_code == 200

def test_indicative_ielts_band_from_a_40_item_set():
    from prepzy_english.models import EnglishTask, ObjectiveItem
    from prepzy_english.scoring import indicative_ielts_band, score_objective_section
    assert indicative_ielts_band(EnglishTask.IELTS_LISTENING, 30, 40) == 7.0
    assert indicative_ielts_band(EnglishTask.IELTS_READING, 30, 40) == 7.0
    assert indicative_ielts_band(EnglishTask.IELTS_READING, 20, 30) is None
    items = [ObjectiveItem(id=str(i), correct=i < 35) for i in range(40)]
    assert score_objective_section(EnglishTask.IELTS_LISTENING, items).reported_score == 8.0


def test_student_data_route_groups_reject_missing_and_forged_bearers(tmp_path):
    """Every student-scoped route family fails closed before reading/writing student state."""
    client, _ = _client(tmp_path)
    cases = [
        ("get", "/v1/me", None),
        ("patch", "/v1/me", {"exam": "sat_math"}),
        ("post", "/v1/check", {"cartridge": "sat_math", "question_id": "sat-psd-001", "working": "1+1=2"}),
        ("get", "/v1/next-question?cartridge_id=sat_math", None),
        ("get", "/v1/plan?cartridge_id=sat_math", None),
        ("get", "/v1/profile", None),
        ("delete", "/v1/profile", None),
        ("post", "/v1/global/observe", {"cartridge": "sat_math", "question_id": "sat-psd-001", "response": "C"}),
        ("get", "/v1/global/next-skill?skills=algebra", None),
        ("post", "/v1/english/score", {"task": "ielts_writing_task2", "response": "An original response."}),
        ("post", "/v1/english/objective-score", {"cartridge": "sat_rw", "items": [{"id": "sat-rw-grammar-001", "response": "A"}]}),
        ("post", "/v1/english/speaking/validate", {"task": "toefl_take_interview", "media_type": "audio/wav", "duration_seconds": 25, "sample_rate_hz": 16000, "channels": 1, "transcript": "This is a sufficiently long transcript.", "transcript_confidence": 0.9, "speech_quality": 0.9, "silence_ratio": 0.1}),
        ("post", "/v1/practice/sessions", {"cartridge": "sat_math", "length": 1}),
        ("get", "/v1/practice/sessions/missing/next", None),
        ("post", "/v1/mocks?cartridge=sat_math", None),
        ("get", "/v1/mocks/missing", None),
        ("post", "/v1/mocks/missing/answer", {"item_id": "sat-psd-001", "response": "C"}),
        ("post", "/v1/mocks/missing/submit-section", None),
        ("get", "/v1/mocks/missing/results", None),
        ("post", "/v1/custom-tests", {"cartridge": "sat_math", "length": 3}),
        ("get", "/v1/dashboard?cartridge=sat_math", None),
        ("get", "/v1/learning/mistakes?cartridge=sat_math", None),   # replaced /v1/notebook (v0.13)
        ("get", "/v1/history", None),
        ("get", "/v1/mastery?cartridge=sat_math", None),
        ("get", "/v1/concepts/percentages?cartridge=sat_math", None),
        ("get", "/v1/notifications", None),
        ("post", "/v1/notifications/read", None),
        ("get", "/v1/notifications/preferences", None),
        ("put", "/v1/notifications/preferences", {"daily_cap": 3}),
        ("post", "/v1/billing/checkout", {"plan": "monthly"}),
        ("post", "/v1/billing/razorpay/verify", {"ref": "x", "razorpay_order_id": "x", "razorpay_payment_id": "x", "razorpay_signature": "x"}),
        ("get", "/v1/billing/entitlement", None),
    ]
    for method, path, body in cases:
        missing = client.request(method, path, json=body)
        forged = client.request(method, path, json=body,
                                headers={"Authorization": "Bearer forged.token.value"})
        assert missing.status_code == 401, (method, path, missing.status_code, missing.text)
        assert forged.status_code == 401, (method, path, forged.status_code, forged.text)
