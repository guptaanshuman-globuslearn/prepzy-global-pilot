"""The database-backed skill-profile store (skill_profile.DbProfileStore) and how the app picks a store."""

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app, _default_store
from prepzy_check.db import Store
from prepzy_check.skill_profile import AccessDenied, DbProfileStore, ProfileStore, SkillState

SECRET = b"profile-secret-for-db-store-tests"


@pytest.fixture(params=["file", "db"])
def store(request, tmp_path):
    return ProfileStore(tmp_path / "p", SECRET) if request.param == "file" else DbProfileStore(Store(":memory:"), SECRET)


def test_both_stores_behave_the_same(store):
    token = store.issue_token("stu-1")
    p = store.load("stu-1", token)
    assert p.skills == {} and p.misconceptions == {} and p.history == []          # a new student: empty profile
    p.skills["algebra.linear"] = SkillState(mastery=0.61, observations=4, last_verdict="correct")
    p.misconceptions["sign_error"] = 2
    p.history.append({"question_id": "q1", "verdict": "correct"})
    store.save("stu-1", token, p)
    again = store.load("stu-1", token)
    assert again.skills["algebra.linear"] == SkillState(0.61, 4, "correct")
    assert again.misconceptions == {"sign_error": 2} and again.history == [{"question_id": "q1", "verdict": "correct"}]
    store.save("stu-1", token, again)                                              # overwrite, not duplicate
    assert store.load("stu-1", token).misconceptions == {"sign_error": 2}


def test_tokens_and_keys_isolate_students(store):
    t1, t2 = store.issue_token("a"), store.issue_token("b")
    with pytest.raises(AccessDenied):
        store.load("a", t2)
    with pytest.raises(AccessDenied):
        store.load("a", "")
    pa = store.load("a", t1)
    with pytest.raises(AccessDenied):
        store.save("b", t2, pa)                                                    # a profile cannot be written as another
    assert pa.student_key != "a" and len(pa.student_key) == 64                      # an HMAC, not the student id


def test_erase_removes_the_profile(store):
    token = store.issue_token("gone")
    p = store.load("gone", token)
    p.misconceptions["x"] = 1
    store.save("gone", token, p)
    store.erase("gone", token)
    assert store.load("gone", token).misconceptions == {}
    store.erase("gone", token)                                                      # idempotent


def test_db_rows_hold_only_keys_never_student_ids():
    db = Store(":memory:")
    s = DbProfileStore(db, SECRET)
    tok = s.issue_token("stu-visible-id")
    s.save("stu-visible-id", tok, s.load("stu-visible-id", tok))
    rows = db.all("SELECT key, data FROM skill_profiles")
    assert len(rows) == 1 and "stu-visible-id" not in rows[0]["key"] + rows[0]["data"]


def test_auto_selection_prefers_the_database_on_postgres_and_files_on_sqlite(monkeypatch, tmp_path):
    monkeypatch.setenv("PROFILE_SECRET", "p" * 40)
    monkeypatch.setenv("PROFILE_DIR", str(tmp_path / "files"))
    monkeypatch.delenv("PREPZY_PROFILE_STORE", raising=False)
    sqlite_db = Store(":memory:")
    if sqlite_db.dialect == "sqlite":
        assert type(_default_store(sqlite_db)) is ProfileStore
    else:                                                                            # suite running on Postgres
        assert type(_default_store(sqlite_db)) is DbProfileStore
    monkeypatch.setenv("PREPZY_PROFILE_STORE", "db")
    assert type(_default_store(sqlite_db)) is DbProfileStore
    monkeypatch.setenv("PREPZY_PROFILE_STORE", "file")
    assert type(_default_store(sqlite_db)) is ProfileStore
    monkeypatch.setenv("PREPZY_PROFILE_STORE", "tape")
    with pytest.raises(RuntimeError):
        _default_store(sqlite_db)
    monkeypatch.delenv("PROFILE_SECRET")
    assert _default_store(sqlite_db) is None                                         # dev: random-secret fallback


def test_the_app_works_end_to_end_on_the_database_store(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 40)
    monkeypatch.setenv("PROFILE_SECRET", "p" * 40)
    monkeypatch.setenv("PREPZY_PROFILE_STORE", "db")
    db = Store(":memory:")
    app = create_app(serve_web=False, db=db)
    assert isinstance(app.state.profiles, DbProfileStore)
    c = TestClient(app)
    token = c.post("/v1/auth/signup", json={"email": "p@example.test", "password": "long-enough-pass-1",
                                            "birth_year": 1990}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    q = next(iter(app.state.cartridges["sat_math"].questions.values()))
    assert c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": q.id,
                                                "working": "x = 1\nAnswer: A"}).status_code == 200
    assert db.one("SELECT COUNT(*) n FROM skill_profiles")["n"] == 1
    assert c.get("/v1/profile", headers=h).status_code == 200
    r = c.post("/v1/me/erase", headers=h, json={"password": "long-enough-pass-1", "confirm": "ERASE MY DATA"})
    assert r.status_code == 200 and db.one("SELECT COUNT(*) n FROM skill_profiles")["n"] == 0
