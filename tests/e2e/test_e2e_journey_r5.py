"""Round 5 Workstream A in a real browser: the first-session win (A2), Today's next-action card (A3), My Learning (A4)
and the upgrade prompt (A5), on a phone and a desktop, light and dark. Data is built through the real API."""
from __future__ import annotations

import pytest
from conftest import call, new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e


def trap_of(q):
    return next(((str(t.answer), t.misconception) for t in q.traps if t.misconception and str(t.answer).strip()),
                ("zzz", None))


def right_of(q):
    return sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value


def diagnostic(live_server, server_app, token, wrong=6):
    cart = server_app.state.cartridges["sat_math"]
    sid = call(live_server, token, "POST", "/v1/practice/sessions", {"cartridge": "sat_math", "mode": "diagnostic"})["session_id"]
    for _ in range(wrong):
        it = call(live_server, token, "GET", f"/v1/practice/sessions/{sid}/next")["item"]
        call(live_server, token, "POST", f"/v1/practice/sessions/{sid}/answer",
             {"item_id": it["id"], "response": trap_of(cart.questions[it["id"]])[0], "seconds": 20})
    return sid


def fix_once(live_server, server_app, token, mid):
    from prepzy_check.learning import _resolve
    nx = call(live_server, token, "POST", f"/v1/learning/mistakes/{mid}/next")
    q = _resolve(server_app.state.cartridges["sat_math"], nx["item"]["id"])
    return call(live_server, token, "POST", f"/v1/learning/mistakes/{mid}/answer",
                {"item_id": nx["item"]["id"], "response": right_of(q)})


@pytest.fixture()
def acct(live_server, server_app, monkeypatch):
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    a = new_account(live_server)
    call(live_server, a["token"], "PUT", "/v1/goals", {"exam": "sat", "target": 1350, "test_date": None,
                                                         "hours_per_week": 6})      # setup done: Today shows its card
    return a


def test_first_win_found_then_fixed_once_with_the_students_own_before_and_after(live_server, server_app, page, acct):
    pg = page
    diagnostic(live_server, server_app, acct["token"])
    sign_in(pg, live_server, acct, route="#win")
    pg.wait_for_selector("a.btn.hi[href^='#fix/']")
    txt = pg.inner_text("#main").lower()
    assert ("your first mistake" in txt or "your first likely mistake" in txt) and "before: your" in txt and "not mastery" in txt
    assert no_horizontal_overflow(pg)
    mid = pg.get_attribute("a.btn.hi[href^='#fix/']", "href").split("/")[1]
    fix_once(live_server, server_app, acct["token"], mid)
    pg.reload()
    pg.wait_for_selector(".beforeafter")
    txt = pg.inner_text("#main").lower()
    assert "fixed it once" in txt and "before: your" in txt and "after: you" in txt
    assert "you beat" not in txt, "one fix is never called beating the mistake"
    assert no_horizontal_overflow(pg)


QUICK = ("Quick adaptive set", "Beat your mistakes", "Check my working", "Mock exam", "My plan")


@pytest.mark.parametrize("width,dark", [(360, False), (390, True), (1024, False), (1440, True)])
def test_today_next_action_card_new_then_with_mistakes(live_server, server_app, page_for, acct, width, dark):
    pg = page_for(width=width, dark=dark)
    sign_in(pg, live_server, acct)
    pg.wait_for_selector(".nextcard")
    txt = pg.inner_text("#main")
    assert "quick adaptive set" in txt.lower() and "About 10 minutes" in txt and "Quick actions" in txt
    assert "baseline" not in txt.lower(), "Today has no separate baseline prompt"
    assert "Three skills to focus on" not in txt, "no evidence yet: no skills are named"
    assert no_horizontal_overflow(pg)
    diagnostic(live_server, server_app, acct["token"], wrong=9)
    pg.reload()
    pg.wait_for_selector(".primary-next #diag")
    txt = pg.inner_text("#main")
    # B5 (1 Dec): the unfinished baseline is the ONE top card; the next action does not stack beside it
    assert pg.locator(".primary-next").count() == 1 and pg.locator("#diag").count() == 1
    assert "Finish your baseline (3 left)" in txt and "do this first" not in txt.lower()
    assert "Evidence still pending" in txt
    assert "Three skills to focus on" in txt and "See why" in txt
    for q in QUICK:
        assert q in txt, q
    assert "second baseline" not in txt.lower() and "12-question" not in txt
    pg.locator(".prio details summary").first.click()
    assert "Based on" in pg.inner_text(".prio details[open]")
    assert no_horizontal_overflow(pg)
    assert pg.locator("h1").count() == 1


@pytest.mark.parametrize("width,dark", [(360, False), (430, True), (1024, True), (1440, False)])
def test_my_learning_four_questions_evidence_and_no_overflow(live_server, server_app, page_for, acct, width, dark):
    pg = page_for(width=width, dark=dark)
    diagnostic(live_server, server_app, acct["token"], wrong=9)
    sign_in(pg, live_server, acct, route="#learning")
    pg.wait_for_selector(".pcard")
    if width <= 640:                                  # a phone opens on the top three, history behind a button
        assert pg.locator("#history").is_hidden() and pg.locator(".pcard:visible").count() <= 3
        assert "work on" in pg.inner_text("#main").lower() and "what should i do next?" in pg.inner_text("#main").lower()
        pg.click("#allhist")
        assert pg.get_attribute("#allhist", "aria-expanded") == "true" and pg.locator("#history").is_visible()
    txt = pg.inner_text("#main").lower()
    for q in ("what am i struggling with?", "what have i fixed?", "what keeps coming back?", "what should i do next?"):
        assert q in txt, q
    assert "nothing beaten yet" in txt and pg.locator(".pcard.beaten").count() == 0, "nothing is beaten without the real mastery path"
    pg.locator(".pcard details summary").first.click()
    assert "different question" in pg.inner_text(".pcard details[open]")
    assert no_horizontal_overflow(pg)
    assert pg.locator("h1").count() == 1


def test_check_that_cannot_judge_a_line_always_offers_a_next_step(live_server, page, acct):
    pg = page
    sign_in(pg, live_server, acct, route="#check")
    pg.wait_for_selector("#checkresult", state="attached")
    pg.evaluate("""renderCheckResult({verdict: 'cannot_prove', headline: 'x', first_wrong_step: null, lines: [{text: 'x = 4', status: 'unchecked'}],
        remediation: [], lines_to_confirm: [], question: null})""")
    pg.wait_for_selector("#abstain")
    txt = pg.inner_text("#abstain").lower()
    assert "cannot prove this one" in txt and "re-check" in txt and "similar question" in txt and "ask prepzy" in txt
    for term in ("checker v2", "transcription v2", "engine", "bkt"):
        assert term not in pg.inner_text("#main").lower()
    assert pg.locator("#abconfirm, #absimilar, #abask").count() == 3
    box = pg.locator("#abask").bounding_box()
    assert box["height"] >= 44 and box["width"] >= 44, "tap targets are at least 44 px"
    assert no_horizontal_overflow(pg)


def test_today_shows_recent_progress_after_a_fix_and_no_raw_streak(live_server, server_app, page, acct):
    diagnostic(live_server, server_app, acct["token"], wrong=9)
    mid = call(live_server, acct["token"], "GET", "/v1/learning/mistakes?cartridge=sat_math")["mistakes"][0]["id"]
    fix_once(live_server, server_app, acct["token"], mid)
    sign_in(pg := page, live_server, acct)
    pg.wait_for_selector("#recent")
    txt = pg.inner_text("#recent").lower()
    assert "fixed on your own" in txt and "last 7 days" in txt
    assert "in a row" not in pg.inner_text("#main").lower()


def test_today_shows_one_top_card_setup_then_baseline_then_next(live_server, server_app, page):
    """B5 (1 Dec): setup, the last setup step, the baseline resume and the next action never stack. One top card, in the
    order finish setup > resume baseline > the next action."""
    a = new_account(live_server)
    diagnostic(live_server, server_app, a["token"], wrong=3)                  # a baseline in progress, no goal yet
    sign_in(page, live_server, a)
    page.wait_for_selector(".primary-next")
    txt = page.inner_text("#main")
    assert page.locator(".primary-next").count() == 1 and page.locator("#setupcard").count() == 1
    assert "Finish setting up" in txt and "Finish your baseline" not in txt and "One last setup step" not in txt
    call(live_server, a["token"], "PUT", "/v1/goals", {"exam": "sat", "target": 1350, "hours_per_week": 6})
    page.reload()
    page.wait_for_selector(".primary-next #diag")
    txt = page.inner_text("#main")
    assert page.locator(".primary-next").count() == 1 and page.locator("#diag").count() == 1
    assert "Finish setting up" not in txt and "Do this first" not in txt and txt.count("Finish your baseline") == 2
