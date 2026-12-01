"""CMS content workflow (docs/48 section 4): validation, revisions, two-person rule, overlays, export."""

import copy
import dataclasses
import json
import time

import pytest
from cms_helpers import make_staff
from fastapi.testclient import TestClient

from prepzy_check.api import CARTRIDGES, create_app
from prepzy_check.cartridge import _question, load_all
from prepzy_check.cms_common import author_kind, content_hash
from prepzy_check.cms_content import VALIDATION_CODES, question_to_item, read_export
from prepzy_check.cms_content import main as content_cli
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

ITEM = "sat-alg-001"          # multiple_choice, key B, traps C and D, givens with key_values x = 5
WARN_ITEM = "sat-psd-001"     # a served item; the test below adds the no_machine_key warning itself if it is missing


def _app(tmp_path, db, name="p"):
    return TestClient(create_app(store=ProfileStore(tmp_path / name, b"0123456789abcdef-secret"),
                                 serve_web=False, db=db))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    return _app(tmp_path, Store(":memory:"))


@pytest.fixture()
def team(client):
    return {role: make_staff(client, role) for role in ("writer", "reviewer", "approver")}


def _item(client, cid=ITEM, cart="sat_math"):
    r = client.get(f"/v1/cms/items/{cart}/{cid}", headers=client._h)
    assert r.status_code == 200, r.text
    return r.json()


def _publish(client, team, item, *, item_id=ITEM, cart="sat_math", ack=False):
    w, r_, a = team["writer"][1], team["reviewer"][1], team["approver"][1]
    body = {"cartridge": cart, "item": item, "note": "test edit"}
    if item_id:
        body["item_id"] = item_id
    rev = client.post("/v1/cms/revisions", headers=w, json=body)
    assert rev.status_code == 200, rev.text
    rid = rev.json()["revision"]["id"]
    assert client.post(f"/v1/cms/revisions/{rid}/submit", headers=w).status_code == 200
    r = client.post(f"/v1/cms/revisions/{rid}/review", headers=r_,
                    json={"decision": "pass", "comment": "", "warnings_ack": ack})
    assert r.status_code == 200, r.text
    r = client.post(f"/v1/cms/revisions/{rid}/approve", headers=a, json={"comment": "ok"})
    assert r.status_code == 200, r.text
    return r.json()


def _student(client, email="stu@b.co"):
    tok = client.post("/v1/auth/signup", json={"email": email, "password": "longpass1", "country": "US",
                                               "exam": "sat_math", "birth_year": 1995}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


def _serve(client, h, cart, item_id):
    """Start a practice session and make `item_id` its current question, as the picker would."""
    sid = client.post("/v1/practice/sessions", headers=h,
                      json={"cartridge": cart, "mode": "adaptive", "length": 3}).json()["session_id"]
    with client.app.state.student_db.tx() as c:
        c.execute("UPDATE sessions SET current=? WHERE id=?", (item_id, sid))
    return sid, client.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()["item"]


# ---------------------------------------------------------------- item <-> dict


def test_question_to_item_round_trips_every_item_of_every_cartridge():
    carts = load_all(CARTRIDGES, include_unserved=True)
    assert len(carts) == 13
    n = 0
    for cart in carts.values():
        manifest = cart.manifest()
        for q in cart.questions.values():
            item = question_to_item(q)
            assert _question(item, manifest, "rt") == q, (cart.id, q.id)
            assert _question(json.loads(json.dumps(item)), manifest, "rt") == q, (cart.id, q.id)
            n += 1
    assert n > 7000


def test_author_kind_refined_from_provenance():
    carts = load_all(CARTRIDGES, include_unserved=True)
    lsat = carts["lsat"].questions
    assert author_kind(lsat["lsat-lr-17-p03"]) == "helper"          # docs/46: helper-written, no human read
    assert author_kind(carts["ielts_english"].questions["ielts-lis-t01-q01"]) == "helper"
    assert author_kind(next(q for q in lsat.values() if "seed" in (q.provenance or {}))) == "template"
    assert author_kind(carts["gre_quant"].questions["gre-quant-aqua-00469"]) == "human"
    q = carts["sat_math"].questions[ITEM]
    assert author_kind(dataclasses.replace(q, provenance={"source": "original_author", "author_kind": "human"})) == "human"


# ---------------------------------------------------------------- the happy path


def test_writer_reviewer_approver_then_students_see_the_edit(client, team):
    client._h = team["writer"][1]
    before = _item(client)
    assert before["source"] == "file" and before["validation"]["ok"], before["validation"]
    edited = copy.deepcopy(before["item"])
    edited["question"] = "EDITED BY CMS: " + edited["question"]
    w = team["writer"][1]
    rev = client.post("/v1/cms/revisions", headers=w,
                      json={"cartridge": "sat_math", "item_id": ITEM, "item": edited, "note": "clearer stem"}).json()
    rid = rev["revision"]["id"]
    assert rev["revision"]["state"] == "draft" and rev["validation"]["ok"]
    assert rev["revision"]["base_hash"] == before["content_hash"]
    assert [d["field"] for d in rev["diff"]] == ["question"]
    assert rev["can"]["submit"] and not rev["can"]["approve"]
    # still live as the file version until approval
    h = _student(client)
    _, served = _serve(client, h, "sat_math", ITEM)
    assert not served["question"].startswith("EDITED")
    assert client.post(f"/v1/cms/revisions/{rid}/submit", headers=w).json()["revision"]["state"] == "in_review"
    r = client.post(f"/v1/cms/revisions/{rid}/review", headers=team["reviewer"][1],
                    json={"decision": "pass", "comment": "reads well"})
    assert r.status_code == 200 and r.json()["revision"]["state"] == "reviewed"
    r = client.post(f"/v1/cms/revisions/{rid}/approve", headers=team["approver"][1], json={"comment": "ship"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["revision"]["state"] == "published" and out["published"]["revision_id"] == rid
    # live everywhere that shares app.state.cartridges: practice, the question browser (search index)
    _, served = _serve(client, _student(client, "stu2@b.co"), "sat_math", ITEM)
    assert served["question"].startswith("EDITED BY CMS")
    hits = client.get("/v1/cartridges/sat_math/questions", params={"q": edited["question"]}).json()
    assert hits[0]["id"] == ITEM and hits[0]["question"].startswith("EDITED BY CMS")
    assert client.app.state.checker.cartridges["sat_math"].questions[ITEM].question.startswith("EDITED")
    after = _item(client)
    assert after["source"] == "cms" and after["published"]["revision_id"] == rid
    assert after["content_hash"] != before["content_hash"] and after["validation"]["ok"]
    actions = [e["action"] for e in client.get(f"/v1/cms/items/sat_math/{ITEM}/history",
                                               headers=w).json()["events"] if e["kind"] == "audit"]
    assert {"content.revision.create", "content.revision.submit", "content.revision.review.pass",
            "content.revision.publish"} <= set(actions)


def test_a_published_edit_is_graded_with_its_new_key(client, team):
    client._h = team["writer"][1]
    item = _item(client)["item"]
    # swap the texts of B (key) and C (trap) and re-key to C: the answer is the same number, new letter
    item["choices"]["B"], item["choices"]["C"] = item["choices"]["C"], item["choices"]["B"]
    item["answer"] = {"choice": "C"}
    for t in item["traps"]:
        if t["answer"] == "C":
            t["answer"] = "B"
    _publish(client, team, item, ack=True)
    h = _student(client)
    sid, _ = _serve(client, h, "sat_math", ITEM)
    r = client.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": ITEM, "response": "C"})
    assert r.status_code == 200 and r.json()["correct"] is True


# ---------------------------------------------------------------- two-person rule and scope


def test_nobody_reviews_or_approves_their_own_revision_admins_included(client, team):
    _, ah = make_staff(client, "admin", exams=("*",))
    client._h = ah
    item = _item(client)["item"]
    item["question"] = "Admin wording: " + item["question"]
    rid = client.post("/v1/cms/revisions", headers=ah, json={"cartridge": "sat_math", "item_id": ITEM,
                                                             "item": item}).json()["revision"]["id"]
    assert client.post(f"/v1/cms/revisions/{rid}/submit", headers=ah).status_code == 200
    r = client.post(f"/v1/cms/revisions/{rid}/review", headers=ah, json={"decision": "pass"})
    assert r.status_code == 403 and "two-person" in r.json()["detail"]
    assert client.post(f"/v1/cms/revisions/{rid}/review", headers=team["reviewer"][1],
                       json={"decision": "pass", "warnings_ack": True}).status_code == 200
    r = client.post(f"/v1/cms/revisions/{rid}/approve", headers=ah, json={})
    assert r.status_code == 403 and "two-person" in r.json()["detail"]
    # an approver who authored cannot pass or approve it either; another approver can, and may also review
    _, a2h = make_staff(client, "approver")
    item["question"] = "Approver wording: " + _item(client)["item"]["question"]
    rid2 = client.post("/v1/cms/revisions", headers=team["approver"][1],
                       json={"cartridge": "sat_math", "item_id": ITEM, "item": item}).json()["revision"]["id"]
    assert client.post(f"/v1/cms/revisions/{rid2}/submit", headers=team["approver"][1]).status_code == 200
    assert client.post(f"/v1/cms/revisions/{rid2}/review", headers=team["approver"][1],
                       json={"decision": "pass"}).status_code == 403
    assert client.post(f"/v1/cms/revisions/{rid2}/review", headers=a2h,
                       json={"decision": "pass", "warnings_ack": True}).status_code == 200
    # the person who reviewed a revision cannot also approve it (two different people besides the author)
    assert client.post(f"/v1/cms/revisions/{rid2}/approve", headers=a2h, json={}).status_code == 403
    _, a3h = make_staff(client, "approver")
    assert client.post(f"/v1/cms/revisions/{rid2}/approve", headers=a3h, json={}).status_code == 200
    # the admin's own revision of the same item was superseded by that publish
    assert client.get(f"/v1/cms/revisions/{rid}", headers=ah).json()["revision"]["state"] == "superseded"
    # only the author edits; a reviewer cannot draft at all
    assert client.put(f"/v1/cms/revisions/{rid2}", headers=a2h, json={"note": "x"}).status_code in (403, 409)
    r = client.post("/v1/cms/revisions", headers=team["reviewer"][1],
                    json={"cartridge": "sat_math", "item_id": ITEM, "item": item})
    assert r.status_code == 403


def test_out_of_scope_cartridges_answer_404(client):
    _, lh = make_staff(client, "writer", exams=("lsat",))
    _, sh = make_staff(client, "writer", exams=("sat_math",))
    client._h = sh
    item = _item(client)["item"]
    item["question"] = "Scoped: " + item["question"]
    rid = client.post("/v1/cms/revisions", headers=sh, json={"cartridge": "sat_math", "item_id": ITEM,
                                                             "item": item}).json()["revision"]["id"]
    assert client.get(f"/v1/cms/items/sat_math/{ITEM}", headers=lh).status_code == 404
    assert client.get(f"/v1/cms/items/sat_math/{ITEM}/preview", headers=lh).status_code == 404
    assert client.get(f"/v1/cms/items/sat_math/{ITEM}/history", headers=lh).status_code == 404
    assert client.get("/v1/cms/items", headers=lh, params={"cartridge": "sat_math"}).status_code == 404
    assert client.post("/v1/cms/validate", headers=lh, json={"cartridge": "sat_math", "item": item}).status_code == 404
    assert client.post("/v1/cms/revisions", headers=lh, json={"cartridge": "sat_math", "item": item}).status_code == 404
    assert client.get(f"/v1/cms/revisions/{rid}", headers=lh).status_code == 404
    assert client.post(f"/v1/cms/revisions/{rid}/comments", headers=lh, json={"body": "hi"}).status_code == 404
    assert client.get("/v1/cms/revisions", headers=lh).json()["total"] == 0
    assert [e["id"] for e in client.get("/v1/cms/exams", headers=lh).json()["exams"]] == ["lsat"]
    assert client.get("/v1/cms/items/nope/x", headers=sh).status_code == 404
    assert client.get("/v1/cms/revisions/abc", headers=sh).status_code == 404


# ---------------------------------------------------------------- validation


def _codes(v):
    return {e["code"] for e in v["errors"]}, {w["code"] for w in v["warnings"]}


def test_validation_blocks_wrong_keys_and_traps_equal_to_the_key(client, team):
    w = team["writer"][1]
    client._h = w
    base = _item(client)["item"]
    # a trap equal to the key: rejected by the audit and by the marking code
    bad = copy.deepcopy(base)
    bad["traps"][0]["answer"] = bad["answer"]["choice"]
    v = client.post("/v1/cms/validate", headers=w, json={"cartridge": "sat_math", "item_id": ITEM, "item": bad}).json()
    errors, _ = _codes(v)
    assert not v["ok"] and {"trap_equals_answer", "trap_accepted"} <= errors
    assert any(e["field"].startswith("traps[0]") for e in v["errors"])
    # givens that are false at the key values
    bad = copy.deepcopy(base)
    bad["key_values"] = {k: v_ + 1 for k, v_ in bad["key_values"].items()}
    assert "givens_false_at_key" in _codes(client.post("/v1/cms/validate", headers=w, json={
        "cartridge": "sat_math", "item_id": ITEM, "item": bad}).json())[0]
    # a numeric key the marking code cannot accept
    num = _item(client, "sat-math-fig-pyth_hyp-001")["item"]
    num["answer"] = {"value": "seven"}
    assert "key_not_accepted" in _codes(client.post("/v1/cms/validate", headers=w, json={
        "cartridge": "sat_math", "item_id": "sat-math-fig-pyth_hyp-001", "item": num}).json())[0]
    # a data-sufficiency key the analysis disproves, and an LSAT key the truth table disproves
    _, gh = make_staff(client, "writer", exams=("gmat_di", "lsat", "ielts_english"))
    client._h = gh
    ds = _item(client, "gmat-ds-001", "gmat_di")["item"]
    ds["answer"] = {"choice": "B"}
    assert "ds_key_mismatch" in _codes(client.post("/v1/cms/validate", headers=gh, json={
        "cartridge": "gmat_di", "item_id": "gmat-ds-001", "item": ds}).json())[0]
    lg = _item(client, "lsat-gen-cond-7-0001", "lsat")["item"]
    lg["answer"] = {"choice": "A"}
    assert "logic_key_unproven" in _codes(client.post("/v1/cms/validate", headers=gh, json={
        "cartridge": "lsat", "item_id": "lsat-gen-cond-7-0001", "item": lg}).json())[0]
    # schema problems come back as errors, not 500s
    for junk in ({"question": "x"}, [], {**base, "skill": "nope"}, {**base, "exam": "GRE"}):
        v = client.post("/v1/cms/validate", headers=w, json={"cartridge": "sat_math", "item": junk}).json()
        assert not v["ok"] and v["errors"][0]["code"] in {"schema_invalid", "not_an_object"}
    assert set(VALIDATION_CODES.values()) == {"error", "warning"}
    # an invalid draft saves, but cannot be submitted
    bad = copy.deepcopy(base)
    bad["traps"][0]["answer"] = bad["answer"]["choice"]
    rev = client.post("/v1/cms/revisions", headers=w, json={"cartridge": "sat_math", "item_id": ITEM, "item": bad})
    assert rev.status_code == 200 and not rev.json()["validation"]["ok"]
    r = client.post(f"/v1/cms/revisions/{rev.json()['revision']['id']}/submit", headers=w)
    assert r.status_code == 422 and "trap_equals_answer" in {e["code"] for e in r.json()["validation"]["errors"]}


def test_fixed_forms_keep_format_and_place_and_new_items_cannot_join(client):
    _, h = make_staff(client, "writer", exams=("ielts_english",))
    client._h = h
    iid = "ielts-rdg-gt-t01-q40"
    detail = _item(client, iid, "ielts_english")
    assert detail["fixed_form"]["form"] == "ielts_gt_reading_full"
    moved = copy.deepcopy(detail["item"])
    moved["evidence"]["n"] = 39
    errors, _ = _codes(client.post("/v1/cms/validate", headers=h, json={
        "cartridge": "ielts_english", "item_id": iid, "item": moved}).json())
    assert "fixed_form_position" in errors
    new = copy.deepcopy(detail["item"])
    new.pop("id")
    errors, _ = _codes(client.post("/v1/cms/validate", headers=h, json={"cartridge": "ielts_english",
                                                                         "item": new}).json())
    assert "fixed_form_new_item" in errors


def test_warnings_need_the_reviewers_acknowledgement(client, team):
    client._h = team["writer"][1]
    detail = _item(client, ITEM)
    item = detail["item"]
    item["question"] = item["question"] + " (reworded)"
    item["givens"], item["key_values"] = [], {}        # no machine key: the validator warns, and the serve gate will refuse to publish it
    w = team["writer"][1]
    rid = client.post("/v1/cms/revisions", headers=w, json={"cartridge": "sat_math", "item_id": ITEM,
                                                            "item": item}).json()["revision"]["id"]
    assert client.post(f"/v1/cms/revisions/{rid}/submit", headers=w).status_code == 200
    r = client.post(f"/v1/cms/revisions/{rid}/review", headers=team["reviewer"][1], json={"decision": "pass"})
    assert r.status_code == 422 and "warnings_ack" in r.json()["detail"] and r.json()["validation"]["warnings"]
    r = client.post(f"/v1/cms/revisions/{rid}/review", headers=team["reviewer"][1],
                    json={"decision": "request_changes"})
    assert r.status_code == 422                      # sending back needs a comment
    r = client.post(f"/v1/cms/revisions/{rid}/review", headers=team["reviewer"][1],
                    json={"decision": "pass", "warnings_ack": True})
    assert r.status_code == 200 and r.json()["revision"]["warnings_ack"] is True
    # the serve gate: an item whose key code cannot prove is not published, however many people looked at it
    r = client.post(f"/v1/cms/revisions/{rid}/approve", headers=team["approver"][1], json={})
    assert r.status_code == 422 and "not proved by code" in r.json()["detail"]


# ---------------------------------------------------------------- state machine


def test_request_changes_edit_resubmit_and_withdraw(client, team):
    w, rv = team["writer"][1], team["reviewer"][1]
    client._h = w
    item = _item(client)["item"]
    rid = client.post("/v1/cms/revisions", headers=w, json={"cartridge": "sat_math", "item_id": ITEM,
                                                            "item": item}).json()["revision"]["id"]
    # not reviewable before submission; not editable while in review
    assert client.post(f"/v1/cms/revisions/{rid}/review", headers=rv, json={"decision": "pass"}).status_code == 409
    client.post(f"/v1/cms/revisions/{rid}/submit", headers=w)
    assert client.put(f"/v1/cms/revisions/{rid}", headers=w, json={"note": "x"}).status_code == 409
    r = client.post(f"/v1/cms/revisions/{rid}/review", headers=rv,
                    json={"decision": "request_changes", "comment": "say 'value of x'"})
    assert r.json()["revision"]["state"] == "changes_requested" and r.json()["comments"]
    item["question"] = item["question"] + " Give the value of x."
    r = client.put(f"/v1/cms/revisions/{rid}", headers=w, json={"item": item, "note": "done"})
    assert r.status_code == 200 and r.json()["revision"]["note"] == "done"
    assert client.post(f"/v1/cms/revisions/{rid}/submit", headers=w).json()["revision"]["state"] == "in_review"
    assert client.post(f"/v1/cms/revisions/{rid}/withdraw", headers=rv).status_code == 403
    assert client.post(f"/v1/cms/revisions/{rid}/withdraw", headers=w).json()["revision"]["state"] == "withdrawn"
    assert client.post(f"/v1/cms/revisions/{rid}/submit", headers=w).status_code == 409
    listed = client.get("/v1/cms/revisions", headers=w, params={"mine": "1", "state": "withdrawn"}).json()
    assert [x["id"] for x in listed["revisions"]] == [rid]
    assert client.get("/v1/cms/revisions", headers=w, params={"state": "bogus"}).status_code == 422


def test_stale_base_answers_409_until_the_author_rebases(client, team):
    w, rv, ap = (team[k][1] for k in ("writer", "reviewer", "approver"))
    client._h = w
    item = _item(client)["item"]
    item["question"] = "Mine: " + item["question"]
    rid = client.post("/v1/cms/revisions", headers=w, json={"cartridge": "sat_math", "item_id": ITEM,
                                                            "item": item}).json()["revision"]["id"]
    client.post(f"/v1/cms/revisions/{rid}/submit", headers=w)
    client.post(f"/v1/cms/revisions/{rid}/review", headers=rv, json={"decision": "pass", "warnings_ack": True})
    # a deploy changes the file version underneath (new cartridge files)
    svc = client.app.state.cms.extras["content"]
    cart = svc.base["sat_math"]
    q = cart.questions[ITEM]
    changed = dataclasses.replace(cart, questions={**cart.questions, ITEM: dataclasses.replace(
        q, solution=(*q.solution, "Check: 3(5) = 15."))})
    svc.base["sat_math"] = changed
    client.app.state.cartridges["sat_math"] = changed
    r = client.post(f"/v1/cms/revisions/{rid}/approve", headers=ap, json={})
    assert r.status_code == 409 and r.json()["code"] == "conflict" and r.json()["base_hash"]
    detail = client.get(f"/v1/cms/revisions/{rid}", headers=w).json()
    assert detail["revision"]["state"] == "changes_requested" and detail["stale"]
    r = client.put(f"/v1/cms/revisions/{rid}", headers=w, json={"rebase": True})
    assert r.status_code == 200 and not r.json()["stale"]
    assert r.json()["revision"]["base_hash"] == content_hash(changed.questions[ITEM])
    client.post(f"/v1/cms/revisions/{rid}/submit", headers=w)
    client.post(f"/v1/cms/revisions/{rid}/review", headers=rv, json={"decision": "pass", "warnings_ack": True})
    assert client.post(f"/v1/cms/revisions/{rid}/approve", headers=ap, json={}).status_code == 200


def test_publishing_supersedes_other_open_revisions(client, team):
    w = team["writer"][1]
    _, w2 = make_staff(client, "writer")
    client._h = w
    item = _item(client)["item"]
    other = client.post("/v1/cms/revisions", headers=w2, json={"cartridge": "sat_math", "item_id": ITEM,
                                                                "item": item}).json()["revision"]["id"]
    item["question"] = "First in: " + item["question"]
    out = _publish(client, team, item, ack=True)
    assert out["published"]["superseded"] == [other]
    assert client.get(f"/v1/cms/revisions/{other}", headers=w2).json()["revision"]["state"] == "superseded"
    assert client.post(f"/v1/cms/revisions/{other}/submit", headers=w2).status_code == 409


# ---------------------------------------------------------------- new items, serving, verdicts, hooks


def test_a_new_item_goes_live_and_is_served(client, team):
    client._h = team["writer"][1]
    item = _item(client)["item"]
    item.pop("id")
    item["question"] = "A brand-new CMS item: if 3x + 4 = 19, what is the value of x?"
    item["provenance"] = {"source": "original_author"}
    out = _publish(client, team, item, item_id=None, ack=True)
    new_id = out["revision"]["item_id"]
    assert new_id.startswith("cms-sat_math-") and out["revision"]["is_new"]
    assert new_id in client.app.state.cartridges["sat_math"].questions
    st = client.app.state.student_db.one("SELECT state FROM item_status WHERE cartridge='sat_math' AND item_id=?",
                                         (new_id,))
    assert st["state"] == "live"
    detail = _item(client, new_id)
    assert detail["source"] == "cms" and detail["author_kind"] == "human" and detail["serving"]["state"] == "live"
    _, served = _serve(client, _student(client), "sat_math", new_id)
    assert served["id"] == new_id and served["question"].startswith("A brand-new CMS item")
    rows = client.get("/v1/cms/items", headers=team["writer"][1],
                      params={"cartridge": "sat_math", "source": "cms"}).json()
    assert [x["item_id"] for x in rows["items"]] == [new_id] and rows["items"][0]["validation"] == "ok"


def test_items_list_pages_filters_and_verdicts(client, team):
    rv = team["reviewer"][1]
    r = client.get("/v1/cms/items", headers=rv, params={"cartridge": "sat_math", "per_page": 500, "page": 2})
    body = r.json()
    assert r.status_code == 200 and body["per_page"] == 100 and len(body["items"]) == 100 and body["total"] > 2000
    assert set(body["items"][0]) >= {"item_id", "skill", "content_area", "answer_format", "difficulty", "snippet",
                                     "serving_state", "source", "author_kind", "last_verdict", "open_reports",
                                     "open_revision_id", "validation"}
    assert client.get("/v1/cms/items", headers=rv).status_code == 422
    one = client.get("/v1/cms/items", headers=rv, params={"cartridge": "sat_math", "q": ITEM}).json()
    assert [x["item_id"] for x in one["items"]] == [ITEM]
    # a verdict on the live hash; bad verdicts and checklists are refused
    url = f"/v1/cms/items/sat_math/{ITEM}/verify"
    assert client.post(url, headers=rv, json={"verdict": "great"}).status_code == 422
    assert client.post(url, headers=rv, json={"verdict": "pass", "checklist": {"vibes": True}}).status_code == 422
    assert client.post(url, headers=team["writer"][1], json={"verdict": "pass"}).status_code == 403
    r = client.post(url, headers=rv, json={"verdict": "pass", "checklist": {"key_correct": True}, "notes": "fine"})
    assert r.status_code == 200 and r.json()["review"]["checklist"]["original"] is None
    passed = client.get("/v1/cms/items", headers=rv, params={"cartridge": "sat_math", "review": "pass"}).json()
    assert [x["item_id"] for x in passed["items"]] == [ITEM] and passed["items"][0]["last_verdict"]["current"]
    # an edit makes that verdict stale
    client._h = rv
    item = _item(client)["item"]
    item["question"] = "Stale: " + item["question"]
    _publish(client, team, item, ack=True)
    stale = client.get("/v1/cms/items", headers=rv, params={"cartridge": "sat_math", "review": "stale"}).json()
    assert [x["item_id"] for x in stale["items"]] == [ITEM]
    reviews = _item(client)["reviews"]
    assert reviews[0]["verdict"] == "pass" and reviews[0]["current"] is False


def test_item_detail_report_summary_has_counts_and_no_student_ids(client, team):
    with client.app.state.student_db.tx() as c:
        for s, reason, status in (("stu_a", "wrong_answer", "open"), ("stu_b", "wrong_answer", "open"),
                                  ("stu_c", "typo_or_display", "closed")):
            c.execute("INSERT INTO item_reports(student, cartridge, item_id, reason, note, status) "
                      "VALUES (?,?,?,?,?,?)", (s, "sat_math", ITEM, reason, "note", status))
    client._h = team["reviewer"][1]
    detail = _item(client)
    assert detail["reports"]["open"] == 2 and detail["reports"]["total"] == 3
    assert detail["reports"]["by_reason"]["wrong_answer"]["open"] == 2
    assert "stu_" not in json.dumps(detail)
    rows = client.get("/v1/cms/items", headers=client._h, params={"cartridge": "sat_math", "q": ITEM}).json()
    assert rows["items"][0]["open_reports"] == 2


def test_preview_shows_before_and_after_answering(client, team):
    h = team["writer"][1]
    r = client.get(f"/v1/cms/items/sat_math/{ITEM}/preview", headers=h).json()
    assert "answer" not in r["before"] and "solution" not in r["before"] and r["before"]["choices"]
    assert r["after"]["correct_answer"].startswith("B") and r["after"]["on_correct"]["correct"] is True
    assert all(t["feedback"]["correct"] is False and t["feedback"]["why"] for t in r["after"]["traps"])
    # a draft revision previews too
    client._h = h
    item = _item(client)["item"]
    item["question"] = "Draft preview: " + item["question"]
    rid = client.post("/v1/cms/revisions", headers=h, json={"cartridge": "sat_math", "item_id": ITEM,
                                                            "item": item}).json()["revision"]["id"]
    r = client.get(f"/v1/cms/items/sat_math/{ITEM}/preview", headers=h, params={"revision": rid}).json()
    assert r["before"]["question"].startswith("Draft preview") and r["revision_id"] == rid


def test_hooks_are_called_on_publish_and_verdict(client, team):
    seen = []
    extras = client.app.state.cms.extras
    extras.setdefault("on_published", []).append(lambda c, i, rid, s: seen.append(("pub", c, i, rid, s.id)))
    extras.setdefault("on_verdict", []).append(lambda c, i, v, s: seen.append(("verdict", c, i, v, s.id)))
    extras["on_verdict"].append(lambda *a: 1 / 0)          # a failing hook never breaks the action
    client._h = team["writer"][1]
    item = _item(client)["item"]
    item["question"] = "Hooked: " + item["question"]
    out = _publish(client, team, item, ack=True)
    r = client.post(f"/v1/cms/items/sat_math/{ITEM}/verify", headers=team["reviewer"][1],
                    json={"verdict": "needs_fix", "notes": "explanation skips a step"})
    assert r.status_code == 200
    assert seen == [("pub", "sat_math", ITEM, out["revision"]["id"], team["approver"][0].id),
                    ("verdict", "sat_math", ITEM, "needs_fix", team["reviewer"][0].id)]
    events = client.get(f"/v1/cms/items/sat_math/{ITEM}/history", headers=team["writer"][1]).json()["events"]
    assert {"revision", "verdict", "audit", "comment"} <= {e["kind"] for e in events}


# ---------------------------------------------------------------- overlays across processes, export


def test_a_second_app_on_the_same_database_picks_up_a_publish(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    db = Store(":memory:")
    one, two = _app(tmp_path, db, "p1"), _app(tmp_path, db, "p2")
    team = {role: make_staff(one, role) for role in ("writer", "reviewer", "approver")}
    one._h = team["writer"][1]
    item = _item(one)["item"]
    item["question"] = "Seen by both: " + item["question"]
    svc2 = two.app.state.cms.extras["content"]
    svc2._checked = time.monotonic()
    _publish(one, team, item, ack=True)
    assert not two.app.state.cartridges["sat_math"].questions[ITEM].question.startswith("Seen by both")
    svc2._checked = time.monotonic() - 6                    # five seconds later
    hits = two.get("/v1/cartridges/sat_math/questions", params={"q": item["question"]}).json()
    assert hits[0]["id"] == ITEM and hits[0]["question"].startswith("Seen by both")
    assert two.app.state.cartridges["sat_math"].questions[ITEM].question.startswith("Seen by both")
    # and a third process started afterwards applies it at start-up
    three = _app(tmp_path, db, "p3")
    assert three.app.state.cartridges["sat_math"].questions[ITEM].question.startswith("Seen by both")


def test_export_cli_writes_overlays_as_jsonl(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    path = tmp_path / "cms.db"
    client = _app(tmp_path, Store(str(path)))
    team = {role: make_staff(client, role) for role in ("writer", "reviewer", "approver")}
    client._h = team["writer"][1]
    item = _item(client)["item"]
    item["question"] = "Exported: " + item["question"]
    rid = _publish(client, team, item, ack=True)["revision"]["id"]
    out = tmp_path / "overlays.jsonl"
    assert content_cli(["export", "--out", str(out), "--db", str(path)]) == 0
    assert "exported 1" in capsys.readouterr().out
    text = out.read_text()
    assert text.startswith("# Prepzy CMS published overlays") and "never edits" in text
    rows = read_export(out)
    assert len(rows) == 1 and rows[0]["item_id"] == ITEM and rows[0]["revision_id"] == rid
    assert rows[0]["is_new"] is False and rows[0]["file"].endswith("questions.jsonl")
    carts = load_all(CARTRIDGES, include_unserved=True)
    assert _question(rows[0]["item"], carts["sat_math"].manifest(), "x").question.startswith("Exported")
    assert carts["sat_math"].questions[ITEM].question == client.app.state.cms.extras["content"].base[
        "sat_math"].questions[ITEM].question                # the cartridge files were not touched


# ---------------------------------------------------------------- CMS should-fix: service-level two-person rule and audit
def _audit_rows(client, action=None):
    q = "SELECT * FROM cms_audit" + (" WHERE action=?" if action else "") + " ORDER BY id"
    return client.app.state.cms.auth.db.all(q, (action,) if action else ())


def test_service_refuses_own_revision_even_when_called_with_self_approve(client, team):
    """The service itself, not only the route, keeps the two-person rule: override and self_approve do not waive it."""
    from prepzy_check.cms_content import ContentError
    admin, ah = make_staff(client, "admin", exams=("*",))
    client._h = ah
    item = _item(client)["item"]
    item["question"] = "Own: " + item["question"]
    rid = client.post("/v1/cms/revisions", headers=ah, json={"cartridge": "sat_math", "item_id": ITEM,
                                                             "item": item}).json()["revision"]["id"]
    svc = client.app.state.cms.extras["content"]
    with pytest.raises(ContentError) as e:
        svc.approve(admin, rid, override=True, self_approve=True)
    assert e.value.status == 403 and "two-person" in e.value.message
    assert client.get(f"/v1/cms/revisions/{rid}", headers=ah).json()["revision"]["state"] != "published"


def test_admin_override_on_someone_elses_revision_is_one_person_approval(client, team):
    """Owner decision 20 Nov 2026: the override is ON by default and publishes another person's revision."""
    _, ah = make_staff(client, "admin", exams=("*",))
    client._h = ah
    item = _item(client)["item"]
    item["question"] = "Writer: " + item["question"]
    wh = team["writer"][1]
    rid = client.post("/v1/cms/revisions", headers=wh, json={"cartridge": "sat_math", "item_id": ITEM,
                                                             "item": item}).json()["revision"]["id"]
    assert client.post(f"/v1/cms/revisions/{rid}/approve", headers=ah, json={"override": True}).status_code == 200


def test_verdicts_and_publish_are_attributed_to_the_real_people_in_the_audit_log(client, team):
    (w, _), (rv, rh), (ap, _) = team["writer"], team["reviewer"], team["approver"]
    item = _item(client_with_header(client))["item"]
    item["question"] = "Attributed: " + item["question"]
    _publish(client, team, item)
    rows = {r["action"]: r for r in _audit_rows(client) if r["action"].startswith("content.revision.")}
    assert rows["content.revision.create"]["staff_id"] == w.id
    assert rows["content.revision.submit"]["staff_id"] == w.id
    review = rows["content.revision.review.pass"]
    assert review["staff_id"] == rv.id and f"author {w.id}" in review["detail"] and f"reviewer {rv.id}" in review["detail"]
    assert "in_review->reviewed" in review["detail"]
    pub = rows["content.revision.publish"]
    assert pub["staff_id"] == ap.id and f"author {w.id}" in pub["detail"] and f"reviewer {rv.id}" in pub["detail"]
    assert f"approver {ap.id}" in pub["detail"] and "reviewed->published" in pub["detail"] and pub["at"]


def client_with_header(client):
    if not hasattr(client, "_h"):
        client._h = make_staff(client, "admin", exams=("*",))[1]
    return client


def test_reject_and_changes_requested_and_human_verdict_are_attributed_and_audited(client, team):
    (w, wh), (rv, rh) = team["writer"], team["reviewer"]
    client_with_header(client)
    item = _item(client)["item"]
    item["question"] = "To reject: " + item["question"]
    rid = client.post("/v1/cms/revisions", headers=wh, json={"cartridge": "sat_math", "item_id": ITEM,
                                                             "item": item}).json()["revision"]["id"]
    client.post(f"/v1/cms/revisions/{rid}/submit", headers=wh)
    assert client.post(f"/v1/cms/revisions/{rid}/review", headers=rh,
                       json={"decision": "reject", "comment": "wrong key"}).status_code == 200
    rej = [r for r in _audit_rows(client, "content.revision.review.reject")][-1]
    assert rej["staff_id"] == rv.id and f"author {w.id}" in rej["detail"] and "in_review->rejected" in rej["detail"]
    r = client.post(f"/v1/cms/items/sat_math/{ITEM}/verify", headers=rh,
                    json={"verdict": "pass", "checklist": {}})
    assert r.status_code == 200, r.text
    v = _audit_rows(client, "content.verify.pass")[-1]
    assert v["staff_id"] == rv.id and f"reviewer {rv.id}" in v["detail"]
    assert client.app.state.cms.auth.db.one("SELECT reviewer FROM item_reviews ORDER BY id DESC")["reviewer"] == rv.id


def test_every_content_state_change_writes_actor_time_and_before_after(client, team):
    (w, wh), (rv, rh) = team["writer"], team["reviewer"]
    client_with_header(client)
    item = _item(client)["item"]
    item["question"] = "Audit chain: " + item["question"]
    rid = client.post("/v1/cms/revisions", headers=wh, json={"cartridge": "sat_math", "item_id": ITEM,
                                                             "item": item}).json()["revision"]["id"]
    item2 = {**item, "question": item["question"] + " (edited)"}
    assert client.put(f"/v1/cms/revisions/{rid}", headers=wh, json={"item": item2}).status_code == 200
    assert client.post(f"/v1/cms/revisions/{rid}/submit", headers=wh).status_code == 200
    assert client.post(f"/v1/cms/revisions/{rid}/review", headers=rh,
                       json={"decision": "request_changes", "comment": "tighten"}).status_code == 200
    assert client.post(f"/v1/cms/revisions/{rid}/withdraw", headers=wh).status_code == 200
    by = {r["action"]: r for r in _audit_rows(client) if r["detail"].startswith(f"revision {rid}")}
    for action in ("content.revision.create", "content.revision.update", "content.revision.submit",
                   "content.revision.review.request_changes", "content.revision.withdraw"):
        assert action in by, action
        assert by[action]["staff_id"] in (w.id, rv.id) and by[action]["at"]
    upd = by["content.revision.update"]["detail"]
    before, after = upd.split("hash ")[1].split("->")
    assert len(before) == 12 and len(after) == 12 and before != after
    assert "state none->draft" in by["content.revision.create"]["detail"]
    assert "state changes_requested->withdrawn" in by["content.revision.withdraw"]["detail"]
