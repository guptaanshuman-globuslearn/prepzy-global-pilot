"""Freeze brief Q2: content-gap feedback. Skills adult students fail repeatedly (small groups hidden) and thin served
coverage per skill and difficulty band are listed as "needed generation"; "Generate" only opens a draft request (a
write batch). No model call, nothing published, two-person approval untouched."""
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from prepzy_check import content_gaps
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore
from cms_helpers import make_staff

ROOT = Path(__file__).resolve().parents[1]
CART = "sat_math"
YEAR = datetime.now(timezone.utc).year


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    return TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"),
                                 serve_web=False, db=Store(":memory:")))


def _students(store, prefix, n, birth_year):
    ids = [f"{prefix}{i}" for i in range(n)]
    with store.tx() as c:
        for s in ids:
            c.execute("INSERT INTO accounts(id, email, pw_hash, birth_year) VALUES (?,?,?,?)",
                      (s, f"{s}@example.test", "x", birth_year))
    return ids


def _fail(store, students, skill, wrong=3, right=0):
    with store.tx() as c:
        for s in students:
            for k in range(wrong + right):
                c.execute("INSERT INTO attempts(student, cartridge, item_id, skill, correct) VALUES (?,?,?,?,?)",
                          (s, CART, f"item-{k}", skill, 1 if k >= wrong else 0))


def _skills(client):
    return sorted(client.app.state.cartridges[CART].skills)


def test_failing_skills_count_adults_only_and_hide_small_groups(client):
    store = client.app.state.cms.store
    a, b, c = _skills(client)[:3]
    _fail(store, _students(store, "adult", 6, YEAR - 30), a)              # 6 adults fail skill a repeatedly
    _fail(store, _students(store, "minor", 12, YEAR - 15), b)             # minors: never counted
    _fail(store, _students(store, "few", 4, YEAR - 30), c)                # 4 adults: below the smallest group
    _fail(store, _students(store, "unknown", 8, None), c)                 # unknown age: never counted
    got = {x["skill"]: x for x in content_gaps.failing_skills(store, CART)}
    assert set(got) == {a}
    assert got[a]["students"] == 6 and got[a]["repeat_failers"] == 6 and got[a]["wrong_rate"] == 1.0
    lo, hi = got[a]["wrong_rate_interval"]
    assert 0 < lo < hi <= 1


def test_a_skill_mostly_answered_right_is_not_listed(client):
    store = client.app.state.cms.store
    a = _skills(client)[0]
    _fail(store, _students(store, "ok", 6, YEAR - 30), a, wrong=2, right=8)   # repeated slips, but 20% wrong
    assert content_gaps.failing_skills(store, CART) == []


def test_thin_bands_count_served_questions_per_skill_and_difficulty():
    q = lambda skill, d: SimpleNamespace(skill=skill, difficulty=d)  # noqa: E731
    cart = SimpleNamespace(skills={"s1": {}, "s2": {}},
                           questions={**{f"a{i}": q("s1", "easy") for i in range(6)},
                                      **{f"b{i}": q("s1", "hard") for i in range(2)}})
    got = {(x["skill"], x["difficulty"]): x for x in content_gaps.thin_bands(cart)}
    assert ("s1", "easy") not in got
    assert got[("s1", "hard")]["served"] == 2 and got[("s1", "hard")]["needed"] == 3
    assert got[("s2", "easy")]["served"] == 0 and got[("s2", "hard")]["needed"] == content_gaps.THIN_PER_BAND


def test_gaps_route_lists_needed_generation_in_scope_only(client):
    store = client.app.state.cms.store
    a = _skills(client)[0]
    _fail(store, _students(store, "adult", 5, YEAR - 25), a)
    _, hd = make_staff(client, "writer")
    d = client.get(f"/v1/cms/coverage/gaps?cartridge={CART}", headers=hd).json()
    row = next(r for r in d["needed"] if r["skill"] == a)
    assert "students fail it repeatedly" in row["reasons"] and row["failing"]["students"] == 5
    assert d["min_group"] == 5 and d["can_request"] is False
    assert set(row["failing"]) == {"skill", "students", "repeat_failers", "answers", "wrong_rate",
                                   "wrong_rate_interval"}                 # aggregates only, no student ids
    assert client.get("/v1/cms/coverage/gaps?cartridge=gre_quant", headers=hd).status_code == 404   # out of scope
    assert client.get(f"/v1/cms/coverage/gaps?cartridge={CART}").status_code == 401


def test_generate_opens_a_write_batch_only(client, monkeypatch):
    import prepzy_check.ai_routing as ai_routing

    def no_model(*a, **k):
        raise AssertionError("no model call from the content-gap screen")
    monkeypatch.setattr(ai_routing, "generate", no_model)
    store = client.app.state.cms.store
    skill = _skills(client)[0]
    _, writer = make_staff(client, "writer")
    assert client.post("/v1/cms/coverage/gaps/request", json={"cartridge": CART, "skill": skill},
                       headers=writer).status_code == 403
    _, lead = make_staff(client, "content_lead", exams=("*",))
    assert client.post("/v1/cms/coverage/gaps/request", json={"cartridge": CART, "skill": "nope"},
                       headers=lead).status_code == 422
    assert client.post("/v1/cms/coverage/gaps/request", json={"cartridge": CART, "skill": skill, "count": 500},
                       headers=lead).status_code == 422
    r = client.post("/v1/cms/coverage/gaps/request",
                    json={"cartridge": CART, "skill": skill, "difficulty": "hard", "count": 3, "note": "thin band"},
                    headers=lead)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["kind"] == "write" and out["created_tasks"] == 3
    tasks = store.all("SELECT kind, status, item_id FROM review_assignments WHERE batch_id=?", (out["batch_id"],))
    assert len(tasks) == 3 and {t["kind"] for t in tasks} == {"write"} and {t["status"] for t in tasks} == {"open"}
    # nothing drafted by a model, nothing published, no generation job
    assert store.one("SELECT COUNT(*) AS n FROM content_revisions")["n"] == 0
    assert store.one("SELECT COUNT(*) AS n FROM content_published")["n"] == 0
    assert store.one("SELECT COUNT(*) AS n FROM ai_generation_jobs")["n"] == 0
    assert store.one("SELECT COUNT(*) AS n FROM cms_audit WHERE action='coverage.gap_request'")["n"] == 1


def test_cms_coverage_view_shows_needed_generation_with_a_draft_only_button():
    html = (ROOT / "web" / "cms.html").read_text(encoding="utf-8")
    assert '["coverage","Coverage per exam",(v)=>h("div",{},coverageTable(v),gapsPanel())]' in html
    i, j = html.index("function gapsPanel(){"), html.index("function autoReviewTable(rows){")
    block = html[i:j]
    assert "/v1/cms/coverage/gaps/request" in block and "/v1/cms/ai/generate" not in block
    assert "innerHTML" not in block
