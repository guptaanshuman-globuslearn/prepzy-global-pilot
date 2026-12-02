"""Backlog section 9: the hourly canary (src/prepzy_check/canary.py, GET /canary, scripts/canary.py)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prepzy_check import canary
from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all
from prepzy_check.catalog import LIVE
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "canary-token-" + "k" * 20


@pytest.fixture(scope="module")
def verified():
    return load_all(ROOT / "cartridges")


def test_every_open_exam_has_a_canary_and_it_passes(verified):
    assert set(LIVE) <= set(canary.CANARY)
    body = canary.run(verified)
    assert body["ok"], body
    for cid in LIVE:
        row = body["exams"][cid]
        assert row == {"question": canary.CANARY[cid], "ok": True, "right": "correct", "wrong": "incorrect"}


def test_a_missing_question_or_an_exam_without_a_canary_fails(verified, monkeypatch):
    monkeypatch.setitem(canary.CANARY, "sat_math", "no-such-item")
    body = canary.run(verified)
    assert not body["ok"] and "not in the served bank" in body["exams"]["sat_math"]["problem"]
    body = canary.run(verified, exams=("act_math",))
    assert not body["ok"] and body["exams"]["act_math"]["problem"] == "no canary question for this exam"


def test_a_wrong_verdict_fails_the_canary(verified):
    class Lying:
        def check(self, request):
            return canary.Checker(verified).check(request.__class__(
                cartridge=request.cartridge, question_id=request.question_id, working_text="x = 999"))
    body = canary.run(verified, checker=Lying(), exams=("sat_math",))
    assert not body["ok"] and "right" in body["exams"]["sat_math"]["problem"]


def test_the_http_canary_needs_the_metrics_token(monkeypatch, tmp_path):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 40)
    monkeypatch.setenv("PREPZY_METRICS_TOKEN", TOKEN)
    app = create_app(db=Store(":memory:"), serve_web=False,
                     store=ProfileStore(tmp_path / "p", b"profile-secret-for-canary-1"))
    c = TestClient(app)
    assert c.get("/canary").status_code == 401
    assert c.get("/canary", headers={"Authorization": "Bearer nope"}).status_code == 401
    r = c.get("/canary", headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200 and r.json()["ok"] is True and r.headers["cache-control"] == "no-store"
    monkeypatch.setitem(canary.CANARY, "gre_quant", "no-such-item")
    r = c.get("/canary", headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 503 and r.json()["exams"]["gre_quant"]["ok"] is False
    monkeypatch.delenv("PREPZY_METRICS_TOKEN")
    assert c.get("/canary", headers={"Authorization": f"Bearer {TOKEN}"}).status_code == 404


def test_the_script_exits_zero_locally_and_two_without_a_token(monkeypatch):
    spec = importlib.util.spec_from_file_location("canary_script", ROOT / "scripts" / "canary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main([]) == 0
    monkeypatch.delenv("PREPZY_METRICS_TOKEN", raising=False)
    assert mod.main(["--url", "https://example.invalid"]) == 2
