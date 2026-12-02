"""Feature flags (brief 8.2, owner decision D8): on/off, per exam, per plan and a cohort percentage, changed from the
CMS with an audit entry and effective within REFRESH_SECONDS, like the usage limits (same cms_meta store).

A student's cohort bucket is a stable hash of (flag, student) into 0-99, so raising 5% -> 25% -> 100% keeps everyone
who already had the feature. `transcription_v2` follows the approved staged rollout and pauses itself when the
95% Wilson upper bound of the line-correction rate (lines students had to correct / lines read) is above the
threshold: a paused flag serves nobody until staff resume it.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import threading
import time
from typing import Any

log = logging.getLogger("prepzy.flags")
META_KEY = "feature_flags"
REFRESH_SECONDS = 5.0
STAGES = {"transcription_v2": (0, 5, 25, 100), "checker_v2": (0, 5, 25, 100)}
DEFAULTS: dict[str, dict[str, Any]] = {
    "transcription_v2": {"on": False, "percent": 0, "exams": [], "plans": [], "paused": False,
                         "pause_threshold": 0.15, "min_lines": 200,
                         "label": "Handwriting review (transcription V2): staged 5% -> 25% -> 100%"},
    "writing_pad_repair": {"on": True, "percent": 100, "exams": [], "plans": [], "paused": False,
                           "label": "Repair step on the writing pad"},
    "assistant": {"on": True, "percent": 100, "exams": [], "plans": [], "paused": False,
                  "label": "Ask Prepzy assistant"},
    "checker_v2": {"on": False, "percent": 0, "exams": [], "plans": [], "paused": False,
                   "label": "Checker v2 for typed questions not in the bank (models parse, code proves)"},
    "guided_solve": {"on": True, "percent": 100, "exams": [], "plans": [], "paused": False,
                     "label": "Solve it step by step"},
    # backlog section 5 (personal.py): change learning behaviour or Today, so OFF until staff turn them on. Routes ask
    # `enabled` (never `allows`), so an unconfigured flag serves nobody in every environment.
    "mistake_spacing": {"on": False, "percent": 0, "exams": [], "plans": [], "paused": False,
                        "label": "Retention checks for fixed mistakes at 1, 3, 7, 21 days (a miss steps back)"},
    "today_rules": {"on": False, "percent": 0, "exams": [], "plans": [], "paused": False,
                    "label": "Today plan rules: recurring mistakes first, under-10-minute version, mistake-type advice"},
    "memory_reset": {"on": False, "percent": 0, "exams": [], "plans": [], "paused": False,
                     "label": "Students can reset what Prepzy remembers"},
}


def env_alert_sender(subject: str, body: str) -> None:
    """Tell the operator that a monitor acted, by e-mail to PREPZY_ALERT_EMAIL through the app's mail settings.
    An alert only: no step waits for a reply. Unset address: the alert is logged and nothing else happens."""
    to = (os.environ.get("PREPZY_ALERT_EMAIL") or "").strip()
    if not to:
        log.warning("flag alert not e-mailed (PREPZY_ALERT_EMAIL is not set): %s", subject)
        return
    from prepzy_check.notifications import Mailer       # imported here: notifications must not import flags at load
    mailer = Mailer()
    mailer.send(to, subject, body, kind="ops_alert")
    mailer.flush()


class FlagError(ValueError):
    pass


def bucket(flag: str, student: str) -> int:
    return int(hashlib.sha256(f"{flag}:{student}".encode()).hexdigest()[:8], 16) % 100


def wilson_upper(k: int, n: int, z: float = 1.959964) -> float:
    if n <= 0:
        return 1.0
    p = k / n
    d = 1 + z * z / n
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return min(1.0, (centre + half) / d)


class Flags:
    def __init__(self, store, alert_sender=None) -> None:
        self.db = store
        self.alert_sender = alert_sender            # (subject, body) -> None; default: e-mail to PREPZY_ALERT_EMAIL
        self._lock = threading.Lock()
        self._cached: dict[str, Any] = {}
        self._read_at = 0.0

    def _stored(self, force: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            if not force and self._read_at and now - self._read_at < REFRESH_SECONDS:
                return self._cached
        try:
            row = self.db.one("SELECT value FROM cms_meta WHERE key=?", (META_KEY,))
            data = json.loads(row["value"]) if row and row["value"] else {}
        except Exception:                                   # noqa: BLE001 - no CMS table yet: defaults
            data = {}
        with self._lock:
            self._cached, self._read_at = (data if isinstance(data, dict) else {}), now
        return self._cached

    def get(self, name: str) -> dict[str, Any]:
        if name not in DEFAULTS:
            raise FlagError(f"unknown flag {name}")
        over = self._stored().get(name)
        return {**DEFAULTS[name], **(over if isinstance(over, dict) else {})}

    def configured(self, name: str) -> bool:
        """Whether staff have set this flag in the CMS (before that, a deployment switch such as
        PREPZY_TRANSCRIPTION_V2 decides on its own)."""
        return isinstance(self._stored().get(name), dict)

    def allows(self, name: str, student: str | None, **kw) -> bool:
        """The rollout check used by routes. Outside production an unconfigured flag does not restrict anything
        (the deployment switch decides on its own, as in development and tests). In production a staged flag
        (STAGES) that staff have not set in the CMS serves nobody: otherwise setting the deployment switch before
        the flag would give the feature to every student with no automatic pause (pilot smoke test, finding 1)."""
        if not self.configured(name):
            return not (name in STAGES and os.environ.get("PREPZY_ENV") == "production")
        return self.enabled(name, student, **kw)

    def allows_any(self, name: str, student: str | None, exams, **kw) -> bool:
        """`allows` for at least one of `exams`: what the app shell asks before it offers the feature at all
        (the upload route still checks the exact exam)."""
        return any(self.allows(name, student, exam=e, **kw) for e in exams)

    def enabled(self, name: str, student: str | None = None, *, exam: str | None = None,
                plan: str | None = None) -> bool:
        f = self.get(name)
        if not f["on"] or f.get("paused"):
            return False
        if f["exams"] and exam not in f["exams"]:
            return False
        if f["plans"] and plan not in f["plans"]:
            return False
        if f["percent"] >= 100:
            return True
        return student is not None and bucket(name, student) < f["percent"]

    def for_student(self, student: str, *, exam: str | None = None, plan: str | None = None) -> dict[str, bool]:
        return {n: self.enabled(n, student, exam=exam, plan=plan) for n in DEFAULTS}

    def view(self) -> dict[str, Any]:
        stored = self._stored(force=True)
        return {"flags": {n: self.get(n) for n in DEFAULTS}, "stages": {k: list(v) for k, v in STAGES.items()},
                "updated": stored.get("updated"), "updated_by": stored.get("updated_by"),
                "note": "Changes apply within 5 seconds. A paused flag serves nobody until it is resumed."}

    def update(self, body: Any, staff_id: str) -> dict[str, Any]:
        if not isinstance(body, dict):
            raise FlagError("the body must be a JSON object")
        stored = dict(self._stored(force=True))
        for name, raw in body.items():
            if name not in DEFAULTS:
                raise FlagError(f"unknown flag {name}")
            if not isinstance(raw, dict):
                raise FlagError(f"{name} must be an object")
            cur = self.get(name)
            if name == "checker_v2":
                self._guard_checker_v2(cur, raw)
            for k, v in raw.items():
                if k == "on" or k == "paused":
                    if not isinstance(v, bool):
                        raise FlagError(f"{name}.{k} must be true or false")
                elif k == "percent":
                    if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 100:
                        raise FlagError(f"{name}.percent must be 0-100")
                    if name in STAGES and v not in STAGES[name]:
                        raise FlagError(f"{name}.percent must be one of the approved stages {STAGES[name]}")
                elif k in ("exams", "plans"):
                    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                        raise FlagError(f"{name}.{k} must be a list of names")
                elif k == "pause_threshold" and name == "transcription_v2":
                    if not isinstance(v, (int, float)) or not 0 < v < 1:
                        raise FlagError("pause_threshold must be between 0 and 1")
                else:
                    raise FlagError(f"{name}: {k} cannot be set")
                cur[k] = v
            if name in STAGES and raw.get("percent") is not None:
                was = self.get(name)["percent"]
                order = STAGES[name]
                if order.index(raw["percent"]) > order.index(was) + 1:
                    raise FlagError(f"{name}: raise one stage at a time ({was}% -> next stage)")
            stored[name] = {k: cur[k] for k in cur if k != "label"}
            if raw.get("percent") is not None and raw["percent"] != self.get(name)["percent"]:
                stored[name]["stage_set_at"] = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())
        stored["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        stored["updated_by"] = staff_id
        self._save(stored)
        return self.view()

    # ------------------------------------------------------------ Checker v2: the automatic kill switch (docs/59 s.9)
    def checker_v2_open_errors(self) -> dict[str, int]:
        """Unresolved reviewed outcomes: a wrong verdict (said incorrect, working was right) or a false alarm (said
        correct, working was wrong). Zero is the only acceptable value (owner decision D13)."""
        try:
            rows = self.db.all("SELECT outcome, COUNT(*) AS n FROM checker_v2_audit WHERE resolved=0 AND "
                               "outcome IN ('wrong_verdict','false_alarm') GROUP BY outcome")
        except Exception:                                   # noqa: BLE001 - no table yet: nothing reviewed
            rows = []
        got = {r["outcome"]: int(r["n"]) for r in rows}
        return {"wrong_verdict": got.get("wrong_verdict", 0), "false_alarm": got.get("false_alarm", 0)}

    def _guard_checker_v2(self, cur: dict[str, Any], raw: dict[str, Any]) -> None:
        open_ = self.checker_v2_open_errors()
        if not (open_["wrong_verdict"] or open_["false_alarm"]):
            return
        pct = raw.get("percent")
        if pct is not None and pct > cur["percent"]:
            raise FlagError(f"checker_v2: the rollout is halted, {open_['wrong_verdict']} wrong verdict(s) and "
                            f"{open_['false_alarm']} false alarm(s) are unresolved; resolve them before raising the stage")
        if raw.get("paused") is False and cur.get("paused"):
            raise FlagError("checker_v2: cannot resume while a wrong verdict or false alarm is unresolved")
        if raw.get("on") is True and not cur["on"]:
            raise FlagError("checker_v2: cannot be turned on while a wrong verdict or false alarm is unresolved")

    def resume_checker_v2(self, staff_id: str) -> dict[str, Any]:
        """Un-pause Checker V2 at its current stage (the Owner's CMS screen). The same guard as a flag change: refused
        while any reviewed wrong verdict or false alarm is unresolved. The automatic pause reason is cleared."""
        cur = self.get("checker_v2")
        if not cur.get("paused"):
            raise FlagError("checker_v2 is not paused")
        self._guard_checker_v2(cur, {"paused": False})
        stored = dict(self._stored(force=True))
        kept = {k: v for k, v in cur.items() if k not in ("label", "paused_reason")}
        kept.update(paused=False, resumed_at=time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), resumed_by=staff_id)
        stored["checker_v2"] = kept
        stored["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        stored["updated_by"] = staff_id
        self._save(stored)
        return self.get("checker_v2")

    def check_checker_v2(self, actor: str = "automation:checker_v2_monitor") -> dict[str, Any]:
        """The automatic kill switch. Any unresolved wrong verdict or false alarm pauses the flag, which serves
        nobody: /v1/check then takes the v1 path (which holds anything it cannot prove without a key). It acts
        at once (record_outcome calls it) and again in the daily job. A flag that is off is left alone."""
        f = self.get("checker_v2")
        open_ = self.checker_v2_open_errors()
        bad = open_["wrong_verdict"] + open_["false_alarm"]
        decision = {**open_, "paused": bool(f.get("paused")), "on": bool(f["on"]), "percent": f["percent"]}
        if bad and f["on"] and not f.get("paused"):
            stored = dict(self._stored(force=True))
            stored["checker_v2"] = {**{k: v for k, v in f.items() if k != "label"}, "paused": True,
                                    "paused_reason": f"{open_['wrong_verdict']} wrong verdict(s) and "
                                                     f"{open_['false_alarm']} false alarm(s) reviewed and unresolved "
                                                     f"(rolled back from {f['percent']}%)",
                                    "rolled_back_from": f["percent"]}
            stored["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            stored["updated_by"] = actor
            self._save(stored)
            decision.update(paused=True, action="rolled_back")
            self._alert("Prepzy: Checker V2 paused automatically",
                        f"Checker V2 was paused and rolled back from {f['percent']}% because "
                        f"{open_['wrong_verdict']} wrong verdict(s) and {open_['false_alarm']} false alarm(s) are "
                        "reviewed and unresolved. Students now take the v1 path, which holds anything it cannot prove. "
                        "Nothing is waiting for you: resolve the audit rows in the CMS, then resume the flag when the "
                        "evidence supports it.")
        return decision

    def _alert(self, subject: str, body: str) -> None:
        """An automatic pause or rollback is reported to the operator; a failure to tell them never undoes the pause."""
        try:
            (self.alert_sender or env_alert_sender)(subject, body)
        except Exception:                                   # noqa: BLE001 - the safety action has already been taken
            log.exception("flag alert failed: %s", subject)

    def _save(self, stored: dict[str, Any]) -> None:
        with self.db.tx() as c:
            c.execute("INSERT INTO cms_meta(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET "
                      "value=excluded.value", (META_KEY, json.dumps(stored, sort_keys=True)))
        self._stored(force=True)

    def check_transcription(self, lines_read: int, lines_corrected: int) -> dict[str, Any]:
        """The automatic pause (D8). Called by the daily job with the live counts since the current stage began.
        Pauses only with at least min_lines of evidence; returns what it decided, for the audit log."""
        f = self.get("transcription_v2")
        upper = wilson_upper(lines_corrected, lines_read)
        decision = {"lines_read": lines_read, "lines_corrected": lines_corrected, "upper95": round(upper, 4),
                    "threshold": f["pause_threshold"], "paused": bool(f.get("paused"))}
        if f["on"] and not f.get("paused") and lines_read >= f["min_lines"] and upper > f["pause_threshold"]:
            stored = dict(self._stored(force=True))
            stored["transcription_v2"] = {**{k: v for k, v in f.items() if k != "label"}, "paused": True,
                                          "paused_reason": f"correction rate upper bound {upper:.3f} > "
                                                           f"{f['pause_threshold']} on {lines_read} lines"}
            stored["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            stored["updated_by"] = "automation:transcription_monitor"
            self._save(stored)
            decision["paused"] = True
            decision["action"] = "paused"
            self._alert("Prepzy: Transcription V2 paused automatically",
                        f"Transcription V2 was paused: the 95% upper bound of the line-correction rate is {upper:.3f}, "
                        f"above the threshold {f['pause_threshold']}, on {lines_read} lines read. Nobody receives it "
                        "until it is resumed; students use the typed route. Nothing is waiting for you.")
        return decision


# ---------------------------------------------------------------------- the daily monitor (scripts/daily_jobs.py)
def transcription_counts(db, since: str | None = None) -> tuple[int, int]:
    """(lines read by the machine, lines students then changed), comparing each submission's first (machine)
    version with its latest version, line by line. `since` limits to submissions created at or after it."""
    import json as _json
    read = corrected = 0
    q = "SELECT submission_id, version_no, lines_json FROM tx_versions"
    args: tuple = ()
    if since:
        q += " WHERE submission_id IN (SELECT id FROM tx_submissions WHERE created >= ?)"
        args = (since,)
    by: dict[str, dict[int, list]] = {}
    for r in db.all(q + " ORDER BY submission_id, version_no", args):
        by.setdefault(r["submission_id"], {})[int(r["version_no"])] = _json.loads(r["lines_json"] or "[]")
    for versions in by.values():
        first, last = versions[min(versions)], versions[max(versions)]
        text = {(ln.get("key") or i): (ln.get("latex") or ln.get("text") or "") for i, ln in enumerate(last)}
        for i, ln in enumerate(first):
            if ln.get("no_default"):      # the readers disagreed and nothing was chosen: not a machine reading to correct
                continue                  # (counted by disagreement_counts instead)
            read += 1
            if text.get(ln.get("key") or i, None) != (ln.get("latex") or ln.get("text") or ""):
                corrected += 1
    return read, corrected


def disagreement_counts(db, since: str | None = None) -> tuple[int, int]:
    """(lines on which the two readers disagreed and no reading was chosen, of those the lines the student typed
    themselves because neither offered reading was what they wrote). Reported to the owner at each rollout stage
    (docs/65a); a high second number means the readers disagree and are both wrong."""
    import json as _json
    q = "SELECT submission_id, version_no, lines_json FROM tx_versions"
    args: tuple = ()
    if since:
        q += " WHERE submission_id IN (SELECT id FROM tx_submissions WHERE created >= ?)"
        args = (since,)
    by: dict[str, dict[int, list]] = {}
    for r in db.all(q + " ORDER BY submission_id, version_no", args):
        by.setdefault(r["submission_id"], {})[int(r["version_no"])] = _json.loads(r["lines_json"] or "[]")
    asked = typed = 0
    for versions in by.values():
        last = {ln.get("key"): ln for ln in versions[max(versions)]}
        for ln in versions[min(versions)]:
            if ln.get("no_default"):
                asked += 1
                typed += (last.get(ln.get("key")) or {}).get("source") == "student_entered"
    return asked, typed


def main(argv=None) -> int:
    """`python -m prepzy_check.flags --check-transcription`: the automatic pause (owner decision D8), run daily.
    Counts lines since the current stage was set and pauses the flag when the upper bound is too high."""
    import argparse
    from prepzy_check.db import Store
    ap = argparse.ArgumentParser(description="feature-flag monitors")
    ap.add_argument("--check-transcription", action="store_true")
    ap.add_argument("--check-checker-v2", action="store_true")
    a = ap.parse_args(argv)
    if a.check_checker_v2:
        print(json.dumps(Flags(Store()).check_checker_v2()))
    if not a.check_transcription:
        return 0
    store = Store()
    f = Flags(store)
    since = (f._stored(force=True).get("transcription_v2") or {}).get("stage_set_at")
    try:
        read, corrected = transcription_counts(store, since)
    except Exception:                                   # noqa: BLE001 - no transcription tables yet: nothing to check
        read, corrected = 0, 0
    decision = f.check_transcription(read, corrected)
    print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
