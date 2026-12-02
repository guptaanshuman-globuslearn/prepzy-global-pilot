"""Marketing copy that staff can change in the CMS, with one default per string and one place that serves it.

The generated pages carry the token {{COPY:key}} (and the contact email is replaced wherever it appears), so the home page,
every exam page, the legal pages and the llms files all show the same wording. The defaults live here and are what the
static build renders, so `build_site.py --check` stays deterministic. A staff edit is a change request that a DIFFERENT
person approves (kind `marketing_copy`, permission `marketing.edit`); once approved it is stored in cms_meta under
`marketing_copy` (with the previous value kept for rollback) and the page cache is flushed.

Claims guard: copy that states a result (a percentage, a score gain, "guarantee", "official", "best", "#1", an accuracy
figure) is refused here. Those claims belong to the claims registry with its evidence, not to a free-text field.
"""
from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass

META_KEY = "marketing_copy"
KIND = "marketing_copy"


class CopyError(ValueError):
    pass


@dataclass(frozen=True)
class Block:
    key: str
    label: str
    default: str
    max_len: int
    where: str
    literal: bool = False          # True: the default is replaced wherever it appears (used for the contact email)


_BLOCKS = (
    # T3 (freeze brief): the headline is a student problem, not a result; it promises nothing that is not measured
    Block("hero_heading", "Home: headline", "Stop repeating the same maths mistake.", 90, "Home page, top"),
    Block("pilot_line", "Home: pilot line",
          "Join the pilot: from 1 December, SAT, GRE and GMAT students can sign up and help us test Prepzy.",
          200, "Home page, top"),
    Block("hero_lede", "Home: sentence under the headline",
          "Prepzy marks the first line it can prove false. When it can, it names the mistake; when it can't, it says so. "
          "Then fresh questions until you beat it.", 260, "Home page, top"),
    Block("footer_tagline", "Footer: one-line description", "Type your working. We mark the first line we can prove false.",
          140, "Every page footer"),
    Block("final_cta_heading", "Closing call to action: heading", "Check your own working today", 80, "Home page, bottom"),
    Block("final_cta_lede", "Closing call to action: sentence",
          "Free daily practice and working checks, no card needed. Upgrade only if you want more.", 200, "Home page, bottom"),
    # 1 Dec 2026 (owner request): the "Request a demo" section above the closing call to action (site_home.demo_request_html)
    Block("demo_heading", "Request a demo: heading", "See Prepzy on your exam", 80, "Home page, above the closing call to action"),
    Block("demo_lede", "Request a demo: sentence",
          "Tell us who you are and which exam you care about. We will email you to arrange a short walk-through of "
          "the working check.", 220, "Home page, above the closing call to action"),
    Block("demo_button", "Request a demo: button", "Request a demo", 40, "Home page, above the closing call to action"),
    Block("contact_email", "Contact and grievance email", "contact@prepzy.ai", 120, "Every page, legal pages, llms files",
          literal=True),
)
REGISTRY = {b.key: b for b in _BLOCKS}

_BANNED = (
    (re.compile(r"\d\s*%|percent", re.I), "a percentage"),
    (re.compile(r"guarante", re.I), "a guarantee"),
    (re.compile(r"\b(?:official|officially)\b", re.I), "the word official"),
    (re.compile(r"\b(?:best|#\s*1|number one|no\.?\s*1|top-rated|leading)\b", re.I), "a ranking claim"),
    (re.compile(r"\b(?:accura\w*|score (?:gain|increase|improvement))\b|\+\s*\d+\s*points?", re.I), "an accuracy or score claim"),
    (re.compile(r"<|>|{{|}}|javascript:", re.I), "markup"),
)
_EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

_lock = threading.Lock()
_store = None
_loaded_at = 0.0
REFRESH_SECONDS = 5.0
_values: dict[str, str] = {}
_version = 0


def check(key: str, value) -> str:
    b = REGISTRY.get(key)
    if b is None:
        raise CopyError(f"{key} is not an editable block")
    if not isinstance(value, str) or not value.strip():
        raise CopyError(f"{key}: text is required")
    v = " ".join(value.split())
    if len(v) > b.max_len:
        raise CopyError(f"{key}: at most {b.max_len} characters")
    if key == "contact_email":
        if not _EMAIL.match(v):
            raise CopyError("contact_email: not a valid email address")
        return v
    for rx, what in _BANNED:
        if rx.search(v):
            raise CopyError(f"{key}: contains {what}; claims like that go through the claims registry, not free text")
    return v


def attach(store) -> None:
    """Give this process the store so it can pick up copy another process published (read at most every 5 s)."""
    global _store
    _store = store
    load(store)


def _maybe_refresh() -> None:
    global _loaded_at
    if _store is not None and time.monotonic() - _loaded_at > REFRESH_SECONDS:
        _loaded_at = time.monotonic()
        try:
            before = dict(_values)
            _read(_store)
            if before != _values:
                _bump()
        except Exception:                 # noqa: BLE001  a read failure keeps what is live
            pass


def get(key: str) -> str:
    _maybe_refresh()
    with _lock:
        return _values.get(key, REGISTRY[key].default)


def version() -> int:
    return _version


def _bump() -> None:
    global _version
    _version += 1


def load(store) -> None:
    """Read the published overrides (called at start-up and after every publish)."""
    _read(store)
    _bump()


def _read(store) -> None:
    row = store.one("SELECT value FROM cms_meta WHERE key=?", (META_KEY,))
    data = json.loads(row["value"]) if row and row["value"] else {}
    with _lock:
        _values.clear()
        for k, v in (data.get("current") or {}).items():
            if k in REGISTRY:
                try:
                    _values[k] = check(k, v)
                except CopyError:
                    pass                      # a stored value that no longer passes the guard falls back to the default


def publish(store, changes: dict[str, str], rollback: bool = False) -> dict:
    """Store checked values; keep the previous set so it can be rolled back. Returns what is now live."""
    clean = {k: check(k, v) for k, v in changes.items()}
    with store.tx() as c:
        row = c.execute("SELECT value FROM cms_meta WHERE key=?", (META_KEY,)).fetchone()
        data = json.loads(row[0]) if row and row[0] else {}
        cur = dict(data.get("current") or {})
        if rollback:
            new = dict(data.get("previous") or {})
            data = {"current": new, "previous": cur}
        else:
            new = {**cur, **clean}
            data = {"current": new, "previous": cur}
        c.execute("INSERT INTO cms_meta(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                  (META_KEY, json.dumps(data, sort_keys=True)))
    load(store)
    return dict(data["current"])


def apply_to_text(text: str) -> str:
    """Fill {{COPY:key}} tokens and replace literal defaults, using the published values."""
    _maybe_refresh()
    for k, b in REGISTRY.items():
        v = get(k)
        text = text.replace("{{COPY:" + k + "}}", _esc(v) if not b.literal else v)
        if b.literal and v != b.default:
            text = text.replace(b.default, v)
    return text


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#x27;")


def tok(key: str) -> str:
    """The token the static build writes in place of the text (filled per request by apply_to_text)."""
    if key not in REGISTRY:
        raise CopyError(f"{key} is not an editable block")
    return "{{COPY:" + key + "}}"
