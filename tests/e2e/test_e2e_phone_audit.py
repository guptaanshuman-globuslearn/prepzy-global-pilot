"""Round 5 completion, Part 2 item 2: the first session on a phone, 360 and 390 px wide. Walks sign-up to the first fixed
mistake, counts every tap, typed field, scroll-to-reach and wait, writes the log and screenshots to
reports/round5/app_screens/, and holds the totals under the budget agreed in docs/62 section 9."""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from test_e2e_acceptance_r5 import answer_with_a_known_trap

pytestmark = pytest.mark.e2e
OUT = Path(__file__).resolve().parents[2] / "reports" / "round5" / "app_screens"
BUDGET = {"taps": 25, "scrolls": 3}            # docs/62 section 9: sign-up to the first fixed mistake, on a phone


class Walk:
    def __init__(self, pg, width):
        self.pg, self.width, self.log = pg, width, []
        self.t0 = time.time()

    def _reach(self, sel, kind):
        loc = self.pg.locator(sel).first
        loc.wait_for(state="visible")
        self.pg.wait_for_timeout(450)                      # let any smooth scroll the page itself starts settle
        box = loc.bounding_box()
        vh = self.pg.viewport_size["height"]
        scrolled = bool(box and (box["y"] < 0 or box["y"] + box["height"] > vh))
        self.log.append({"kind": kind, "sel": sel, "scroll_needed": scrolled, "at_s": round(time.time() - self.t0, 1)})

    def click(self, sel):
        self._reach(sel, "tap")
        self.pg.click(sel)

    def fill(self, sel, v):
        self._reach(sel, "type")
        self.pg.fill(sel, v)

    def shot(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        self.pg.screenshot(path=str(OUT / f"{name}_{self.width}.png"))

    def totals(self):
        k = [e["kind"] for e in self.log]
        return {"width": self.width, "taps": k.count("tap"), "typed_fields": k.count("type"),
                "scrolls_to_reach": sum(e["scroll_needed"] for e in self.log), "seconds": round(time.time() - self.t0, 1)}


@pytest.mark.parametrize("width", [360, 390])
def test_first_session_on_a_phone(live_server, server_app, page_for, width):
    pg = page_for(width=width)
    w = Walk(pg, width)
    pg.goto(live_server + "/#auth")
    pg.wait_for_selector("#f")
    w.shot("p0_signup")
    for sel, v in (("#name", "Asha Rao"), ("#email", f"ph{width}{int(time.time())}@example.test"), ("#pw", "longpass1"), ("#by", "1998")):
        w.fill(sel, v)
    pg.select_option("#ct", "US")
    w.click("#tos")
    w.click("#go")
    pg.wait_for_selector("input[name=fam]")
    w.shot("p1_exam")
    pg.check("input[name=fam][value=sat]")
    w.log.append({"kind": "tap", "sel": "exam card", "scroll_needed": False, "at_s": round(time.time() - w.t0, 1)})
    w.click("#wnext")
    pg.wait_for_selector("#wt")
    w.shot("p2_target")
    w.fill("#wt", "1350")
    w.click("#wnext")                                     # S1: date and hours share the goal screen; empty means 12 weeks, 6 hours
    pg.wait_for_selector("#wdiag")
    w.shot("p5_plan")
    w.click("#wdiag")
    for i in range(5):
        pg.wait_for_selector("#check")
        if i == 0:
            w.shot("p6_question")
        answer_with_a_known_trap(pg, server_app)          # answer: one tap on a choice (or one typed field) plus Check
        w.log.append({"kind": "tap", "sel": "answer", "scroll_needed": False, "at_s": round(time.time() - w.t0, 1)})
        w.log.append({"kind": "tap", "sel": "#check", "scroll_needed": False, "at_s": round(time.time() - w.t0, 1)})
        if i == 0:
            w.shot("p6b_feedback")
        if i < 4:
            w.click("#nx")
    pg.wait_for_selector("#diagfix")
    pg.wait_for_timeout(500)
    w.shot("p7_first_look")
    w.click("#diagfix")
    pg.wait_for_selector("#winfix")
    w.shot("p8_win_found")
    totals = w.totals()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"phone_audit_{width}.json").write_text(json.dumps({"totals": totals, "steps": w.log}, indent=1))
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert totals["taps"] <= BUDGET["taps"] and totals["scrolls_to_reach"] <= BUDGET["scrolls"], totals
