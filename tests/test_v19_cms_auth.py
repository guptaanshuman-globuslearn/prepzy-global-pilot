"""CMS staff hardening (docs/48 section 3): TOTP, staged sign-in, lockout, password rules, staff admin, CLI."""

import base64
import hashlib
import io
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prepzy_check import cms_admin, retention
from prepzy_check.api import create_app
from prepzy_check.cms_auth import (SecretBox, StaffAuthError, StaffConflict, StaffForbidden, b32_decode, hotp,
                                   totp)
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore
from cms_helpers import PASSWORD, make_staff

ROOT = Path(__file__).resolve().parent.parent
T0 = 1_800_000_000          # a fixed clock, aligned to a 30 s step


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    c = TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"),
                              serve_web=False, db=Store(":memory:")))
    clock = {"t": T0}
    c.app.state.cms.auth.clock = lambda: clock["t"]
    c.clock = clock
    return c


def auth_of(client):
    return client.app.state.cms.auth


def sign_in(client, email, password=PASSWORD):
    """(response, header-dict carrying the partial token read from Set-Cookie)."""
    r = client.post("/v1/cms/auth/sign-in", json={"email": email, "password": password})
    if r.status_code != 200:
        return r, {}
    return r, {"X-Staff-Token": r.cookies.get("prepzy_staff") or _cookie(r)}


def _cookie(r):
    return r.headers["set-cookie"].split("prepzy_staff=", 1)[1].split(";", 1)[0]


def code_at(secret_b32, t, offset=0):
    return totp(b32_decode(secret_b32), t + offset * 30)


def enrol(client, email, password=PASSWORD):
    """Full sign-in with first-time enrolment. Returns (full headers, secret)."""
    r, h = sign_in(client, email, password)
    assert r.status_code == 200 and r.json()["stage"] == "enroll", r.text
    secret = r.json()["secret"]
    r = client.post("/v1/cms/auth/totp", json={"code": code_at(secret, client.clock["t"])}, headers=h)
    assert r.status_code == 200, r.text
    return {"X-Staff-Token": _cookie(r)}, secret


def audit_text(client):
    return "\n".join(f"{r['staff_id']} {r['action']} {r['detail']}"
                     for r in auth_of(client).db.all("SELECT * FROM cms_audit ORDER BY id"))


# ---------------------------------------------------------------- TOTP primitives
def test_rfc6238_test_vectors():
    k1 = b"12345678901234567890"
    k256 = b"12345678901234567890123456789012"
    k512 = b"1234567890123456789012345678901234567890123456789012345678901234"
    vectors = {59: ("94287082", "46119246", "90693936"),
               1111111109: ("07081804", "68084774", "25091201"),
               1111111111: ("14050471", "67062674", "99943326"),
               1234567890: ("89005924", "91819424", "93441116"),
               2000000000: ("69279037", "90698825", "38618901"),
               20000000000: ("65353130", "77737706", "47863826")}
    for t, (s1, s256, s512) in vectors.items():
        assert totp(k1, t, digits=8) == s1
        assert totp(k256, t, digits=8, digest=hashlib.sha256) == s256
        assert totp(k512, t, digits=8, digest=hashlib.sha512) == s512
    assert hotp(k1, 0, digits=6) == "755224" and hotp(k1, 9, digits=6) == "520489"   # RFC 4226 appendix D


def test_secret_box_is_authenticated_and_bound_to_the_account():
    box = SecretBox(b"k" * 32)
    sealed = box.seal(b"0123456789abcdefghij", b"stf_1")
    assert sealed.startswith("v1.") and box.open(sealed, b"stf_1") == b"0123456789abcdefghij"
    assert box.seal(b"0123456789abcdefghij", b"stf_1") != sealed                 # random nonce
    with pytest.raises(StaffAuthError):
        box.open(sealed, b"stf_2")                                              # copied to another row
    raw = bytearray(base64.urlsafe_b64decode(sealed[3:] + "=" * (-len(sealed[3:]) % 4)))
    raw[20] ^= 1
    with pytest.raises(StaffAuthError):
        box.open("v1." + base64.urlsafe_b64encode(bytes(raw)).decode().rstrip("="), b"stf_1")
    with pytest.raises(StaffAuthError):
        SecretBox(b"other-key" * 4).open(sealed, b"stf_1")                      # rotated auth secret


# ---------------------------------------------------------------- staged sign-in
def test_enrolment_flow_end_to_end_through_the_routes(client):
    _, admin_h = make_staff(client, "admin", email="boss@globuslearn.test")
    r = client.post("/v1/cms/staff", headers=admin_h,
                    json={"email": "New.Writer@globuslearn.test", "name": "Nia", "role": "writer",
                          "exams": ["sat_math"]})
    assert r.status_code == 200, r.text
    temp = r.json()["temporary_password"]
    assert len(temp) >= 16 and r.json()["staff"]["must_change_password"] is True
    email = "new.writer@globuslearn.test"

    r, partial = sign_in(client, email, temp)
    body = r.json()
    assert body["stage"] == "enroll" and "token" not in body
    assert body["otpauth_uri"].startswith("otpauth://totp/Prepzy%20CMS:new.writer@globuslearn.test?secret=")
    assert f"secret={body['secret']}" in body["otpauth_uri"] and "period=30" in body["otpauth_uri"]
    cookie = r.headers["set-cookie"].lower()
    assert all(f in cookie for f in ("httponly", "secure", "samesite=strict", "path=/", "max-age=600"))

    # a partial session is not a staff session
    assert client.get("/v1/cms/me", headers=partial).status_code == 401
    assert client.get("/v1/cms/staff", headers=partial).status_code == 401

    bad = client.post("/v1/cms/auth/totp", json={"code": "000000"}, headers=partial)
    assert bad.status_code == 401
    t = client.clock["t"]
    r = client.post("/v1/cms/auth/totp", json={"code": code_at(body["secret"], t)}, headers=partial)
    assert r.status_code == 200, r.text
    assert r.json()["stage"] == "full" and r.json()["must_change_password"] is True
    assert r.json()["staff"]["email"] == email and "token" not in r.json()
    assert "max-age=43200" in r.headers["set-cookie"].lower()
    full = {"X-Staff-Token": _cookie(r)}
    # the partial token is spent
    assert client.post("/v1/cms/auth/totp", json={"code": code_at(body["secret"], t, 1)},
                       headers=partial).status_code == 401

    # must-change-password gate: /me, password and sign-out only
    me = client.get("/v1/cms/me", headers=full)
    assert me.status_code == 200 and me.json()["must_change_password"] is True
    r = client.get("/v1/cms/staff", headers=full)
    assert r.status_code == 403 and r.json()["detail"] == "change your password first"
    r = client.post("/v1/cms/auth/password", headers=full, json={"current": temp, "new": "a-brand-new-pass-77"})
    assert r.status_code == 200 and r.json() == {"ok": True, "must_change_password": False}
    assert client.get("/v1/cms/me", headers=full).json()["must_change_password"] is False
    assert client.get("/v1/cms/staff", headers=full).status_code == 403          # writer: no staff.manage

    # next sign-in asks for a code (no new secret); the code already used is refused, the next one works
    r, partial = sign_in(client, email, "a-brand-new-pass-77")
    assert r.json() == {"stage": "totp"}
    assert client.post("/v1/cms/auth/totp", json={"code": code_at(body["secret"], t)},
                       headers=partial).status_code == 401
    client.clock["t"] += 30
    r = client.post("/v1/cms/auth/totp", json={"code": code_at(body["secret"], client.clock["t"])},
                    headers=partial)
    assert r.status_code == 200 and r.json()["must_change_password"] is False


def test_totp_window_and_step_reuse(client):
    staff, _ = make_staff(client, "reviewer")
    _, secret = enrol(client, staff.email)                     # spends step T0
    t = client.clock["t"]
    for offset, ok in ((-1, False), (0, False), (2, False), (1, True), (1, False)):
        _, h = sign_in(client, staff.email)
        r = client.post("/v1/cms/auth/totp", json={"code": code_at(secret, t, offset)}, headers=h)
        assert (r.status_code == 200) is ok, (offset, r.status_code)
    # +/-1 step window around the clock: a code from the previous step is accepted once the clock moves
    client.clock["t"] = t + 90                                 # now step T0+3; T0+2 is inside the window
    _, h = sign_in(client, staff.email)
    assert client.post("/v1/cms/auth/totp", json={"code": code_at(secret, t, 2)}, headers=h).status_code == 200
    with auth_of(client).db.tx() as c:                         # five failures so far: start the count again
        c.execute("DELETE FROM staff_login_failures")
    _, h = sign_in(client, staff.email)
    assert client.post("/v1/cms/auth/totp", json={"code": "12345"}, headers=h).status_code == 401
    assert client.post("/v1/cms/auth/totp", json={"code": "abcdef"}, headers=h).status_code == 401


def test_partial_session_expires_after_ten_minutes(client):
    staff, _ = make_staff(client, "writer")
    r, h = sign_in(client, staff.email)
    client.clock["t"] += 601
    code = code_at(r.json()["secret"], client.clock["t"])
    assert client.post("/v1/cms/auth/totp", json={"code": code}, headers=h).status_code == 401


def test_totp_route_honours_the_cookie_and_its_csrf_header(client):
    staff, _ = make_staff(client, "writer")
    r = client.post("/v1/cms/auth/sign-in", json={"email": staff.email, "password": PASSWORD})
    client.cookies.set("prepzy_staff", _cookie(r))          # TestClient is http: Secure cookies are not resent
    code = code_at(r.json()["secret"], client.clock["t"])
    assert client.post("/v1/cms/auth/totp", json={"code": code}).status_code == 403
    r = client.post("/v1/cms/auth/totp", json={"code": code}, headers={"X-CMS": "1"})
    assert r.status_code == 200
    client.cookies.set("prepzy_staff", _cookie(r))
    assert client.get("/v1/cms/me").status_code == 200
    assert client.post("/v1/cms/auth/sign-out", headers={"X-CMS": "1"}).status_code == 200
    assert client.get("/v1/cms/me").status_code == 401


def test_secret_is_encrypted_at_rest(client):
    staff, _ = make_staff(client, "writer")
    r, _ = sign_in(client, staff.email)
    secret = r.json()["secret"]
    stored = auth_of(client).db.one("SELECT totp_secret FROM staff_users WHERE id=?", (staff.id,))["totp_secret"]
    raw = b32_decode(secret)
    assert stored.startswith("v1.") and secret not in stored and secret.lower() not in stored.lower()
    assert raw.hex() not in stored and base64.b64encode(raw).decode() not in stored
    assert auth_of(client).box().open(stored, staff.id.encode()) == raw


# ---------------------------------------------------------------- lockout
def test_password_lockout_per_email_returns_429_with_retry_after(client):
    staff, _ = make_staff(client, "writer")
    for _ in range(5):
        assert sign_in(client, staff.email, "wrong-password-xx")[0].status_code == 401
    r, _ = sign_in(client, staff.email)                         # even the right password
    assert r.status_code == 429 and 1 <= int(r.headers["Retry-After"]) <= 900
    client.clock["t"] += 901
    assert sign_in(client, staff.email)[0].status_code == 200
    rows = auth_of(client).db.all("SELECT key FROM staff_login_failures")
    assert rows and all(staff.email not in r["key"] and "testclient" not in r["key"] for r in rows)   # hashed


def test_lockout_per_ip_counts_unknown_emails(client):
    staff, _ = make_staff(client, "writer")
    for i in range(20):
        assert sign_in(client, f"nobody{i}@globuslearn.test")[0].status_code == 401
    assert sign_in(client, staff.email)[0].status_code == 429                # same client ip: one ip, many accounts


def test_one_address_cannot_lock_staff_out_of_their_account(client):
    """An attacker's 5 bad guesses lock that address out of the account; the staff member on another address
    still signs in."""
    staff, _ = make_staff(client, "writer")
    a = auth_of(client)
    attacker, victim = "203.0.113.9", "198.51.100.7"
    for _ in range(5):
        try:
            a.sign_in(staff.email, "wrong-password-xx", attacker)
        except Exception:
            pass
    from prepzy_check.cms_auth import StaffLocked
    with pytest.raises(StaffLocked):
        a.sign_in(staff.email, PASSWORD, attacker)
    assert a.sign_in(staff.email, PASSWORD, victim).stage in ("enroll", "totp")


def test_one_address_cannot_guess_across_many_accounts(client):
    a = auth_of(client)
    from prepzy_check.cms_auth import StaffAuthError, StaffLocked
    ip = "203.0.113.50"
    for i in range(20):
        with pytest.raises(StaffAuthError):
            a.sign_in(f"person{i}@globuslearn.test", "guess-guess-guess", ip)
    with pytest.raises(StaffLocked):
        a.sign_in("person99@globuslearn.test", "guess-guess-guess", ip)
    with pytest.raises(StaffAuthError):                               # another address is unaffected
        a.sign_in("person99@globuslearn.test", "guess-guess-guess", "203.0.113.51")


def test_failures_and_locks_are_audited_with_ip_and_email(client):
    staff, _ = make_staff(client, "writer")
    a = auth_of(client)
    from prepzy_check.cms_auth import StaffAuthError
    for _ in range(5):
        with pytest.raises(StaffAuthError):
            a.sign_in(staff.email, "wrong-password-xx", "203.0.113.9")
    rows = a.db.all("SELECT * FROM cms_audit WHERE action IN ('auth.failure','auth.locked') ORDER BY id")
    assert [r["action"] for r in rows].count("auth.failure") == 5 and rows[-1]["action"] == "auth.locked"
    assert all(r["staff_id"] == staff.id and staff.email in r["detail"] and "203.0.113.9" in r["detail"]
               and r["at"] for r in rows)


def test_totp_secret_is_shown_once_and_never_after_enrolment(client):
    staff, _ = make_staff(client, "admin", ("*",))
    full, secret = enrol(client, staff.email)
    # later sign-ins and every staff-facing view are free of the secret and the otpauth uri
    r, h = sign_in(client, staff.email)
    assert r.json() == {"stage": "totp"}
    seen = [r.text, str(r.headers)]
    r2 = client.post("/v1/cms/auth/totp", json={"code": code_at(secret, client.clock["t"], 1)}, headers=h)
    assert r2.status_code == 200
    full = {"X-Staff-Token": _cookie(r2)}
    seen += [r2.text, client.get("/v1/cms/me", headers=full).text,
             client.get("/v1/cms/staff", headers=full).text,
             client.get("/v1/cms/audit", headers=full).text]
    stored = auth_of(client).db.one("SELECT totp_secret FROM staff_users WHERE id=?", (staff.id,))["totp_secret"]
    for text in seen:
        assert secret not in text and "otpauth" not in text and "totp_secret" not in text and stored not in text
    assert "secret issued (shown once)" in audit_text(client)


def test_wrong_codes_lock_out_too(client):
    staff, _ = make_staff(client, "writer")
    r, h = sign_in(client, staff.email)
    secret = r.json()["secret"]
    for _ in range(5):
        assert client.post("/v1/cms/auth/totp", json={"code": "000000"}, headers=h).status_code == 401
    r = client.post("/v1/cms/auth/totp", json={"code": code_at(secret, client.clock["t"])}, headers=h)
    assert r.status_code == 429 and "Retry-After" in r.headers


# ---------------------------------------------------------------- password change
def test_password_rules_and_other_sessions_revoked(client):
    staff, h = make_staff(client, "approver", email="priya.k@globuslearn.test")
    other = {"X-Staff-Token": auth_of(client)._open_session(staff.id)}
    for new, why in (("short-pass", "12"), (PASSWORD, "different"), ("xx-PRIYA.K-2026-yy", "email")):
        r = client.post("/v1/cms/auth/password", headers=h, json={"current": PASSWORD, "new": new})
        assert r.status_code == 400 and why in r.json()["detail"], (new, r.text)
    r = client.post("/v1/cms/auth/password", headers=h, json={"current": "not-the-password", "new": "x" * 14})
    assert r.status_code == 400
    r = client.post("/v1/cms/auth/password", headers=h, json={"current": PASSWORD, "new": "long-and-fresh-42"})
    assert r.status_code == 200
    assert client.get("/v1/cms/me", headers=h).status_code == 200
    assert client.get("/v1/cms/me", headers=other).status_code == 401
    assert client.post("/v1/cms/auth/password", json={"current": "a", "new": "b"}).status_code == 401


# ---------------------------------------------------------------- staff administration
def test_staff_routes_need_staff_manage(client):
    _, wh = make_staff(client, "approver")
    assert client.get("/v1/cms/staff", headers=wh).status_code == 403
    assert client.post("/v1/cms/staff", headers=wh, json={"email": "a@b.co", "role": "writer",
                                                          "exams": ["sat_math"]}).status_code == 403
    assert client.get("/v1/cms/staff").status_code == 401


def test_staff_crud_and_guards(client):
    admin, ah = make_staff(client, "admin")
    r = client.post("/v1/cms/staff", headers=ah, json={"email": "rev@globuslearn.test", "name": "Ravi",
                                                       "role": "reviewer", "exams": ["sat_math"]})
    assert r.status_code == 200
    rev = r.json()["staff"]
    assert rev["role"] == "reviewer" and rev["exams"] == ["sat_math"] and rev["active"] is True
    assert rev["totp_enabled"] is False and "pw_hash" not in rev and "totp_secret" not in rev
    for bad in ({"email": "rev@globuslearn.test", "role": "writer", "exams": ["sat_math"]},   # duplicate
                {"email": "x@globuslearn.test", "role": "superuser", "exams": ["sat_math"]},
                {"email": "y@globuslearn.test", "role": "writer", "exams": ["nope"]},
                {"email": "not-an-email", "role": "writer", "exams": ["sat_math"]}):
        assert client.post("/v1/cms/staff", headers=ah, json=bad).status_code == 400, bad
    listed = client.get("/v1/cms/staff", headers=ah).json()["staff"]
    assert {s["email"] for s in listed} >= {admin.email, "rev@globuslearn.test"}

    # a role change revokes that person's sessions
    tok = {"X-Staff-Token": auth_of(client)._open_session(rev["id"])}
    with auth_of(client).db.tx() as c:
        c.execute("UPDATE staff_users SET must_change_password=0 WHERE id=?", (rev["id"],))
    assert client.get("/v1/cms/me", headers=tok).status_code == 200
    r = client.put(f"/v1/cms/staff/{rev['id']}", headers=ah, json={"role": "approver"})
    assert r.status_code == 200 and r.json()["staff"]["role"] == "approver"
    assert client.get("/v1/cms/me", headers=tok).status_code == 401
    # a name change does not
    tok = {"X-Staff-Token": auth_of(client)._open_session(rev["id"])}
    assert client.put(f"/v1/cms/staff/{rev['id']}", headers=ah, json={"name": "Ravi K"}).json()["staff"]["name"] \
        == "Ravi K"
    assert client.get("/v1/cms/me", headers=tok).status_code == 200
    # deactivation revokes and blocks sign-in
    assert client.put(f"/v1/cms/staff/{rev['id']}", headers=ah, json={"active": False}).status_code == 200
    assert client.get("/v1/cms/me", headers=tok).status_code == 401
    assert client.put(f"/v1/cms/staff/{rev['id']}", headers=ah, json={"exams": ["nope"]}).status_code == 400
    assert client.put("/v1/cms/staff/stf_missing", headers=ah, json={"name": "x"}).status_code == 404

    # nobody changes their own role or active flag (or resets themselves); a name is fine
    assert client.put(f"/v1/cms/staff/{admin.id}", headers=ah, json={"role": "writer",
                                                                     "exams": ["sat_math"]}).status_code == 403
    assert client.put(f"/v1/cms/staff/{admin.id}", headers=ah, json={"active": False}).status_code == 403
    assert client.post(f"/v1/cms/staff/{admin.id}/reset", headers=ah).status_code == 403
    assert client.put(f"/v1/cms/staff/{admin.id}", headers=ah, json={"name": "Boss"}).status_code == 200

    # a second admin can demote the first while two are active; the last active admin is protected
    other, oh = make_staff(client, "admin")
    r = client.put(f"/v1/cms/staff/{admin.id}", headers=oh, json={"role": "approver", "exams": ["*"]})
    assert r.status_code == 200
    with pytest.raises(StaffConflict):
        auth_of(client).update_staff("someone-else", other.id, active=False)
    with pytest.raises(StaffConflict):
        auth_of(client).update_staff("someone-else", other.id, role="writer", exams=["sat_math"])
    with pytest.raises(StaffForbidden):
        auth_of(client).update_staff(other.id, other.id, active=False)
    assert auth_of(client).active_admins() == 1


def test_reset_gives_a_new_temporary_password_clears_totp_and_signs_out(client):
    _, ah = make_staff(client, "admin")
    staff, _ = make_staff(client, "writer")
    full, secret = enrol(client, staff.email)
    assert client.get("/v1/cms/me", headers=full).status_code == 200
    r = client.post(f"/v1/cms/staff/{staff.id}/reset", headers=ah)
    assert r.status_code == 200
    temp = r.json()["temporary_password"]
    assert len(temp) >= 16 and r.json()["staff"]["totp_enabled"] is False
    assert r.json()["staff"]["must_change_password"] is True
    assert client.get("/v1/cms/me", headers=full).status_code == 401
    assert sign_in(client, staff.email)[0].status_code == 401                 # old password gone
    r, _ = sign_in(client, staff.email, temp)
    assert r.json()["stage"] == "enroll" and r.json()["secret"] != secret
    assert client.post("/v1/cms/staff/stf_missing/reset", headers=ah).status_code == 404


def test_audit_rows_cover_auth_and_staff_actions_without_secrets(client):
    _, ah = make_staff(client, "admin")
    r = client.post("/v1/cms/staff", headers=ah, json={"email": "aud@globuslearn.test", "role": "writer",
                                                       "exams": ["sat_math"]})
    sid, temp = r.json()["staff"]["id"], r.json()["temporary_password"]
    sign_in(client, "aud@globuslearn.test", "wrong-password-xx")
    r, h = sign_in(client, "aud@globuslearn.test", temp)
    secret = r.json()["secret"]
    code = code_at(secret, client.clock["t"])
    client.post("/v1/cms/auth/totp", json={"code": "000000"}, headers=h)
    r = client.post("/v1/cms/auth/totp", json={"code": code}, headers=h)
    full = {"X-Staff-Token": _cookie(r)}
    client.post("/v1/cms/auth/password", headers=full, json={"current": temp, "new": "brand-new-secret-99"})
    client.put(f"/v1/cms/staff/{sid}", headers=ah, json={"role": "reviewer"})
    r2 = client.post(f"/v1/cms/staff/{sid}/reset", headers=ah)
    sign_in(client, "ghost@globuslearn.test", "typed-into-the-wrong-box")
    text = audit_text(client)
    for action in ("staff.create", "auth.failure", "auth.password_ok", "auth.totp_enrolled", "auth.sign_in",
                   "auth.password_changed", "staff.update", "staff.reset"):
        assert action in text, action
    for leak in (temp, secret, code, "000000", "brand-new-secret-99", "wrong-password-xx", PASSWORD,
                 r2.json()["temporary_password"], "typed-into-the-wrong-box", "ghost@"):
        assert leak not in text, leak


# ---------------------------------------------------------------- retention
def test_retention_purges_old_staff_sessions_and_failures(client):
    db = auth_of(client).db
    now = int(datetime.now(timezone.utc).timestamp())
    with db.tx() as c:
        for sid, exp, rev in (("a", now - 2 * 86400, None), ("b", now + 3600, now - 2 * 86400),
                              ("c", now + 3600, now - 60), ("d", now + 3600, None)):
            c.execute("INSERT INTO staff_sessions(sid_hash, staff_id, stage, created, expires, last_seen, "
                      "revoked, revoked_at) VALUES (?,?,?,?,?,?,?,?)",
                      (sid, "s", "full", now - 3 * 86400, exp, now, 1 if rev else 0, rev))
        c.execute("INSERT INTO staff_login_failures(key, at) VALUES ('old', ?)", (now - 2 * 86400,))
        c.execute("INSERT INTO staff_login_failures(key, at) VALUES ('new', ?)", (now - 60,))
    out = retention.purge_expired(db)
    assert out["staff_sessions"] == 2 and out["staff_login_failures"] == 1
    assert {r["sid_hash"] for r in db.all("SELECT sid_hash FROM staff_sessions")} == {"c", "d"}
    assert {"staff_sessions", "staff_login_failures"} <= set(retention.POLICY)


# ---------------------------------------------------------------- CLI
def test_cli_create_admin_list_and_reset_totp(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    dbfile = tmp_path / "cms.db"
    env = {**os.environ, "PREPZY_DB": str(dbfile), "PYTHONPATH": str(ROOT / "src")}
    env.pop("DATABASE_URL", None)
    p = subprocess.run([sys.executable, "-m", "prepzy_check.cms_admin", "create-admin", "--email",
                        "Lead@GlobusLearn.test", "--name", "Lead", "--password-stdin"],
                       input="a-long-admin-password-1\n", capture_output=True, text=True, env=env, timeout=120)
    assert p.returncode == 0, p.stderr
    assert "a-long-admin-password-1" not in p.stdout + p.stderr and "created admin" in p.stdout

    store = Store(str(dbfile))
    monkeypatch.setattr(sys, "stdin", io.StringIO("short\n"))
    assert cms_admin.main(["create-admin", "--email", "b@globuslearn.test", "--password-stdin"], store=store) == 1
    monkeypatch.setattr(sys, "stdin", io.StringIO("a-long-admin-password-1\n"))
    assert cms_admin.main(["create-admin", "--email", "lead@globuslearn.test", "--password-stdin"],
                          store=store) == 1                                      # exists
    capsys.readouterr()
    assert cms_admin.main(["list"], store=store) == 0
    out = capsys.readouterr().out
    assert "lead@globuslearn.test" in out and "admin" in out and "pw_hash" not in out and "scrypt" not in out

    row = store.one("SELECT * FROM staff_users WHERE email='lead@globuslearn.test'")
    assert row["role"] == "admin" and row["must_change_password"] == 0 and row["created_by"] == "cli"
    with store.tx() as c:
        c.execute("UPDATE staff_users SET totp_enabled=1, totp_secret='v1.x', totp_last_step=5 WHERE id=?",
                  (row["id"],))
    assert cms_admin.main(["reset-totp", "--email", "lead@globuslearn.test"], store=store) == 0
    row = store.one("SELECT * FROM staff_users WHERE email='lead@globuslearn.test'")
    assert row["totp_enabled"] == 0 and row["totp_secret"] is None and row["totp_last_step"] == 0
    assert cms_admin.main(["reset-totp", "--email", "nobody@globuslearn.test"], store=store) == 1
    actions = [r["action"] for r in store.all("SELECT action FROM cms_audit ORDER BY id")]
    assert actions[0] == "staff.create" and "staff.reset_totp" in actions
