"""Session 4.1 review #14: /v1/check uses Checker v2 only with the flag on, a model configured and two DIFFERENT
models for the two formalisations; consent is checked first, as for any model-assisted check."""
import json

from fastapi.testclient import TestClient

from engine.providers.base import ModelResponse
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.flags import Flags
from prepzy_check.plugins import ScriptedLLM, TranscriptReader
from prepzy_check.skill_profile import ProfileStore

Q = "A club buys 3 boxes of 7 pens and 4 loose pens. How many pens does the club buy in total?"


class Fake:
    name = "fake"

    def __init__(self, model):
        self.model = model
        self.calls = 0

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
        self.calls += 1
        data = json.loads(prompt)
        if "lines" in data:
            return ModelResponse({"lines": [{"relations": [ln]} if not ln.lower().startswith("answer") else
                                            {"answer": ln[8:]} for ln in data["lines"]]})
        return ModelResponse({"variables": {}, "equations": [], "target": "3*7 + 4"})


def _client(tmp_path):
    db = Store(":memory:")
    app = create_app(llm=ScriptedLLM({"steps": [], "concept_tags": []}), reader=TranscriptReader(), db=db,
                     serve_web=False, store=ProfileStore(tmp_path / "p", b"profile-secret-for-checker-v2-api"))
    client = TestClient(app)
    r = client.post("/v1/auth/signup", json={"email": "v2-adult@example.test", "password": "CorrectHorse9!",
                                              "birth_year": 1990})
    assert r.status_code == 200, r.text
    return client, db, {"Authorization": "Bearer " + r.json()["token"]}


def _check(client, headers):
    r = client.post("/v1/check", headers=headers, json={"cartridge": "sat_math", "question_text": Q,
                                                         "working": "3*7 + 4 = 25\nAnswer: 25"})
    assert r.status_code == 200, r.text
    return r.json()


def test_flag_off_or_same_model_never_calls_checker_v2(tmp_path):
    client, db, headers = _client(tmp_path)
    checker = client.app.state.checker
    a, b = Fake("model-a"), Fake("model-a")
    checker.v2_models = (a, b, None)
    assert "checker v2" not in " ".join(_check(client, headers)["decision_trace"])      # flag off
    flags = Flags(db)
    for pct in (5, 25, 100):
        flags.update({"checker_v2": {"on": True, "percent": pct}}, "owner")
    import time
    time.sleep(5.1)                                       # the API's flag cache refreshes every 5 s
    assert "checker v2" not in " ".join(_check(client, headers)["decision_trace"])      # same model twice
    assert a.calls == 0 and b.calls == 0


def test_flag_on_and_two_models_uses_checker_v2(tmp_path):
    client, db, headers = _client(tmp_path)
    flags = Flags(db)
    for pct in (5, 25, 100):
        flags.update({"checker_v2": {"on": True, "percent": pct}}, "owner")
    a, b = Fake("model-a"), Fake("model-b")
    client.app.state.checker.v2_models = (a, b, None)
    out = _check(client, headers)
    assert out["verdict"] == "correct" and "checker v2" in " ".join(out["decision_trace"])
    assert a.calls == 2 and b.calls == 1                  # A formalises and parses, B formalises
