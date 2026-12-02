"""Backlog section 6 in a real browser: the two-minute note and a trap alert on the concept page after a repair, the
trap alert on "What I learned", and the Revise page (revision sheet that prints on its own, flashcards from the
student's own wrong line, strategy and pacing)."""
from __future__ import annotations

import pytest
from conftest import call, new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e

WRONG = "20% of 40 = 8"


@pytest.fixture()
def acct(live_server, server_app, monkeypatch):
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    a = new_account(live_server)
    call(live_server, a["token"], "PUT", "/v1/goals", {"exam": "sat", "target": 1350, "test_date": None, "hours_per_week": 6})
    L = server_app.state.learning
    q = L.carts["sat_math"].questions["sat-psd-001"]
    mid = L.observe(a["student_id"], "sat_math", q, correct=False, response=None, misconception="pct.wrong_base",
                    source="check", proven=True, idem="e2e-rev-1",
                    detail={"input_mode": "typed", "first_error": {"line": 1, "text": WRONG, "basis": "proof",
                                                                    "before": []}})["mistake"]["id"]
    L.record_repair(a["student_id"], mid, "0.8P = 40\nP = 50", "correct")
    return a


def test_notes_trap_alerts_sheet_flashcards_and_strategy(live_server, page_for, acct):
    pg = page_for(width=360)
    sign_in(pg, live_server, acct, route="#concept/percentages")
    pg.wait_for_selector("#twominute")
    note = pg.inner_text("#twominute")
    assert "Rule." in note and "Trap" in note and "Prepzy team, 1 Dec 2026, pending review" in note
    assert pg.locator("#twominute .revlines li").count() == 3
    assert "Trap alert" in pg.inner_text("#trapalerts")
    assert no_horizontal_overflow(pg)

    pg.goto(live_server + "/#learning")
    pg.wait_for_selector("#revlinks")
    assert pg.locator("#trapalerts [data-alert='pct.wrong_base']").count() == 1

    pg.click("#revlinks a[href='#revise/cards']")
    pg.wait_for_selector(".flashcard[data-side=front]")
    assert "20% of 40 = 8" in pg.inner_text(".flashcard").replace(" ", "")
    pg.click("#fflip")
    back = pg.inner_text(".flashcard[data-side=back]")
    assert "your checked rewrite" in back and "Rule." in back
    assert no_horizontal_overflow(pg)

    pg.goto(live_server + "/#revise/sheet")
    pg.wait_for_selector("#revsheet")
    assert pg.locator("#revsheet [data-sheet]").count() == 1
    assert pg.locator("#printsheet").is_visible()
    pg.emulate_media(media="print")
    assert not pg.locator("#printsheet").is_visible() and not pg.locator("nav.rail").is_visible()
    assert pg.locator("#revsheet").is_visible()
    pg.emulate_media(media="screen")

    pg.goto(live_server + "/#revise/strategy")
    pg.wait_for_selector("#pacing")
    assert pg.locator("#pacing tbody tr").count() == 2
    assert "plug in an answer" in pg.inner_text("#main").lower()
    assert no_horizontal_overflow(pg)
