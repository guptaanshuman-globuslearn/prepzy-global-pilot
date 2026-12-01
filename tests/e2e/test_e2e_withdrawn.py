"""Withdrawn questions in the browser (v0.19; server fields from v0.18, mocks.py): a question pulled for checking
is shown as "Withdrawn — not scored", never "Wrong" or "Not answered"; a result scored on fewer questions than the
full form is labelled as shortened and shows no band; a new attempt says which question is left out."""

import json
import urllib.request

import pytest

from conftest import call, new_account, sign_in

pytestmark = pytest.mark.e2e
EXAM = "ielts_gt_reading_full"


def pull(live_server, item_id):
    req = urllib.request.Request(
        live_server + "/v1/admin/reports/resolve", method="POST",
        data=json.dumps({"cartridge": "ielts_english", "item_id": item_id, "decision": "confirmed_error",
                         "actor": "admin_e2e", "detail": "key under review"}).encode(),
        headers={"Content-Type": "application/json", "X-Admin-Token": "e2e-admin-token-0123456789"})
    with urllib.request.urlopen(req, timeout=20) as r:
        assert json.loads(r.read())["state"] == "pulled"


def test_withdrawn_question_in_review_and_in_a_new_attempt(live_server, page_for):
    a = new_account(live_server)
    v = call(live_server, a["token"], "POST", f"/v1/mocks/full?exam={EXAM}")
    mid, ids = v["id"], v["section"]["all_ids"]
    assert len(ids) == 40 and v["section"]["withdrawn"] == []
    # the student answers the first two (wrongly) and leaves the rest; then the first question is pulled mid-session
    for qid in ids[:2]:
        call(live_server, a["token"], "POST", f"/v1/mocks/{mid}/answer", {"item_id": qid, "response": "zzz", "seconds": 4})
    pull(live_server, ids[0])
    out = call(live_server, a["token"], "POST", f"/v1/mocks/{mid}/submit-section")
    assert out["finished"] is True
    res = call(live_server, a["token"], "GET", f"/v1/mocks/{mid}/results")
    assert res["score"]["shortened"] is True and res["review"][0]["withdrawn"] is True

    pg = page_for(width=390)
    sign_in(pg, live_server, a, exam="ielts_english", route=f"#results/{mid}")
    pg.wait_for_selector("#wdnote")
    assert pg.inner_text("h1").strip() == "Raw score 0 out of 39"
    assert pg.inner_text("#shortened") == "Shortened form"
    note = pg.inner_text("#wdnote")
    assert "No band" in note and "1 question was withdrawn and not scored" in note
    top = pg.inner_text("#main")
    assert "Indicative band unavailable" not in top and "out of 40" not in top      # the full-form note is not shown
    assert pg.locator("[data-wd]").first.inner_text() == "1 withdrawn, not scored"   # on the section row
    first = pg.locator("details.panel").nth(0)
    head = first.locator("summary").inner_text()
    assert "Withdrawn — not scored" in head and "Wrong" not in head and "Not answered" not in head
    first.locator("summary").click()
    body = first.inner_text()
    assert "does not count for or against you" in body and "Correct:" not in body
    assert first.locator("button").count() == 0                                     # nothing to beat, check or report
    assert "Wrong" in pg.locator("details.panel").nth(1).locator("summary").inner_text()
    assert "Not answered" in pg.locator("details.panel").nth(2).locator("summary").inner_text()
    assert pg.locator("[data-withdrawn]").count() == 1
    assert not pg.errors, pg.errors

    # a new attempt on the same form leaves the question out and says so in the player
    b = new_account(live_server)
    form = call(live_server, a["token"], "GET", f"/v1/mocks/{mid}/results")["score"]["form"]
    v2 = call(live_server, b["token"], "POST", f"/v1/mocks/full?exam={EXAM}&form={form}")
    assert v2["section"]["withdrawn"] == [{"number": 1}]
    pg2 = page_for(width=1280)
    sign_in(pg2, live_server, b, exam="ielts_english", route=f"#exam/{v2['id']}")
    pg2.wait_for_selector("#wdchip")
    assert pg2.inner_text("#wdchip") == "Question 1 of the full form is withdrawn: not shown, not scored"
    assert "of 39" in pg2.inner_text(".qhead")
    assert not pg2.errors, pg2.errors
