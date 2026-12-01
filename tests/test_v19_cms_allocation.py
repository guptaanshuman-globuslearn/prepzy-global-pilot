"""CMS allocation (docs/48 sections 5 and 6): serving pull/restore, student reports, batches and tasks,
content callbacks, dashboards by role, team and audit scoping, dashboard speed on the full bank."""

import json
import math
import time

import pytest
from fastapi.testclient import TestClient

from prepzy_check import reports as R
from prepzy_check.api import create_app
from prepzy_check.cms_allocation import NAMED_SAMPLE, norm_due, sample
from prepzy_check.cms_common import author_kind, content_hash
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore
from cms_helpers import make_staff

CART = "sat_math"
TOKEN = "admin-token-for-tests-0123456789"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.delenv("PREPZY_REPORT_PULL_THRESHOLD", raising=False)
    monkeypatch.delenv("PREPZY_ADMIN_TOKEN", raising=False)
    return TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"),
                                 serve_web=False, db=Store(":memory:")))


def db(client):
    return client.app.state.cms.store


def alloc(client):
    return client.app.state.cms.extras["allocation"]


def ids(client, cart=CART):
    return sorted(client.app.state.cartridges[cart].questions)


def q(client, iid, cart=CART):
    return client.app.state.cartridges[cart].questions[iid]


_n = [0]


def student(client):
    _n[0] += 1
    r = client.post("/v1/auth/signup", json={"email": f"alloc{_n[0]}@b.co", "password": "longpass1",
                                             "country": "US", "exam": CART}).json()
    return r["student_id"], {"Authorization": "Bearer " + r["token"]}


def report(client, h, iid, reason="wrong_answer", note=None, cart=CART):
    r = client.post("/v1/items/report", headers=h, json={"cartridge": cart, "item_id": iid, "reason": reason,
                                                          "note": note})
    assert r.status_code == 200, r.text


def verdict_row(client, iid, verdict="pass", at=None, h=None, reviewer="stf_x", cart=CART):
    with db(client).tx() as c:
        c.execute("INSERT INTO item_reviews(cartridge, item_id, content_hash, reviewer, verdict, at) "
                  "VALUES (?,?,?,?,?,COALESCE(?, datetime('now')))",
                  (cart, iid, h or content_hash(q(client, iid, cart)), reviewer, verdict, at))


def tasks(client, headers, **params):
    r = client.get("/v1/cms/work", headers=headers, params={"mine": "0", "status": "all", "per_page": 200, **params})
    assert r.status_code == 200, r.text
    return r.json()["tasks"]


def set_pull_time(client, iid, at, cart=CART):
    with db(client).tx() as c:
        c.execute("UPDATE item_audit SET at=? WHERE cartridge=? AND item_id=?", (at, cart, iid))


# ---------------------------------------------------------------------------------------------- serving
def test_pull_and_restore_rule(client):
    lead, h = make_staff(client, "approver", [CART])
    _, hw = make_staff(client, "writer", [CART])
    _, hl = make_staff(client, "approver", ["lsat"])
    iid = ids(client)[3]
    body = {"cartridge": CART, "item_id": iid, "reason": "key looks wrong"}
    assert client.post("/v1/cms/serving/pull", headers=hw, json=body).status_code == 403
    assert client.post("/v1/cms/serving/pull", headers=hl, json=body).status_code == 404       # out of scope
    assert client.post("/v1/cms/serving/pull", headers=h, json={**body, "item_id": "nope"}).status_code == 404
    assert client.post("/v1/cms/serving/pull", headers=h, json={**body, "reason": ""}).status_code == 422
    r = client.post("/v1/cms/serving/pull", headers=h, json=body)
    assert r.status_code == 200 and r.json()["state"] == "pulled"
    assert iid in R.pulled_set(db(client), CART)
    assert client.post("/v1/cms/serving/pull", headers=h, json=body).status_code == 409
    audit = R.ItemReports(db(client), client.app.state.cartridges).audit(CART, iid)
    assert audit[-1]["action"] == "pulled" and audit[-1]["actor"] == lead.id
    fix = [t for t in tasks(client, h) if t["item_id"] == iid]
    assert len(fix) == 1 and fix[0]["kind"] == "fix" and fix[0]["source"] == "pull"
    assert fix[0]["id"] == r.json()["fix_task_id"]

    set_pull_time(client, iid, "2026-01-10 10:00:00")
    rb = {"cartridge": CART, "item_id": iid, "reason": "checked"}
    assert client.post("/v1/cms/serving/restore", headers=h, json=rb).status_code == 409       # nothing yet
    verdict_row(client, iid, "pass", at="2026-01-11 10:00:00", h="0" * 64)                     # stale hash
    verdict_row(client, iid, "pass", at="2026-01-09 10:00:00")                                 # before the pull
    verdict_row(client, iid, "needs_fix", at="2026-01-11 10:00:00")                            # not a pass
    assert client.post("/v1/cms/serving/restore", headers=h, json=rb).status_code == 409
    sv = client.get("/v1/cms/serving", headers=h, params={"cartridge": CART}).json()
    row = next(i for i in sv["items"] if i["item_id"] == iid)
    assert row["restorable"] is False and row["fix_task"]["id"] == fix[0]["id"]
    assert row["last_action"]["actor"] == lead.id
    verdict_row(client, iid, "pass", at="2026-01-12 10:00:00")
    sv = client.get("/v1/cms/serving", headers=h, params={"cartridge": CART}).json()
    assert next(i for i in sv["items"] if i["item_id"] == iid)["restore_basis"]["kind"] == "verdict"
    assert client.post("/v1/cms/serving/restore", headers=hw, json=rb).status_code == 403
    r = client.post("/v1/cms/serving/restore", headers=h, json=rb)
    assert r.status_code == 200 and r.json()["basis"]["kind"] == "verdict"
    assert iid not in R.pulled_set(db(client), CART)
    assert client.post("/v1/cms/serving/restore", headers=h, json=rb).status_code == 409       # not pulled
    assert [t["status"] for t in tasks(client, h) if t["item_id"] == iid] == ["skipped"]
    audit = R.ItemReports(db(client), client.app.state.cartridges).audit(CART, iid)
    assert audit[-1]["action"] == "restored" and audit[-1]["actor"] == lead.id

    # second pull, restored by a revision published after it
    assert client.post("/v1/cms/serving/pull", headers=h, json=body).status_code == 200
    set_pull_time(client, iid, "2026-02-10 10:00:00")
    with db(client).tx() as c:
        c.execute("INSERT INTO content_published(cartridge, item_id, revision_id, item_json, content_hash, published_at) "
                  "VALUES (?,?,?,?,?,?)", (CART, iid, 77, "{}", "h", "2026-02-09 00:00:00"))
    assert client.post("/v1/cms/serving/restore", headers=h, json=rb).status_code == 409       # published before
    with db(client).tx() as c:
        c.execute("UPDATE content_published SET published_at='2026-02-11 00:00:00' WHERE item_id=?", (iid,))
    r = client.post("/v1/cms/serving/restore", headers=h, json=rb)
    assert r.status_code == 200 and r.json()["basis"] == {"kind": "published", "revision_id": 77,
                                                          "at": "2026-02-11 00:00:00"}
    live = client.get("/v1/cms/serving", headers=h, params={"cartridge": CART, "state": "live", "per_page": 5}).json()
    assert live["total"] == len(ids(client)) and len(live["items"]) == 5
    assert client.get("/v1/cms/serving", headers=h, params={"state": "bogus"}).status_code == 422
    assert client.get("/v1/cms/serving", headers=hl, params={"cartridge": CART}).status_code == 404


# ---------------------------------------------------------------------------------------------- reports
def test_reports_grouped_by_item_without_student_ids(client):
    _, hr = make_staff(client, "reviewer", [CART])
    _, hl = make_staff(client, "reviewer", ["lsat"])
    a, b = ids(client)[0], ids(client)[1]
    sids = []
    for i in range(2):
        sid, h = student(client)
        sids.append(sid)
        report(client, h, a, "wrong_answer", note=f"<b>answer</b> is C {i}")
    sid, h = student(client)
    sids.append(sid)
    report(client, h, b, "typo_or_display")
    r = client.get("/v1/cms/reports", headers=hr)
    assert r.status_code == 200
    items = {i["item_id"]: i for i in r.json()["items"]}
    assert items[a]["reports"] == 2 and items[a]["distinct_reporters"] == 2
    assert items[a]["reasons"] == {"wrong_answer": 2}
    assert sorted(n["note"] for n in items[a]["notes"]) == ["<b>answer</b> is C 0", "<b>answer</b> is C 1"]
    assert items[b]["reasons"] == {"typo_or_display": 1} and items[b]["notes"] == []
    assert not any(s in r.text for s in sids) and "student" not in r.text
    assert client.get("/v1/cms/reports", headers=hl).json()["items"] == []
    assert client.get("/v1/cms/reports", headers=hl, params={"cartridge": CART}).status_code == 404
    assert client.get("/v1/cms/reports", headers=hr, params={"status": "weird"}).status_code == 422
    body = {"cartridge": CART, "item_id": a, "decision": "rejected"}
    assert client.post("/v1/cms/reports/resolve", headers=hr, json=body).status_code == 403
    _, hw = make_staff(client, "writer", [CART])
    assert client.get("/v1/cms/reports", headers=hw).status_code == 403


def test_auto_pull_and_confirmed_error_open_one_fix_task(client, monkeypatch):
    lead, h = make_staff(client, "approver", [CART])
    a, b, c = ids(client)[5:8]
    for _ in range(3):
        _, hs = student(client)
        report(client, hs, a)
    assert a in R.pulled_set(db(client), CART)
    fix = [t for t in tasks(client, h) if t["item_id"] == a]
    assert len(fix) == 1 and fix[0]["source"] == "report" and fix[0]["kind"] == "fix"
    # a confirmed error on the same item does not open a second task
    r = client.post("/v1/cms/reports/resolve", headers=h,
                    json={"cartridge": CART, "item_id": a, "decision": "confirmed_error", "detail": "key is B"})
    assert r.status_code == 200 and r.json()["fix_task_id"] == fix[0]["id"] and r.json()["state"] == "pulled"
    assert alloc(client).sync_report_pulls() == 0
    assert len([t for t in tasks(client, h) if t["item_id"] == a]) == 1
    audit = R.ItemReports(db(client), client.app.state.cartridges).audit(CART, a)
    assert audit[-1]["actor"] == lead.id and audit[-1]["action"] == "confirmed_error"
    # confirmed error through the CMS on a live item
    _, hs = student(client)
    report(client, hs, b)
    r = client.post("/v1/cms/reports/resolve", headers=h, json={"cartridge": CART, "item_id": b,
                                                                "decision": "confirmed_error"})
    assert r.status_code == 200
    assert [t["source"] for t in tasks(client, h) if t["item_id"] == b] == ["report"]
    # confirmed error through the legacy admin-token route is picked up by the sync, once
    monkeypatch.setenv("PREPZY_ADMIN_TOKEN", TOKEN)
    assert client.post("/v1/admin/reports/resolve", headers={"X-Admin-Token": TOKEN},
                       json={"cartridge": CART, "item_id": c, "decision": "confirmed_error"}).status_code == 200
    assert [t["source"] for t in tasks(client, h) if t["item_id"] == c] == ["report"]
    assert [t["source"] for t in tasks(client, h) if t["item_id"] == c] == ["report"]
    # resolving a pulled item as rejected serves it again: needs a pass on the current hash after the pull
    body = {"cartridge": CART, "item_id": a, "decision": "rejected", "detail": "key is right"}
    assert client.post("/v1/cms/reports/resolve", headers=h, json=body).status_code == 409
    set_pull_time(client, a, "2026-01-01 00:00:00")
    verdict_row(client, a, "pass", at="2026-01-02 00:00:00")
    r = client.post("/v1/cms/reports/resolve", headers=h, json=body)
    assert r.status_code == 200 and r.json()["state"] == "rejected" and r.json()["reports_closed"] == 3
    assert [t["status"] for t in tasks(client, h) if t["item_id"] == a] == ["skipped"]
    assert client.post("/v1/cms/reports/resolve", headers=h, json={**body, "decision": "x"}).status_code == 422


# ---------------------------------------------------------------------------------------------- batches
def batch(client, h, **kw):
    body = {"name": "b", "kind": "review", "cartridge": CART, "filter": {}, **kw}
    return client.post("/v1/cms/batches", headers=h, json=body)


def batch_items(r):
    assert r.status_code == 200, r.text
    return [t["item_id"] for t in r.json()["tasks"]]


def test_batch_filters(client):
    _, h = make_staff(client, "approver", [CART, "ielts_english"])
    all_ids = ids(client)
    skill = q(client, all_ids[0]).skill
    want = [i for i in all_ids if q(client, i).skill == skill]
    assert batch_items(batch(client, h, filter={"skill": skill})) == want
    area = q(client, all_ids[-1]).content_area
    got = batch_items(batch(client, h, kind="fix", filter={"content_area": area, "max_items": 7}))
    assert got == [i for i in all_ids if q(client, i).content_area == area][:7]
    hum = [i for i in all_ids if author_kind(q(client, i)) == "human"]
    r = batch(client, h, kind="write", filter={"item_ids": ["x1", "x2"]})       # write batches take any ids
    assert batch_items(r) == ["x1", "x2"]
    hum_skill = q(client, hum[0]).skill
    got = batch_items(batch(client, h, name="h", kind="fix", filter={"author_kind": "human", "skill": [hum_skill]}))
    assert got == [i for i in hum if q(client, i).skill == hum_skill]
    # explicit ids keep their order; only_unreviewed drops items with a verdict on the CURRENT hash
    pick = [all_ids[30], all_ids[10], all_ids[20]]
    verdict_row(client, all_ids[10], "pass")
    verdict_row(client, all_ids[20], "pass", h="f" * 64)                        # stale hash: still unreviewed
    r = client.post("/v1/cms/batches", headers=h, json={"name": "u", "kind": "review", "cartridge": CART,
                                                        "filter": {"item_ids": pick, "only_unreviewed": True}})
    assert batch_items(r) == [all_ids[30], all_ids[20]]
    assert r.json()["filter"]["only_unreviewed"] is True and r.json()["cartridges"] == [CART]
    # one open task per (item, kind): items already in an open review task are skipped
    r = batch(client, h, filter={"item_ids": [all_ids[30], all_ids[40]]})
    assert batch_items(r) == [all_ids[40]] and r.json()["skipped_existing"] == [f"{CART}/{all_ids[30]}"]
    assert batch(client, h, filter={"item_ids": [all_ids[40]]}).status_code == 422
    # helper-written IELTS items by author_kind
    r = client.post("/v1/cms/batches", headers=h, json={"name": "i", "kind": "fix", "cartridge": "ielts_english",
                                                        "filter": {"author_kind": "helper", "max_items": 500}})
    helper = [i for i in ids(client, "ielts_english") if author_kind(q(client, i, "ielts_english")) == "helper"]
    assert batch_items(r) == helper and len(helper) >= 200     # depends on the author_kind rule (cms_common)
    # validation, all after the staff gate
    for bad in ({"filter": {"item_ids": ["nope"]}}, {"filter": {"colour": "red"}}, {"filter": {"sample_pct": 0}},
                {"filter": {"sample_pct": 101}}, {"filter": {"seed": 3}}, {"filter": {"author_kind": "robot"}},
                {"filter": {"max_items": 0}}, {"kind": "edit"}, {"name": ""}, {"due": "tomorrow"},
                {"strategy": "round_robin"}, {"strategy": "unassigned", "assignees": ["stf_1"]},
                {"kind": "write", "filter": {}}, {"filter": {"count": 3}}, {"filter": {"skill": "no.such.skill"}}):
        assert batch(client, h, **bad).status_code == 422, bad
    assert batch(client, h, cartridge="lsat").status_code == 404
    assert batch(client, h, cartridge="nope").status_code == 404
    _, hr = make_staff(client, "reviewer", [CART])
    assert batch(client, hr).status_code == 403
    assert client.get("/v1/cms/batches", headers=hr).status_code == 403


def test_sampling_is_seeded_and_reproducible(client):
    _, h = make_staff(client, "approver", [CART])
    all_ids = ids(client)
    r = batch(client, h, filter={"sample_pct": 5, "seed": 123})
    got = batch_items(r)
    assert len(got) == math.ceil(len(all_ids) * 5 / 100)
    assert got == sample(all_ids, 5, 123) == sorted(got)
    assert sample(list(reversed(all_ids)), 5, 123) == got                    # input order does not matter
    assert sample(all_ids, 5, 124) != got
    assert r.json()["filter"] == {"sample_pct": 5.0, "seed": 123, "cartridge": CART}
    # without a seed one is chosen and recorded, so the batch can be re-derived
    r = batch(client, h, kind="fix", filter={"sample_pct": 1})
    seed = r.json()["filter"]["seed"]
    assert isinstance(seed, int) and batch_items(r) == sample(all_ids, 1, seed)
    # sample after the other filters, then max_items
    skill = q(client, all_ids[0]).skill
    pool = [i for i in all_ids if q(client, i).skill == skill]
    r = batch(client, h, kind="write", filter={"item_ids": ["w1"]})
    assert r.status_code == 200
    r = client.post("/v1/cms/batches", headers=h, json={"name": "s", "kind": "write", "cartridge": CART,
                                                        "filter": {"count": 1}})
    assert r.status_code == 200
    _, h2 = make_staff(client, "approver", [CART])
    with db(client).tx() as c:
        c.execute("UPDATE review_assignments SET status='done'")
    r = client.post("/v1/cms/batches", headers=h2, json={"name": "s2", "kind": "review", "cartridge": CART,
                                                         "filter": {"skill": skill, "sample_pct": 50, "seed": 9,
                                                                    "max_items": 3, "only_unreviewed": True}})
    assert batch_items(r) == sample(pool, 50, 9)[:3]


def test_round_robin_and_assignee_checks(client):
    _, h = make_staff(client, "approver", [CART])
    r1, _ = make_staff(client, "reviewer", [CART])
    r2, _ = make_staff(client, "reviewer", ["*"])
    w, _ = make_staff(client, "writer", [CART])
    rl, _ = make_staff(client, "reviewer", ["lsat"])
    six = ids(client)[:6]
    r = batch(client, h, filter={"item_ids": six}, assignees=[r1.id, r2.id], due="2030-01-31")
    assert r.status_code == 200
    assert [t["assignee"] for t in r.json()["tasks"]] == [r1.id, r2.id] * 3
    assert all(t["due"] == "2030-01-31 23:59:59" and t["status"] == "open" for t in r.json()["tasks"])
    assert r.json()["strategy"] == "round_robin"
    prog = r.json()["progress"]
    assert prog["total"] == 6 and {p["assignee"]: p["total"] for p in prog["by_assignee"]} == {r1.id: 3, r2.id: 3}
    nxt = ids(client)[6:8]
    for bad in ([w.id], [rl.id], ["stf_unknown"]):
        assert batch(client, h, filter={"item_ids": nxt}, assignees=bad).status_code == 422
    # writers take fix tasks; reviewers do not
    assert batch(client, h, kind="fix", filter={"item_ids": nxt}, assignees=[w.id]).status_code == 200
    assert batch(client, h, kind="fix", filter={"item_ids": ids(client)[9:10]}, assignees=[r1.id]).status_code == 422
    r = batch(client, h, filter={"item_ids": nxt}, strategy="unassigned")
    assert all(t["assignee"] is None for t in r.json()["tasks"])
    lst = client.get("/v1/cms/batches", headers=h).json()
    assert lst["total"] == 3 and lst["batches"][0]["id"] == r.json()["id"]
    one = client.get(f"/v1/cms/batches/{r.json()['id']}", headers=h)
    assert one.status_code == 200 and len(one.json()["tasks"]) == 2
    assert client.get("/v1/cms/batches/999", headers=h).status_code == 404
    assert client.get("/v1/cms/batches/abc", headers=h).status_code == 404
    _, hl = make_staff(client, "approver", ["lsat"])
    assert client.get(f"/v1/cms/batches/{r.json()['id']}", headers=hl).status_code == 404
    assert client.get("/v1/cms/batches", headers=hl).json()["batches"] == []
    assert norm_due("2030-01-31T08:15") == "2030-01-31 08:15:00"


def test_claim_release_skip_reassign(client):
    lead, h = make_staff(client, "approver", [CART])
    r1, h1 = make_staff(client, "reviewer", [CART])
    r2, h2 = make_staff(client, "reviewer", [CART])
    w, hw = make_staff(client, "writer", [CART])
    _, hl = make_staff(client, "reviewer", ["lsat"])
    r = batch(client, h, filter={"item_ids": ids(client)[:3]}, strategy="unassigned")
    t1, t2, t3 = [t["id"] for t in r.json()["tasks"]]
    # the unassigned review tasks are visible to reviewers (claimable) but not to the writer
    assert {t["id"] for t in tasks(client, h1, status="active")} == {t1, t2, t3}
    assert tasks(client, hw, status="active") == []
    assert client.post(f"/v1/cms/work/{t1}/claim", headers=hw).status_code == 403
    assert client.post(f"/v1/cms/work/{t1}/claim", headers=hl).status_code == 404       # out of scope
    assert client.post("/v1/cms/work/999999/claim", headers=h1).status_code == 404
    assert client.post("/v1/cms/work/abc/claim", headers=h1).status_code == 404
    r = client.post(f"/v1/cms/work/{t1}/claim", headers=h1)
    assert r.status_code == 200 and r.json()["task"]["assignee"] == r1.id and r.json()["task"]["status"] == "in_progress"
    assert client.post(f"/v1/cms/work/{t1}/claim", headers=h1).status_code == 409
    assert client.post(f"/v1/cms/work/{t1}/claim", headers=h2).status_code == 409
    assert client.post(f"/v1/cms/work/{t1}/release", headers=h2).status_code == 403
    assert client.post(f"/v1/cms/work/{t1}/skip", headers=h2).status_code == 403
    mine = client.get("/v1/cms/work", headers=h1).json()
    assert [t["id"] for t in mine["tasks"]] == [t1] and mine["total"] == 1
    r = client.post(f"/v1/cms/work/{t1}/release", headers=h1)
    assert r.status_code == 200 and r.json()["task"]["assignee"] is None and r.json()["task"]["status"] == "open"
    assert client.post(f"/v1/cms/work/{t1}/release", headers=h1).status_code == 409
    # reassign: exam leads only, and only to someone who may do the kind
    assert client.post(f"/v1/cms/work/{t1}/reassign", headers=h1, json={"assignee": r2.id}).status_code == 403
    assert client.post(f"/v1/cms/work/{t1}/reassign", headers=h, json={"assignee": w.id}).status_code == 422
    r = client.post(f"/v1/cms/work/{t1}/reassign", headers=h, json={"assignee": r2.id})
    assert r.status_code == 200 and r.json()["task"]["assignee"] == r2.id
    assert client.post(f"/v1/cms/work/{t1}/claim", headers=h1).status_code == 409
    assert client.post(f"/v1/cms/work/{t1}/claim", headers=h2).status_code == 200      # start own assigned task
    r = client.post(f"/v1/cms/work/{t1}/skip", headers=h2)
    assert r.status_code == 200 and r.json()["task"]["status"] == "skipped"
    for action in ("claim", "release", "skip"):
        assert client.post(f"/v1/cms/work/{t1}/{action}", headers=h2).status_code == 409
    assert client.post(f"/v1/cms/work/{t1}/reassign", headers=h, json={"assignee": r1.id}).status_code == 409
    # a lead may release or skip anyone's task, and unassign
    client.post(f"/v1/cms/work/{t2}/claim", headers=h1)
    assert client.post(f"/v1/cms/work/{t2}/release", headers=h).status_code == 200
    assert client.post(f"/v1/cms/work/{t3}/reassign", headers=h, json={"assignee": None}).json()["task"]["assignee"] is None
    assert client.post(f"/v1/cms/work/{t3}/skip", headers=h).status_code == 200
    assert client.get("/v1/cms/work", headers=h1, params={"status": "nope"}).status_code == 422
    assert client.get("/v1/cms/work", headers=h1, params={"mine": "maybe"}).status_code == 422
    assert client.get("/v1/cms/work", headers=h1, params={"cartridge": "lsat"}).status_code == 404
    assert any(row["action"] == "work.claim" for row in client.get("/v1/cms/audit", headers=h).json()["rows"])


def test_due_dates_and_overdue(client):
    _, h = make_staff(client, "approver", [CART])
    r1, h1 = make_staff(client, "reviewer", [CART])
    r = batch(client, h, filter={"item_ids": ids(client)[:2]}, assignees=[r1.id], due="2020-01-01")
    assert r.json()["progress"]["overdue"] == 2
    batch(client, h, filter={"item_ids": ids(client)[2:3]}, assignees=[r1.id], due="2099-01-01T09:00")
    batch(client, h, filter={"item_ids": ids(client)[3:4]}, assignees=[r1.id])
    mine = client.get("/v1/cms/work", headers=h1).json()["tasks"]
    assert [t["overdue"] for t in mine] == [True, True, False, False]                  # due first, no due last
    assert mine[-1]["due"] is None
    dash = client.get("/v1/cms/dashboard", headers=h).json()
    assert len(dash["overdue_tasks"]) == 2
    rdash = client.get("/v1/cms/dashboard", headers=h1).json()
    assert [t["overdue"] for t in rdash["my_tasks"]] == [True, True, False, False]


def test_human_review_sample_preset(client):
    _, h = make_staff(client, "admin")
    r1, _ = make_staff(client, "reviewer", ["*"])
    r = client.post("/v1/cms/batches/presets/human-review-sample", headers=h, json={"seed": 7})
    assert r.status_code == 200, r.text
    got = [(t["cartridge"], t["item_id"]) for t in r.json()["tasks"]]
    carts = client.app.state.cartridges
    named = [x for x in NAMED_SAMPLE if x[1] in carts[x[0]].questions]
    assert len(named) == len(NAMED_SAMPLE) == 13
    assert got[:13] == named
    helper = sorted((c, i) for c in carts for i, qq in carts[c].questions.items() if author_kind(qq) == "helper")
    named_helper = [x for x in named if x in set(helper)]
    assert len(got) == math.ceil(len(helper) * 0.2) + len(named) - len(named_helper)
    assert all(x in set(helper) for x in got[13:]) and got[13:] == sorted(got[13:])
    assert r.json()["kind"] == "review" and r.json()["filter"]["seed"] == 7
    assert r.json()["filter"]["preset"] == "human_review_sample"
    # reproducible: close the tasks, run again with the same seed, get the same items
    with db(client).tx() as c:
        c.execute("UPDATE review_assignments SET status='done'")
    again = client.post("/v1/cms/batches/presets/human-review-sample", headers=h, json={"seed": 7})
    assert [(t["cartridge"], t["item_id"]) for t in again.json()["tasks"]] == got
    with db(client).tx() as c:
        c.execute("UPDATE review_assignments SET status='done'")
    # one cartridge, round robin
    r = client.post("/v1/cms/batches/presets/human-review-sample", headers=h,
                    json={"cartridge": "ielts_english", "seed": 7, "assignees": [r1.id], "pct": 10})
    items = [t["item_id"] for t in r.json()["tasks"]]
    named = [i for c, i in NAMED_SAMPLE if c == "ielts_english"]
    helper = [i for i in ids(client, "ielts_english") if author_kind(q(client, i, "ielts_english")) == "helper"]
    want = len(named) + math.ceil(len(helper) * 10 / 100) - len([i for i in named if i in helper])
    assert items[:4] == named and len(items) == want
    assert {t["assignee"] for t in r.json()["tasks"]} == {r1.id}
    _, hl = make_staff(client, "approver", ["lsat"])
    assert client.post("/v1/cms/batches/presets/human-review-sample", headers=hl,
                       json={"cartridge": "ielts_english"}).status_code == 404
    assert client.post("/v1/cms/batches/presets/human-review-sample", headers=h, json={"pct": 0}).status_code == 422


# ---------------------------------------------------------------------------------------------- callbacks
def test_content_callbacks_close_and_open_tasks(client):
    lead, h = make_staff(client, "approver", [CART])
    rv, hr = make_staff(client, "reviewer", [CART])
    w, hw = make_staff(client, "writer", [CART])
    ex = client.app.state.cms.extras
    assert alloc(client).on_published in ex["on_published"] and alloc(client).on_verdict in ex["on_verdict"]
    a, b, c = ids(client)[:3]
    batch(client, h, filter={"item_ids": [a, b]}, assignees=[rv.id])
    batch(client, h, kind="fix", filter={"item_ids": [c]}, assignees=[w.id])
    # verdict pass closes the reviewer's task; needs_fix closes it and opens a fix task
    for fn in ex["on_verdict"]:
        fn(CART, a, "pass", rv)
    for fn in ex["on_verdict"]:
        fn(CART, b, "needs_fix", rv)
    t = {(x["item_id"], x["kind"]): x for x in tasks(client, h)}
    assert t[(a, "review")]["status"] == "done" and t[(a, "review")]["result_ref"] == "pass"
    assert t[(b, "review")]["status"] == "done" and t[(b, "fix")]["source"] == "review"
    assert t[(b, "fix")]["status"] == "open" and (a, "fix") not in t
    # a verdict by someone else does not close a task assigned to another reviewer
    batch(client, h, filter={"item_ids": [c]}, assignees=[rv.id])
    for fn in ex["on_verdict"]:
        fn(CART, c, "fail", lead)
    t = {(x["item_id"], x["kind"]): x for x in tasks(client, h)}
    assert t[(c, "review")]["status"] == "open" and t[(c, "fix")]["assignee"] == w.id      # fix de-duplicated
    # publishing closes the open fix tasks with the revision id
    for item in (b, c):
        for fn in ex["on_published"]:
            fn(CART, item, 41, lead)
    t = {(x["item_id"], x["kind"]): x for x in tasks(client, h)}
    assert t[(b, "fix")]["status"] == "done" and t[(b, "fix")]["result_ref"] == "41"
    assert t[(c, "fix")]["status"] == "done" and t[(c, "review")]["status"] == "open"
    # a new item published from a write placeholder closes the author's write task
    r = batch(client, h, kind="write", filter={"count": 2}, assignees=[w.id])
    assert [x["item_id"] for x in r.json()["tasks"]] == [f"new-{r.json()['id']}-1", f"new-{r.json()['id']}-2"]
    with db(client).tx() as conn:
        rid = conn.execute("INSERT INTO content_revisions(cartridge, item_id, is_new, item_json, state, author) "
                           "VALUES (?,?,1,'{}','published',?)", (CART, "cms-sat_math-abc", w.id)).lastrowid
    for fn in ex["on_published"]:
        fn(CART, "cms-sat_math-abc", rid, lead)
    done = [x for x in tasks(client, h) if x["kind"] == "write" and x["status"] == "done"]
    assert len(done) == 1 and done[0]["item_id"] == "cms-sat_math-abc" and done[0]["result_ref"] == str(rid)
    # callbacks never raise into the content branch
    alloc(client).on_published("nope", "x", None, None)
    alloc(client).on_verdict(CART, a, "pass", None)


# ---------------------------------------------------------------------------------------------- dashboards
WRITER_KEYS = {"my_drafts", "changes_requested", "my_tasks", "recently_published"}
REVIEWER_KEYS = {"in_review", "my_tasks", "verdicts_this_week", "open_reports"}
APPROVER_KEYS = {"awaiting_approval", "pulled", "open_reports_by_item", "coverage", "overdue_tasks", "team_throughput"}
BASE = {"role", "staff", "exams", "generated_at"}


def revision(client, author, state, cart=CART, item=None, **cols):
    item = item or ids(client, cart)[0]
    names = ["cartridge", "item_id", "item_json", "state", "author", *cols]
    with db(client).tx() as c:
        return c.execute(f"INSERT INTO content_revisions({', '.join(names)}) VALUES ({','.join('?' * len(names))})",
                         (cart, item, "{}", state, author, *cols.values())).lastrowid


def test_dashboards_by_role_and_scope(client):
    w, hw = make_staff(client, "writer", [CART])
    rv, hr = make_staff(client, "reviewer", [CART])
    ap, ha = make_staff(client, "approver", [CART])
    ad, hd = make_staff(client, "admin")
    revision(client, w.id, "draft")
    revision(client, w.id, "changes_requested")
    revision(client, w.id, "published", published_at="2026-11-01 00:00:00")
    mine_in_review = revision(client, rv.id, "in_review", submitted_at="2026-11-01 00:00:00")
    other_in_review = revision(client, w.id, "in_review", submitted_at="2026-11-02 00:00:00")
    lsat_in_review = revision(client, w.id, "in_review", cart="lsat")
    revision(client, w.id, "reviewed", reviewed_at="2026-11-03 00:00:00")
    verdict_row(client, ids(client)[0], "pass", reviewer=rv.id)
    verdict_row(client, ids(client)[1], "fail", reviewer=rv.id)
    _, hs = student(client)
    report(client, hs, ids(client)[2], note="looks off")

    d = client.get("/v1/cms/dashboard", headers=hw).json()
    assert set(d) == BASE | WRITER_KEYS and d["role"] == "writer" and d["exams"] == [CART]
    assert [x["state"] for x in d["my_drafts"]] == ["draft"]
    assert [x["state"] for x in d["changes_requested"]] == ["changes_requested"]
    assert [x["state"] for x in d["recently_published"]] == ["published"]

    d = client.get("/v1/cms/dashboard", headers=hr).json()
    assert set(d) == BASE | REVIEWER_KEYS
    assert [x["id"] for x in d["in_review"]] == [other_in_review]                      # not mine, not lsat
    assert d["verdicts_this_week"] == {"count": 2, "by_verdict": {"pass": 1, "needs_fix": 0, "fail": 1}}
    assert d["open_reports"]["items"] == 1 and d["open_reports"]["reports"] == 1
    assert "student" not in json.dumps(d)

    d = client.get("/v1/cms/dashboard", headers=ha).json()
    assert set(d) == BASE | APPROVER_KEYS
    assert [x["state"] for x in d["awaiting_approval"]] == ["reviewed"]
    assert [c["cartridge"] for c in d["coverage"]] == [CART]
    cov = d["coverage"][0]
    assert cov["total"] == len(ids(client)) and sum(cov["by_author_kind"].values()) == cov["total"]
    assert cov["by_source"] == {"file": cov["total"], "cms": 0}
    assert cov["verified"]["count"] == 1 and cov["verified"]["reviewed_on_current"] == 2
    assert cov["verified"]["pass_rate"] == 0.5 and len(cov["verified"]["pass_rate_interval"]) == 2
    assert cov["open_reports"] == {"items": 1, "reports": 1} and cov["pulled"] == 0
    assert cov["open_revisions"] == 5 and cov["failing_validation"] in (None, 0)   # 0 once content registers its cached count    # draft, cr, 2x in_review, reviewed
    assert d["open_reports_by_item"][0]["item_id"] == ids(client)[2]
    assert set(d["team_throughput"]) == {"last_7", "last_30"}

    d = client.get("/v1/cms/dashboard", headers=hd).json()
    assert set(d) == BASE | WRITER_KEYS | REVIEWER_KEYS | APPROVER_KEYS | {"staff_counts", "recent_audit"}
    assert len(d["coverage"]) == len(client.app.state.cartridges)
    assert {x["id"] for x in d["in_review"]} == {mine_in_review, other_in_review, lsat_in_review}
    assert {k: v for k, v in d["staff_counts"].items() if v} == {"writer": 1, "reviewer": 1, "approver": 1, "admin": 1}
    assert isinstance(d["recent_audit"], list)
    assert client.get("/v1/cms/dashboard").status_code == 401


def test_coverage_tracks_current_hash_overlay_and_validation_hook(client):
    _, ha = make_staff(client, "approver", [CART])
    iid = ids(client)[0]
    verdict_row(client, iid, "pass")
    cov = lambda: client.get("/v1/cms/dashboard", headers=ha).json()["coverage"][0]  # noqa: E731
    assert cov()["verified"]["count"] == 1
    # the CMS overlay replaces the item: a new Question object, a new hash, the old verdict no longer counts
    import dataclasses
    cart = client.app.state.cartridges[CART]
    old = cart.questions[iid]
    cart.questions[iid] = dataclasses.replace(old, question=old.question + " (edited)")
    with db(client).tx() as c:
        c.execute("INSERT INTO content_published(cartridge, item_id, revision_id, item_json, content_hash) "
                  "VALUES (?,?,?,?,?)", (CART, iid, 1, "{}", content_hash(cart.questions[iid])))
    try:
        got = cov()
        assert got["verified"]["count"] == 0 and got["by_source"]["cms"] == 1
        client.app.state.cms.extras["validation_failures"] = lambda c: 3 if c == CART else 0
        assert cov()["failing_validation"] == 3
    finally:
        cart.questions[iid] = old


def test_team_and_audit_scoping(client):
    ap, ha = make_staff(client, "approver", [CART])
    ad, hd = make_staff(client, "admin")
    w, _ = make_staff(client, "writer", [CART])
    wl, _ = make_staff(client, "writer", ["lsat"])
    rs, _ = make_staff(client, "reviewer", ["*"])
    _, hr = make_staff(client, "reviewer", [CART])
    revision(client, w.id, "draft")
    revision(client, w.id, "draft", cart="lsat")
    t = client.get("/v1/cms/team", headers=ha).json()
    seen = {s["id"] for s in t["staff"]}
    assert {ap.id, ad.id, w.id, rs.id} <= seen and wl.id not in seen
    me = next(s for s in t["staff"] if s["id"] == w.id)
    assert me["last_7"]["authored"] == 1 and me["last_30"]["authored"] == 1               # the lsat draft is out of scope
    assert set(me["last_7"]) == {"authored", "reviewed", "approved", "verdicts", "tasks_done"}
    t = client.get("/v1/cms/team", headers=hd).json()
    assert wl.id in {s["id"] for s in t["staff"]}
    assert next(s for s in t["staff"] if s["id"] == w.id)["last_7"]["authored"] == 2
    p = client.get("/v1/cms/team", headers=hd, params={"per_page": 2, "page": 2}).json()
    assert len(p["staff"]) == 2 and p["total"] == t["total"]
    assert client.get("/v1/cms/team", headers=hr).status_code == 403

    auth = client.app.state.cms.auth
    auth.audit(ad.id, "x.sat", CART, "i1")
    auth.audit(ad.id, "x.lsat", "lsat", "i2")
    a = client.get("/v1/cms/audit", headers=ha).json()
    assert {r["cartridge"] for r in a["rows"]} == {CART} and a["rows"][0]["action"] == "x.sat"
    a = client.get("/v1/cms/audit", headers=hd).json()
    assert {"x.sat", "x.lsat", "staff.create"} <= {r["action"] for r in a["rows"]}
    assert client.get("/v1/cms/audit", headers=ha, params={"cartridge": "lsat"}).status_code == 404
    a = client.get("/v1/cms/audit", headers=hd, params={"cartridge": "lsat", "staff": ad.id}).json()
    assert [r["action"] for r in a["rows"]] == ["x.lsat"] and a["total"] == 1
    p = client.get("/v1/cms/audit", headers=hd, params={"per_page": 1}).json()
    assert len(p["rows"]) == 1 and p["total"] > 1
    assert client.get("/v1/cms/audit", headers=hd, params={"per_page": 0}).status_code == 422
    assert client.get("/v1/cms/audit", headers=hr).status_code == 403


def test_every_allocation_route_gates_before_reading_the_body(client):
    _, hw = make_staff(client, "writer", [CART])
    routes = [("GET", "/v1/cms/serving"), ("POST", "/v1/cms/serving/pull"), ("POST", "/v1/cms/serving/restore"),
              ("GET", "/v1/cms/reports"), ("POST", "/v1/cms/reports/resolve"), ("POST", "/v1/cms/batches"),
              ("POST", "/v1/cms/batches/presets/human-review-sample"), ("GET", "/v1/cms/batches"),
              ("GET", "/v1/cms/batches/1"), ("GET", "/v1/cms/work"), ("POST", "/v1/cms/work/1/claim"),
              ("POST", "/v1/cms/work/1/release"), ("POST", "/v1/cms/work/1/skip"),
              ("POST", "/v1/cms/work/1/reassign"), ("GET", "/v1/cms/dashboard"), ("GET", "/v1/cms/team"),
              ("GET", "/v1/cms/audit")]
    for method, path in routes:
        assert client.request(method, path, json={}).status_code == 401, path
        assert client.request(method, path, content=b"not json").status_code == 401, path
        assert client.request(method, path, headers=hw, json={}).status_code in (200, 403, 404, 422), path
    _, ha = make_staff(client, "approver", [CART])
    assert client.post("/v1/cms/serving/pull", headers=ha, content=b"[1]").status_code == 422
    assert client.post("/v1/cms/serving/pull", headers=ha, json={}).status_code == 404       # no cartridge


def test_dashboard_is_fast_on_the_full_bank(client):
    _, hd = make_staff(client, "admin")
    n = sum(len(c.questions) for c in client.app.state.cartridges.values())
    assert n > 6000      # served items (the gate holds back the rest)
    t0 = time.perf_counter()
    assert client.get("/v1/cms/dashboard", headers=hd).status_code == 200                # cold: hashes every item
    cold = time.perf_counter() - t0
    t0 = time.perf_counter()
    d = client.get("/v1/cms/dashboard", headers=hd).json()
    warm = time.perf_counter() - t0
    assert sum(c["total"] for c in d["coverage"]) == n
    assert cold < 3.0 and warm < 1.0, (cold, warm)
