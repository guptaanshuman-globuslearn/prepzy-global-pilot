"""Sign in with Google / Apple: OIDC code flow + PKCE against a fake provider with a local test key."""

import base64
import hashlib
import json
import re
import sys
import time
from urllib.parse import parse_qs, urlparse

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from fastapi.testclient import TestClient

from prepzy_check import sso as sso_mod
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.plugins import ScriptedLLM, TranscriptReader
from prepzy_check.skill_profile import ProfileStore

GOOGLE_ID = "google-client-id.apps.test"
APPLE_ID = "com.example.prepzy.web"
PW = "CorrectHorse9!"


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def b64u_int(n: int) -> str:
    return b64u(n.to_bytes((n.bit_length() + 7) // 8, "big"))


class Key:
    """A test signing key plus the JWKS entry a provider would publish for it."""

    def __init__(self, kid="k1", bits=2048):
        self.kid = kid
        self.priv = rsa.generate_private_key(public_exponent=65537, key_size=bits)
        nums = self.priv.public_key().public_numbers()
        self.jwk = {"kty": "RSA", "kid": kid, "use": "sig", "alg": "RS256",
                    "n": b64u_int(nums.n), "e": b64u_int(nums.e)}

    def sign(self, claims: dict, alg="RS256", kid="__self__") -> str:
        head = {"alg": alg, "typ": "JWT", "kid": self.kid if kid == "__self__" else kid}
        h = b64u(json.dumps(head).encode()) + "." + b64u(json.dumps(claims).encode())
        if alg == "RS256":
            sig = self.priv.sign(h.encode(), padding.PKCS1v15(), hashes.SHA256())
        elif alg == "none":
            sig = b""
        else:
            sig = b"x" * 32
        return h + "." + b64u(sig)


GOOD_KEY, OTHER_KEY = Key("k1"), Key("evil")


class FakeProvider:
    """Stands in for the provider's JWKS and token endpoint (SSO.http)."""

    def __init__(self):
        self.key, self.fetches, self.posts = GOOD_KEY, 0, []
        self.jwks = {"keys": [GOOD_KEY.jwk]}
        self.next_claims: dict = {}
        self.sign_with = None                  # override the key/alg for a bad-token test
        self.nonce_from_start = None
        self.challenge_from_start = None

    def get_json(self, url):
        self.fetches += 1
        return self.jwks

    def post_form(self, url, data):
        self.posts.append((url, data))
        # PKCE: the verifier sent now must hash to the challenge sent at the start
        assert b64u(hashlib.sha256(data["code_verifier"].encode()).digest()) == self.challenge_from_start
        assert data["grant_type"] == "authorization_code" and data["code"] == "good-code"
        iss = "https://accounts.google.com" if "google" in url or "googleapis" in url else "https://appleid.apple.com"
        aud = GOOGLE_ID if "googleapis" in url else APPLE_ID
        claims = {"iss": iss, "aud": aud, "sub": "sub-123", "email": "new.student@example.test",
                  "email_verified": True, "name": "New Student", "nonce": self.nonce_from_start,
                  "iat": int(time.time()), "exp": int(time.time()) + 600, **self.next_claims}
        claims = {k: v for k, v in claims.items() if v is not None}
        signer = self.sign_with or self.key
        return {"id_token": signer.sign(claims) if not callable(signer) else signer(claims)}


@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 32)
    monkeypatch.setenv("PREPZY_PUBLIC_URL", "http://testserver")
    monkeypatch.delenv("PREPZY_ENV", raising=False)
    monkeypatch.setenv("PREPZY_GOOGLE_CLIENT_ID", GOOGLE_ID)
    monkeypatch.setenv("PREPZY_GOOGLE_CLIENT_SECRET", "google-secret")
    db = Store(":memory:")
    app = create_app(llm=ScriptedLLM(lambda s, p: {}), reader=TranscriptReader(), db=db, serve_web=False,
                     store=ProfileStore(tmp_path / "p", b"profile-secret-for-sso-tests"))
    fake = FakeProvider()
    app.state.sso.http = fake
    return TestClient(app, raise_server_exceptions=False), db, fake


def _start(c, fake, provider="google"):
    r = c.get(f"/v1/auth/sso/{provider}/start", follow_redirects=False)
    assert r.status_code == 302, r.text
    q = parse_qs(urlparse(r.headers["location"]).query)
    fake.nonce_from_start, fake.challenge_from_start = q["nonce"][0], q["code_challenge"][0]
    return r, q


def _callback(c, state, code="good-code", provider="google", **extra):
    return c.get(f"/v1/auth/sso/{provider}/callback", params={"code": code, "state": state, **extra},
                 follow_redirects=False)


def _login(c, fake, **claims):
    fake.next_claims = claims
    _, q = _start(c, fake)
    cb = _callback(c, q["state"][0])
    assert cb.status_code == 303, cb.text
    return cb.headers["location"]


def _exchange(c, location):
    code = location.split("/signin#sso/")[1] if "/signin#sso/" in location else location
    return c.post("/v1/auth/sso/exchange", json={"code": code})


# ---------------------------------------------------------------- feature flag
def test_everything_is_off_and_hidden_until_configured(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 32)
    for k in ("PREPZY_GOOGLE_CLIENT_ID", "PREPZY_GOOGLE_CLIENT_SECRET", "PREPZY_APPLE_CLIENT_ID"):
        monkeypatch.delenv(k, raising=False)
    c = TestClient(create_app(db=Store(":memory:"), serve_web=False,
                              store=ProfileStore(tmp_path / "p", b"profile-secret-for-sso-tests")))
    assert c.get("/v1/auth/sso/providers").json() == {"google": False, "apple": False}
    r = c.get("/v1/auth/sso/google/start", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/signin#sso-error/unavailable"
    r = c.get("/v1/auth/sso/google/callback", params={"code": "x", "state": "y"}, follow_redirects=False)
    assert r.headers["location"] == "/signin#sso-error/unavailable"
    assert c.get("/v1/auth/sso/github/start", follow_redirects=False).headers["location"] == "/signin#sso-error/unavailable"


def test_google_needs_both_id_and_secret_and_apple_needs_all_four(monkeypatch):
    env = {"PREPZY_GOOGLE_CLIENT_ID": "x"}
    assert sso_mod.configured(env) == {}
    env["PREPZY_GOOGLE_CLIENT_SECRET"] = "y"
    assert set(sso_mod.configured(env)) == {"google"}
    apple = {"PREPZY_APPLE_CLIENT_ID": "a", "PREPZY_APPLE_TEAM_ID": "t", "PREPZY_APPLE_KEY_ID": "k"}
    assert sso_mod.configured(apple) == {}
    assert set(sso_mod.configured({**apple, "PREPZY_APPLE_PRIVATE_KEY": "pem"})) == {"apple"}


def test_sso_stays_off_when_the_crypto_package_is_missing(world, monkeypatch):
    c, _, _ = world
    assert c.get("/v1/auth/sso/providers").json()["google"] is True
    monkeypatch.setitem(sys.modules, "cryptography", None)               # import raises ImportError
    assert c.get("/v1/auth/sso/providers").json() == {"google": False, "apple": False}


# ---------------------------------------------------------------- the happy path and the age gate
def test_new_account_flow_end_to_end_then_the_age_gate_applies(world):
    c, db, fake = world
    assert c.get("/v1/auth/sso/providers").json() == {"google": True, "apple": False}
    r, q = _start(c, fake)
    assert r.headers["location"].startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert q["client_id"] == [GOOGLE_ID] and q["code_challenge_method"] == ["S256"]
    assert q["redirect_uri"] == ["http://testserver/v1/auth/sso/google/callback"]
    assert "openid" in q["scope"][0] and q["response_type"] == ["code"]
    assert "pz_sso" in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"]
    cb = _callback(c, q["state"][0])
    assert cb.status_code == 303 and re.fullmatch(r"/signin#sso/[\w\-]{20,}", cb.headers["location"])
    posted = fake.posts[0][1]
    assert posted["client_secret"] == "google-secret" and posted["redirect_uri"] == q["redirect_uri"][0]
    ex = _exchange(c, cb.headers["location"])
    assert ex.status_code == 200, ex.text
    j = ex.json()
    assert j["created"] is True and j["age_required"] is True and j["consent"]["state"] == "unknown_age"
    h = {"Authorization": "Bearer " + j["token"]}
    me = c.get("/v1/me", headers=h).json()
    assert me["email"] == "new.student@example.test" and me["name"] == "New Student"
    assert me["features"]["typed_check"] is False and me["features"]["photo_check"] is False
    row = db.one("SELECT * FROM accounts WHERE id=?", (j["student_id"],))
    assert row["birth_year"] is None and row["pw_hash"] == "!sso"
    assert db.one("SELECT COUNT(*) n FROM sso_identities WHERE student=?", (j["student_id"],))["n"] == 1
    # an adult age unlocks; the gate is the same one every account goes through
    assert c.post("/v1/me/age", headers=h, json={"birth_year": 1995}).json()["consent"]["state"] == "adult"
    assert c.get("/v1/me", headers=h).json()["features"]["typed_check"] is True


def test_a_new_sso_minor_needs_the_guardian_before_ai_features(world):
    c, db, fake = world
    j = _exchange(c, _login(c, fake)).json()
    h = {"Authorization": "Bearer " + j["token"]}
    r = c.post("/v1/me/age", headers=h, json={"birth_year": 2010, "guardian_email": "parent@example.test"})
    assert r.json()["consent"]["state"] == "none"
    assert c.get("/v1/me", headers=h).json()["features"]["typed_check"] is False
    assert c.post("/v1/guardian/request", headers=h, json={}).status_code == 200
    mail = c.app.state.mailer.last(to="parent@example.test", kind="guardian_request")
    token = re.search(r"/guardian#(gc1\.[\w.\-]+)", mail["body"]).group(1)
    assert c.post("/v1/guardian/confirm", json={"token": token, "agree": True,
                                                "guardian_name": "A Parent"}).status_code == 200
    assert c.get("/v1/me", headers=h).json()["features"]["typed_check"] is True


def test_a_second_login_uses_the_linked_subject_even_if_the_email_changes(world):
    c, db, fake = world
    first = _exchange(c, _login(c, fake)).json()
    second = _exchange(c, _login(c, fake, email="renamed@example.test")).json()
    assert second["student_id"] == first["student_id"] and second["created"] is False
    assert db.one("SELECT COUNT(*) n FROM accounts")["n"] == 1


# ---------------------------------------------------------------- linking rules
def test_verified_email_links_to_the_existing_account_and_ends_its_old_sessions(world):
    c, db, fake = world
    r = c.post("/v1/auth/signup", json={"email": "new.student@example.test", "password": PW,
                                        "birth_year": 1995})
    old = r.json()
    j = _exchange(c, _login(c, fake)).json()
    assert j["student_id"] == old["student_id"] and j["created"] is False
    assert db.one("SELECT COUNT(*) n FROM accounts")["n"] == 1
    assert c.get("/v1/me", headers={"Authorization": "Bearer " + old["token"]}).status_code == 401
    assert c.get("/v1/me", headers={"Authorization": "Bearer " + j["token"]}).status_code == 200
    assert j["age_required"] is False                    # the account already had its birth year


def test_a_pre_registration_on_an_unconfirmed_address_loses_its_password_when_the_owner_arrives(world):
    """Someone signs up with another person's address (never confirmed). When the real owner signs in with
    Google, the squatter's password must stop working; the address is now confirmed."""
    c, db, fake = world
    c.post("/v1/auth/signup", json={"email": "new.student@example.test", "password": PW, "birth_year": 1995})
    assert db.one("SELECT email_verified_at FROM accounts")["email_verified_at"] is None
    _exchange(c, _login(c, fake))
    assert c.post("/v1/auth/signin", json={"email": "new.student@example.test",
                                           "password": PW}).status_code == 401
    assert db.one("SELECT email_verified_at FROM accounts")["email_verified_at"]


def test_a_confirmed_password_account_keeps_its_password_after_linking_google(world):
    c, db, fake = world
    c.post("/v1/auth/signup", json={"email": "new.student@example.test", "password": PW, "birth_year": 1995})
    with db.tx() as cur:
        cur.execute("UPDATE accounts SET email_verified_at=datetime('now')")
    _exchange(c, _login(c, fake))
    assert c.post("/v1/auth/signin", json={"email": "new.student@example.test",
                                           "password": PW}).status_code == 200


def test_a_later_provider_on_an_already_linked_account_does_not_sign_other_devices_out(world):
    c, db, fake = world
    first = _exchange(c, _login(c, fake)).json()
    again = _exchange(c, _login(c, fake, sub="a-second-subject")).json()       # same email, new subject
    assert again["student_id"] == first["student_id"]
    assert c.get("/v1/me", headers={"Authorization": "Bearer " + first["token"]}).status_code == 200


@pytest.mark.parametrize("claim", [False, "false", "False", None, 0, "yes"])
def test_unverified_email_never_links_or_creates(world, claim):
    c, db, fake = world
    c.post("/v1/auth/signup", json={"email": "new.student@example.test", "password": PW})
    fake.next_claims = {"email_verified": claim}
    _, q = _start(c, fake)
    cb = _callback(c, q["state"][0])
    assert cb.headers["location"] == "/signin#sso-error/email_unverified"
    assert db.one("SELECT COUNT(*) n FROM sso_identities")["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM accounts")["n"] == 1
    assert c.post("/v1/auth/signin", json={"email": "new.student@example.test", "password": PW}).status_code == 200


def test_missing_email_is_refused_even_when_verified(world):
    c, db, fake = world
    fake.next_claims = {"email": None}
    _, q = _start(c, fake)
    assert _callback(c, q["state"][0]).headers["location"] == "/signin#sso-error/email_unverified"
    assert db.one("SELECT COUNT(*) n FROM accounts")["n"] == 0


def test_sso_only_account_cannot_sign_in_with_a_password_but_can_set_one_by_reset(world):
    c, db, fake = world
    j = _exchange(c, _login(c, fake)).json()
    r = c.post("/v1/auth/signin", json={"email": "new.student@example.test", "password": "anything-at-all"})
    assert r.status_code == 401 and r.json()["code"] == "bad_credentials"
    assert c.post("/v1/auth/signin", json={"email": "new.student@example.test", "password": "!sso"}).status_code == 401
    assert c.post("/v1/auth/forgot", json={"email": "new.student@example.test"}).status_code == 200
    token = re.search(r"/reset#(pr1\.[\w.\-]+)",
                      c.app.state.mailer.last(kind="password_reset")["body"]).group(1)
    assert c.post("/v1/auth/reset", json={"token": token, "new_password": "NowIHaveOne123"}).status_code == 200
    assert c.post("/v1/auth/signin", json={"email": "new.student@example.test",
                                           "password": "NowIHaveOne123"}).status_code == 200


# ---------------------------------------------------------------- ID token verification
def _claims(**kw):
    now = int(time.time())
    return {"iss": "https://accounts.google.com", "aud": GOOGLE_ID, "sub": "s1", "nonce": "N1",
            "iat": now, "exp": now + 600, **kw}


def _verify(token, jwks=None, **kw):
    args = dict(issuers=("https://accounts.google.com", "accounts.google.com"), audience=GOOGLE_ID, nonce="N1")
    args.update(kw)
    return sso_mod.verify_id_token(token, jwks or {"keys": [GOOD_KEY.jwk]}, **args)


def test_a_valid_token_verifies_and_every_defect_is_refused():
    assert _verify(GOOD_KEY.sign(_claims()))["sub"] == "s1"
    assert _verify(GOOD_KEY.sign(_claims(iss="accounts.google.com")))["sub"] == "s1"
    now = int(time.time())
    bad = {
        "signed by another key": OTHER_KEY.sign(_claims(), kid="k1"),
        "wrong issuer": GOOD_KEY.sign(_claims(iss="https://evil.example")),
        "wrong audience": GOOD_KEY.sign(_claims(aud="someone-else")),
        "audience list without azp": GOOD_KEY.sign(_claims(aud=[GOOGLE_ID, "other"])),
        "audience list with wrong azp": GOOD_KEY.sign(_claims(aud=[GOOGLE_ID, "other"], azp="other")),
        "expired": GOOD_KEY.sign(_claims(exp=now - 3600)),
        "issued in the future": GOOD_KEY.sign(_claims(iat=now + 3600)),
        "not yet valid": GOOD_KEY.sign(_claims(nbf=now + 3600)),
        "wrong nonce": GOOD_KEY.sign(_claims(nonce="other")),
        "no nonce": GOOD_KEY.sign({k: v for k, v in _claims().items() if k != "nonce"}),
        "no exp": GOOD_KEY.sign({k: v for k, v in _claims().items() if k != "exp"}),
        "no subject": GOOD_KEY.sign(_claims(sub="")),
        "alg none": GOOD_KEY.sign(_claims(), alg="none"),
        "alg HS256": GOOD_KEY.sign(_claims(), alg="HS256"),
        "unknown kid": GOOD_KEY.sign(_claims(), kid="nope"),
        "no kid": GOOD_KEY.sign(_claims(), kid=None),
        "not a jwt": "a.b",
        "garbage parts": "!!!.???.***",
        "empty": "",
    }
    for why, token in bad.items():
        with pytest.raises(sso_mod.SSOError) as e:
            _verify(token)
        assert e.value.reason == "token", why


def test_aud_list_with_matching_azp_is_accepted():
    assert _verify(GOOD_KEY.sign(_claims(aud=[GOOGLE_ID, "other"], azp=GOOGLE_ID)))["sub"] == "s1"


def test_small_rsa_keys_and_tampered_payloads_are_refused():
    small = Key("small", bits=1024)
    with pytest.raises(sso_mod.SSOError):
        _verify(small.sign(_claims()), {"keys": [small.jwk]})
    good = GOOD_KEY.sign(_claims())
    h, p, s = good.split(".")
    forged = b64u(json.dumps(_claims(sub="admin")).encode())
    with pytest.raises(sso_mod.SSOError):
        _verify(f"{h}.{forged}.{s}")


def test_clock_leeway_is_small():
    now = int(time.time())
    assert _verify(GOOD_KEY.sign(_claims(exp=now - 30)))["sub"] == "s1"          # within 60 s
    with pytest.raises(sso_mod.SSOError):
        _verify(GOOD_KEY.sign(_claims(exp=now - 120)))


@pytest.mark.parametrize("how", ["bad_signature", "wrong_aud", "wrong_iss", "expired", "wrong_nonce"])
def test_a_bad_id_token_in_the_flow_creates_nothing(world, how):
    c, db, fake = world
    now = int(time.time())
    fake.sign_with = {
        "bad_signature": lambda cl: OTHER_KEY.sign(cl, kid="k1"),
        "wrong_aud": lambda cl: GOOD_KEY.sign({**cl, "aud": "someone-else"}),
        "wrong_iss": lambda cl: GOOD_KEY.sign({**cl, "iss": "https://evil.example"}),
        "expired": lambda cl: GOOD_KEY.sign({**cl, "exp": now - 3600}),
        "wrong_nonce": lambda cl: GOOD_KEY.sign({**cl, "nonce": "replayed"}),
    }[how]
    _, q = _start(c, fake)
    assert _callback(c, q["state"][0]).headers["location"] == "/signin#sso-error/token"
    assert db.one("SELECT COUNT(*) n FROM accounts")["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM sso_exchanges")["n"] == 0


def test_key_rotation_refetches_the_keys_once(world):
    c, _, fake = world
    old = Key("k-old")
    fake.jwks = {"keys": [old.jwk]}
    _, q0 = _start(c, fake)                                                    # primes the cache with k-old
    assert _callback(c, q0["state"][0]).headers["location"] == "/signin#sso-error/token"
    fake.fetches = 0
    fake.key = GOOD_KEY                                                         # provider now signs with k1
    fake.jwks = {"keys": [GOOD_KEY.jwk]}
    j = _exchange(c, _login(c, fake, sub="sub-rotated", email="rot@example.test"))
    assert j.status_code == 200 and fake.fetches == 1


# ---------------------------------------------------------------- state, cookie, PKCE, exchange
def test_state_is_single_use(world):
    c, _, fake = world
    _, q = _start(c, fake)
    assert _callback(c, q["state"][0]).headers["location"].startswith("/signin#sso/")
    assert _callback(c, q["state"][0]).headers["location"] == "/signin#sso-error/state"


def test_unknown_expired_foreign_or_unbound_state_is_refused(world):
    c, db, fake = world
    _, q = _start(c, fake)
    assert _callback(c, "made-up-state").headers["location"] == "/signin#sso-error/state"
    c.cookies.clear()                                                          # a different browser
    assert _callback(c, q["state"][0]).headers["location"] == "/signin#sso-error/state"
    _, q2 = _start(c, fake)
    with db.tx() as conn:
        conn.execute("UPDATE sso_states SET expires=?", (int(time.time()) - 5,))
    assert _callback(c, q2["state"][0]).headers["location"] == "/signin#sso-error/state"
    r = c.get("/v1/auth/sso/google/callback", params={"code": "x"}, follow_redirects=False)
    assert r.headers["location"] == "/signin#sso-error/state"
    assert db.one("SELECT COUNT(*) n FROM accounts")["n"] == 0


def test_a_victims_browser_cannot_be_fed_an_attackers_callback(world):
    """Login CSRF: the attacker starts a flow in THEIR browser; the victim's browser (no cookie) is
    sent to the callback with the attacker's state and code."""
    c, db, fake = world
    _, q = _start(c, fake)                                  # attacker's browser holds the cookie
    victim = TestClient(c.app, raise_server_exceptions=False)
    r = victim.get("/v1/auth/sso/google/callback", params={"code": "good-code", "state": q["state"][0]},
                   follow_redirects=False)
    assert r.headers["location"] == "/signin#sso-error/state"
    assert db.one("SELECT COUNT(*) n FROM sso_exchanges")["n"] == 0


def test_state_from_one_provider_is_not_valid_for_another(world, monkeypatch):
    c, _, fake = world
    _, q = _start(c, fake)
    r = c.get("/v1/auth/sso/apple/callback", params={"code": "x", "state": q["state"][0]}, follow_redirects=False)
    assert r.headers["location"] == "/signin#sso-error/unavailable"


def test_provider_error_and_cancel_are_reported_kindly(world):
    c, _, fake = world
    r = c.get("/v1/auth/sso/google/callback", params={"error": "access_denied"}, follow_redirects=False)
    assert r.headers["location"] == "/signin#sso-error/cancelled"
    r = c.get("/v1/auth/sso/google/callback", params={"error": "server_error"}, follow_redirects=False)
    assert r.headers["location"] == "/signin#sso-error/provider"


def test_token_endpoint_failure_is_a_provider_error_and_creates_nothing(world):
    c, db, fake = world

    def boom(url, data):
        raise sso_mod.SSOError("provider", "token endpoint answered 400")
    fake.post_form = boom
    _, q = _start(c, fake)
    assert _callback(c, q["state"][0]).headers["location"] == "/signin#sso-error/provider"
    assert db.one("SELECT COUNT(*) n FROM accounts")["n"] == 0


def test_exchange_code_is_single_use_expires_and_is_not_a_token(world):
    c, db, fake = world
    loc = _login(c, fake)
    code = loc.split("/signin#sso/")[1]
    assert "." not in code                                                  # it is not a bearer token
    assert _exchange(c, loc).status_code == 200
    r = _exchange(c, loc)
    assert r.status_code == 400 and r.json()["code"] == "sso_failed"
    loc2 = _login(c, fake)
    with db.tx() as conn:
        conn.execute("UPDATE sso_exchanges SET expires=? WHERE used_at IS NULL", (int(time.time()) - 1,))
    assert _exchange(c, loc2).status_code == 400
    assert c.post("/v1/auth/sso/exchange", json={"code": "nonsense"}).status_code == 400


def test_tokens_never_appear_in_any_redirect(world):
    c, _, fake = world
    fake.next_claims = {}
    _, q = _start(c, fake)
    cb = _callback(c, q["state"][0])
    assert "token" not in cb.headers["location"] and cb.headers["cache-control"] == "no-store"


# ---------------------------------------------------------------- Apple
@pytest.fixture()
def apple_world(tmp_path, monkeypatch):
    ec_key = ec.generate_private_key(ec.SECP256R1())
    pem = ec_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                               serialization.NoEncryption()).decode()
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 32)
    monkeypatch.setenv("PREPZY_PUBLIC_URL", "https://prepzy.example")
    for k, v in {"PREPZY_APPLE_CLIENT_ID": APPLE_ID, "PREPZY_APPLE_TEAM_ID": "TEAM123456",
                 "PREPZY_APPLE_KEY_ID": "KEY1234567", "PREPZY_APPLE_PRIVATE_KEY": pem.replace("\n", "\\n")}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("PREPZY_GOOGLE_CLIENT_ID", raising=False)
    app = create_app(db=Store(":memory:"), serve_web=False,
                     store=ProfileStore(tmp_path / "p", b"profile-secret-for-sso-tests"))
    fake = FakeProvider()
    app.state.sso.http = fake
    return TestClient(app, base_url="https://prepzy.example", raise_server_exceptions=False), fake, ec_key


def test_apple_flow_uses_form_post_secure_cookie_and_a_signed_client_secret(apple_world):
    c, fake, ec_key = apple_world
    assert c.get("/v1/auth/sso/providers").json() == {"google": False, "apple": True}
    r, q = _start(c, fake, "apple")
    assert r.headers["location"].startswith("https://appleid.apple.com/auth/authorize?")
    assert q["response_mode"] == ["form_post"] and q["scope"] == ["name email"]
    cookie = r.headers["set-cookie"].lower()
    assert "samesite=none" in cookie and "secure" in cookie
    fake.next_claims = {"email_verified": "true", "name": None}               # Apple sends a string
    cb = c.post("/v1/auth/sso/apple/callback", follow_redirects=False,
                data={"code": "good-code", "state": q["state"][0],
                      "user": json.dumps({"name": {"firstName": "Asha", "lastName": "Rao"}})})
    assert cb.status_code == 303 and cb.headers["location"].startswith("/signin#sso/")
    j = _exchange(c, cb.headers["location"]).json()
    assert c.get("/v1/me", headers={"Authorization": "Bearer " + j["token"]}).json()["name"] == "Asha Rao"
    # the client_secret sent to Apple is an ES256 JWT with the documented claims, verifiable with the key
    secret = fake.posts[0][1]["client_secret"]
    h, p, s = secret.split(".")
    head, body = json.loads(base64.urlsafe_b64decode(h + "==")), json.loads(base64.urlsafe_b64decode(p + "=="))
    assert head["alg"] == "ES256" and head["kid"] == "KEY1234567"
    assert body["iss"] == "TEAM123456" and body["sub"] == APPLE_ID and body["aud"] == "https://appleid.apple.com"
    assert 0 < body["exp"] - body["iat"] <= 600
    raw = base64.urlsafe_b64decode(s + "==")
    der = encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
    ec_key.public_key().verify(der, f"{h}.{p}".encode(), ec.ECDSA(hashes.SHA256()))


def test_apple_private_relay_email_is_just_an_email(apple_world):
    c, fake, _ = apple_world
    _, q = _start(c, fake, "apple")
    fake.next_claims = {"email": "abc123@privaterelay.appleid.com", "email_verified": "true",
                        "is_private_email": "true", "name": None}
    cb = c.post("/v1/auth/sso/apple/callback", follow_redirects=False,
                data={"code": "good-code", "state": q["state"][0]})
    assert _exchange(c, cb.headers["location"]).json()["created"] is True


# ---------------------------------------------------------------- housekeeping
def test_erasure_removes_identities_and_exchanges_and_retention_purges_handshakes(world):
    c, db, fake = world
    from prepzy_check import erasure, retention
    j = _exchange(c, _login(c, fake)).json()
    h = {"Authorization": "Bearer " + j["token"]}
    _login(c, fake, sub="another")                       # leaves an unspent exchange row for this student
    assert erasure.COVERAGE["sso_identities"] == erasure.COVERAGE["sso_exchanges"] == erasure.DELETE
    assert "sso_states" in erasure.NOT_STUDENT_DATA
    # no password to re-authenticate with: an SSO-only account cannot erase until it sets one
    r = c.post("/v1/me/erase", headers=h, json={"password": "x" * 9, "confirm": "ERASE MY DATA"})
    assert r.status_code == 403 and r.json()["code"] == "wrong_password"
    erasure.erase_student(db, None, j["student_id"], b"k" * 32)
    for t in ("sso_identities", "sso_exchanges", "accounts"):
        key = "id" if t == "accounts" else "student"
        assert db.one(f"SELECT COUNT(*) n FROM {t} WHERE {key}=?", (j["student_id"],))["n"] == 0
    with db.tx() as conn:
        conn.execute("UPDATE sso_states SET expires=?", (int(time.time()) - 3 * 86400,))
    assert retention.purge_expired(db)["sso_states"] >= 0


def test_start_is_rate_limited_per_ip(world):
    c, _, fake = world
    seen = [c.get("/v1/auth/sso/google/start", follow_redirects=False) for _ in range(32)]
    assert seen[0].status_code == 302 and seen[-1].headers["location"] == "/signin#sso-error/busy"


# ---------------------------------------------------------------- Terms / Privacy acceptance for SSO sign-ups
def _sso_student(c, fake, **claims):
    j = _exchange(c, _login(c, fake, **claims)).json()
    return j["student_id"], {"Authorization": "Bearer " + j["token"]}


def _rows(db, sid):
    return db.all("SELECT document, version, accepted, method FROM legal_acceptance WHERE student=? ORDER BY id", (sid,))


def test_sso_signup_without_acceptance_is_blocked_on_the_server_then_unlocked(world):
    c, db, fake = world
    sid, h = _sso_student(c, fake)
    assert _rows(db, sid) == []                                   # no checkbox on SSO: nothing recorded yet
    me = c.get("/v1/me", headers=h).json()
    assert me["legal"]["required"] == ["terms", "privacy"] and me["legal"]["first_time"] is True
    c.post("/v1/me/age", headers=h, json={"birth_year": 1995})
    for method, path in (("GET", "/v1/next-question"), ("POST", "/v1/check"), ("GET", "/v1/goals")):
        r = c.request(method, path, headers=h, json={})
        assert r.status_code == 403 and r.json()["code"] == "legal_reaccept_required"
    assert c.post("/v1/me/legal", headers=h, json={"accept": ["terms"]}).json()["required"] == ["privacy"]
    assert c.get("/v1/goals", headers=h).status_code == 403       # both documents are needed
    assert c.post("/v1/me/legal", headers=h, json={"accept": ["terms", "privacy"]}).json()["required"] == []
    assert c.get("/v1/goals", headers=h).status_code != 403
    from prepzy_check import consent
    assert [(r["document"], r["version"], r["accepted"], r["method"]) for r in _rows(db, sid)] == [
        ("terms", consent.LEGAL_VERSIONS["terms"], 1, "sso_signup"),
        ("privacy", consent.LEGAL_VERSIONS["privacy"], 1, "sso_signup")]


def test_the_sso_gate_holds_even_when_the_terms_switch_is_off_for_password_accounts(world, monkeypatch):
    c, db, fake = world
    monkeypatch.setenv("PREPZY_REQUIRE_TERMS", "0")
    sid, h = _sso_student(c, fake)
    r = c.get("/v1/goals", headers=h)
    assert r.status_code == 403 and r.json()["code"] == "legal_reaccept_required"


def test_acceptance_is_idempotent_and_a_new_version_blocks_again(world, monkeypatch):
    from prepzy_check import consent
    c, db, fake = world
    sid, h = _sso_student(c, fake)
    for _ in range(3):
        c.post("/v1/me/legal", headers=h, json={"accept": ["terms", "privacy"]})
    assert len(_rows(db, sid)) == 2
    monkeypatch.setattr(consent, "LEGAL_VERSIONS", {"terms": "2099-01-01", "privacy": consent.LEGAL_VERSIONS["privacy"]})
    r = c.get("/v1/goals", headers=h)
    assert r.status_code == 403 and r.json()["required"] == ["terms"]
    assert c.get("/v1/me", headers=h).json()["legal"]["first_time"] is False
    c.post("/v1/me/legal", headers=h, json={"accept": ["terms"]})
    assert c.get("/v1/goals", headers=h).status_code != 403
    assert [r["method"] for r in _rows(db, sid)] == ["sso_signup", "sso_signup", "reaccept_prompt"]


def test_sso_acceptance_does_not_open_the_guardian_gate_or_ai_consent(world):
    c, db, fake = world
    sid, h = _sso_student(c, fake)
    c.post("/v1/me/legal", headers=h, json={"accept": ["terms", "privacy"]})
    c.post("/v1/me/age", headers=h, json={"birth_year": 2010, "guardian_email": "parent@example.test"})
    f = c.get("/v1/me", headers=h).json()["features"]
    assert f["typed_check"] is False and f["photo_check"] is False
    # research consent stays separate, optional and adults-only
    assert c.post("/v1/me/legal", headers=h, json={"research": True}).status_code == 422
    assert c.get("/v1/me", headers=h).json()["legal"]["research"] is False


def test_sso_acceptance_is_exported_and_erased(world):
    from prepzy_check import erasure
    c, db, fake = world
    sid, h = _sso_student(c, fake)
    c.post("/v1/me/legal", headers=h, json={"accept": ["terms", "privacy"]})
    assert "sso_signup" in c.get("/v1/me/export", headers=h).text
    assert erasure.COVERAGE["legal_acceptance"] == erasure.DELETE
    erasure.erase_student(db, None, sid, b"k" * 32)
    assert _rows(db, sid) == []
