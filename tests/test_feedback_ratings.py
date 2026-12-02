"""In-app ratings and student reviews (1 Dec owner request; ratings.py, cms_ratings_routes.py, migration 0037)."""
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from cms_helpers import make_staff
from prepzy_check import erasure, retention
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.ratings import CALLS_PER_HOUR, mean_interval
from prepzy_check.skill_profile import ProfileStore

_n = [0]
CONFIRM = "ERASE MY DATA"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 32)
    return TestClient(create_app(store=ProfileStore(tmp_path / "p", b"0123456789abcdef-secret"), serve_web=False,
                                 db=Store(":memory:")))


def student(client, birth_year=1990, name="Asha Rao"):
    _n[0] += 1
    body = {"email": f"fr{_n[0]}@example.test", "password": "CorrectHorse9!", "name": name}
    if birth_year is not None:
        body["birth_year"] = birth_year
        if birth_year > datetime.now().year - 19:
            body["guardian_email"] = f"g{_n[0]}@example.test"
    r = client.post("/v1/auth/signup", json=body)
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}, r.json()["student_id"]


RATE = {"screen": "fix_success", "exam": "sat_math", "input_mode": "typed", "rating": 4, "comment": "Clear steps."}


def test_rating_is_stored_once_a_day_and_a_skip_counts_as_asked(client):
    h, sid = student(client)
    assert client.get("/v1/feedback/rating", headers=h).json()["ask_today"] is True
    r = client.post("/v1/feedback/rating", headers=h, json=RATE)
    assert r.status_code == 200 and r.json()["saved"]
    row = client.app.state.student_db.one("SELECT * FROM feedback_ratings WHERE student=?", (sid,))
    assert (row["rating"], row["comment"], row["screen"], row["exam"], row["input_mode"]) == \
        (4, "Clear steps.", "fix_success", "sat_math", "typed")
    assert client.get("/v1/feedback/rating", headers=h).json()["ask_today"] is False
    assert client.post("/v1/feedback/rating", headers=h, json=RATE).status_code == 409      # once per day
    h2, sid2 = student(client)
    assert client.post("/v1/feedback/rating", headers=h2, json={"screen": "session_end", "skipped": True}).json()["skipped"]
    assert client.get("/v1/feedback/rating", headers=h2).json()["ask_today"] is False
    assert client.app.state.student_db.one("SELECT rating FROM feedback_ratings WHERE student=?", (sid2,))["rating"] is None
    # yesterday's answer does not block today
    with client.app.state.student_db.tx() as c:
        c.execute("UPDATE feedback_ratings SET day='2000-01-01' WHERE student=?", (sid2,))
    assert client.get("/v1/feedback/rating", headers=h2).json()["ask_today"] is True


def test_rating_input_is_validated_and_needs_sign_in(client):
    assert client.post("/v1/feedback/rating", json=RATE).status_code == 401
    assert client.put("/v1/feedback/publish-consent", json={"publish_consent": True}).status_code == 401
    h, _ = student(client)
    for bad in ({**RATE, "rating": 0}, {**RATE, "rating": 6}, {**RATE, "rating": "5"}, {**RATE, "rating": True},
                {**RATE, "screen": "mock_section"}, {**RATE, "comment": "x" * 501}):
        assert client.post("/v1/feedback/rating", headers=h, json=bad).status_code == 422, bad
    assert client.post("/v1/feedback/rating", headers=h, json={**RATE, "comment": "x" * 500}).status_code == 200


def test_rating_calls_are_rate_limited_per_student(client):
    h, _ = student(client)
    for _ in range(CALLS_PER_HOUR):
        assert client.put("/v1/feedback/publish-consent", headers=h, json={"publish_consent": False}).status_code == 200
    assert client.put("/v1/feedback/publish-consent", headers=h, json={"publish_consent": False}).status_code == 429
    assert client.post("/v1/feedback/rating", headers=h, json=RATE).status_code == 429
    h2, _ = student(client)                                                    # another student is not affected
    assert client.post("/v1/feedback/rating", headers=h2, json=RATE).status_code == 200


@pytest.mark.parametrize("birth_year", [None, datetime.now().year - 15, datetime.now().year - 18])
def test_consent_to_quote_is_refused_for_possible_minors_and_unknown_ages(client, birth_year):
    h, sid = student(client, birth_year=birth_year)
    st = client.get("/v1/feedback/rating", headers=h).json()
    assert st["can_offer_publish"] is False and st["publish_consent"] is False
    r = client.put("/v1/feedback/publish-consent", headers=h, json={"publish_consent": True})
    assert r.status_code == 403
    assert client.post("/v1/feedback/rating", headers=h, json={**RATE, "publish_ok": True}).status_code == 403
    assert client.get("/v1/feedback/publish-consent", headers=h).json()["publish_consent"] is False
    assert client.app.state.student_db.one("SELECT 1 FROM feedback_publish_consent WHERE student=? AND consent=1",
                                           (sid,)) is None


def test_adult_consent_is_off_by_default_and_can_be_withdrawn(client):
    h, sid = student(client)
    assert client.get("/v1/feedback/publish-consent", headers=h).json()["publish_consent"] is False
    assert client.post("/v1/feedback/rating", headers=h, json={**RATE, "publish_ok": True}).json()["publish_consent"]
    _, owner = make_staff(client, "owner", ["sat_math"])
    rows = client.get("/v1/cms/ratings/publishable", headers=owner).json()["comments"]
    assert rows[0]["first_name"] == "Asha" and "email" not in rows[0] and "Rao" not in str(rows[0])
    assert client.put(f"/v1/cms/ratings/{rows[0]['id']}/approval", headers=owner, json={"approved": True}).status_code == 200
    assert client.put("/v1/feedback/publish-consent", headers=h, json={"publish_consent": False}).json()["publish_consent"] is False
    assert client.app.state.student_db.one("SELECT site_approved FROM feedback_ratings WHERE student=?",
                                           (sid,))["site_approved"] == 0              # withdrawal clears approvals
    assert client.get("/v1/cms/ratings/publishable", headers=owner).json()["comments"] == []
    assert client.put(f"/v1/cms/ratings/{rows[0]['id']}/approval", headers=owner,
                      json={"approved": True}).status_code == 409                       # no consent: cannot approve


def test_erasure_export_and_retention_cover_ratings(client):
    h, sid = student(client)
    client.post("/v1/feedback/rating", headers=h, json={**RATE, "publish_ok": True})
    exp = client.get("/v1/me/export", headers=h).json()
    tables = exp.get("tables", exp)
    assert "feedback_ratings" in str(tables) and "Clear steps." in str(tables) and "feedback_publish_consent" in str(tables)
    db = client.app.state.student_db
    with db.tx() as c:
        c.execute("UPDATE feedback_ratings SET created='2000-01-01 00:00:00' WHERE student=?", (sid,))
    assert retention.purge_expired(db)["feedback_ratings"] == 1
    assert "feedback_ratings" in retention.POLICY and erasure.COVERAGE["feedback_ratings"] == erasure.DELETE
    with db.tx() as c:
        c.execute("INSERT INTO feedback_ratings(id, student, day, rating, screen) VALUES ('fr_e', ?, '2026-11-30', 3, "
                  "'session_end')", (sid,))
    assert client.post("/v1/me/erase", headers=h, json={"password": "CorrectHorse9!",
                                                         "confirm": CONFIRM}).status_code == 200
    assert db.one("SELECT COUNT(*) n FROM feedback_ratings WHERE student=?", (sid,))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM feedback_publish_consent WHERE student=?", (sid,))["n"] == 0


def test_mean_interval():
    m, lo, hi = mean_interval([5, 5, 5, 5, 5])
    assert (m, lo, hi) == (5, 5, 5)
    m, lo, hi = mean_interval([1, 5, 3, 4, 2])
    assert m == 3 and 1 <= lo < 3 < hi <= 5


def test_cms_permissions_audit_and_small_groups(client):
    adults = [student(client) for _ in range(5)]
    minor_h, _ = student(client, birth_year=datetime.now().year - 15)
    for i, (h, _) in enumerate(adults):
        assert client.post("/v1/feedback/rating", headers=h,
                           json={**RATE, "rating": 3 + i % 3, "comment": f"note {i}"}).status_code == 200
    client.post("/v1/feedback/rating", headers=minor_h, json={**RATE, "rating": 1, "screen": "twin_success",
                                                               "comment": "minor's comment"})
    _, analyst = make_staff(client, "analyst", ["*"])
    _, support = make_staff(client, "support", ["*"])
    owner_staff, owner = make_staff(client, "owner", ["*"])
    _, writer = make_staff(client, "writer", ["sat_math"])
    # summary: analytics.read; adults only; a group of fewer than min_cell students is hidden
    s = client.get("/v1/cms/ratings/summary", headers=analyst).json()["groups"]
    fix = next(g for g in s if g["screen"] == "fix_success")
    assert fix["n"] == 5 and fix["students"] == 5 and fix["mean"] == 3.8 and len(fix["interval"]) == 2
    assert all(g["screen"] != "twin_success" for g in s)                  # the minor's rating is not counted
    with client.app.state.student_db.tx() as c:
        c.execute("UPDATE feedback_ratings SET screen='session_end' WHERE comment='note 0'")
    s = client.get("/v1/cms/ratings/summary", headers=analyst).json()["groups"]
    assert next(g for g in s if g["screen"] == "session_end") == {"exam": "sat_math", "screen": "session_end",
                                                                   "suppressed": True, "students": "<5"}
    assert next(g for g in s if g["screen"] == "fix_success")["suppressed"] is True
    # comments: support.lookup; every view audited
    for hdr in (writer, analyst):
        assert client.get("/v1/cms/ratings/comments", headers=hdr).status_code == 403
    assert client.get("/v1/cms/ratings/summary", headers=writer).status_code == 403
    before = client.app.state.student_db.one("SELECT COUNT(*) n FROM cms_audit WHERE action='rating_comments_viewed'")["n"]
    got = client.get("/v1/cms/ratings/comments", headers=support).json()["comments"]
    assert len(got) == 6 and any(c["comment"] == "minor's comment" for c in got)
    after = client.app.state.student_db.one("SELECT COUNT(*) n FROM cms_audit WHERE action='rating_comments_viewed'")["n"]
    assert after == before + 1
    # publishable + approval: Owner only, audited
    for hdr in (support, analyst, writer):
        assert client.get("/v1/cms/ratings/publishable", headers=hdr).status_code == 403
    rid = client.app.state.student_db.one("SELECT id FROM feedback_ratings WHERE comment='note 1'")["id"]
    assert client.put(f"/v1/cms/ratings/{rid}/approval", headers=support, json={"approved": True}).status_code == 403
    assert client.put(f"/v1/cms/ratings/{rid}/approval", headers=owner, json={"approved": True}).status_code == 409
    h1 = adults[1][0]
    assert client.put("/v1/feedback/publish-consent", headers=h1, json={"publish_consent": True}).status_code == 200
    assert [c["comment"] for c in client.get("/v1/cms/ratings/publishable", headers=owner).json()["comments"]] == ["note 1"]
    assert client.put(f"/v1/cms/ratings/{rid}/approval", headers=owner, json={"approved": True}).json()["approved"]
    assert client.get("/v1/cms/ratings/publishable", headers=owner).json()["comments"][0]["approved"] is True
    assert client.put("/v1/cms/ratings/nope/approval", headers=owner, json={"approved": True}).status_code == 404
    audit = {r["action"] for r in client.app.state.student_db.all("SELECT action FROM cms_audit WHERE staff_id=?",
                                                                    (owner_staff.id,))}
    assert {"rating_publishable_viewed", "rating_site_approved"} <= audit
