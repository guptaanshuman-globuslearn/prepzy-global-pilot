"""Regression: a CMS-published edit is the version every marking path uses (docs/48 section 4).

The overlay replaces the Cartridge object in `app.state.cartridges`; practice, mocks, the step checker,
the question browser and the mock review all have to read the new object, never a stale copy. A module
that cached the file version would mark students against the old key without any visible error.
"""

import pytest
from reg_helpers import (cms_item, finish_mock, make_client, mock_with_item, practice_serve, publish,
                         rekey_swap, student, team)

pytestmark = pytest.mark.regression

CART, ITEM = "sat_math", "sat-alg-001"      # "If 3x + 5 = 20, what is x?" key B (5), trap C (25/3)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    return make_client(tmp_path)


def _rekey(client):
    crew = team(client)
    before = cms_item(client, crew["writer"], CART, ITEM)
    assert before["item"]["answer"] == {"choice": "B"} and before["item"]["choices"]["B"] == "5"
    item = rekey_swap(before["item"], "B", "C")              # now C is "5" (the key) and B is "25/3"
    out = publish(client, crew, CART, item, ITEM)
    assert out["revision"]["state"] == "published"
    return crew


def test_marking_before_the_edit_uses_the_file_key(client):
    """Control for the test below: the same calls mark B correct before any CMS edit."""
    _, h = student(client)
    sid, _ = practice_serve(client, h, CART, ITEM)
    assert client.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                       json={"item_id": ITEM, "response": "B"}).json()["correct"] is True
    r = client.post("/v1/check", headers=h, json={"cartridge": CART, "question_id": ITEM,
                                                  "working": "3x = 15\nx = 5\nAnswer: B"})
    assert r.status_code == 200 and r.json()["verdict"] == "correct"


def test_published_rekey_is_used_by_practice_mocks_checker_and_browser(client):
    _rekey(client)
    _, h = student(client)

    # practice: the new letter is right, the old letter is now the trap
    sid, served = practice_serve(client, h, CART, ITEM)
    assert served["id"] == ITEM and served["choices"]["C"] == "5" and "answer" not in served
    r = client.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": ITEM, "response": "C"})
    assert r.status_code == 200 and r.json()["correct"] is True
    sid, _ = practice_serve(client, h, CART, ITEM)
    r = client.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": ITEM, "response": "B"})
    assert r.status_code == 200 and r.json()["correct"] is False

    # mocks: a section mock containing the item is scored and reviewed with the published key
    mid = mock_with_item(client, h, CART, ITEM)
    view = client.get(f"/v1/mocks/{mid}", headers=h).json()
    first = view["section"]["items"][0]
    assert first["id"] == ITEM and first["choices"]["C"] == "5"
    assert client.post(f"/v1/mocks/{mid}/answer", headers=h, json={"item_id": ITEM, "response": "C"}).status_code == 200
    res = finish_mock(client, h, mid)
    entry = next(e for e in res["review"] if e["id"] == ITEM)
    assert entry["correct"] is True and entry["correct_answer"].startswith("C")
    assert entry["solution"][-1] == "Answer: C"

    # the step checker: the worked answer with the new letter is correct, the old letter is the trap
    ok = client.post("/v1/check", headers=h, json={"cartridge": CART, "question_id": ITEM,
                                                   "working": "3x = 15\nx = 5\nAnswer: C"})
    assert ok.status_code == 200 and ok.json()["verdict"] == "correct", ok.json()["verdict"]
    bad = client.post("/v1/check", headers=h, json={"cartridge": CART, "question_id": ITEM,
                                                    "working": "3x = 15\nx = 5\nAnswer: B"})
    assert bad.status_code == 200 and bad.json()["verdict"] != "correct"
    assert client.app.state.checker.cartridges[CART] is client.app.state.cartridges[CART]

    # the question browser shows the published choices
    hits = client.get(f"/v1/cartridges/{CART}/questions", params={"q": "3x + 5 = 20"}).json()
    hit = next(x for x in hits if x["id"] == ITEM)
    assert hit["choices"]["C"] == "5"


def test_a_second_process_on_the_same_database_marks_with_the_published_key(tmp_path, monkeypatch):
    """Two app processes on one database file: the one that did not publish converges through the
    request middleware (cms_meta content_version, read at most every REFRESH_SECONDS) and marks with
    the published key in practice and in the checker."""
    import time

    from prepzy_check.db import Store
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    path = str(tmp_path / "shared.db")
    a = make_client(tmp_path, Store(path), name="pa")
    b = make_client(tmp_path, Store(path), name="pb")
    _, h = student(b)                                   # b has served a request: its refresh clock is running
    _rekey(a)
    b.app.state.cms.extras["content"]._checked = time.monotonic() - 6        # five seconds later
    sid, served = practice_serve(b, h, CART, ITEM)
    assert served["choices"]["C"] == "5"
    assert b.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                  json={"item_id": ITEM, "response": "C"}).json()["correct"] is True
    r = b.post("/v1/check", headers=h, json={"cartridge": CART, "question_id": ITEM,
                                             "working": "3x = 15\nx = 5\nAnswer: C"})
    assert r.json()["verdict"] == "correct"
