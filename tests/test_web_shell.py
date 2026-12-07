"""The web product's server side: the landing page at /, the single-page app shell at /app and the sign-in
pages, the /static allowlist, the links in emails, and instant sign-up with a background confirmation link."""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from prepzy_check import verification
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

PW = "Correct-horse-42"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 40)
    monkeypatch.delenv("PREPZY_SIGNUP_MODE", raising=False)
    app = create_app(store=ProfileStore(tmp_path / "p", b"profile-secret-web-shell"), serve_web=True,
                     db=Store(str(tmp_path / "t.db")))
    return TestClient(app, raise_server_exceptions=False)


def test_landing_page_is_served_at_the_root_with_the_question(client):
    r = client.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "Struggling with" in r.text and "maths?" in r.text
    assert 'href="/signup"' in r.text and 'href="/signin"' in r.text
    csp = r.headers["content-security-policy"]
    assert "script-src 'self'" in csp and "'unsafe-inline'" not in csp.split("script-src")[1].split(";")[0]
    assert client.head("/").status_code == 200


@pytest.mark.parametrize("path", ["/app", "/app/practice", "/app/solve/sat_math/x", "/signin", "/signup",
                                  "/forgot", "/reset", "/verify", "/guardian"])
def test_every_app_route_gets_the_same_shell_with_a_strict_policy(client, path):
    r = client.get(path)
    assert r.status_code == 200
    assert '<script type="module" src="/static/js/app/main.js">' in r.text
    assert r.headers["cache-control"].startswith("no-cache") or "no-store" in r.headers["cache-control"]
    assert "noindex" in r.headers["x-robots-tag"]
    csp = r.headers["content-security-policy"]
    for must in ("default-src 'self'", "object-src 'none'", "base-uri 'none'", "frame-ancestors 'none'"):
        assert must in csp
    script_src = [d for d in csp.split("; ") if d.startswith("script-src ")][0]
    assert "'unsafe-inline'" not in script_src and "'unsafe-eval'" not in csp


def test_static_files_are_an_allowlist(client):
    ok = client.get("/static/js/app/main.js")
    assert ok.status_code == 200 and ok.headers["content-type"].startswith("text/javascript")
    assert client.get("/static/css/app.css").headers["content-type"].startswith("text/css")
    for bad in ("../app.html", "..%2Fapp.html", "js/app/../../../app.html", "nope.js", "js/app/main.js.map",
                "/etc/passwd"):
        r = client.get("/static/" + bad)
        assert r.status_code == 404, bad
        assert "<html" not in r.text.lower()


def test_old_site_check_path_moves_to_practice(client):
    r = client.get("/check", follow_redirects=False)
    assert r.status_code in (301, 302, 307, 308) and r.headers["location"] == "/app/practice"


def test_signup_is_instant_by_default_and_emails_a_confirmation_link(client):
    assert verification.mode({}) == "instant"
    assert verification.mode({"PREPZY_ENV": "production"}) == "instant"
    assert verification.mode({"PREPZY_SIGNUP_MODE": "verify"}) == "verify"
    r = client.post("/v1/auth/signup", json={"name": "Asha Rao", "email": "asha@example.test", "password": PW,
                                             "accept_terms": True})
    assert r.status_code == 200 and r.json()["token"]
    mail = client.app.state.mailer.last(to="asha@example.test", kind="verify_email")
    token = re.search(r"/verify#(\S+)", mail["body"]).group(1)
    me = client.get("/v1/me", headers={"Authorization": "Bearer " + r.json()["token"]}).json()
    assert me["email_verified"] is False
    assert client.post("/v1/auth/verify-email", json={"token": token}).status_code == 200
    me = client.get("/v1/me", headers={"Authorization": "Bearer " + r.json()["token"]}).json()
    assert me["email_verified"] is True


def test_a_taken_email_gets_a_clear_answer(client):
    body = {"name": "Asha", "email": "dupe@example.test", "password": PW, "accept_terms": True}
    assert client.post("/v1/auth/signup", json=body).status_code == 200
    r = client.post("/v1/auth/signup", json=body)
    assert r.status_code == 422 and r.json()["code"] == "email_taken"


def test_reset_email_links_to_the_new_reset_page(client):
    client.post("/v1/auth/signup", json={"name": "Asha", "email": "r@example.test", "password": PW,
                                         "accept_terms": True})
    assert client.post("/v1/auth/forgot", json={"email": "r@example.test"}).status_code in (200, 202)
    mail = client.app.state.mailer.last(to="r@example.test")
    assert re.search(r"/reset#pr1\.[\w.\-]+", mail["body"]), mail["body"]
    assert "/#reset/" not in mail["body"]


@pytest.mark.parametrize("old,new", [("/home", "/"), ("/trust", "/#why"), ("/how-we-verify", "/#why"),
                                     ("/facts", "/#why"), ("/exams", "/#exams"), ("/exams/sat", "/#exams"),
                                     ("/guides", "/"), ("/guides/anything", "/"), ("/home/", "/")])
def test_old_marketing_pages_move_to_the_landing_page_for_good(client, old, new):
    r = client.get(old, follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == new


def test_sitemap_lists_only_the_landing_page_and_legal_pages(client):
    xml = client.get("/sitemap.xml").text
    locs = [re.sub(r"^https?://[^/]+", "", u) for u in re.findall(r"<loc>([^<]*)</loc>", xml)]
    assert "/" in locs and all(p == "/" or p.startswith("/legal/") for p in locs), locs
    assert client.get("/legal/terms").status_code == 200
    txt = client.get("/llms.txt").text
    assert "/exams/" not in txt and "/guides/" not in txt and "/signup" in txt
