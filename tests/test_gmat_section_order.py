"""The real GMAT lets the test taker answer the three sections in any order and take the one optional break
after the first or second section (https://www.mba.com/exams/gmat-exam/about/exam-structure, checked 2026-11-09;
content/exam_specs.json gmat.di). The full simulation must offer the same choice and nothing else."""

import json
import random
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.mocks import FULL_EXAMS, MockError, Mocks
from test_v15_exams import _mocks, carts  # noqa: F401  (module-scoped fixture reused)

ROOT = Path(__file__).resolve().parent.parent


def _sections(m, student, view):
    return m._load(student, view["id"])["sections"]


def test_spec_file_states_any_order_and_the_break_rule():
    specs = json.loads((ROOT / "content" / "exam_specs.json").read_text())
    di = next(e for e in specs["entries"] if e["id"] == "gmat.di")
    assert "any order" in di["breaks"] and "first or second" in di["breaks"]
    assert "https://www.mba.com/exams/gmat-exam/about/exam-structure" in di["sources"]
    assert FULL_EXAMS["gmat_full"]["choose_order"] is True
    assert not FULL_EXAMS["sat_full"].get("choose_order")


def test_default_order_is_unchanged_with_the_break_after_the_second_section(carts):  # noqa: F811
    m = _mocks(carts)
    secs = _sections(m, "a", m.create_full("a", "gmat_full", rng=random.Random(1)))
    assert [s["stream"] for s in secs] == ["quant", "verbal", "di"]
    assert [s["break_after"] for s in secs] == [0, 600, 0]


@pytest.mark.parametrize("order", [["di", "quant", "verbal"], ["verbal", "di", "quant"], ["quant", "di", "verbal"]])
@pytest.mark.parametrize("brk,expected", [("first", [600, 0, 0]), ("second", [0, 600, 0]), (None, [0, 600, 0])])
def test_student_chosen_order_and_break_position(carts, order, brk, expected):  # noqa: F811
    m = _mocks(carts)
    secs = _sections(m, "b", m.create_full("b", "gmat_full", order=order, break_after=brk, rng=random.Random(2)))
    assert [s["stream"] for s in secs] == order
    assert [s["break_after"] for s in secs] == expected
    assert [s["n"] for s in secs] == [{"quant": 21, "verbal": 23, "di": 20}[k] for k in order]
    assert next(s for s in secs if s["stream"] == "di")["tools"] == ["calculator"]      # calculator stays with DI only
    assert sum(1 for s in secs if s["tools"]) == 1


@pytest.mark.parametrize("bad", [["quant", "verbal"], ["quant", "quant", "di"], ["quant", "verbal", "di", "di"],
                                 ["quant", "verbal", "writing"], []])
def test_anything_but_a_permutation_is_refused(carts, bad):  # noqa: F811
    with pytest.raises(MockError):
        _mocks(carts).create_full("c", "gmat_full", order=bad)


def test_break_position_is_validated_and_other_exams_stay_fixed(carts):  # noqa: F811
    m = _mocks(carts)
    with pytest.raises(MockError):
        m.create_full("d", "gmat_full", break_after="third")
    with pytest.raises(MockError):
        m.create_full("d", "sat_full", order=["x"])


def test_a_whole_exam_in_a_chosen_order_runs_and_scores_all_three_sections(carts):  # noqa: F811
    from test_v15_exams import _run
    m = _mocks(carts)
    mid = m.create_full("e", "gmat_full", order=["di", "verbal", "quant"], break_after="first",
                        rng=random.Random(3))["id"]
    res = _run(m, "e", mid)
    total = res["score"]["total"]
    lo, hi = total["scale"]
    assert total["estimate"] >= lo + 0.7 * (hi - lo), total          # same estimate whatever the order
    assert set(res["score"]["sections"]) == {"gmat_quant", "gmat_verbal", "gmat_di"}
    assert [e["cartridge"] for e in res["review"]][0] == "gmat_di"    # the review follows the order taken


def test_http_route_and_ui_expose_the_choice(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 40)
    c = TestClient(create_app(serve_web=True, db=Store(":memory:")), raise_server_exceptions=False)
    r = c.post("/v1/auth/signup", json={"email": "order@example.test", "password": "correct horse 9 battery",
                                        "name": "Order", "birth_year": 1990})
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    info = c.get("/v1/mocks/full", headers=h).json()["gmat_full"]
    assert info["choose_order"] is True and [s["key"] for s in info["sections"]] == ["quant", "verbal", "di"]
    assert c.get("/v1/mocks/full", headers=h).json()["sat_full"]["choose_order"] is False
    bad = c.post("/v1/mocks/full?exam=gmat_full&order=quant,quant,di", headers=h)
    assert bad.status_code == 409
    ok = c.post("/v1/mocks/full?exam=gmat_full&order=di,quant,verbal&break_after=first", headers=h)
    if info["available"]:
        assert ok.status_code == 200, ok.text
        mid = ok.json()["id"]
        assert c.get(f"/v1/mocks/{mid}", headers=h).json()["section"]["name"] == "Data Insights"
    html = (ROOT / "web" / "app.html").read_text()
    assert "data-order-slot" in html and "&order=" in html and "data-break-after" in html
    assert 'onclick="' not in html and 'onchange="' not in html           # CSP: no inline handlers
