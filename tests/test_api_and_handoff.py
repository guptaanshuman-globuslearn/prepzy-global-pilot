"""HTTP API and the doubt-solver handoff contract."""

from fastapi.testclient import TestClient

from prepzy_check.api import app
from prepzy_check.handoff import CONTRACT

client = TestClient(app)
_signup = client.post("/v1/auth/signup", json={"email": "handoff@example.test", "password": "CorrectHorse9!", "birth_year": 1990}).json()
AUTH = {"Authorization": "Bearer " + _signup["token"]}


def test_health_and_cartridges():
    assert client.get("/health").json()["cartridges"] == [
        "act_english", "act_math", "act_science", "gmat_di", "gmat_quant", "gmat_verbal",
        "gre_quant", "gre_verbal", "ielts_english", "lsat", "sat_math", "sat_rw", "toefl_english",
    ]
    exams = {c["id"]: c["exam"] for c in client.get("/v1/cartridges").json()}
    assert exams == {
        "sat_math": "SAT", "gre_quant": "GRE", "gmat_quant": "GMAT",
        "gmat_di": "GMAT", "act_math": "ACT", "sat_rw": "SAT",
        "gre_verbal": "GRE", "toefl_english": "TOEFL", "act_english": "ACT", "act_science": "ACT",
        "gmat_verbal": "GMAT", "ielts_english": "IELTS", "lsat": "LSAT",
    }


def test_check_and_handoff_payload():
    r = client.post("/v1/check", json={"cartridge": "sat_math", "question_id": "sat-alg-001",
                                       "working": "3x + 5 = 20\n3x = 25\nx = 25/3\nAnswer: C"}, headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert body["verdict"] == "incorrect"
    payload = body["doubt_solver"]["payload"]
    assert payload["contract"] == CONTRACT
    assert payload["question_id"] == "sat-alg-001"
    assert payload["skill"] == "linear_equations_one_variable"
    assert payload["student_lines"] == ["3x + 5 = 20", "3x = 25", "x = 25/3", "Answer: C"]
    assert payload["first_wrong_step"]["line_number"] == 2
    assert payload["correct_answer"] == "B (5)"
    assert payload["reference_solution"]


def test_no_handoff_when_correct():
    body = client.post("/v1/check", json={"cartridge": "sat_math", "question_id": "sat-alg-001",
                                          "working": "3x + 5 = 20\n3x = 15\nx = 5"}, headers=AUTH).json()
    assert body["verdict"] == "correct" and body["doubt_solver"] is None


def test_errors_are_clear():
    assert client.post("/v1/check", json={"cartridge": "nope", "working": "x"}, headers=AUTH).status_code \
        == 422
    from prepzy_check.billing import BillingError
    sid = _signup["student_id"]
    try:                                          # use up today's free checks (a failed check gives its unit back)
        while True:
            client.app.state.billing.consume(sid, "check")
    except BillingError:
        pass
    r = client.post("/v1/check/photo", data={"cartridge": "sat_math"},
                    files={"photos": ("p.jpg", b"not really a photo", "image/jpeg")}, headers=AUTH)
    # Free users are metered before any photo-model/reader call.
    assert r.status_code == 402 and "daily check limit" in r.json()["detail"]
    assert client.post("/v1/check", json={"cartridge": "sat_math", "working": "x"}).status_code == 401


def test_web_page_is_served():
    r = client.get("/")                       # v0.9: the student app
    assert r.status_code == 200 and "<title>Prepzy</title>" in r.text
    r = client.get("/check")                  # legacy URL redirects to the authenticated student app
    assert r.status_code == 200 and "<title>Prepzy</title>" in r.text
    assert r.history and r.history[0].status_code == 307
    assert "/#check" in r.history[0].headers["location"]


def test_english_endpoint_abstains_before_uncalibrated_model_call():
    from prepzy_check.api import create_app
    from prepzy_check.plugins import ScriptedLLM

    llm = ScriptedLLM(lambda _system, _prompt: {"overall": 7, "criteria": {"grammar": 7}})
    test_app = create_app(llm=llm, serve_web=False)
    test_client = TestClient(test_app)
    signup = test_client.post("/v1/auth/signup", json={"email": "english@example.test", "password": "CorrectHorse9!"}).json()
    response = test_client.post("/v1/english/score", headers={"Authorization": "Bearer " + signup["token"]}, json={
        "task": "ielts_writing_task2",
        "response": ("This is a sufficiently long response for the assessment task. " * 60),
    })
    assert response.status_code == 200
    assert response.json()["status"] == "abstain"
    assert llm.calls == []


def test_question_photo_is_rejected_before_reader_for_invalid_image():
    from prepzy_check.api import create_app
    from prepzy_check.plugins import TranscriptReader

    test_app = create_app(reader=TranscriptReader(), serve_web=False)
    test_client = TestClient(test_app)
    signup = test_client.post("/v1/auth/signup", json={"email": "photo@example.test", "password": "CorrectHorse9!", "birth_year": 1990}).json()
    response = test_client.post(
        "/v1/check/photo",
        data={"cartridge": "sat_math", "question_text": "2+2=?"},
        files={
            "photos": ("working.jpg", b"not-a-real-image", "image/jpeg"),
            "question_photo": ("question.jpg", b"not-a-real-image", "image/jpeg"),
        }, headers={"Authorization": "Bearer " + signup["token"]},
    )
    assert response.status_code == 422
    assert "image" in response.json()["detail"].lower()
