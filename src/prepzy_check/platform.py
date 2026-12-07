"""Platform settings an admin changes in the CMS (v0.21): which exams are offered, and the admin overrides.

Stored as JSON in `cms_meta` under `platform_settings`, read at most every 5 seconds by every process, so the
student app, the marketing site and the CMS converge without a restart.

  disabled_exams          exam families that are switched off: sat, gre, gmat (maths sections only).
                          Student app: not offered at onboarding or in the pickers; starting practice, a mock
                          or setting a goal for it is refused (403). Marketing site: its hub answers 404 and
                          links and cards to it are hidden. Existing student data is kept, nothing is deleted.
  admin_override          an admin may publish a revision the validator flags (errors or warnings). Default on.
  admin_self_approve      an admin may publish a revision they wrote themselves (waives the two-person rule for
                          admins only). Default off.

Every change is audited (`platform.update`); every override is audited per revision (`content.override`).
"""

from __future__ import annotations

import json
import threading
import time
from typing import Any

META_KEY = "platform_settings"
REFRESH_SECONDS = 5.0
EXAM_FAMILIES = ("sat", "gre", "gmat")
EXAM_NAMES = {"sat": "SAT", "gre": "GRE", "gmat": "GMAT"}
# Exams removed from the product (maths-only web app). The public site treats them as switched off, so their hub
# pages answer 404 and links to them are hidden (disabled_exams below).
REMOVED_FAMILIES = ("act", "lsat", "ielts", "toefl")
DEFAULTS: dict[str, Any] = {"disabled_exams": [], "admin_override": True, "admin_self_approve": False}


class PlatformError(ValueError):
    pass


def family_of(x: str | None) -> str | None:
    """sat_math, sat_full, gre_quant, gmat_quant ... -> the exam family, or None."""
    head = str(x or "").lower().split("_", 1)[0]
    return head if head in EXAM_FAMILIES else None


class PlatformSettings:
    def __init__(self, store) -> None:
        self.db = store
        self._lock = threading.Lock()
        self._cached: dict[str, Any] = dict(DEFAULTS)
        self._read_at = 0.0

    def get(self, *, force: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            if not force and self._read_at and now - self._read_at < REFRESH_SECONDS:
                return self._cached
        data: dict[str, Any] = dict(DEFAULTS)
        try:
            row = self.db.one("SELECT value FROM cms_meta WHERE key=?", (META_KEY,))
            raw = json.loads(row["value"]) if row and row["value"] else {}
            if isinstance(raw, dict):
                data["disabled_exams"] = [e for e in EXAM_FAMILIES if e in (raw.get("disabled_exams") or [])]
                for k in ("admin_override", "admin_self_approve"):
                    if isinstance(raw.get(k), bool):
                        data[k] = raw[k]
                data["updated"], data["updated_by"] = raw.get("updated"), raw.get("updated_by")
        except Exception:                                   # noqa: BLE001 - no CMS tables or bad JSON: defaults
            pass
        with self._lock:
            self._cached, self._read_at = data, now
        return data

    def disabled(self) -> tuple[str, ...]:
        return tuple(self.get()["disabled_exams"])

    def is_open(self, exam_or_cartridge: str | None) -> bool:
        fam = family_of(exam_or_cartridge)
        return fam is None or fam not in self.get()["disabled_exams"]

    def view(self, cartridges: dict[str, Any] | None = None) -> dict[str, Any]:
        d = self.get(force=True)
        counts: dict[str, int] = {}
        for cid, cart in (cartridges or {}).items():
            fam = family_of(cid)
            if fam:
                counts[fam] = counts.get(fam, 0) + len(cart.questions)
        return {"exams": [{"id": e, "name": EXAM_NAMES[e], "enabled": e not in d["disabled_exams"],
                           "live_questions": counts.get(e, 0)} for e in EXAM_FAMILIES],
                "admin_override": d["admin_override"], "admin_self_approve": d["admin_self_approve"],
                "updated": d.get("updated"), "updated_by": d.get("updated_by")}

    def update(self, body: Any, staff_id: str) -> dict[str, Any]:
        if not isinstance(body, dict):
            raise PlatformError("the body must be a JSON object")
        unknown = set(body) - {"disabled_exams", "admin_override", "admin_self_approve"}
        if unknown:
            raise PlatformError(f"unknown setting: {', '.join(sorted(unknown))}")
        cur = self.get(force=True)
        new = {k: cur[k] for k in DEFAULTS}
        if "disabled_exams" in body:
            off = body["disabled_exams"]
            if not isinstance(off, list) or any(e not in EXAM_FAMILIES for e in off):
                raise PlatformError(f"disabled_exams must be a list of: {', '.join(EXAM_FAMILIES)}")
            if len(set(off)) >= len(EXAM_FAMILIES):
                raise PlatformError("at least one exam must stay enabled")
            new["disabled_exams"] = [e for e in EXAM_FAMILIES if e in off]
        for k in ("admin_override", "admin_self_approve"):
            if k in body:
                if not isinstance(body[k], bool):
                    raise PlatformError(f"{k} must be true or false")
                new[k] = body[k]
        new["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        new["updated_by"] = staff_id
        with self.db.tx() as c:
            c.execute("INSERT INTO cms_meta(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET "
                      "value=excluded.value", (META_KEY, json.dumps(new, sort_keys=True)))
        return self.get(force=True)


# The running app's settings, for modules built without a store (site_routes.py). Set by api.create_app.
_ACTIVE: PlatformSettings | None = None


def activate(settings: PlatformSettings | None) -> None:
    global _ACTIVE
    _ACTIVE = settings


def disabled_exams() -> tuple[str, ...]:
    """Switched-off exams for the public site: the CMS choice plus the exams removed from the product."""
    try:
        return (_ACTIVE.disabled() if _ACTIVE is not None else ()) + REMOVED_FAMILIES
    except Exception:                                       # noqa: BLE001 - the site must render regardless
        return REMOVED_FAMILIES
