"""R7 step 4 in a real browser: the check can prove the answer wrong but cannot locate a line. The student sees the verdict
it can prove, is told plainly "I can't pin down the line", and always gets three next steps (never a dead end)."""
from __future__ import annotations

import json

import pytest
from conftest import new_account, no_horizontal_overflow, sign_in, call

pytestmark = pytest.mark.e2e

RESULT = {
    "verdict": "incorrect", "headline": "Your answer is incorrect.", "answer_status": "incorrect", "first_wrong_step": None,
    "lines": [{"text": "d = 60 + 45", "status": "unchecked"}, {"text": "Answer: D", "status": "unchecked"}],
    "remediation": [], "lines_to_confirm": [], "question": None, "misconception": None,
    "explanation": {"full_solution": ["d^2 = 60^2 + 45^2 = 5625", "d = 75", "Answer: A"]},
}


@pytest.fixture()
def acct(live_server, monkeypatch):
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    a = new_account(live_server)
    call(live_server, a["token"], "PUT", "/v1/goals", {"exam": "sat", "target": 1350, "test_date": None, "hours_per_week": 6})
    return a


@pytest.mark.parametrize("width,dark", [(360, False), (390, True)])
def test_no_line_found_says_so_plainly_and_offers_three_next_steps(live_server, page_for, acct, width, dark):
    pg = page_for(width=width, dark=dark)
    sign_in(pg, live_server, acct, route="#check")
    pg.wait_for_selector("#checkresult", state="attached")
    sent = []
    pg.on("request", lambda r: sent.append(json.loads(r.post_data or "{}")) if r.url.endswith("/v1/events") else None)
    pg.evaluate("r => renderCheckResult(r)", RESULT)
    pg.wait_for_selector("#noline")
    txt = pg.inner_text("#noline").lower()
    assert "i can't pin down the line" in txt
    assert "does not match the verified answer key" in txt
    assert "compare my lines with the worked steps" in txt and "similar question" in txt and "ask prepzy about this" in txt
    assert pg.locator("#abstain").count() == 0, "the cannot-prove panel must not also say nothing is wrong"
    assert "your answer is not right" in pg.inner_text("#checkresult").lower()
    assert pg.locator("#checkresult [aria-current=step]").count() == 0, "no line is circled"
    for sel in ("#nlcompare", "#nlsimilar", "#nlask"):
        box = pg.locator(sel).bounding_box()
        assert box["height"] >= 44 and box["width"] >= 44, sel
    assert no_horizontal_overflow(pg)
    pg.click("#nlcompare")
    assert pg.evaluate("document.querySelector('#vsol').open") is True
    pg.wait_for_timeout(300)
    assert any(s.get("event") == "no_line_found" and s["props"] == {"action": "shown"} for s in sent)
    assert any(s.get("event") == "no_line_found" and s["props"] == {"action": "compare"} for s in sent)
    for term in ("checker v2", "transcription v2", "engine", "bkt"):
        assert term not in pg.inner_text("#main").lower()


def test_no_line_found_without_worked_steps_falls_back_to_recheck(live_server, page, acct):
    pg = page
    sign_in(pg, live_server, acct, route="#check")
    pg.wait_for_selector("#checkresult", state="attached")
    pg.evaluate("r => renderCheckResult(r)", {**RESULT, "explanation": None})
    pg.wait_for_selector("#noline")
    assert "edit and re-check my lines" in pg.inner_text("#noline").lower()
    pg.click("#nlcompare")
    pg.wait_for_selector("#working")           # back in the editor with the lines kept
    assert "d = 60 + 45" in pg.input_value("#working")
