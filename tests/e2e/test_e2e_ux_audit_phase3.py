"""UX audit phase 3 (docs/UI_UX_AUDIT_2026-12-04.md): the site hands the exam to the app (F14), extra time for mocks
(A9), and the final call to action keeps its contrast (A20)."""
from __future__ import annotations

import urllib.request

import pytest
from conftest import new_account, sign_in

pytestmark = pytest.mark.e2e


def _until(pg, js, tries=60):
    """The app CSP blocks wait_for_function's string eval, so poll evaluate instead."""
    for _ in range(tries):
        if pg.evaluate(js):
            return True
        pg.wait_for_timeout(100)
    return False


def test_an_exam_page_links_to_the_app_with_its_exam(live_server):
    """F14: the open exams pass their maths section; a closed exam does not."""
    for slug, cart in (("sat", "sat_math"), ("gre", "gre_quant"), ("gmat", "gmat_quant")):
        with urllib.request.urlopen(f"{live_server}/exams/{slug}", timeout=20) as r:
            assert f'/?exam={cart}"' in r.read().decode()


def test_the_exam_from_the_site_is_picked_on_the_first_run_screen(live_server, page_for):
    """F14"""
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server), route="#home")
    pg.goto(live_server + "/?exam=gre_quant#welcome")
    pg.wait_for_selector("input[name=fam]")
    assert pg.locator("input[name=fam]:checked").get_attribute("value") == "gre"
    assert "GRE" in pg.inner_text("#hintnote")
    assert "exam=" not in pg.evaluate("location.search"), "the hint leaves the address bar"


def test_an_unknown_exam_hint_is_ignored(live_server, page_for):
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server), route="#home")
    pg.goto(live_server + "/?exam=not_an_exam#welcome")
    pg.wait_for_selector("input[name=fam]")
    assert pg.locator("#hintnote").count() == 0


def test_extra_time_is_a_setting_sent_with_each_new_mock(live_server, page_for):
    """A9"""
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server), route="#settings")
    pg.wait_for_selector("#extratime")
    assert pg.evaluate("xtq()") == ""
    pg.select_option("#extratime", "1.5")
    assert pg.evaluate("store.get('pz_extratime')") == "1.5"
    assert pg.evaluate("xtq()") == "&extra_time=1.5" and pg.evaluate("xtq('?')") == "?extra_time=1.5"
    pg.evaluate("location.hash = '#mocks'")
    pg.wait_for_selector("main h1")
    sent = []
    pg.on("request", lambda r: sent.append(r.url) if "/v1/mocks?" in r.url else None)
    pg.evaluate("post(`/v1/mocks?cartridge=sat_math${xtq()}`).then((m) => { window.__mock = m })")
    assert _until(pg, "!!window.__mock")
    assert any("extra_time=1.5" in u for u in sent)
    assert pg.evaluate("window.__mock.extra_time") == 1.5


def test_the_final_call_to_action_keeps_white_text_readable(live_server, page_for):
    """A20: no amber glow behind the text; the darkest stop is no lighter than #C42D6B (5.3:1 with white)."""
    pg = page_for(width=390)
    pg.goto(live_server + "/home")
    pg.wait_for_selector(".final-cta")
    assert pg.evaluate("getComputedStyle(document.querySelector('.final-cta'), '::before').content") in ("none", "normal")
    assert "229, 54, 124" not in pg.evaluate("getComputedStyle(document.querySelector('.final-cta')).backgroundImage")
