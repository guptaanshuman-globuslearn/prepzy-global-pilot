"""De-identified, versioned research export of the learning loop (v0.22.1, Round 2).

    python -m prepzy_check.research_export --out exports/2026-11 [--weeks 52]

Writes three files into a new directory:
  episodes.csv    one row per remediation episode
  events.csv      one row per learning event inside those episodes (attempts, hints, repairs, diagnoses)
  manifest.json   export version, engine rules versions, the population rule, column definitions, row counts and
                  the SHA-256 of each file

De-identification (decided conservatively):
  * Adults only, by the analytics birth-year rule (learning_metrics.adults): possible minors and unknown ages are
    never exported.
  * Student ids are replaced by an HMAC under a random key made for this export and never stored, so a pseudonym
    cannot be linked to the product, to another export, or back to an account, even by us.
  * No free text leaves: no response, no working, no item text, no notes. Event detail is reduced to an
    allow-list of coded fields (input mode, evidence level, working verdict, proof basis).
  * Times are whole days since that student's first exported episode (no calendar dates or clock times).
  * A cartridge with fewer than analytics.MIN_CELL students in the window is left out entirely.
Item ids, skills and misconception codes are content identifiers, not personal data, and are kept so results
can be tied to the item bank version recorded on each event.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from prepzy_check import consent
from prepzy_check.analytics import MIN_CELL
from prepzy_check.learning import RULES_VERSION
from prepzy_check.learning_metrics import adults

EXPORT_VERSION = "research-2026-11.1"
EPISODE_COLUMNS = ("learner", "episode", "cartridge", "skill", "misconception", "number", "reason", "state",
                   "close_reason", "rules_version", "opened_day", "closed_day")
EVENT_COLUMNS = ("learner", "episode", "day", "seq", "kind", "item_id", "item_version", "template_family",
                 "correct", "independent", "hint_level", "misconception", "evidence", "rule_version",
                 "input_mode", "mastery_evidence", "working_verdict", "repair_verdict", "first_error_basis")
DEFINITIONS = {
    "learner": "pseudonym for one adult student, valid inside this export only",
    "episode": "pseudonym for one remediation episode (one attempt to fix one mistake pattern)",
    "number": "1 for the first episode on a pattern, 2+ when the pattern came back after mastery",
    "reason": "first | recurred",
    "close_reason": "mastered, or empty while open",
    "opened_day / closed_day / day": "whole days since the learner's first exported episode",
    "seq": "order of the event within its episode",
    "kind": "attempt:<source> (check, practice, mock, remediation:twin|review|transfer), hint, repair, diagnosis, served:*",
    "correct": "1 / 0 / empty when not graded",
    "independent": "1 when no hint was logged for that item in that episode; only independent answers are evidence",
    "evidence": "suspected | confirmed | unclassified (diagnosis events)",
    "input_mode": "how a checked working arrived: typed, photo, photo_confirmed, transcription:photo|ink",
    "mastery_evidence": "on a transfer answer: worked (steps checked by code) or answer (final answer only)",
    "working_verdict": "the code checker's verdict on transfer working when it did not count",
    "repair_verdict": "the code checker's verdict on a repair (guided; never counted as mastery)",
    "first_error_basis": "proof | known_trap | look_again: how the first wrong line was established",
}


def _day(at: str | None, origin: datetime) -> int | None:
    if not at:
        return None
    t = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return (t - origin).days


def export(db, out: Path, *, weeks: int = 52, now: datetime | None = None, key: bytes | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} is not empty: an export is never written over another")
    out.mkdir(parents=True, exist_ok=True)
    key = key or secrets.token_bytes(32)                          # never stored: pseudonyms cannot be reversed
    pseud = lambda kind, x: kind + hmac.new(key, f"{kind}:{x}".encode(), hashlib.sha256).hexdigest()[:16]  # noqa: E731
    since = (now - timedelta(weeks=weeks)).strftime("%Y-%m-%d %H:%M:%S")
    # Session 1: only adults who opted in to research (latest choice), never anyone else
    counted = adults(db, now) & consent.research_consenters(db)
    eps = [dict(r) for r in db.all("SELECT * FROM remediation_episodes WHERE opened_at >= ? ORDER BY opened_at, id",
                                   (since,)) if r["student"] in counted]
    per_cart: dict[str, set[str]] = {}
    for e in eps:
        per_cart.setdefault(e["cartridge"], set()).add(e["student"])
    kept_carts = {c for c, s in per_cart.items() if len(s) >= MIN_CELL}
    eps = [e for e in eps if e["cartridge"] in kept_carts]
    origin: dict[str, datetime] = {}
    for e in eps:
        t = datetime.fromisoformat(str(e["opened_at"]).replace("Z", "+00:00"))
        t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
        t = t.replace(hour=0, minute=0, second=0, microsecond=0)
        origin[e["student"]] = min(origin.get(e["student"], t), t)
    with (out / "episodes.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(EPISODE_COLUMNS)
        for e in eps:
            o = origin[e["student"]]
            w.writerow([pseud("L", e["student"]), pseud("E", e["id"]), e["cartridge"], e["skill"],
                        e["misconception"] or "", e["number"], e["reason"], e["state"], e["close_reason"] or "",
                        e["rules_version"], _day(e["opened_at"], o), _day(e["closed_at"], o)])
    n_events = 0
    with (out / "events.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(EVENT_COLUMNS)
        for e in eps:
            o = origin[e["student"]]
            rows = db.all("SELECT kind, item_id, item_version, template_family, correct, independent, hint_level, "
                          "misconception, evidence, rule_version, detail, at FROM learning_events "
                          "WHERE episode_id=? ORDER BY at, id", (e["id"],))
            for i, r in enumerate(rows, 1):
                d = json.loads(r["detail"]) if r["detail"] else {}
                d = d if isinstance(d, dict) else {}
                fe = d.get("first_error") if isinstance(d.get("first_error"), dict) else {}
                kind = r["kind"]
                w.writerow([pseud("L", e["student"]), pseud("E", e["id"]), _day(r["at"], o), i, kind,
                            r["item_id"] or "", r["item_version"] or "", r["template_family"] or "",
                            "" if r["correct"] is None else int(r["correct"]),
                            "" if r["independent"] is None else int(r["independent"]),
                            r["hint_level"] or "", r["misconception"] or "", r["evidence"] or "",
                            r["rule_version"] or "", _coded(d.get("input_mode")),
                            _coded(d.get("evidence")) if kind == "attempt:remediation:transfer" else "",
                            _coded(d.get("working_verdict")), _coded(d.get("verdict")) if kind == "repair" else "",
                            _coded(fe.get("basis"))])
                n_events += 1
    files = {}
    for name in ("episodes.csv", "events.csv"):
        files[name] = hashlib.sha256((out / name).read_bytes()).hexdigest()
    manifest = {
        "export_version": EXPORT_VERSION, "generated_on": now.date().isoformat(), "window_weeks": weeks,
        "engine_rules_current": RULES_VERSION,
        "rules_versions_in_export": sorted({e["rules_version"] for e in eps}),
        "population": "Adult accounts only (analytics birth-year rule); cartridges with fewer than "
                      f"{MIN_CELL} students are left out.",
        "de_identification": "Learner and episode ids are HMACs under a random key that was not kept. No free text, "
                             "no dates: days are counted from each learner's first exported episode.",
        "cartridges": sorted(kept_carts), "rows": {"episodes.csv": len(eps), "events.csv": n_events},
        "learners": len({e["student"] for e in eps}),
        "sha256": files, "columns": {"episodes.csv": list(EPISODE_COLUMNS), "events.csv": list(EVENT_COLUMNS)},
        "definitions": DEFINITIONS,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


_CODE_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789_:.-")


def _coded(v: Any) -> str:
    """Only short code words pass (verdicts, modes, bases); anything that looks like text is dropped."""
    if not isinstance(v, str) or len(v) > 40 or not set(v.lower()) <= _CODE_CHARS:
        return ""
    return v


def main(argv: list[str] | None = None) -> int:
    from prepzy_check.db import Store
    p = argparse.ArgumentParser(description="De-identified research export of the learning loop")
    p.add_argument("--out", required=True, help="a new, empty directory")
    p.add_argument("--weeks", type=int, default=52)
    a = p.parse_args(argv)
    m = export(Store(), Path(a.out), weeks=a.weeks)
    print(json.dumps({"out": a.out, "rows": m["rows"], "learners": m["learners"], "cartridges": m["cartridges"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
