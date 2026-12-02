"""1 Dec 2026 (owner request): the home page "Request a demo" form in a real browser at 360 px in dark mode: labelled fields,
no horizontal overflow, no console or CSP errors, the request stored and the owner emailed (demo_requests.py)."""
from __future__ import annotations

import pytest
from conftest import no_horizontal_overflow

pytestmark = pytest.mark.e2e


def test_a_visitor_requests_a_demo_from_the_home_page(live_server, server_app, page_for, monkeypatch):
    monkeypatch.setenv("PREPZY_DEMO_REQUEST_EMAIL", "owner@prepzy.test")
    pg = page_for(width=360, height=800, dark=True)
    pg.goto(live_server + "/home")
    form = pg.locator("#demo-form")
    form.scroll_into_view_if_needed()
    for label in ("Your name", "Email", "Exam", "Message (optional)"):
        assert pg.get_by_label(label, exact=True).count() == 1, label
    assert pg.locator("#demo-form a[href='/legal/privacy']").count() == 1
    bg = pg.evaluate("getComputedStyle(document.getElementById('demo-form')).backgroundColor")
    assert bg not in ("rgb(255, 255, 255)", "rgba(0, 0, 0, 0)"), "the form follows the dark theme"
    pg.get_by_label("Your name", exact=True).fill("Meera Iyer")
    pg.get_by_label("Email", exact=True).fill("meera.e2e@example.test")
    pg.get_by_label("Exam", exact=True).select_option("gmat_quant")
    pg.get_by_label("Tutor").check()
    pg.get_by_label("Message (optional)", exact=True).fill("I tutor six GMAT students.")
    pg.locator("#demo-form input[name=consent]").check()
    pg.click("#dr-send")
    pg.wait_for_selector("#dr-status.ok")
    assert "email you" in pg.inner_text("#dr-status").lower()
    assert pg.input_value("#dr-name") == "", "the form is cleared after sending"
    assert no_horizontal_overflow(pg)
    assert pg.errors == [], pg.errors
    row = server_app.state.student_db.one("SELECT exam, role, message FROM demo_requests WHERE email=?",
                                          ("meera.e2e@example.test",))
    assert dict(row) == {"exam": "gmat_quant", "role": "tutor", "message": "I tutor six GMAT students."}
    mail = server_app.state.mailer.last(to="owner@prepzy.test", kind="demo_request")
    assert mail and "meera.e2e@example.test" in mail["body"]
