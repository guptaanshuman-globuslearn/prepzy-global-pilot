"""Freeze brief M3: pilot metrics are staff-only aggregates; groups under 5 stay hidden unless the Owner turns on the
audited setting, and the override never leaks to other routes."""
from fastapi.testclient import TestClient

from cms_helpers import make_staff
from prepzy_check import analytics
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore


def test_small_groups_are_hidden_until_the_owner_turns_on_the_pilot_setting(tmp_path):
    client = TestClient(create_app(store=ProfileStore(tmp_path / "p", b"0123456789abcdef-secret"), serve_web=False,
                                   db=Store(":memory:")))
    r = client.post("/v1/auth/signup", json={"email": "m@example.test", "password": "CorrectHorse9!", "birth_year": 1990})
    h = {"Authorization": "Bearer " + r.json()["token"]}
    qid = sorted(client.app.state.cartridges["sat_math"].questions)[0]
    client.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": qid, "working": "x = 1"})
    _, owner = make_staff(client, "owner", ["sat_math"])
    hidden = client.get("/v1/cms/pilot/metrics", headers=owner).json()
    assert hidden["friction"] is None and hidden["outcomes_by_mode"] is None and not hidden["small_cells_shown"]
    from prepzy_check.cms_settings import CmsSettings
    db = client.app.state.student_db

    class _Owner:
        id, role = "t", "owner"

        @staticmethod
        def can(_p):
            return True
    CmsSettings(db).update({"pilot.small_cells": True}, _Owner())
    client.app.state.cms.extras.pop("cms_settings", None)
    shown = client.get("/v1/cms/pilot/metrics", headers=owner).json()
    assert shown["small_cells_shown"] and sum(shown["outcomes_by_mode"]["typed"].values()) == 1
    ab = shown["abstention_by_exam_and_mode"]                              # watch list: by exam AND input mode
    assert hidden["abstention_by_exam_and_mode"] is None
    assert [(r["exam"], r["input_mode"], r["checks"]) for r in ab] == [("sat_math", "typed", 1)]
    assert len(ab[0]["interval"]) == 2 and 0 <= ab[0]["interval"][0] <= ab[0]["interval"][1] <= 1
    assert analytics.min_cell() == analytics.MIN_CELL                       # the override never leaks
    _, writer = make_staff(client, "writer", ["sat_math"])
    assert client.get("/v1/cms/pilot/metrics", headers=writer).status_code == 403


def test_each_group_is_hidden_on_its_own_and_minors_are_never_counted(tmp_path, monkeypatch):
    """Code review, 1 Dec 2026: hiding was all-or-nothing for the page and minors were counted."""
    monkeypatch.setattr(analytics, "MIN_CELL", 2)
    client = TestClient(create_app(store=ProfileStore(tmp_path / "p", b"0123456789abcdef-secret"), serve_web=False,
                                   db=Store(":memory:")))

    def check(email, year, cart, guardian=None):
        body = {"email": email, "password": "CorrectHorse9!", "birth_year": year}
        if guardian:
            body["guardian_email"] = guardian
        tok = client.post("/v1/auth/signup", json=body).json()["token"]
        qid = sorted(client.app.state.cartridges[cart].questions)[0]
        client.post("/v1/check", headers={"Authorization": "Bearer " + tok},
                    json={"cartridge": cart, "question_id": qid, "working": "x = 1"})
    check("a1@example.test", 1990, "sat_math")
    check("a2@example.test", 1991, "sat_math")
    check("a3@example.test", 1992, "gre_quant")                              # alone in its group
    check("kid@example.test", 2010, "gre_quant", guardian="parent@example.test")   # a minor: never counted
    _, owner = make_staff(client, "owner", ["sat_math"])
    d = client.get("/v1/cms/pilot/metrics", headers=owner).json()
    assert d["students_with_checks"] == 3
    assert [r["exam"] for r in d["abstention_by_exam_and_mode"]] == ["sat_math"]
    assert sum(d["outcomes_by_mode"]["typed"].values()) == 3


def test_an_override_approval_by_staff_at_prepzy_ai_counts(tmp_path):
    client = TestClient(create_app(store=ProfileStore(tmp_path / "p", b"0123456789abcdef-secret"), serve_web=False,
                                   db=Store(":memory:")))
    make_staff(client, "admin")
    svc = client.app.state.cms.extras["content"]

    class Staff:
        id, email = "s1", "owner@prepzy.ai"
    svc._record_person_approval(Staff(), "sat_math", "sat-alg-001")
    assert "sat-alg-001" in svc.person_approvals("sat_math", None)
