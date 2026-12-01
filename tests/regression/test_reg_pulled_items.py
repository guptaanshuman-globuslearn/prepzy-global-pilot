"""Regression: an item pulled through the CMS never reaches a student on any serving path, and a restore
(after a published fix) brings it back (docs/48 sections 5-6, reports.pulled_set).

tests/test_v18_pulled_items.py covers each path at unit level with the reports module. This scenario
goes through the staff route (`POST /v1/cms/serving/pull`) and then sweeps every student-facing path in
one app, with roughly half of the SAT Math bank pulled so that a path which ignored pulls would leak on
almost every draw.
"""

import pytest
from cms_helpers import make_staff
from reg_helpers import buy_pass, cms_item, make_client, mock_item_ids, publish, student, team

from prepzy_check import reports as R

pytestmark = pytest.mark.regression

CART = "sat_math"
NAMED = "sat-alg-001"
PULLED_SKILLS = ("percentages", "ratios_rates", "center_spread", "linear_equations_one_variable")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.delenv("PREPZY_REPORT_PULL_THRESHOLD", raising=False)
    return make_client(tmp_path)


def _pull_half(client):
    staff, h = make_staff(client, "approver", [CART])
    r = client.post("/v1/cms/serving/pull", headers=h, json={"cartridge": CART, "item_id": NAMED,
                                                              "reason": "regression: key disputed"})
    assert r.status_code == 200 and r.json()["state"] == "pulled", r.text
    alloc = client.app.state.cms.extras["allocation"]
    qs = client.app.state.cartridges[CART].questions
    bulk = sorted(i for i, q in qs.items() if q.skill in PULLED_SKILLS and i != NAMED)
    for iid in bulk:                                   # same service the route calls, without HTTP per item
        alloc.pull(staff, CART, iid, "regression sweep")
    pulled = R.pulled_set(client.app.state.cms.store, CART)
    assert NAMED in pulled and len(pulled) == len(bulk) + 1
    assert len(pulled) > 0.2 * len(qs), len(pulled)          # a large share of the bank; the bank keeps growing, so keep this a ratio, not a count
    return h, pulled


def _leaks(ids, pulled):
    return sorted(set(ids) & set(pulled))


def test_pulled_items_never_appear_on_any_serving_path(client):
    _, pulled = _pull_half(client)
    _, h = student(client)
    buy_pass(client, h)                                 # paid plan: several mocks in one day
    seen: list[str] = []

    # practice picker: several adaptive sessions answered to the end
    carts = client.app.state.cartridges
    for _ in range(4):
        sid = client.post("/v1/practice/sessions", headers=h,
                          json={"cartridge": CART, "mode": "adaptive", "length": 10}).json()["session_id"]
        for _ in range(10):
            item = client.get(f"/v1/practice/sessions/{sid}/next", headers=h).json().get("item")
            if not item:
                break
            seen.append(item["id"])
            q = carts[CART].questions.get(item["id"])
            wrong = next((t.answer for t in q.traps), "A") if q else "A"
            client.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                        json={"item_id": item["id"], "response": str(wrong), "seconds": 20})
    assert len(seen) >= 20
    assert not _leaks(seen, pulled), "practice picker"

    # a practice session asked for a fully pulled skill serves nothing from it
    r = client.post("/v1/practice/sessions", headers=h, json={"cartridge": CART, "skill": "percentages", "length": 5})
    if r.status_code == 200:
        item = client.get(f"/v1/practice/sessions/{r.json()['session_id']}/next", headers=h).json().get("item")
        assert item is None or item["id"] not in pulled, "practice by skill"
    else:
        assert r.status_code in (404, 409, 422), r.text

    # an explicit item_id deep link to a pulled item is refused or replaced
    r = client.post("/v1/practice/sessions", headers=h, json={"cartridge": CART, "item_id": NAMED, "length": 1})
    if r.status_code == 200:
        item = client.get(f"/v1/practice/sessions/{r.json()['session_id']}/next", headers=h).json().get("item")
        assert item is None or item["id"] != NAMED, "practice deep link"

    # question browser: listing and search
    listed = [x["id"] for x in client.get(f"/v1/cartridges/{CART}/questions", params={"limit": 200}).json()]
    assert listed and not _leaks(listed, pulled), "browser listing"
    found = [x["id"] for x in client.get(f"/v1/cartridges/{CART}/questions",
                                         params={"q": "3x + 5 = 20", "limit": 50}).json()]
    assert NAMED not in found, "browser search"

    # legacy recommendations, plan and twins
    for skill in (None, "linear_functions"):
        params = {"cartridge_id": CART, "limit": 20, **({"skill": skill} if skill else {})}
        rec = client.get("/v1/next-question", params=params, headers=h)
        assert rec.status_code == 200, rec.text
        assert not _leaks([x["id"] for x in rec.json()], pulled), "next-question"
    plan = client.get("/v1/plan", params={"cartridge_id": CART}, headers=h)
    assert plan.status_code == 200
    assert not _leaks(_ids_in(plan.json()), pulled), "plan"
    tw = client.get("/v1/twin", params={"cartridge_id": CART, "question_id": NAMED})
    assert tw.status_code in (404, 409, 410) or NAMED not in _ids_in(tw.json()), "twin of a pulled source"

    # mocks: section mocks and custom tests are built without pulled items
    for _ in range(3):
        r = client.post("/v1/mocks", params={"cartridge": CART}, headers=h)
        assert r.status_code == 200, r.text
        assert not _leaks(mock_item_ids(client, r.json()["id"]), pulled), "section mock"
    r = client.post("/v1/custom-tests", headers=h, json={"cartridge": CART, "length": 10})
    assert r.status_code == 200, r.text
    assert not _leaks(mock_item_ids(client, r.json()["id"]), pulled), "custom test"
    r = client.post("/v1/mocks/full", params={"exam": "sat_full"}, headers=h)
    if r.status_code == 200:
        assert not _leaks(mock_item_ids(client, r.json()["id"]), pulled), "full SAT"

    # concept cards and learning remediation
    for skill in ("linear_functions", "quadratics"):
        r = client.get(f"/v1/concepts/{skill}", params={"cartridge": CART}, headers=h)
        if r.status_code == 200:
            assert not _leaks(_ids_in(r.json()), pulled), "concept card " + skill
    mistakes = client.get("/v1/learning/mistakes", params={"cartridge": CART}, headers=h).json().get("mistakes", [])
    for m in mistakes[:3]:
        nx = client.post(f"/v1/learning/mistakes/{m['id']}/next", headers=h)
        if nx.status_code == 200 and nx.json().get("item"):
            assert nx.json()["item"]["id"] not in pulled, "learning remediation"


def test_restore_after_a_published_fix_serves_the_new_version(client):
    h_lead, pulled = _pull_half(client)
    crew = team(client)
    item = cms_item(client, crew["writer"], CART, NAMED)["item"]
    item["question"] = "Fixed after a pull: " + item["question"]
    publish(client, crew, CART, item, NAMED)
    assert NAMED in R.pulled_set(client.app.state.cms.store, CART)        # publishing alone does not restore
    found = [x["id"] for x in client.get(f"/v1/cartridges/{CART}/questions", params={"q": "Fixed after a pull"}).json()]
    assert NAMED not in found
    r = client.post("/v1/cms/serving/restore", headers=h_lead,
                    json={"cartridge": CART, "item_id": NAMED, "reason": "fix published"})
    assert r.status_code == 200 and r.json()["basis"]["kind"] == "published", r.text
    hits = client.get(f"/v1/cartridges/{CART}/questions", params={"q": "Fixed after a pull"}).json()
    assert hits and hits[0]["id"] == NAMED and hits[0]["question"].startswith("Fixed after a pull")
    still = R.pulled_set(client.app.state.cms.store, CART)
    assert NAMED not in still and len(still) == len(pulled) - 1


def _ids_in(obj) -> list[str]:
    """Every value under an 'id', 'item_id' or 'question_id' key anywhere in a JSON answer."""
    out: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("id", "item_id", "question_id") and isinstance(v, str):
                out.append(v)
            else:
                out += _ids_in(v)
    elif isinstance(obj, list):
        for v in obj:
            out += _ids_in(v)
    return out
