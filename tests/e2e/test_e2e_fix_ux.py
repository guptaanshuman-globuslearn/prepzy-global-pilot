"""Brief 2.5 in the browser: Fix my mistakes names the skill on every card, groups cards by skill, gives each card
one primary action, and never leaves an unclassified pattern as a dead end. Phone and desktop, light and dark."""
from __future__ import annotations

import pytest
from conftest import call, new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e

SKILLS = ("linear_inequalities", "linear_functions", "linear_equations_one_variable", "linear_systems",
          "quadratics", "exponential_equations")      # round 3: skills with older items first (filler options)


def _unclassified_mistake(live_server, token, cart, skill) -> bool:
    """Answer one practice question on `skill` with a wrong choice no trap explains. Round 3: exam-level items tie
    every wrong option to a misconception, so the question is chosen directly (an older item with a filler option)."""
    picks = sorted(q.id for q in cart.questions.values() if q.skill == skill and q.choices
                   and [k for k in q.choices if k not in q.correct_choices and k not in {t.answer for t in q.traps}])
    for qid in picks[:5]:
        q = cart.questions[qid]
        wrong = [k for k in q.choices if k not in q.correct_choices and k not in {t.answer for t in q.traps}]
        try:
            sid = call(live_server, token, "POST", "/v1/practice/sessions",
                       {"cartridge": "sat_math", "mode": "skill", "skill": skill, "length": 1, "item_id": qid})["session_id"]
        except Exception:                                   # noqa: BLE001 - this item cannot start a set; next one
            continue
        it = call(live_server, token, "GET", f"/v1/practice/sessions/{sid}/next")["item"]
        if it is None or it["id"] != qid:
            continue
        out = call(live_server, token, "POST", f"/v1/practice/sessions/{sid}/answer",
                   {"item_id": qid, "response": wrong[0]})
        if not out["correct"] and not (out.get("grade") or {}).get("misconception"):
            return True
    return False


@pytest.fixture()
def student(live_server, server_app, monkeypatch):
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")   # finding unclassified mistakes may take many answers
    acct = new_account(live_server)
    cart = server_app.state.cartridges["sat_math"]
    made = 0
    for skill in SKILLS:
        made += _unclassified_mistake(live_server, acct["token"], cart, skill)
        if made == 2:
            break
    if made < 2:
        # Round 3: adaptive practice now serves exam-level items whose every wrong option names a misconception, so
        # an unclassified answer is rare through practice; record the remaining ones the way practice would
        from prepzy_check.learning import Learning
        L = Learning(server_app.state.student_db, server_app.state.cartridges)
        done = {m["skill"] for m in call(live_server, acct["token"], "GET",
                                         "/v1/learning/mistakes?cartridge=sat_math")["mistakes"]}
        for skill in sorted({q.skill for q in cart.questions.values()}):
            if made == 2:
                break
            if skill in done:
                continue
            q = next((q for q in sorted(cart.questions.values(), key=lambda q: q.id) if q.skill == skill and q.choices
                      and [k for k in q.choices if k not in q.correct_choices and k not in {t.answer for t in q.traps}]),
                     None)
            if q is None:
                continue
            wrong = next(k for k in q.choices if k not in q.correct_choices and k not in {t.answer for t in q.traps})
            L.observe(acct["student_id"], "sat_math", q, correct=False, response=wrong, misconception=None,
                      source="practice")
            made += 1
    assert made == 2, "need two unclassified mistakes on different skills"
    r = call(live_server, acct["token"], "POST", "/v1/check",
             {"cartridge": "sat_math", "question_id": "sat-psd-001",
              "working": "20% of 40 = 8\n40 + 8 = 48\nAnswer: B"})
    assert r["misconception"] == "pct.wrong_base"
    mistakes = call(live_server, acct["token"], "GET", "/v1/learning/mistakes?cartridge=sat_math")["mistakes"]
    assert sum(1 for m in mistakes if not m["misconception"]) >= 2 and any(m["misconception"] for m in mistakes)
    assert all(m["skill_name"] for m in mistakes)
    return acct, mistakes


CARDS_JS = """() => [...document.querySelectorAll('#main .fixcard')].map(c => ({
  id: c.dataset.mistake, skill: c.dataset.skill,
  title: c.querySelector('h3').innerText.trim(),
  skillLine: (c.querySelector('[data-skillname]') || {}).innerText || '',
  group: (c.closest('section.fixgroup') && c.closest('section.fixgroup').querySelector('h2').innerText.trim()) || null,
  primary: c.querySelectorAll('[data-primary]').length,
  primaryLabel: (c.querySelector('[data-primary]') || {}).innerText || '',
  check: !!c.querySelector('a[href="#check"]'),
  label: c.getAttribute('aria-label') || ''}))"""


@pytest.mark.parametrize("width,dark", [(390, False), (1280, False), (390, True)])
def test_notebook_cards_name_their_skill_are_grouped_and_have_one_next_action(page_for, live_server, student,
                                                                             width, dark):
    acct, mistakes = student
    by_id = {m["id"]: m for m in mistakes if m["state"] != "mastered"}
    pg = page_for(width=width, height=900, dark=dark)
    sign_in(pg, live_server, acct, route="#notebook")
    pg.wait_for_selector("#main .fixcard")
    cards = pg.evaluate(CARDS_JS)
    assert {c["id"] for c in cards} == set(by_id)
    for c in cards:
        m = by_id[c["id"]]
        assert m["skill_name"] in c["skillLine"] and m["skill_name"] in c["label"]
        assert c["group"] == m["skill_name"]                         # sits under its skill's heading
        assert c["primary"] == 1, c                                  # exactly one primary next action
        if not m["misconception"]:
            assert "no pattern identified" not in c["title"]
            assert m["skill_name"] in c["title"]
            assert c["primaryLabel"].strip() == "Practise this skill" and c["check"]
    assert len({c["title"] for c in cards}) == len(cards)           # no two identical cards
    headings = pg.eval_on_selector_all("#main section.fixgroup > h2", "els => els.map(e => e.innerText.trim())")
    assert len(headings) == len(set(headings)) == len({m["skill"] for m in by_id.values()})
    assert no_horizontal_overflow(pg)
    assert not pg.errors, pg.errors


def test_unclassified_card_starts_a_skill_set_and_offers_check_my_working(page, live_server, student):
    acct, mistakes = student
    m = next(m for m in mistakes if not m["misconception"])
    sign_in(page, live_server, acct, route="#notebook")
    card = page.locator(f'#main .fixcard[data-mistake="{m["id"]}"]')
    card.wait_for()
    assert card.locator('a[href="#check"]').inner_text().strip() == "Check my working"
    card.locator("[data-primary]").focus()
    page.keyboard.press("Enter")                                     # keyboard reaches the primary action
    page.wait_for_selector("#main .qtext")
    assert page.locator("#main .fixcard").count() == 0               # a practice question replaced the list
    assert no_horizontal_overflow(page)
    assert not page.errors, page.errors
