"""Round 5 completion deliverable: screenshots of the final onboarding, Today, pricing, My learning, the abstain moment and
the demo hand-off, desktop and phone, light and dark, into reports/round5/app_screens/ (run with -m e2e; they overwrite)."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote

import pytest
from conftest import call, new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e
OUT = Path(__file__).resolve().parents[2] / "reports" / "round5" / "app_screens"


@pytest.mark.parametrize("width,dark", [(390, False), (390, True), (1280, False), (1280, True)])
def test_final_screens(live_server, server_app, page_for, width, dark):
    OUT.mkdir(parents=True, exist_ok=True)
    tag = f"{width}_{'dark' if dark else 'light'}"
    pg = page_for(width=width, dark=dark, height=844 if width < 600 else 900)
    acct = new_account(live_server)
    call(live_server, acct["token"], "PUT", "/v1/goals", {"exam": "sat", "target": 1350, "hours_per_week": 6})
    sign_in(pg, live_server, acct, route="#welcome")
    pg.wait_for_selector("input[name=fam]")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / f"final_onboarding_exam_{tag}.png"))
    pg.goto(live_server + "/#welcome/plan")
    pg.wait_for_selector("#wdiag")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / f"final_onboarding_plan_{tag}.png"))
    pg.goto(live_server + "/#welcome/pass")
    pg.wait_for_selector("#wfree")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / f"final_onboarding_pass_{tag}.png"))
    assert no_horizontal_overflow(pg)
    pg.goto(live_server + "/#plans")
    pg.wait_for_selector("h1")
    pg.wait_for_timeout(400)
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / f"final_pricing_{tag}.png"), full_page=True)
    assert no_horizontal_overflow(pg)
    pg.goto(live_server + "/#home")
    pg.wait_for_selector(".home-head")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / f"final_today_{tag}.png"))
    pg.goto(live_server + "/#check")
    pg.wait_for_selector("#checkresult", state="attached")
    pg.evaluate("""renderCheckResult({verdict: 'cannot_prove', headline: 'x', first_wrong_step: null,
        lines: [{text: '3x + 5 = 20', status: 'ok'}, {text: 'x = 4', status: 'unchecked'}], remediation: [], lines_to_confirm: [], question: null})""")
    pg.wait_for_selector("#abstain")
    pg.locator("#abstain").scroll_into_view_if_needed()
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / f"final_abstain_{tag}.png"))
    assert no_horizontal_overflow(pg)


@pytest.mark.parametrize("width", [390, 1280])
def test_demo_handoff_screens(live_server, server_app, page_for, width):
    pg = page_for(width=width)
    pack = json.loads(Path(__file__).resolve().parents[2].joinpath("web/site/demo_pack.json").read_text())["samples"]
    s = next(x for x in pack if x["exam"] == "sat_math" and x["outcome"] == "found_error")
    rec = {"sample_id": s["sample_id"], "exam": s["exam"], "ran_at": "2026-11-18T10:00:00.000Z", "outcome": s["outcome"],
           "first_wrong_line": s["first_wrong"]["line"], "misconception_id": s["first_wrong"]["misconception_id"]}
    pg.goto(live_server + "/#demo=" + quote(json.dumps(rec)))
    pg.wait_for_selector("#f")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / f"final_demo_signup_{width}.png"))
    from test_e2e_onboarding import sign_up
    sign_up(pg, live_server)
    pg.wait_for_selector("#demonote")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / f"final_demo_onboarding_{width}.png"))


def test_my_learning_phone_top_three(live_server, server_app, page_for):
    from test_e2e_journey_r5 import diagnostic
    pg = page_for(width=390)
    acct = new_account(live_server)
    diagnostic(live_server, server_app, acct["token"], wrong=9)
    sign_in(pg, live_server, acct, route="#learning")
    pg.wait_for_selector("#allhist")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / "final_my_learning_top3_390.png"))
    pg.click("#allhist")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / "final_my_learning_history_390.png"))
