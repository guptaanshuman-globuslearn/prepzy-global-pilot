"""Sign in with Google and Sign in with Apple: OpenID Connect authorization-code flow + PKCE.

Off unless configured, and then hidden in the app (`GET /v1/auth/sso/providers` says which are on):

  Google  PREPZY_GOOGLE_CLIENT_ID + PREPZY_GOOGLE_CLIENT_SECRET
  Apple   PREPZY_APPLE_CLIENT_ID (the Services ID) + PREPZY_APPLE_TEAM_ID + PREPZY_APPLE_KEY_ID +
          PREPZY_APPLE_PRIVATE_KEY (the .p8 PEM; `\\n` escapes are accepted)
  both    PREPZY_PUBLIC_URL (https in production) builds the redirect URI
          {PREPZY_PUBLIC_URL}/v1/auth/sso/{google|apple}/callback, which must be registered with the
          provider.

Flow (`start` -> provider -> `callback` -> `exchange`)
  start     makes a random state, nonce and PKCE verifier, keeps them server-side (single use, 10
            minutes) and sets a short-lived cookie that binds the flow to this browser (stops login
            CSRF: an attacker cannot hand a victim the attacker's own callback), then redirects.
  callback  checks state (and the cookie), exchanges the code at the provider's token endpoint, and
            VERIFIES THE ID TOKEN: RS256 signature against the provider's JWKS, `iss`, `aud`
            (and `azp` when audiences are many), `exp`, `iat`, and the `nonce`. Any other
            algorithm, including "none" and HS256, is refused. Then the account is resolved.
  exchange  the browser is redirected to `/#sso/<one-time code>`; it trades the code for Prepzy
            tokens with POST /v1/auth/sso/exchange. Tokens never travel in a URL.

Accounts (`resolve`)
  * a (provider, subject) already linked signs that student in;
  * otherwise a verified provider email that matches an existing account LINKS to it (never on an
    unverified email), and every session on that account is ended, so anyone who pre-registered the
    address before its owner arrived is signed out. If that address was never confirmed, the password set
    at sign-up is also disabled (the owner can choose their own with "Forgot password"), so a
    pre-registration cannot be used to keep a way into the owner's account;
  * otherwise a new account is created with no password and NO birth year, so it is "age unknown":
    the same age / guardian gate as any sign-up applies (consent.py), the app asks for the age
    first (POST /v1/me/age) and for a guardian's approval if the student is under 18.

Verification needs the `cryptography` package (`pip install prepzy-check[sso]`). It is imported only
when SSO is used; if it is missing, SSO stays off and says why in the log. The HTTP calls are made
through `SSO.http`, which tests replace with a fake provider.

Provider endpoints and Apple's PKCE support are written from the providers' public documentation
and have not been checked against a live provider from here: verify them (docs/34).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlencode

from prepzy_check.accounts import UNUSABLE_HASH, Accounts
from prepzy_check.db import Store

log = logging.getLogger("prepzy.sso")

STATE_SECONDS = 600
EXCHANGE_SECONDS = 120
LEEWAY = 60
JWKS_TTL = 3600
COOKIE = "pz_sso"

# why a sign-in failed, as shown to the student (the app has a message for each)
REASONS = ("cancelled", "state", "token", "email_unverified", "provider", "unavailable", "busy")


class SSOError(Exception):
    def __init__(self, reason: str, detail: str = "") -> None:
        assert reason in REASONS, reason
        super().__init__(detail or reason)
        self.reason = reason


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def b64u_dec(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# ---------------------------------------------------------------------- providers
@dataclass(frozen=True)
class Provider:
    name: str
    client_id: str
    auth_url: str
    token_url: str
    jwks_url: str
    issuers: tuple[str, ...]
    scope: str
    secret: Callable[[], str]                  # the client secret (a signed JWT for Apple)
    auth_extra: tuple[tuple[str, str], ...] = ()


def apple_client_secret(client_id: str, team_id: str, key_id: str, pem: str, now: int | None = None,
                        lifetime: int = 300) -> str:
    """The ES256-signed JWT Apple wants in place of a client secret."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    now = int(now or time.time())
    head = b64u(json.dumps({"alg": "ES256", "kid": key_id, "typ": "JWT"}, separators=(",", ":")).encode())
    body = b64u(json.dumps({"iss": team_id, "iat": now, "exp": now + lifetime,
                            "aud": "https://appleid.apple.com", "sub": client_id},
                           separators=(",", ":")).encode())
    key = serialization.load_pem_private_key(pem.replace("\\n", "\n").encode(), password=None)
    r, s = decode_dss_signature(key.sign(f"{head}.{body}".encode(), ec.ECDSA(hashes.SHA256())))
    return f"{head}.{body}." + b64u(r.to_bytes(32, "big") + s.to_bytes(32, "big"))


def configured(env) -> dict[str, Provider]:
    out: dict[str, Provider] = {}
    if env.get("PREPZY_GOOGLE_CLIENT_ID") and env.get("PREPZY_GOOGLE_CLIENT_SECRET"):
        secret = env["PREPZY_GOOGLE_CLIENT_SECRET"]
        out["google"] = Provider(
            "google", env["PREPZY_GOOGLE_CLIENT_ID"],
            "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token",
            "https://www.googleapis.com/oauth2/v3/certs",
            ("https://accounts.google.com", "accounts.google.com"), "openid email profile",
            lambda: secret, (("prompt", "select_account"),))
    keys = ("PREPZY_APPLE_CLIENT_ID", "PREPZY_APPLE_TEAM_ID", "PREPZY_APPLE_KEY_ID", "PREPZY_APPLE_PRIVATE_KEY")
    if all(env.get(k) for k in keys):
        cid, team, kid, pem = (env[k] for k in keys)
        out["apple"] = Provider(
            "apple", cid, "https://appleid.apple.com/auth/authorize",
            "https://appleid.apple.com/auth/token", "https://appleid.apple.com/auth/keys",
            ("https://appleid.apple.com",), "name email",
            lambda: apple_client_secret(cid, team, kid, pem), (("response_mode", "form_post"),))
    return out


# ---------------------------------------------------------------------- ID token verification
def verify_id_token(token: str, jwks: dict, *, issuers: tuple[str, ...], audience: str, nonce: str,
                    now: float | None = None, leeway: int = LEEWAY) -> dict[str, Any]:
    """Return the claims of a valid RS256 ID token, or raise SSOError("token")."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa

    def bad(why: str) -> SSOError:
        return SSOError("token", why)

    now = time.time() if now is None else now
    try:
        head_b, body_b, sig_b = token.split(".")
        header, claims = json.loads(b64u_dec(head_b)), json.loads(b64u_dec(body_b))
        sig = b64u_dec(sig_b)
    except (ValueError, AttributeError, TypeError) as exc:
        raise bad("malformed token") from exc
    if not isinstance(header, dict) or not isinstance(claims, dict):
        raise bad("malformed token")
    if header.get("alg") != "RS256":                       # pinned: never "none", never HS256
        raise bad("unexpected signing algorithm")
    kid = header.get("kid")
    jwk = next((k for k in jwks.get("keys", []) if k.get("kid") == kid and k.get("kty") == "RSA"
                and k.get("use", "sig") == "sig" and k.get("alg", "RS256") == "RS256"), None)
    if not kid or jwk is None:
        raise bad("unknown signing key")
    try:
        n, e = int.from_bytes(b64u_dec(jwk["n"]), "big"), int.from_bytes(b64u_dec(jwk["e"]), "big")
        if n.bit_length() < 2048:
            raise bad("signing key too small")
        key = rsa.RSAPublicNumbers(e, n).public_key()
        key.verify(sig, f"{head_b}.{body_b}".encode(), padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature as exc:
        raise bad("bad signature") from exc
    except (KeyError, ValueError, TypeError) as exc:
        raise bad("unusable signing key") from exc
    if claims.get("iss") not in issuers:
        raise bad("wrong issuer")
    aud = claims.get("aud")
    auds = aud if isinstance(aud, list) else [aud]
    if audience not in auds or (len(auds) > 1 and claims.get("azp") != audience):
        raise bad("wrong audience")
    try:
        exp, iat = float(claims["exp"]), float(claims.get("iat", now))
    except (KeyError, TypeError, ValueError) as exc:
        raise bad("missing expiry") from exc
    if exp < now - leeway:
        raise bad("token expired")
    if iat > now + leeway or ("nbf" in claims and float(claims["nbf"]) > now + leeway):
        raise bad("token not yet valid")
    got = claims.get("nonce")
    if not isinstance(got, str) or not hmac.compare_digest(got.encode(), nonce.encode()):
        raise bad("nonce mismatch")
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        raise bad("no subject")
    return claims


class Http:
    """The two calls SSO makes. Replaced by a fake provider in tests."""

    def get_json(self, url: str) -> dict:
        import httpx
        r = httpx.get(url, timeout=10)
        r.raise_for_status()
        return r.json()

    def post_form(self, url: str, data: dict) -> dict:
        import httpx
        r = httpx.post(url, data=data, timeout=10, headers={"Accept": "application/json"})
        if r.status_code >= 400:
            raise SSOError("provider", f"token endpoint answered {r.status_code}")
        return r.json()


# ---------------------------------------------------------------------- the flow
class SSO:
    def __init__(self, store: Store, accounts: Accounts, env=None, http: Http | None = None) -> None:
        import os
        self.db, self.accounts = store, accounts
        self.env = env if env is not None else os.environ
        self.http = http or Http()
        self._jwks: dict[str, tuple[float, dict]] = {}

    # ----- configuration
    def providers(self) -> dict[str, Provider]:
        found = configured(self.env)
        if found:
            try:
                import cryptography  # noqa: F401
            except ImportError:
                log.warning("SSO is configured but the `cryptography` package is missing; SSO is off "
                            "(pip install 'prepzy-check[sso]')")
                return {}
        return found

    def enabled(self) -> dict[str, bool]:
        on = self.providers()
        return {"google": "google" in on, "apple": "apple" in on}

    def public_url(self) -> str:
        return self.env.get("PREPZY_PUBLIC_URL", "http://localhost:8000").rstrip("/")

    def redirect_uri(self, provider: str) -> str:
        return f"{self.public_url()}/v1/auth/sso/{provider}/callback"

    def cookie_attrs(self) -> dict:
        https = self.public_url().startswith("https://")
        # Apple posts the callback cross-site, which only a SameSite=None (hence Secure) cookie survives
        return {"httponly": True, "secure": https, "samesite": "none" if https else "lax",
                "path": "/v1/auth/sso", "max_age": STATE_SECONDS}

    def _provider(self, name: str) -> Provider:
        p = self.providers().get(name)
        if p is None:
            raise SSOError("unavailable", f"{name} sign-in is not configured")
        return p

    # ----- step 1
    def start(self, name: str) -> tuple[str, str]:
        """Returns (provider authorization URL, browser-binding cookie value)."""
        p = self._provider(name)
        state, nonce, verifier, binder = (secrets.token_urlsafe(24), secrets.token_urlsafe(24),
                                          secrets.token_urlsafe(48), secrets.token_urlsafe(24))
        now = int(time.time())
        with self.db.tx() as c:
            c.execute("INSERT INTO sso_states(state_hash, provider, nonce, verifier, binder_hash, "
                      "created, expires) VALUES (?,?,?,?,?,?,?)",
                      (_h(state), name, nonce, verifier, _h(binder), now, now + STATE_SECONDS))
        challenge = b64u(hashlib.sha256(verifier.encode()).digest())
        query = urlencode({"response_type": "code", "client_id": p.client_id,
                           "redirect_uri": self.redirect_uri(name), "scope": p.scope, "state": state,
                           "nonce": nonce, "code_challenge": challenge, "code_challenge_method": "S256",
                           **dict(p.auth_extra)})
        return f"{p.auth_url}?{query}", binder

    # ----- step 2
    def callback(self, name: str, params: dict, binder: str | None) -> str:
        """Verify everything and return a one-time exchange code. Raises SSOError."""
        p = self._provider(name)
        if params.get("error"):
            raise SSOError("cancelled" if params["error"] in ("access_denied", "user_cancelled_authorize")
                           else "provider", str(params["error"])[:80])
        code, state = params.get("code"), params.get("state")
        if not code or not state:
            raise SSOError("state", "missing code or state")
        now = int(time.time())
        with self.db.tx() as c:                                    # spend the state exactly once
            row = c.execute("SELECT * FROM sso_states WHERE state_hash=?", (_h(state),)).fetchone()
            ok = bool(row and row["provider"] == name and row["used_at"] is None
                      and row["expires"] >= now
                      and hmac.compare_digest(row["binder_hash"].encode(), _h(binder or "").encode()))
            if row:
                c.execute("UPDATE sso_states SET used_at=? WHERE state_hash=? AND used_at IS NULL",
                          (now, _h(state)))
        if not ok:
            raise SSOError("state", "unknown, reused, expired or foreign state")
        token_reply = self.http.post_form(p.token_url, {
            "grant_type": "authorization_code", "code": code, "client_id": p.client_id,
            "client_secret": p.secret(), "redirect_uri": self.redirect_uri(name),
            "code_verifier": row["verifier"]})
        id_token = token_reply.get("id_token") if isinstance(token_reply, dict) else None
        if not isinstance(id_token, str):
            raise SSOError("provider", "no id_token in the token response")
        claims = self._verify(p, id_token, row["nonce"])
        student, is_new = self.resolve(name, claims, params.get("user"))
        return self._issue_exchange(student, is_new)

    def _verify(self, p: Provider, id_token: str, nonce: str) -> dict:
        try:
            return verify_id_token(id_token, self._keys(p), issuers=p.issuers, audience=p.client_id,
                                   nonce=nonce)
        except SSOError as exc:
            if "unknown signing key" not in str(exc):
                raise
        return verify_id_token(id_token, self._keys(p, refresh=True), issuers=p.issuers,
                               audience=p.client_id, nonce=nonce)      # the provider rotated its keys

    def _keys(self, p: Provider, refresh: bool = False) -> dict:
        at, cached = self._jwks.get(p.jwks_url, (0.0, {}))
        if refresh or not cached or time.time() - at > JWKS_TTL:
            try:
                cached = self.http.get_json(p.jwks_url)
            except Exception as exc:
                raise SSOError("provider", "could not fetch the provider's signing keys") from exc
            self._jwks[p.jwks_url] = (time.time(), cached)
        return cached

    # ----- accounts
    def resolve(self, provider: str, claims: dict, apple_user: str | None = None) -> tuple[str, bool]:
        """(student id, created now?). Links to an existing account only on a VERIFIED email."""
        sub = claims["sub"]
        ident = self.db.one("SELECT student FROM sso_identities WHERE provider=? AND sub=?", (provider, sub))
        if ident and self.db.one("SELECT 1 FROM accounts WHERE id=?", (ident["student"],)):
            return ident["student"], False
        email = str(claims.get("email") or "").strip().lower()
        verified = claims.get("email_verified") in (True, "true", "True")
        if not email or not verified:
            raise SSOError("email_unverified", "the provider has not verified an email for this account")
        name = str(claims.get("name") or "")
        if not name and apple_user:
            try:
                n = json.loads(apple_user).get("name", {})
                name = f"{n.get('firstName', '')} {n.get('lastName', '')}".strip()
            except (ValueError, AttributeError):
                name = ""
        existing = self.db.one("SELECT id, pw_hash, email_verified_at FROM accounts WHERE email=?", (email,))
        if existing:
            first_link = (existing["pw_hash"] != UNUSABLE_HASH and not self.db.one(
                "SELECT 1 FROM sso_identities WHERE student=?", (existing["id"],)))
            unproven = not existing["email_verified_at"]
            with self.db.tx() as c:
                c.execute("INSERT INTO sso_identities(provider, sub, student, email) VALUES (?,?,?,?) "
                          "ON CONFLICT(provider, sub) DO UPDATE SET student=excluded.student, "
                          "email=excluded.email", (provider, sub, existing["id"], email))
                # the provider has just proved who owns this address
                c.execute("UPDATE accounts SET email_verified_at=COALESCE(email_verified_at, datetime('now')) "
                          "WHERE id=?", (existing["id"],))
                if first_link and unproven:
                    # Pre-registration takeover guard: the password was set by someone who never proved they own
                    # this address. Now that its owner has, that password stops working (they can set their own
                    # later with "Forgot password"), so the earlier registrant cannot sign back in.
                    c.execute("UPDATE accounts SET pw_hash=? WHERE id=?", (UNUSABLE_HASH, existing["id"]))
            if first_link:
                # a password account met its provider for the first time: whoever held a session on
                # this address before its owner proved it (a pre-registration) is signed out
                self.accounts.logout_all(existing["id"])
            return existing["id"], False
        student = self.accounts.create_sso_account(email, name[:80])
        with self.db.tx() as c:
            c.execute("INSERT INTO sso_identities(provider, sub, student, email) VALUES (?,?,?,?)",
                      (provider, sub, student, email))
        return student, True

    # ----- step 3
    def _issue_exchange(self, student: str, is_new: bool) -> str:
        code, now = secrets.token_urlsafe(24), int(time.time())
        with self.db.tx() as c:
            c.execute("INSERT INTO sso_exchanges(code_hash, student, is_new, created, expires) "
                      "VALUES (?,?,?,?,?)", (_h(code), student, int(is_new), now, now + EXCHANGE_SECONDS))
        return code

    def exchange(self, code: str) -> dict:
        now = int(time.time())
        with self.db.tx() as c:
            row = c.execute("SELECT * FROM sso_exchanges WHERE code_hash=?", (_h(code or ""),)).fetchone()
            ok = bool(row and row["used_at"] is None and row["expires"] >= now)
            if row:
                c.execute("UPDATE sso_exchanges SET used_at=? WHERE code_hash=? AND used_at IS NULL",
                          (now, _h(code)))
        if not ok:
            raise SSOError("state", "this sign-in link was already used or has expired")
        return {"student_id": row["student"], **self.accounts.issue_session(row["student"]),
                "created": bool(row["is_new"])}


def _h(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


__all__ = ["SSO", "SSOError", "REASONS", "verify_id_token", "configured"]
