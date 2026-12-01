"""CMS staff accounts and sessions (docs/48_CMS.md section 3). Separate from student accounts.

Sign-in is staged and the second factor is mandatory:

    password  ->  partial session, stage 'enroll' (no TOTP yet) or 'totp'   (10 minutes)
    TOTP code ->  full session                                               (12 h absolute, 60 min idle)

A partial session can do nothing except POST /v1/cms/auth/totp (and sign out): `session()` and
`current()` only accept stage 'full'. A full session whose account still carries
`must_change_password` is refused by `current()` / `require()` with 403 "change your password first",
except on the routes that pass `allow_pending_password=True` (/v1/cms/me, /v1/cms/auth/password,
sign-out), so every CMS route on every branch gets the gate without doing anything.

Sessions: a random token, stored only as its SHA-256. Sent by the browser as the HttpOnly, Secure,
SameSite=Strict cookie `prepzy_staff` (path /), or by API clients and tests as header `X-Staff-Token`.
The token is never put in a JSON body. A cookie-authenticated request that changes anything must also
carry header `X-CMS: 1` (a custom header a cross-site form cannot set), on top of SameSite=Strict.

TOTP (RFC 6238): HMAC-SHA1, 30-second steps, 6 digits, the current step +/- 1 accepted, and a step is
never accepted twice for the same account (`staff_users.totp_last_step`, advanced with a conditional
UPDATE so two concurrent requests cannot both spend one code).

Lockout: 5 failures (wrong password, unknown email, wrong code) per (account, client IP) pair, and 20 per
client IP across all accounts, within 15 minutes -> 429 with Retry-After. There is no account-wide counter:
a stranger can lock only their own address out of an account, never the staff member; and one address
cannot guess across many accounts. Locks and every failure are audited (ip and attempted email). Keys in `staff_login_failures` are SHA-256 hashes, rows purged after a
day (retention.py). Unknown emails spend the same scrypt work as a real check (`_burn_time`) and count
as failures, so neither timing nor lockout behaviour tells whether an address has an account.

The authenticator secret is returned once, by the sign-in that starts enrolment (stage "enroll"). After
enrolment no response carries it (sign-in answers stage "totp", staff views never include it).

TOTP secret at rest - choice and justification
-----------------------------------------------
The secret is encrypted with an AEAD built only from the standard library: encrypt-then-MAC with
HMAC-SHA256 as both the stream cipher (counter-mode keystream, block i = HMAC(k_enc, nonce || i)) and the
MAC (HMAC(k_mac, version || staff_id || nonce || ciphertext), 32-byte tag, constant-time compare).
k_enc and k_mac are independent 32-byte keys from HKDF-SHA256 (RFC 5869) over PREPZY_AUTH_SECRET with a
purpose label. With HMAC-SHA256 modelled as a PRF this is the standard generic composition (IND-CPA
stream cipher + SUF-CMA MAC, encrypt-then-MAC) and is IND-CCA2 / authenticated; the 128-bit random nonce
makes keystream reuse negligible for the handful of secrets stored. The staff id is bound in as
associated data, so a ciphertext copied onto another account's row does not decrypt.
Why not `cryptography`'s AES-GCM: it is an optional extra here (only SSO needs it). A format that
depends on whether an optional package happens to be importable could leave secrets written on one
host unreadable on another; one stdlib format on every host avoids that. Stored form: "v1." + base64url
(nonce 16 | ciphertext | tag 32). Rotating PREPZY_AUTH_SECRET makes stored secrets unreadable: staff then
re-enrol after `python -m prepzy_check.cms_admin reset-totp` or an admin reset (sign-in fails closed).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import struct
import time
import uuid
from dataclasses import dataclass
from urllib.parse import quote

from fastapi import HTTPException, Request

from prepzy_check.accounts import _burn_time, _hash, _verify
from prepzy_check.cms_roles import PermissionDenied, Staff, validate_role
from prepzy_check.db import Store

COOKIE = "prepzy_staff"
HEADER = "X-Staff-Token"
CSRF_HEADER = "X-CMS"
SESSION_SECONDS = 12 * 3600          # absolute lifetime
IDLE_SECONDS = 60 * 60               # idle timeout
PARTIAL_SECONDS = 10 * 60            # password accepted, second factor pending
PARTIAL_STAGES = ("enroll", "totp")
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

TOTP_STEP = 30
TOTP_DIGITS = 6
TOTP_WINDOW = 1
LOCK_MAX = 5                 # failures per (account, ip) in the window
LOCK_IP_MAX = 20             # failures per ip across all accounts
LOCK_WINDOW = 15 * 60
MIN_PASSWORD = 12
MAX_PASSWORD = 200
DEFAULT_ISSUER = "Prepzy CMS"


class StaffAuthError(Exception):
    pass


class StaffLocked(StaffAuthError):
    def __init__(self, retry_after: int) -> None:
        super().__init__("too many attempts: try again later")
        self.retry_after = max(1, int(retry_after))


class StaffConflict(StaffAuthError):
    """A guard refused the change (last admin)."""


class StaffForbidden(StaffAuthError):
    """A guard refused the change (acting on yourself)."""


@dataclass(frozen=True)
class SignInStep:
    """Result of the password step: a partial-session token and what the client must do next."""
    token: str
    stage: str                       # 'enroll' | 'totp'
    staff: Staff
    secret: str | None = None        # base32, enrolment only
    otpauth_uri: str | None = None   # enrolment only


def _sid_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _row_to_staff(row) -> Staff:
    return Staff(id=row["id"], email=row["email"], name=row["name"] or "", role=row["role"],
                 exams=tuple(json.loads(row["exams"] or "[]")))


# ---------------------------------------------------------------- TOTP (RFC 4226 / RFC 6238)
def hotp(key: bytes, counter: int, digits: int = TOTP_DIGITS, digest=hashlib.sha1) -> str:
    mac = hmac.new(key, struct.pack(">Q", counter), digest).digest()
    off = mac[-1] & 0x0F
    code = (struct.unpack(">I", mac[off:off + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(code).zfill(digits)


def totp(key: bytes, at: float, digits: int = TOTP_DIGITS, step: int = TOTP_STEP, digest=hashlib.sha1) -> str:
    return hotp(key, int(at) // step, digits, digest)


def b32_secret(raw: bytes) -> str:
    return base64.b32encode(raw).decode().rstrip("=")


def b32_decode(secret: str) -> bytes:
    s = secret.strip().replace(" ", "").upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def otpauth_uri(secret_b32: str, email: str, issuer: str) -> str:
    issuer = issuer.replace(":", " ")
    label = quote(issuer) + ":" + quote(email, safe="@")
    return (f"otpauth://totp/{label}?secret={secret_b32}&issuer={quote(issuer)}"
            f"&algorithm=SHA1&digits={TOTP_DIGITS}&period={TOTP_STEP}")


# ---------------------------------------------------------------- secret box (see module docstring)
def hkdf_sha256(ikm: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out, block, i = b"", b"", 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([i]), hashlib.sha256).digest()
        out += block
        i += 1
    return out[:length]


class SecretBox:
    VERSION = b"v1"

    def __init__(self, master: bytes) -> None:
        keys = hkdf_sha256(master, b"prepzy-cms", b"staff-totp-secret/v1", 64)
        self._enc, self._mac = keys[:32], keys[32:]

    def _stream(self, nonce: bytes, n: int) -> bytes:
        out = bytearray()
        i = 0
        while len(out) < n:
            out += hmac.new(self._enc, nonce + struct.pack(">I", i), hashlib.sha256).digest()
            i += 1
        return bytes(out[:n])

    def _tag(self, aad: bytes, nonce: bytes, ct: bytes) -> bytes:
        msg = self.VERSION + struct.pack(">I", len(aad)) + aad + nonce + ct
        return hmac.new(self._mac, msg, hashlib.sha256).digest()

    def seal(self, plaintext: bytes, aad: bytes) -> str:
        nonce = secrets.token_bytes(16)
        ct = bytes(a ^ b for a, b in zip(plaintext, self._stream(nonce, len(plaintext))))
        blob = nonce + ct + self._tag(aad, nonce, ct)
        return "v1." + base64.urlsafe_b64encode(blob).decode().rstrip("=")

    def open(self, sealed: str, aad: bytes) -> bytes:
        try:
            ver, body = sealed.split(".", 1)
            blob = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        except (ValueError, AttributeError) as exc:
            raise StaffAuthError("unreadable second-factor secret") from exc
        if ver != "v1" or len(blob) < 48:
            raise StaffAuthError("unreadable second-factor secret")
        nonce, ct, tag = blob[:16], blob[16:-32], blob[-32:]
        if not hmac.compare_digest(tag, self._tag(aad, nonce, ct)):
            raise StaffAuthError("unreadable second-factor secret")
        return bytes(a ^ b for a, b in zip(ct, self._stream(nonce, len(ct))))


def _master_secret() -> bytes:
    raw = os.environ.get("PREPZY_AUTH_SECRET", "").encode()
    if len(raw) >= 16:
        return raw
    if os.environ.get("PREPZY_ENV") == "production":
        raise RuntimeError("PREPZY_AUTH_SECRET (16+ chars) is required in production")
    return b""                      # caller substitutes a per-process random key (dev only)


def password_problem(new: str, email: str, current: str | None = None) -> str | None:
    """Why a staff password is unacceptable, or None."""
    if len(new) < MIN_PASSWORD:
        return f"staff passwords need at least {MIN_PASSWORD} characters"
    if len(new) > MAX_PASSWORD:
        return f"staff passwords can have at most {MAX_PASSWORD} characters"
    if current is not None and new == current:
        return "choose a password different from the current one"
    local = (email or "").split("@", 1)[0].lower()
    if len(local) >= 3 and local in new.lower():
        return "the password must not contain your email name"
    return None


def temporary_password() -> str:
    return secrets.token_urlsafe(15)          # 20 characters, ~120 bits


class StaffAuth:
    def __init__(self, store: Store, known_cartridges: set[str] | None = None) -> None:
        self.db = store
        self.known = set(known_cartridges or ())
        self.clock = time.time                 # tests may replace it
        self._box: SecretBox | None = None

    @property
    def issuer(self) -> str:
        return (os.environ.get("PREPZY_CMS_TOTP_ISSUER") or DEFAULT_ISSUER).strip()[:60] or DEFAULT_ISSUER

    def box(self) -> SecretBox:
        if self._box is None:
            # dev without a secret: random per process, so enrolments die on restart (reset-totp)
            self._box = SecretBox(_master_secret() or secrets.token_bytes(32))
        return self._box

    def _now(self) -> int:
        return int(self.clock())

    # ---------------------------------------------------------------- accounts
    def create_staff(self, email: str, password: str, role: str, exams: list[str] | None = None, *,
                     name: str = "", created_by: str | None = None,
                     must_change_password: bool = False) -> Staff:
        email = email.strip().lower()
        if "@" not in email or len(email) > 200:
            raise StaffAuthError("enter a valid email")
        problem = password_problem(password, email)
        if problem:
            raise StaffAuthError(problem)
        role, scope = validate_role(role, list(exams or []), self.known)
        sid = "stf_" + uuid.uuid4().hex[:16]
        with self.db.tx() as conn:
            if conn.execute("SELECT 1 FROM staff_users WHERE email=?", (email,)).fetchone():
                raise StaffAuthError("a staff account with that email exists")
            conn.execute("INSERT INTO staff_users(id, email, name, pw_hash, role, exams, created_by, "
                         "must_change_password) VALUES (?,?,?,?,?,?,?,?)",
                         (sid, email, name.strip()[:120], _hash(password), role, json.dumps(list(scope)),
                          created_by, 1 if must_change_password else 0))
        self.audit(created_by or "system", "staff.create", detail=f"{sid} role={role} exams={','.join(scope)}")
        return self.get(sid)

    def get(self, staff_id: str) -> Staff:
        return _row_to_staff(self._row(staff_id))

    def _row(self, staff_id: str):
        with self.db.tx() as conn:
            row = conn.execute("SELECT * FROM staff_users WHERE id=?", (staff_id,)).fetchone()
        if not row:
            raise StaffAuthError("no such staff member")
        return row

    def admin_view(self, staff_id: str) -> dict:
        return _admin_view(self._row(staff_id))

    def list_staff(self) -> list[dict]:
        rows = self.db.all("SELECT * FROM staff_users ORDER BY active DESC, role, email")
        return [_admin_view(r) for r in rows]

    def update_staff(self, actor: str, staff_id: str, *, name: str | None = None, role: str | None = None,
                     exams: list[str] | None = None, active: bool | None = None) -> dict:
        """Change name/role/exams/active. Nobody changes their own role, scope or active flag; the last
        active admin keeps the role. A role, scope or active change revokes that person's sessions."""
        with self.db.tx() as conn:
            row = conn.execute("SELECT * FROM staff_users WHERE id=?", (staff_id,)).fetchone()
            if not row:
                raise StaffAuthError("no such staff member")
            old_role, old_exams = row["role"], tuple(json.loads(row["exams"] or "[]"))
            new_role = role if role is not None else old_role
            if role is not None or exams is not None:
                scope_in = list(exams) if exams is not None else list(old_exams)
                new_role, new_exams = validate_role(new_role, scope_in, self.known)
            else:
                new_exams = old_exams
            new_active = bool(row["active"]) if active is None else bool(active)
            access_change = (new_role != old_role or new_exams != old_exams
                             or new_active != bool(row["active"]))
            if access_change and actor == staff_id:
                raise StaffForbidden("you cannot change your own role, exams or active flag")
            if (old_role in ("admin", "owner") and row["active"]
                    and (new_role not in ("admin", "owner") or not new_active)):
                n = conn.execute("SELECT COUNT(*) AS n FROM staff_users WHERE role IN ('admin','owner') AND active=1"
                                 ).fetchone()["n"]
                if n <= 1:
                    raise StaffConflict("the last active admin cannot be demoted or deactivated")
            new_name = row["name"] if name is None else name.strip()[:120]
            conn.execute("UPDATE staff_users SET name=?, role=?, exams=?, active=? WHERE id=?",
                         (new_name, new_role, json.dumps(list(new_exams)), 1 if new_active else 0, staff_id))
            if access_change:
                conn.execute("UPDATE staff_sessions SET revoked=1, revoked_at=? WHERE staff_id=? AND revoked=0",
                             (self._now(), staff_id))
        changes = []
        if new_name != row["name"]:
            changes.append("name")
        if new_role != old_role:
            changes.append(f"role {old_role}->{new_role}")
        if new_exams != old_exams:
            changes.append(f"exams {','.join(old_exams)}->{','.join(new_exams)}")
        if new_active != bool(row["active"]):
            changes.append(f"active {int(bool(row['active']))}->{int(new_active)}")
        self.audit(actor, "staff.update", detail=f"{staff_id} " + ("; ".join(changes) or "no change")
                   + ("; sessions revoked" if access_change else ""))
        return self.admin_view(staff_id)

    def reset_staff(self, actor: str, staff_id: str) -> tuple[str, dict]:
        """New temporary password, must change it, TOTP cleared (re-enrol), every session revoked."""
        if actor == staff_id:
            raise StaffForbidden("reset your own password with POST /v1/cms/auth/password")
        row = self._row(staff_id)
        temp = temporary_password()
        with self.db.tx() as conn:
            conn.execute("UPDATE staff_users SET pw_hash=?, must_change_password=1, totp_secret=NULL, "
                         "totp_enabled=0, totp_last_step=0 WHERE id=?", (_hash(temp), row["id"]))
            conn.execute("UPDATE staff_sessions SET revoked=1, revoked_at=? WHERE staff_id=? AND revoked=0",
                         (self._now(), row["id"]))
        self.audit(actor, "staff.reset", detail=f"{staff_id} password and second factor reset; sessions revoked")
        return temp, self.admin_view(staff_id)

    def reset_totp(self, actor: str, staff_id: str) -> None:
        with self.db.tx() as conn:
            conn.execute("UPDATE staff_users SET totp_secret=NULL, totp_enabled=0, totp_last_step=0 WHERE id=?",
                         (staff_id,))
            conn.execute("UPDATE staff_sessions SET revoked=1, revoked_at=? WHERE staff_id=? AND revoked=0",
                         (self._now(), staff_id))
        self.audit(actor, "staff.reset_totp", detail=f"{staff_id} second factor cleared; sessions revoked")

    def active_admins(self) -> int:
        return self.db.one("SELECT COUNT(*) AS n FROM staff_users WHERE role='admin' AND active=1")["n"]

    # ---------------------------------------------------------------- lockout
    # Three counters, all hashed. A failure counts against:
    #   pair  (account, ip)  LOCK_MAX      - one attacker locks only their own address out of that account, so a
    #                                        stranger can never lock staff out of their own account;
    #   ip    (all accounts) LOCK_IP_MAX   - one address cannot guess across many accounts;
    # and the lock for a request is checked on the pair and the ip, never on the account alone.
    @staticmethod
    def _keys(email: str, ip: str) -> list[tuple[str, int]]:
        h = lambda s: hashlib.sha256(s.encode()).hexdigest()      # noqa: E731
        e = (email or "").strip().lower()
        keys = [("p:" + h(e + "|" + (ip or "")), LOCK_MAX)]
        if ip:
            keys.append(("i:" + h(ip), LOCK_IP_MAX))
        return keys

    def _locked_for(self, keys: list[tuple[str, int]]) -> int:
        """Seconds until the lock lifts (0 = not locked)."""
        now = self._now()
        wait = 0
        for key, limit in keys:
            rows = self.db.all("SELECT at FROM staff_login_failures WHERE key=? AND at>? ORDER BY at DESC",
                               (key, now - LOCK_WINDOW))
            if len(rows) >= limit:
                wait = max(wait, rows[limit - 1]["at"] + LOCK_WINDOW - now)
        return wait

    def _check_lock(self, email: str, ip: str) -> None:
        wait = self._locked_for(self._keys(email, ip))
        if wait > 0:
            raise StaffLocked(wait)

    def _fail(self, email: str, ip: str, staff_id: str, what: str) -> None:
        now = self._now()
        keys = self._keys(email, ip)
        locked_now = False
        with self.db.tx() as conn:
            for key, limit in keys:
                conn.execute("INSERT INTO staff_login_failures(key, at) VALUES (?,?)", (key, now))
                n = conn.execute("SELECT COUNT(*) AS n FROM staff_login_failures WHERE key=? AND at>?",
                                 (key, now - LOCK_WINDOW)).fetchone()["n"]
                locked_now = locked_now or n == limit
        # an unknown address is not written down: it may be a password typed into the wrong box
        who = (email or "").strip().lower()[:120] if staff_id else "unknown"
        self.audit(staff_id or "unknown", "auth.failure",
                   detail=f"{what}; account {staff_id or 'unknown'}; email {who}; ip {ip or 'unknown'}")
        if locked_now:
            self.audit(staff_id or "unknown", "auth.locked",
                       detail=f"email {who}; ip {ip or 'unknown'}; for {LOCK_WINDOW // 60} minutes")

    def _clear_failures(self, email: str, ip: str = "") -> None:
        with self.db.tx() as conn:
            conn.execute("DELETE FROM staff_login_failures WHERE key=?", (self._keys(email, ip)[0][0],))

    # ---------------------------------------------------------------- sign-in
    def sign_in(self, email: str, password: str, ip: str = "") -> SignInStep:
        """Password step -> partial session. Raises StaffLocked (429) or StaffAuthError (401)."""
        email = (email or "").strip().lower()
        self._check_lock(email, ip)
        with self.db.tx() as conn:
            row = conn.execute("SELECT * FROM staff_users WHERE email=?", (email,)).fetchone()
        if not row:
            _burn_time(password)
            self._fail(email, ip, "", "password (unknown email)")
            raise StaffAuthError("email or password is wrong")
        if not _verify(password, row["pw_hash"]) or not row["active"]:
            self._fail(email, ip, row["id"], "password" if row["active"] else "password (inactive account)")
            raise StaffAuthError("email or password is wrong")
        staff = _row_to_staff(row)
        if row["totp_enabled"] and row["totp_secret"]:
            token = self._open_session(row["id"], stage="totp")
            self.audit(row["id"], "auth.password_ok", detail="stage=totp")
            return SignInStep(token, "totp", staff)
        raw = secrets.token_bytes(20)
        sealed = self.box().seal(raw, row["id"].encode())
        with self.db.tx() as conn:
            conn.execute("UPDATE staff_users SET totp_secret=?, totp_enabled=0, totp_last_step=0 WHERE id=?",
                         (sealed, row["id"]))
        token = self._open_session(row["id"], stage="enroll")
        self.audit(row["id"], "auth.password_ok", detail=f"stage=enroll; new authenticator secret issued (shown once); ip {ip or 'unknown'}")
        b32 = b32_secret(raw)
        return SignInStep(token, "enroll", staff, b32, otpauth_uri(b32, email, self.issuer))

    def verify_totp(self, token: str, code: str, ip: str = "") -> tuple[str, Staff, bool]:
        """Second step: a partial session + a valid code -> (full token, staff, must_change_password).
        The partial session is spent either way only on success; failures count towards the lockout."""
        now = self._now()
        s, u = self._rows(token)
        if s["stage"] not in PARTIAL_STAGES:
            raise StaffAuthError("sign in")
        self._check_lock(u["email"], ip)
        clean = (code or "").replace(" ", "")
        step = None
        if clean.isdigit() and len(clean) == TOTP_DIGITS and u["totp_secret"]:
            try:
                key = self.box().open(u["totp_secret"], u["id"].encode())
            except StaffAuthError:
                key = None
            if key:
                cur = now // TOTP_STEP
                for st in range(cur - TOTP_WINDOW, cur + TOTP_WINDOW + 1):
                    if st > u["totp_last_step"] and hmac.compare_digest(hotp(key, st), clean):
                        step = st
                        break
        if step is not None:
            with self.db.tx() as conn:
                won = conn.execute("UPDATE staff_users SET totp_last_step=?, totp_enabled=1 "
                                   "WHERE id=? AND totp_last_step<? AND active=1",
                                   (step, u["id"], step)).rowcount
                if won:
                    conn.execute("UPDATE staff_sessions SET revoked=1, revoked_at=? WHERE sid_hash=?",
                                 (now, s["sid_hash"]))
            if not won:
                step = None
        if step is None:
            self._fail(u["email"], ip, u["id"], "code")
            raise StaffAuthError("that code is not valid")
        self._clear_failures(u["email"], ip)
        full = self._open_session(u["id"], stage="full")
        with self.db.tx() as conn:
            conn.execute("UPDATE staff_users SET last_login=datetime('now') WHERE id=?", (u["id"],))
        if s["stage"] == "enroll":
            self.audit(u["id"], "auth.totp_enrolled")
        self.audit(u["id"], "auth.sign_in")
        return full, _row_to_staff(u), bool(u["must_change_password"])

    def change_password(self, token: str, current: str, new: str, ip: str = "") -> None:
        """Signed-in change; clears must_change_password and revokes every other session."""
        s, u = self._rows(token)
        if s["stage"] != "full":
            raise StaffAuthError("sign in")
        self._check_lock(u["email"], ip)
        if not _verify(current or "", u["pw_hash"]):
            self._fail(u["email"], ip, u["id"], "password (change)")
            raise StaffAuthError("the current password is wrong")
        problem = password_problem(new or "", u["email"], current)
        if problem:
            raise ValueError(problem)
        with self.db.tx() as conn:
            conn.execute("UPDATE staff_users SET pw_hash=?, must_change_password=0 WHERE id=?",
                         (_hash(new), u["id"]))
            conn.execute("UPDATE staff_sessions SET revoked=1, revoked_at=? "
                         "WHERE staff_id=? AND sid_hash<>? AND revoked=0", (self._now(), u["id"], s["sid_hash"]))
        self.audit(u["id"], "auth.password_changed", detail="other sessions revoked")

    # ---------------------------------------------------------------- sessions
    def _open_session(self, staff_id: str, stage: str = "full") -> str:
        token = secrets.token_urlsafe(32)
        now = self._now()
        life = SESSION_SECONDS if stage == "full" else PARTIAL_SECONDS
        with self.db.tx() as conn:
            conn.execute("INSERT INTO staff_sessions(sid_hash, staff_id, stage, created, expires, last_seen) "
                         "VALUES (?,?,?,?,?,?)", (_sid_hash(token), staff_id, stage, now, now + life, now))
        return token

    def _rows(self, token: str):
        """(session row, user row) for a live session of any stage, or StaffAuthError."""
        if not token or len(token) > 200:
            raise StaffAuthError("sign in")
        now = self._now()
        with self.db.tx() as conn:
            s = conn.execute("SELECT * FROM staff_sessions WHERE sid_hash=?", (_sid_hash(token),)).fetchone()
            if not s or s["revoked"] or s["expires"] < now or s["last_seen"] + IDLE_SECONDS < now:
                raise StaffAuthError("sign in")
            u = conn.execute("SELECT * FROM staff_users WHERE id=?", (s["staff_id"],)).fetchone()
            if not u or not u["active"]:
                raise StaffAuthError("sign in")
            conn.execute("UPDATE staff_sessions SET last_seen=? WHERE sid_hash=?", (now, s["sid_hash"]))
        return s, u

    def session(self, token: str, *, stage: str = "full") -> Staff:
        """The staff member behind a live session at `stage`, or StaffAuthError."""
        s, u = self._rows(token)
        if s["stage"] != stage:
            raise StaffAuthError("sign in")
        return _row_to_staff(u)

    def sign_out(self, token: str) -> None:
        with self.db.tx() as conn:
            conn.execute("UPDATE staff_sessions SET revoked=1, revoked_at=? WHERE sid_hash=? AND revoked=0",
                         (self._now(), _sid_hash(token)))

    def revoke_all(self, staff_id: str) -> None:
        with self.db.tx() as conn:
            conn.execute("UPDATE staff_sessions SET revoked=1, revoked_at=? WHERE staff_id=? AND revoked=0",
                         (self._now(), staff_id))

    # ---------------------------------------------------------------- audit
    def audit(self, staff_id: str, action: str, cartridge: str = "", item_id: str = "",
              detail: str = "") -> None:
        with self.db.tx() as conn:
            conn.execute("INSERT INTO cms_audit(staff_id, action, cartridge, item_id, detail) VALUES (?,?,?,?,?)",
                         (staff_id, action, cartridge, item_id, detail[:1000]))

    # ---------------------------------------------------------------- request dependency
    def token_of(self, request: Request) -> tuple[str, bool]:
        """(token, came_from_cookie)."""
        header = request.headers.get(HEADER)
        if header:
            return header, False
        return request.cookies.get(COOKIE, ""), True

    def check_csrf(self, request: Request, from_cookie: bool) -> None:
        if from_cookie and request.method not in SAFE_METHODS and request.headers.get(CSRF_HEADER) != "1":
            raise HTTPException(status_code=403, detail="missing X-CMS header")

    def current(self, request: Request, *, allow_pending_password: bool = False) -> Staff:
        """Full-stage staff session (401), CSRF header for cookie writes (403), and the
        must-change-password gate (403) unless the route opts out."""
        token, from_cookie = self.token_of(request)
        try:
            s, u = self._rows(token)
            if s["stage"] != "full":
                raise StaffAuthError("sign in")
        except StaffAuthError as exc:
            raise HTTPException(status_code=401, detail="staff sign-in required") from exc
        self.check_csrf(request, from_cookie)
        if u["must_change_password"] and not allow_pending_password:
            raise HTTPException(status_code=403, detail="change your password first")
        return _row_to_staff(u)

    def require(self, request: Request, permission: str, cartridge: str | None = None, *,
                allow_pending_password: bool = False) -> Staff:
        """The one gate every CMS route calls: signed in (401), allowed (403)."""
        staff = self.current(request, allow_pending_password=allow_pending_password)
        try:
            staff.require(permission, cartridge)
        except PermissionDenied as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        return staff

    def must_change_password(self, staff_id: str) -> bool:
        return bool(self._row(staff_id)["must_change_password"])


def _admin_view(row) -> dict:
    return {"id": row["id"], "email": row["email"], "name": row["name"] or "", "role": row["role"],
            "exams": json.loads(row["exams"] or "[]"), "active": bool(row["active"]),
            "totp_enabled": bool(row["totp_enabled"]), "must_change_password": bool(row["must_change_password"]),
            "created": row["created"], "created_by": row["created_by"], "last_login": row["last_login"]}
