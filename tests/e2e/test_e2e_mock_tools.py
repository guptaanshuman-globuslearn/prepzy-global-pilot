"""Release checklist B7/B8 in the browser: the GMAT Quant mock shows no calculator; the SAT Math mock shows its
calculator with the honest note and a reference sheet; the GRE Quant mock shows a calculator."""
import pytest

from conftest import call, new_account, sign_in

pytestmark = pytest.mark.e2e
SAT_NOTE = "Basic calculator and a practice graphing panel; the real test has Desmos."


def _open(live_server, page_for, cartridge, exam, **kw):
    a = new_account(live_server)
    v = call(live_server, a["token"], "POST", f"/v1/mocks?cartridge={cartridge}")
    pg = page_for(**({"width": 1280} | kw))
    sign_in(pg, live_server, a, exam=exam, route=f"#exam/{v['id']}")
    pg.wait_for_selector(".exam-tools #leave")
    return v, pg


def test_gmat_quant_mock_has_no_calculator(live_server, page_for):
    v, pg = _open(live_server, page_for, "gmat_quant", "gmat_quant")
    assert v["section"]["tools"] == [] and v["section"]["calculator_note"] is None
    assert pg.locator("#calcb").count() == 0 and pg.locator("#refb").count() == 0
    assert v["section"]["graphing"] is False and pg.locator("#graphb").count() == 0
    assert "No calculator in this section" in pg.inner_text(".etop")
    assert not pg.errors, pg.errors


def test_sat_math_mock_labels_the_calculator(live_server, page_for):
    v, pg = _open(live_server, page_for, "sat_math", "sat_math")
    assert v["section"]["calculator_note"] == SAT_NOTE
    assert pg.inner_text("#calcchip") == SAT_NOTE
    assert pg.locator("#refb").count() == 1
    pg.click("#calcb")
    assert SAT_NOTE in pg.inner_text(".drawer.calc")
    assert not pg.errors, pg.errors


def test_gre_quant_mock_has_a_calculator(live_server, page_for):
    v, pg = _open(live_server, page_for, "gre_quant", "gre_quant")
    assert v["section"]["tools"] == ["calculator"] and v["section"]["calculator_note"] is None
    assert pg.locator("#calcb").count() == 1
    assert v["section"]["graphing"] is False and pg.locator("#graphb").count() == 0
    assert pg.inner_text("#calcchip") == "Practice calculator available"
    assert not pg.errors, pg.errors


@pytest.mark.parametrize("width,dark", [(1280, False), (360, True)])
def test_sat_math_mock_has_the_practice_graphing_panel(live_server, page_for, width, dark):
    v, pg = _open(live_server, page_for, "sat_math", "sat_math", width=width, dark=dark)
    assert v["section"]["graphing"] is True
    pg.click("#graphb")
    panel = pg.locator(".drawer.graph")
    assert "Graphing panel (practice). The real test uses Desmos." in panel.inner_text()
    pg.get_by_label("y₁ =").fill("x^2 - 4")
    pg.get_by_label("y₂ =").fill("3x")
    res = pg.inner_text("#gres")
    assert "y₁ crosses the x-axis at x = -2, 2" in res
    assert "y₁ and y₂ meet at (-1, -3), (4, 12)" in res
    assert pg.locator("#gsvg path.g1").count() == 1 and pg.locator("#gsvg circle.gdot").count() == 5
    pg.get_by_label("y₃ =").fill("constructor.constructor('x')()")
    assert pg.inner_text("#gerr2") and pg.get_attribute("#gf2", "aria-invalid") == "true"
    pg.focus("#gsvg")
    pg.keyboard.press("+")                                       # keyboard zoom
    assert "x from -8 to 8" in pg.inner_text("#gres")
    pg.click("#g0")
    assert "x from -10 to 10" in pg.inner_text("#gres")
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert panel.evaluate("(d) => d.getBoundingClientRect().right <= window.innerWidth + 1 && d.getBoundingClientRect().left >= -1 && d.scrollWidth <= d.clientWidth + 1")
    assert not pg.errors, pg.errors
