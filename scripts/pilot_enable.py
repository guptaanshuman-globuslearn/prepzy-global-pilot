#!/usr/bin/env python3
"""Switch the closed-pilot features on, once, on the server (owner instruction, 30 Nov 2026).

Run AFTER `migrate` and with the server's environment (DATABASE_URL etc.):
    docker compose run --rm --no-deps app python scripts/pilot_enable.py            # dry run: shows what it would do
    docker compose run --rm --no-deps app python scripts/pilot_enable.py --apply

What it does, every step audited in cms_audit as staff "pilot-setup":
  1. Handwriting review and the writing pad (flag `transcription_v2`): on, raised one approved stage at a time
     (5% -> 25% -> 100%), exam list empty. The automatic pause stays active (line-correction rate), and "Pause now"
     in the CMS stops every photo read.
  2. The one-time free tutor try ("Talk it through", CMS setting `tutor_trial.enabled`): on. It is a two-person
     setting; the owner's approval of the trial (decision D31) is recorded as the second person.
  3. Free accounts: unlimited working checks a day for the pilot (owner, 2 Dec 2026; was 3). Stored as a CMS
     limits override (`free.check = unlimited`), so it shows in CMS > Commercial settings and can be changed there;
     other overrides are kept. The AI spending caps still apply.
It does NOT touch Checker V2 (stays off) or the website chat (stays off: it failed its fact check, docs/64).

The server ALSO needs, in .env (see docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md section 3):
  PREPZY_TRANSCRIPTION_V2=1, PREPZY_MATHPIX_APP_ID / PREPZY_MATHPIX_APP_KEY, OPENAI_API_KEY,
  PREPZY_LLM=openai, PREPZY_LLM_MODEL=gpt-6-luna, PREPZY_UNPINNED_MODEL_ALLOW=gpt-6-luna.
Without them the features stay hidden even with the flags on (they fail closed).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

ACTOR = "pilot-setup"


class _Owner:
    """The owner acting through this script (D31 recorded the owner's approval of the tutor trial)."""
    id = ACTOR
    role = "owner"

    @staticmethod
    def can(_permission: str) -> bool:
        return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true", help="make the changes (default: dry run)")
    a = ap.parse_args(argv)
    from prepzy_check.cms_settings import CmsSettings
    from prepzy_check.db import Store
    from prepzy_check.flags import STAGES, Flags

    db = Store()
    from prepzy_check.limits import UNLIMITED, UsageLimits
    flags, settings, limits = Flags(db), CmsSettings(db), UsageLimits(db)
    now = flags.get("transcription_v2")
    steps = [p for p in STAGES["transcription_v2"] if p > (now["percent"] if now["on"] else 0)]
    print(f"transcription_v2 now: on={now['on']} percent={now['percent']} paused={now.get('paused')}")
    print(f"tutor_trial.enabled now: {settings.get('tutor_trial.enabled')}")
    over = {k: v for k, v in (limits.overrides(force=True) or {}).items() if k in ("free", "paid", "generation")}
    print(f"free checks a day override now: {(over.get('free') or {}).get('check', 'none (published limit)')}")
    missing = [k for k in ("PREPZY_TRANSCRIPTION_V2", "PREPZY_MATHPIX_APP_ID", "PREPZY_MATHPIX_APP_KEY",
                           "OPENAI_API_KEY", "PREPZY_LLM", "PREPZY_LLM_MODEL") if not os.environ.get(k)]
    if missing:
        print("WARNING: not set in this environment, so the features will stay hidden: " + ", ".join(missing))
    if not a.apply:
        print(f"dry run: would raise transcription_v2 through {steps or 'nothing (already at 100%)'} "
              "set tutor_trial.enabled = true and free checks a day = unlimited. Add --apply.")
        return 0
    for pct in steps:
        flags.update({"transcription_v2": {"on": True, "paused": False, "exams": [], "percent": pct}}, ACTOR)
        print(f"transcription_v2 -> {pct}%")
    if settings.get("tutor_trial.enabled") is not True:
        settings.update({"tutor_trial.enabled": True}, _Owner(), via_queue=True)
        print("tutor_trial.enabled -> true")
    if (over.get("free") or {}).get("check") != UNLIMITED:
        limits.update({**over, "free": {**(over.get("free") or {}), "check": "unlimited"}}, ACTOR)
        print("free checks a day -> unlimited")
    with db.tx() as c:
        c.execute("INSERT INTO cms_audit(staff_id, action, cartridge, item_id, detail) VALUES (?,?,?,?,?)",
                  (ACTOR, "pilot_enable", "", "", "transcription_v2 100% (staged); tutor_trial on (owner D31, 30 Nov); free checks unlimited (owner, 2 Dec)"))
    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
