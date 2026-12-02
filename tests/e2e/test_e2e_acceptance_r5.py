"""Round 5 acceptance test (contract, additional instruction 8). A new student registers, chooses an exam, sets a goal,
begins ONE adaptive baseline, gets an honest provisional first look, completes a mistake-fixing loop, sees a personalised
next action on Today and makes an informed free-versus-paid decision, without ever being asked to repeat a diagnostic."""
from __future__ import annotations

import pytest
from test_e2e_onboarding import choose_exam, sign_up

pytestmark = pytest.mark.e2e


def answer_with_a_known_trap(pg, server_app):
    """Answer the question on screen with the wrong answer a declared trap explains (a real, nameable mistake)."""
    pg.wait_for_selector("#check")
    cur = pg.evaluate("api('/v1/practice/sessions/active').then((r) => r.sessions[0].current)")
    q = server_app.state.cartridges["sat_math"].questions[cur]
    ans = next((str(t.answer) for t in q.traps if t.misconception and str(t.answer).strip()), None)
    if ans is None:                                                       # an item with no declared trap: any wrong answer
        ans = next((k for k in "ABCDE" if k not in (q.correct_choices or []) and pg.locator(f'.choice[data-k="{k}"]').count()), "0")
    if pg.locator(".choice").count():
        pg.locator(f'.choice[data-k="{ans}"]').click()
    else:
        pg.locator("#main input:not([type=radio]):not([type=checkbox]):not([type=hidden])").first.fill(ans)
    pg.click("#check")
    pg.wait_for_selector("#nx")


def test_new_student_registers_baselines_fixes_and_chooses_free_or_paid(live_server, server_app, page, payments):
    pg = page
    sign_up(pg, live_server, country="US")
    choose_exam(pg, "sat")                                                    # 1. registers and chooses an exam
    assert "why we ask" in pg.inner_text("#main").lower()                    # one question per screen, each explained
    pg.fill("#wt", "1350")                                                    # 2. sets a goal: target, date, time on one screen
    pg.evaluate("document.querySelector('#wd').value = dayPlus(70)")
    pg.click("[data-hours='6']")
    pg.click("#wnext")
    pg.wait_for_selector("#wdiag")
    assert "adaptive baseline" in pg.inner_text("#main").lower()
    assert "does not claim to find all your strengths" in pg.inner_text("#main").lower()

    pg.click("#wdiag")                                                        # 3. ONE adaptive baseline, stage 1
    for i in range(5):
        pg.wait_for_selector("#check")
        assert f"Question {i + 1} of 12" in pg.inner_text("#main")
        answer_with_a_known_trap(pg, server_app)
        if i < 4:
            pg.click("#nx")
    pg.wait_for_selector("#diagfix")                                          # 4. honest, provisional first look
    insight = pg.inner_text("#fb").lower()
    assert "provisional" in insight and ("likely" in insight or "no mistake pattern is named" in insight)
    assert "thinner picture" in insight or "broader picture" in insight or "fairer picture" in insight
    assert "official" not in insight or "not an official" in insight

    pg.click("#diagfix")                                                      # 5. the repair moment, inside the sequence
    pg.wait_for_selector("#winfix")
    assert "not mastery" in pg.inner_text("#main").lower()
    assert pg.locator("#wcont").count() == 1, "the rest of the baseline is still offered, in the same assessment"
    mid = pg.get_attribute("#winfix", "href").split("/")[1]
    pg.click("#winfix")
    pg.wait_for_selector("#go")
    nx = pg.evaluate(f"api('/v1/learning/mistakes/{mid}/next', {{method: 'POST', body: '{{}}'}})")
    from prepzy_check.learning import _resolve
    q = _resolve(server_app.state.cartridges["sat_math"], nx["item"]["id"])
    key = sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value
    if pg.locator(".choice").count():
        pg.locator(f'.choice[data-k="{key}"]').click()
    else:
        pg.locator("#main input:not([type=radio]):not([type=checkbox]):not([type=hidden])").first.fill(str(key))
    if pg.locator("#wk").count():
        pg.fill("#wk", "\n".join(q.solution))
    pg.click("#go")
    pg.wait_for_selector("#fb a[href='#win']")
    pg.click("#fb a[href='#win']")                                            # before / after of their own answer
    pg.wait_for_selector(".beforeafter")
    win = pg.inner_text("#main").lower()
    assert "before: your" in win and "after: you" in win and "you beat" not in win

    pg.goto(live_server + "/#home")                                           # 6. ONE top card (B5): setup comes first
    pg.wait_for_selector(".primary-next")
    today = pg.inner_text("#main").lower()
    assert pg.locator(".primary-next").count() == 1 and pg.locator("#setupnote").count() == 1
    assert "one last setup step" in today and "finish your baseline" not in today and "do this first" not in today
    assert "start your adaptive baseline" not in today and "12-question" not in today and "in a row" not in today
    assert "about 20 checked answers" in today, "the student is told when the estimate appears"
    pg.goto(live_server + "/#plan")                                           # My Plan offers the same resume, no old prompt
    pg.wait_for_selector("#planbase")
    plan_txt = pg.inner_text("#main").lower()
    assert "finish your baseline (7 left)" in plan_txt and "12-question" not in plan_txt and "start the baseline" not in plan_txt

    pg.goto(live_server + "/#welcome/pass")                                   # 7. an informed free-versus-paid choice
    pg.wait_for_selector("#wfree")
    plans = pg.inner_text("#main").lower()
    assert "never renews by itself" in plans and "free stays free" in plans and "$14" in plans
    pg.click("#wfree")
    pg.wait_for_selector(".primary-next #diag")                               # setup done: resuming the baseline leads
    today = pg.inner_text("#main").lower()
    assert pg.locator(".primary-next").count() == 1 and pg.locator("#diag").count() == 1
    assert "finish your baseline (7 left)" in today, "the unfinished baseline resumes the same assessment, with what is left"
    assert "do this first" not in today and "one last setup step" not in today
    assert "start your adaptive baseline" not in today
    pg.click("#diag")                                                         # resumes: question 6 of the same set
    pg.wait_for_selector("#check")
    assert "Question 6 of 12" in pg.inner_text("#main")


def test_demo_handoff_from_the_site_is_recorded_once_after_signup_and_preselects_the_exam(live_server, server_app, page):
    import json
    import time
    from urllib.parse import quote
    from prepzy_check import demo_attempt
    pack = json.loads((demo_attempt.PACK).read_text())["samples"]
    s = next(x for x in pack if x["exam"] == "gre_quant" and x["outcome"] == "found_error")
    rec = {"sample_id": s["sample_id"], "exam": s["exam"], "ran_at": "2026-11-18T10:00:00.000Z", "outcome": s["outcome"],
           "first_wrong_line": s["first_wrong"]["line"], "misconception_id": s["first_wrong"]["misconception_id"]}
    page.goto(live_server + "/#demo=" + quote(json.dumps(rec)))
    page.wait_for_selector("#f")
    assert "demo=" not in page.url                                             # the record never stays in the address bar
    db = server_app.state.student_db
    n0 = db.one("SELECT COUNT(*) n FROM demo_attempts")["n"]                   # other tests share this server
    page.wait_for_timeout(500)
    assert db.one("SELECT COUNT(*) n FROM demo_attempts")["n"] == n0           # nothing is sent before sign-up
    sign_up(page, live_server)
    assert page.is_checked("input[name=fam][value=gre]") and page.locator("#demonote").count() == 1
    for _ in range(40):                                                        # posted once, after sign-up and consent
        if db.one("SELECT COUNT(*) n FROM demo_attempts")["n"] > n0:
            break
        time.sleep(0.25)
    assert db.one("SELECT COUNT(*) n FROM demo_attempts")["n"] == n0 + 1
    assert page.evaluate("sessionStorage.getItem('prepzy.demo.v1')") is None


@pytest.mark.parametrize("width", [360, 390])
def test_baseline_left_at_a_question_resumes_there_after_a_reload(live_server, server_app, page_for, width):
    from conftest import call, new_account, sign_in
    pg = page_for(width=width)
    acct = new_account(live_server)
    tok = acct["token"]
    call(live_server, tok, "PUT", "/v1/goals", {"exam": "sat", "target": 1300, "hours_per_week": 5})
    sess = call(live_server, tok, "POST", "/v1/practice/sessions", {"cartridge": "sat_math", "mode": "diagnostic"})
    carts = server_app.state.cartridges["sat_math"].questions
    for _ in range(3):                                                        # three answered, left at question 4
        it = call(live_server, tok, "GET", f"/v1/practice/sessions/{sess['session_id']}/next")["item"]
        q = carts[it["id"]]
        resp = sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value
        call(live_server, tok, "POST", f"/v1/practice/sessions/{sess['session_id']}/answer",
             {"item_id": it["id"], "response": resp, "seconds": 10})
    sign_in(pg, live_server, acct, route="#home")
    pg.wait_for_selector(".home-head")
    pg.reload()                                                               # a reload changes nothing
    pg.wait_for_selector(".home-head")
    today = pg.inner_text("#main").lower()
    assert "finish your baseline (9 left)" in today and "12-question" not in today
    pg.click("#diag")
    pg.wait_for_selector("#check")
    assert "Question 4 of 12" in pg.inner_text("#main"), "the same assessment, at the same question"
    pg.reload()                                                               # a reload on the question itself
    pg.wait_for_selector("#main")
    pg.wait_for_load_state("networkidle")                                     # let the reloaded page's own render finish
    pg.goto(live_server + "/#plan")
    pg.wait_for_function("() => document.querySelector('#main').innerText.toLowerCase().includes('finish your baseline (9 left)')")
    pg.wait_for_load_state("networkidle")
    for _ in range(6):                                                        # the page may re-render once while loading
        try:
            pg.click("#planbase", timeout=4000)
            break
        except Exception:                                                     # noqa: BLE001
            pg.wait_for_timeout(300)
    pg.wait_for_selector("#check")
    assert "Question 4 of 12" in pg.inner_text("#main")
