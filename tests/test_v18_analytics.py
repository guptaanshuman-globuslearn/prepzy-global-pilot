"""v0.18 privacy-safe product analytics (analytics.py, analytics_routes.py) and the /admin screen."""

import json
import re
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from prepzy_check import analytics, erasure, retention
from prepzy_check.api import create_app
from prepzy_check.billing import PLANS
from prepzy_check.db import Store
from prepzy_check.intelligence import wilson
from prepzy_check.skill_profile import ProfileStore

SECRET = "x" * 32
ADULT = 1990
PW = "longpass1"


@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", SECRET)
    monkeypatch.delenv("PREPZY_ANALYTICS_SECRET", raising=False)
    monkeypatch.delenv("PREPZY_ADMIN_TOKEN", raising=False)
    db = Store(":memory:")
    app = create_app(store=ProfileStore(tmp_path / "p", b"profile-secret-for-analytics"), serve_web=True, db=db)
    return TestClient(app), db


def _signup(client, email, birth_year=ADULT, **kw):
    body = {"email": email, "password": PW, "country": "US", "exam": "sat_math", **kw}
    if birth_year is not None:
        body["birth_year"] = birth_year
    r = client.post("/v1/auth/signup", json=body)
    assert r.status_code == 200, r.text
    return r.json()["student_id"], {"Authorization": "Bearer " + r.json()["token"]}


def _answer_some(client, h, n=2):
    carts = client.app.state.cartridges
    s = client.post("/v1/practice/sessions", json={"cartridge": "sat_math", "length": 5}, headers=h).json()
    for _ in range(n):
        item = client.get(f"/v1/practice/sessions/{s['session_id']}/next", headers=h).json()["item"]
        q = carts["sat_math"].questions[item["id"]]
        wrong = next((t.answer for t in q.traps if t.misconception), None) or "zzz"
        client.post(f"/v1/practice/sessions/{s['session_id']}/answer", headers=h,
                    json={"item_id": item["id"], "response": str(wrong), "seconds": 5})


def _events(db, subject=None):
    if subject is None:
        return db.all("SELECT * FROM analytics_events ORDER BY id")
    return db.all("SELECT * FROM analytics_events WHERE subject=? ORDER BY id", (subject,))


def _key(sid):
    return analytics.subject_key(SECRET.encode(), sid)


# ------------------------------------------------------------------ allow-list
def test_allow_list_rejects_unknown_events_properties_values_and_server_events():
    with pytest.raises(analytics.AnalyticsError):
        analytics.validate("page_view", {})
    with pytest.raises(analytics.AnalyticsError):
        analytics.validate("onboarding_step", {"step": 1, "url": "/home"})
    with pytest.raises(analytics.AnalyticsError):
        analytics.validate("onboarding_step", {"step": 99})
    with pytest.raises(analytics.AnalyticsError):
        analytics.validate("onboarding_step", {"step": "1"})          # strings are not ints
    with pytest.raises(analytics.AnalyticsError):
        analytics.validate("weekly_report_seen", {"has_items": "a free text note"})
    with pytest.raises(analytics.AnalyticsError):
        analytics.validate("purchase", {"plan": PLANS[next(iter(PLANS))].id}, client=True)
    assert analytics.validate("weekly_report_seen", {"has_items": True}, client=True) == {"has_items": 1}
    assert analytics.CLIENT_EVENTS == {"onboarding_step", "weekly_report_seen", "no_line_found"}
    for spec in analytics.EVENTS.values():                             # every value is a small enum or int
        for allowed in spec.props.values():
            assert len(allowed) <= 12 and all(isinstance(v, (str, int)) for v in allowed)


def test_events_endpoint_validates_and_needs_a_session(world):
    client, db = world
    _, h = _signup(client, "a@b.co")
    assert client.post("/v1/events", json={"event": "onboarding_step", "props": {"step": 1}}).status_code == 401
    for bad in ({"event": "page_view", "props": {}}, {"event": "purchase", "props": {"plan": "x"}},
                {"event": "onboarding_step", "props": {"step": 1, "ua": "Mozilla"}},
                {"event": "onboarding_step", "props": {"step": 0}}):
        assert client.post("/v1/events", json=bad, headers=h).status_code == 422, bad
    r = client.post("/v1/events", json={"event": "onboarding_step", "props": {"step": 2, "action": "view"}}, headers=h)
    assert r.status_code == 202 and r.json()["recorded"] is True
    # de-duplicated: the same step and action once per student
    r = client.post("/v1/events", json={"event": "onboarding_step", "props": {"step": 2, "action": "view"}}, headers=h)
    assert r.status_code == 202 and r.json()["recorded"] is False


def test_no_line_found_event_is_enum_only_and_logged_for_an_adult(world):
    """R7 step 4: the "I can't pin down the line" panel logs one enum event per action, never free text."""
    client, db = world
    _, h = _signup(client, "a@b.co")
    for bad in ({"action": "shown", "text": "x"}, {"action": "dismissed"}, {"action": "I could not find it"}):
        assert client.post("/v1/events", json={"event": "no_line_found", "props": bad}, headers=h).status_code == 422, bad
    for action in ("shown", "compare", "similar", "ask"):
        r = client.post("/v1/events", json={"event": "no_line_found", "props": {"action": action}}, headers=h)
        assert r.status_code == 202 and r.json()["recorded"] is True, action
    assert db.one("SELECT COUNT(*) n FROM analytics_events WHERE event='no_line_found'")["n"] == 4


def test_events_endpoint_is_rate_limited(world, monkeypatch):
    client, _ = world
    _, h = _signup(client, "a@b.co")
    monkeypatch.setattr(analytics, "CLIENT_EVENTS_PER_HOUR", 3)
    codes = [client.post("/v1/events", headers=h, json={"event": "onboarding_step",
                                                         "props": {"step": i, "action": "view"}}).status_code
             for i in range(1, 6)]
    assert codes == [202, 202, 202, 429, 429]


# ------------------------------------------------------------------ pseudonymous key, hooks
def test_events_are_keyed_by_a_pseudonym_and_carry_no_identifiers(world):
    client, db = world
    sid, h = _signup(client, "adult@b.co")
    _answer_some(client, h, 2)
    client.put("/v1/goals", json={"exam": "sat", "hours_per_week": 5}, headers=h)
    rows = _events(db)
    assert rows, "server-side hooks recorded nothing"
    assert {r["subject"] for r in rows} == {_key(sid)}
    assert _key(sid).startswith("a_") and sid not in _key(sid) and len(_key(sid)) == 34
    kinds = [r["event"] for r in rows]
    assert kinds[0] == "signup" and kinds.count("answer_checked") == 2 and "plan_set" in kinds
    assert "misconception_shown" in kinds
    cols = {r["name"] for r in db.all("PRAGMA table_info(analytics_events)")}
    assert cols == {"id", "subject", "event", "props", "at"}          # no ip, user agent, url or free text
    blob = json.dumps([dict(r) for r in rows])
    assert sid not in blob and "adult@b.co" not in blob and "sat-" not in blob   # no ids, emails, question ids
    assert analytics.subject_key(b"another-secret-value!", sid) != _key(sid)


def test_separate_analytics_secret_is_used_when_set(monkeypatch):
    monkeypatch.setenv("PREPZY_ANALYTICS_SECRET", "y" * 20)
    assert analytics.analytics_secret(b"auth") == b"y" * 20
    monkeypatch.setenv("PREPZY_ANALYTICS_SECRET", "short")
    assert analytics.analytics_secret(b"auth") == b"auth"


def test_purchase_and_checkout_hooks(world):
    client, db = world
    sid, h = _signup(client, "buyer@b.co")
    plan = next(iter(PLANS.values()))
    client.app.state.billing.on_paid(sid, plan.name, "2099-01-01T00:00:00+00:00")     # what fulfil calls
    row = [r for r in _events(db, _key(sid)) if r["event"] == "purchase"]
    assert len(row) == 1 and json.loads(row[0]["props"]) == {"plan": plan.id}
    assert db.one("SELECT COUNT(*) n FROM notifications WHERE student=? AND kind='payment'", (sid,))["n"] == 1


# ------------------------------------------------------------------ consent rule
def test_minors_and_unknown_ages_record_nothing(world):
    client, db = world
    minor, hm = _signup(client, "kid@b.co", birth_year=datetime.now().year - 15, guardian_email="g@parent.example")
    unknown, hu = _signup(client, "who@b.co", birth_year=None)
    for h in (hm, hu):
        _answer_some(client, h, 2)
        r = client.post("/v1/events", headers=h, json={"event": "weekly_report_seen", "props": {"has_items": 0}})
        assert r.status_code == 202 and r.json()["recorded"] is False
    assert _events(db) == []
    # a guardian's consent covers AI features, not analytics: still nothing
    with db.tx() as c:
        c.execute("UPDATE accounts SET guardian_consent_at='2026-11-01 00:00:00' WHERE id=?", (minor,))
    _answer_some(client, hm, 1)
    assert _events(db) == []
    # an adult birth year given later enrols the student, dated to account creation
    assert client.post("/v1/me/age", json={"birth_year": ADULT}, headers=hu).status_code == 200
    rows = _events(db, _key(unknown))
    created = db.one("SELECT created FROM accounts WHERE id=?", (unknown,))["created"]
    assert [r["event"] for r in rows] == ["signup"] and rows[0]["at"] == created
    assert json.loads(rows[0]["props"]) == {"method": "late"}


# ------------------------------------------------------------------ data rights
def test_export_includes_and_erasure_deletes_the_pseudonymous_events(world):
    client, db = world
    sid, h = _signup(client, "a@b.co")
    other, h2 = _signup(client, "o@b.co")
    _answer_some(client, h, 1)
    _answer_some(client, h2, 1)
    exp = json.loads(client.get("/v1/me/export", headers=h).content)
    mine = exp["tables"]["analytics_events"]
    assert mine and {r["subject"] for r in mine} == {_key(sid)} and isinstance(mine[0]["props"], dict)
    r = client.post("/v1/me/erase", json={"password": PW, "confirm": "ERASE MY DATA"}, headers=h)
    assert r.status_code == 200 and r.json()["rows_deleted"]["analytics_events"] >= 2
    assert _events(db, _key(sid)) == []
    assert _events(db, _key(other))                                   # someone else's events stay


def test_retention_deletes_events_after_13_months(world):
    _, db = world
    now = datetime.now(timezone.utc)
    with db.tx() as c:
        for days in (retention.ANALYTICS_EVENT_DAYS + 1, retention.ANALYTICS_EVENT_DAYS - 1):
            c.execute("INSERT INTO analytics_events(subject, event, props, at) VALUES ('a_x','signup','{}',?)",
                      ((now - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S"),))
    assert retention.purge_expired(db, now)["analytics_events"] == 1
    assert len(_events(db)) == 1
    assert 390 <= retention.ANALYTICS_EVENT_DAYS <= 400 and "analytics_events" in retention.POLICY


# ------------------------------------------------------------------ metrics math
def _put(db, subject, event, at, props=None):
    with db.tx() as c:
        c.execute("INSERT INTO analytics_events(subject, event, props, at) VALUES (?,?,?,?)",
                  (subject, event, json.dumps(props or {}), at.strftime("%Y-%m-%d %H:%M:%S")))


NOW = datetime(2026, 11, 11, 12, 0, tzinfo=timezone.utc)              # a Wednesday


def test_metrics_math_with_intervals_and_small_cell_suppression():
    db = Store(":memory:")
    signup = NOW - timedelta(days=40)                                 # Monday-ish cohort, every period complete
    for i in range(10):
        s = f"a_{i:02d}"
        _put(db, s, "signup", signup + timedelta(minutes=i))
        if i < 6:                                                     # 6 of 10 check within 24 h
            _put(db, s, "answer_checked", signup + timedelta(hours=2), {"source": "practice", "correct": 1})
            _put(db, s, "misconception_shown", signup + timedelta(minutes=30 + i), {"source": "practice"})
        elif i < 8:                                                   # 2 more within 7 days
            _put(db, s, "answer_checked", signup + timedelta(days=3), {"source": "practice", "correct": 0})
        if i < 4:                                                     # 4 active on days 7-13 (week 1)
            _put(db, s, "answer_checked", signup + timedelta(days=8), {"source": "fix", "correct": 1})
        if i < 3:
            _put(db, s, "purchase", signup + timedelta(days=5), {"plan": "x"})
    m = analytics.compute_metrics(db, None, weeks=12, now=NOW)
    a24, a7 = m["activation"]["within_24h"], m["activation"]["within_7d"]
    assert (a24["k"], a24["n"], a7["k"], a7["n"]) == (6, 10, 8, 10)
    lo, hi = wilson(6, 10)
    assert a24["interval"] == [round(lo, 4), round(hi, 4)] and a24["rate"] == 0.6
    (cohort,) = m["retention"]
    assert cohort["students"] == 10 and (cohort["week_1"]["k"], cohort["week_1"]["n"]) == (4, 10)
    assert cohort["week_4"]["k"] == 0
    assert m["conversion"]["signup_to_paid"]["k"] == 3
    assert m["conversion"]["checkout_to_paid"]["suppressed"] is True   # nobody started a checkout: n=0
    t = m["time_to_first_misconception"]
    assert t["minutes"]["n"] == 6 and t["minutes"]["median"] == 30.0   # 30+i-i minutes for each of six
    assert t["within_7_days"]["k"] == 6
    assert m["signups"] == 10 and m["funnel_students"]["purchase"] == "<5"
    # a week where only four students were active is suppressed
    weeks = {w["week"]: w for w in m["checks_per_active_student"]}
    wk = [w for w in weeks.values() if w["active_students"] == "<5"]
    assert wk and all(w["checks_per_active_student"]["suppressed"] for w in wk)
    assert "rate" not in json.dumps(wk)
    assert m["north_star"] is None and "activation" in m["definitions"]


def test_small_cohorts_are_suppressed_and_incomplete_periods_pending():
    db = Store(":memory:")
    for i in range(4):                                                # four students only
        _put(db, f"a_{i}", "signup", NOW - timedelta(days=30))
        _put(db, f"a_{i}", "answer_checked", NOW - timedelta(days=29), {"source": "practice", "correct": 1})
    for i in range(6):                                                # six recent sign-ups: week-4 not complete
        _put(db, f"b_{i}", "signup", NOW - timedelta(days=15))
    m = analytics.compute_metrics(db, None, weeks=8, now=NOW)
    rows = {r["cohort"]: r for r in m["retention"]}
    small = [r for r in rows.values() if r["students"] == "<5"]
    assert small and small[0]["week_1"] == {"suppressed": True, "n": "<5"}
    big = [r for r in rows.values() if r["students"] == 6][0]
    assert big["week_4"] == {"pending": True} and big["week_1"]["n"] == 6
    assert analytics.rate(3, 4) == {"suppressed": True, "n": "<5"}
    assert analytics.rate(0, 5)["interval"][0] == 0.0


def test_plan_adherence_counts_students_with_three_plan_days():
    db = Store(":memory:")
    monday = analytics._monday(NOW) - timedelta(weeks=1)              # last complete week
    for i in range(6):
        s = f"p_{i}"
        _put(db, s, "signup", monday - timedelta(days=20))
        _put(db, s, "plan_set", monday - timedelta(days=10), {"hours": "3_to_6"})
        for d in range(3 if i < 2 else 1):
            _put(db, s, "plan_day_done", monday + timedelta(days=d, hours=9))
    m = analytics.compute_metrics(db, None, weeks=2, now=NOW)
    last = m["plan_adherence"][-1]
    assert (last["k"], last["n"]) == (2, 6)


def test_plan_day_is_recorded_after_enough_answers_with_a_goal(world, monkeypatch):
    client, db = world
    sid, h = _signup(client, "plan@b.co")
    monkeypatch.setattr(analytics, "PLAN_DAY_ANSWERS", 2)
    _answer_some(client, h, 2)
    assert not [r for r in _events(db) if r["event"] == "plan_day_done"]          # no goal yet
    client.put("/v1/goals", json={"exam": "sat", "hours_per_week": 5}, headers=h)
    _answer_some(client, h, 2)
    assert len([r for r in _events(db) if r["event"] == "plan_day_done"]) == 1   # once per day


# ------------------------------------------------------------------ admin
def test_admin_metrics_uses_the_north_star_gate(world, monkeypatch):
    client, _ = world
    assert client.get("/v1/admin/metrics").status_code == 404
    monkeypatch.setenv("PREPZY_ADMIN_TOKEN", "t" * 24)
    assert client.get("/v1/admin/metrics").status_code == 401
    assert client.get("/v1/admin/metrics", headers={"X-Admin-Token": "wrong"}).status_code == 401
    r = client.get("/v1/admin/metrics", headers={"X-Admin-Token": "t" * 24})
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    d = r.json()
    assert "mastered" in d["north_star"] and d["min_cell"] == 5


def test_admin_page_is_served_no_index_no_cache_with_a_strict_csp(world):
    client, _ = world
    r = client.get("/admin")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "noindex" in r.headers["x-robots-tag"] and r.headers["cache-control"] == "no-store"
    csp = r.headers["content-security-policy"]
    assert "default-src 'none'" in csp and "connect-src 'self'" in csp and "frame-ancestors 'none'" in csp
    assert "unsafe-inline" not in csp.replace("style-src-attr 'none'", "") and "unsafe-eval" not in csp
    assert "https:" not in csp and "http:" not in csp                  # nothing third-party
    html = r.text
    assert '<meta name="robots" content="noindex' in html
    assert not re.search(r"""(src|href)=["']https?:""", html)           # no external scripts, styles or fonts
    assert not re.search(r"\son[a-z]+=", html) and 'style="' not in html  # CSP: no inline handlers or style attrs
    assert "sessionStorage" in html and "localStorage" not in html
    from prepzy_check.security import inline_hashes
    scripts, styles = inline_hashes(html)
    assert scripts and all(h in csp for h in scripts + styles)
