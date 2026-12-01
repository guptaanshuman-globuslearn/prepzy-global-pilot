"""Coming soon (v0.22.1): only SAT, GRE and GMAT maths (and GMAT Data Insights) are open; ACT, LSAT, IELTS,
TOEFL, the English sections, writing and speaking, and full-length mocks (which need an English section) are
refused by the server with code `coming_soon` and shown as coming soon in the app."""
import pytest
from fastapi.testclient import TestClient

from prepzy_check import catalog
from prepzy_check.api import create_app
from prepzy_check.db import Store


def test_default_catalog():
    env = {}
    assert set(catalog.LIVE) == {"sat_math", "gre_quant", "gmat_quant"}       # D15: Data Insights coming soon
    assert {"sat_rw", "gre_verbal", "gmat_verbal", "act_math", "lsat", "ielts_english", "toefl_english"} <= \
        catalog.coming_soon(env)
    assert catalog.is_coming_soon("lsat", env) and catalog.is_coming_soon("act", env) and catalog.is_coming_soon("ielts_academic", env)
    assert not catalog.is_coming_soon("sat", env) and catalog.is_coming_soon("gmat_di", env)
    assert not catalog.full_mock_open("sat_full", env) and not catalog.english_open(env)
    assert catalog.coming_soon({"PREPZY_COMING_SOON": "none"}) == frozenset()


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    monkeypatch.delenv("PREPZY_COMING_SOON", raising=False)          # the production default
    c = TestClient(create_app(serve_web=False, db=Store(":memory:")))
    tok = c.post("/v1/auth/signup", json={"email": "cs@b.co", "password": "CorrectHorse9!", "birth_year": 1995}).json()["token"]
    return c, {"Authorization": f"Bearer {tok}"}


@pytest.mark.parametrize("cart", ["lsat", "sat_rw", "gre_verbal", "gmat_verbal", "act_math", "ielts_english", "toefl_english",
                                  "gmat_di"])
def test_coming_soon_sections_cannot_be_started(client, cart):
    c, h = client
    r = c.post("/v1/practice/sessions", headers=h, json={"cartridge": cart, "length": 3})
    assert r.status_code == 403 and r.json()["code"] == "coming_soon"


@pytest.mark.parametrize("cart", ["sat_math", "gre_quant", "gmat_quant"])
def test_the_maths_core_stays_open(client, cart):
    c, h = client
    assert c.post("/v1/practice/sessions", headers=h, json={"cartridge": cart, "length": 3}).status_code == 200


def test_full_length_mocks_wait_for_the_english_sections_but_maths_section_mocks_run(client):
    c, h = client
    r = c.post("/v1/mocks/full", headers=h, params={"exam": "sat_full"})
    assert r.status_code == 403 and r.json()["code"] == "coming_soon"
    assert c.post("/v1/mocks", headers=h, params={"cartridge": "sat_math"}).status_code == 200


def test_checks_writing_and_the_public_catalog(client):
    c, h = client
    r = c.post("/v1/check", headers=h, json={"cartridge": "act_math", "question_id": "x", "working": "x = 1"})
    assert r.status_code == 403 and r.json()["code"] == "coming_soon"
    r = c.post("/v1/writing/essays", headers=h, params={"prompt_id": "anything"})
    assert r.status_code == 403 and r.json()["code"] == "coming_soon"
    p = c.get("/v1/platform").json()
    assert "sat_rw" in p["coming_soon"] and "lsat" in p["coming_soon_exams"] and p["full_mocks"]["gre"] is False
    assert p["english_features"] is False


def test_the_override_opens_everything(client, monkeypatch):
    c, h = client
    monkeypatch.setenv("PREPZY_COMING_SOON", "none")
    assert c.post("/v1/practice/sessions", headers=h, json={"cartridge": "lsat", "length": 3}).status_code == 200
