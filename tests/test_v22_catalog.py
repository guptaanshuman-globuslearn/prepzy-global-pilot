"""The catalog: SAT Math, GRE Quant and GMAT Quant are the only sections, and all three are open. Nothing is
"coming soon"; full-length mocks are not offered (section mocks are); the removed sections and exams are unknown."""
import pytest
from fastapi.testclient import TestClient

from prepzy_check import catalog
from prepzy_check.api import create_app
from prepzy_check.db import Store


def test_default_catalog():
    env = {}
    assert set(catalog.LIVE) == {"sat_math", "gre_quant", "gmat_quant"}
    assert catalog.SECTIONS == {"sat": ("sat_math",), "gre": ("gre_quant",), "gmat": ("gmat_quant",)}
    assert catalog.coming_soon(env) == frozenset()
    assert not catalog.is_coming_soon("sat", env) and not catalog.is_coming_soon("gmat_quant", env)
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


@pytest.mark.parametrize("cart", ["lsat", "sat_rw", "gre_verbal", "gmat_verbal", "act_math", "ielts_english",
                                  "toefl_english", "gmat_di"])
def test_removed_sections_cannot_be_started(client, cart):
    c, h = client
    r = c.post("/v1/practice/sessions", headers=h, json={"cartridge": cart, "length": 3})
    assert 400 <= r.status_code < 500, (cart, r.status_code)


@pytest.mark.parametrize("cart", ["sat_math", "gre_quant", "gmat_quant"])
def test_the_maths_sections_are_open(client, cart):
    c, h = client
    assert c.post("/v1/practice/sessions", headers=h, json={"cartridge": cart, "length": 3}).status_code == 200


def test_full_length_mocks_are_not_offered_but_section_mocks_run(client):
    c, h = client
    assert c.get("/v1/mocks/full", headers=h).json() == {}
    r = c.post("/v1/mocks/full", headers=h, params={"exam": "sat_full"})
    assert 400 <= r.status_code < 500
    assert c.post("/v1/mocks", headers=h, params={"cartridge": "sat_math"}).status_code == 200


def test_checks_of_removed_sections_and_the_public_catalog(client):
    c, h = client
    r = c.post("/v1/check", headers=h, json={"cartridge": "act_math", "question_id": "x", "working": "x = 1"})
    assert 400 <= r.status_code < 500
    p = c.get("/v1/platform").json()
    assert p["coming_soon"] == [] and p["coming_soon_exams"] == []
    assert p["full_mocks"] == {"sat": False, "gre": False, "gmat": False} and p["english_features"] is False
