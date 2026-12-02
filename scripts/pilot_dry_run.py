"""Pilot dry run (docs/68 flow, docs/70 "Pilot launch") on fixture data. In-memory database, no model, no network.

It drives the REAL routes with scripted synthetic students (example.test emails), then reads the ten funnel events and
the abstention report the way the owner would during a pilot. It changes no code or setting and writes nothing but the
JSON it prints. Anything it has to do by touching the database (account age for day 7, a payment) is flagged "direct".

    PYTHONPATH=src python scripts/pilot_dry_run.py
"""
from __future__ import annotations

import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta, timezone

os.environ.setdefault("PREPZY_AUTH_SECRET", "d" * 32)
os.environ["PREPZY_ADMIN_TOKEN"] = "t" * 24
logging.disable(logging.CRITICAL)

from fastapi.testclient import TestClient  # noqa: E402

from prepzy_check import abstention_report as AR  # noqa: E402
from prepzy_check.api import create_app  # noqa: E402
from prepzy_check.db import Store  # noqa: E402

from prepzy_check.practice import DIAGNOSTIC_LENGTH as DIAG_LEN  # noqa: E402

EXAMS = ("sat_math", "gre_quant", "gmat_quant")
OFFBANK = {"sat_math": "A shirt costs $40 and is marked up 20%. What is the new price?",
           "gre_quant": "A rectangle has length 12 and width 5. What is its perimeter?",
           "gmat_quant": "What is the least positive integer divisible by both 6 and 8?"}
OFFBANK_WORK = {"sat_math": "40 * 1.2 = 48\nAnswer: 48", "gre_quant": "2(12 + 5) = 34\nAnswer: 34",
                "gmat_quant": "6 = 2*3 and 8 = 2^3\nlcm = 2^3 * 3 = 24\nAnswer: 24"}


def main() -> int:
    db = Store(":memory:")
    c = TestClient(create_app(serve_web=False, db=db), raise_server_exceptions=False)
    _req = c.request

    def timed(*a, **k):
        t = time.time()
        r = _req(*a, **k)
        r.elapsed_s = time.time() - t
        return r
    c.request = timed
    log: list[dict] = []
    found: dict = {"gaps": [], "events": {}}

    def step(who, name, r, expect=(200, 202)):
        ok = r.status_code in expect
        log.append({"who": who, "step": name, "status": r.status_code, "ok": ok, "detail": None if ok else r.text[:160],
                    "seconds": round(getattr(r, "elapsed_s", 0), 2)})
        if not ok:
            found["gaps"].append(f"{who} {name}: HTTP {r.status_code} {r.text[:120]}")
        return r

    def signup(email, year, exam_tag, research=True, guardian=None):
        body = {"email": email, "password": "longpass123", "birth_year": year, "accept_terms": True,
                "research_consent": research}
        if guardian:
            body["guardian_email"] = guardian
        r = c.post("/v1/auth/signup", json=body)
        j = r.json()
        return j.get("student_id"), {"Authorization": "Bearer " + j.get("token", "")}, r

    students = []
    for ex in EXAMS:
        for i in range(5):
            sid, h, r = signup(f"{ex}{i}@example.test", 1990 + i, ex)
            step(f"{ex}{i}", "signup", r)
            students.append((ex, i, sid, h))
    # controls: an adult who did not agree to research, and a possible minor with a guardian
    c_nores = signup("nores@example.test", 1991, "sat_math", research=False)
    c_minor = signup("minor@example.test", 2010, "sat_math", research=False, guardian="g@example.test")
    step("control_no_research", "signup", c_nores[2])
    step("control_minor", "signup", c_minor[2], expect=(200, 202, 422))

    for ex, i, sid, h in students:
        who = f"{ex}{i}"
        # demo hand-off (the recorded sample carried across sign-up)
        r = c.post("/v1/onboarding/demo-attempt", headers=h,
                   json={"sample_id": "sat-001", "exam": ex, "ran_at": "2026-11-18T10:00:00Z",
                         "outcome": "found_error", "first_wrong_line": 2, "misconception_id": "alg.sign_error"})
        step(who, "demo_attempt", r, expect=(200, 202, 403, 422))
        if r.status_code not in (200, 202):
            found["gaps"].append(f"{who} demo hand-off refused with {r.status_code}: {r.text[:100]}")
        # baseline: the one diagnostic
        r = step(who, "diagnostic_start", c.post("/v1/practice/sessions", headers=h,
                                                 json={"cartridge": ex, "mode": "diagnostic", "length": DIAG_LEN}))
        sess = r.json().get("session_id")
        for k in range(DIAG_LEN):
            nx = c.get(f"/v1/practice/sessions/{sess}/next", headers=h).json()
            item = nx.get("item")
            if not item:
                break
            q = c.app.state.cartridges[ex].questions[item["id"]]
            right = q.answer.get("choice") if isinstance(q.answer, dict) else None
            choice = next((x for x in (item.get("choices") or {}) if x != right), "A") if k < 2 else (right or "A")
            c.post(f"/v1/practice/sessions/{sess}/answer", headers=h, json={"item_id": item["id"], "response": choice})
        st = c.get(f"/v1/journey/diagnostic?cartridge={ex}", headers=h).json()
        found.setdefault("baseline_state", []).append(st.get("baseline_done") and st.get("status"))
        rp = c.get(f"/v1/journey/diagnostic/{sess}", headers=h)
        step(who, "diagnostic_report", rp)
        # typed check, bank question, wrong working, then off-bank question
        qid = next(iter(c.app.state.cartridges[ex].questions))
        step(who, "typed_check_bank", c.post("/v1/check", headers=h, json={
            "cartridge": ex, "question_id": qid, "working": "x = 3\n2x = 7\nAnswer: 99", "attempt_key": f"k{who}bank0001"}))
        step(who, "typed_check_offbank", c.post("/v1/check", headers=h, json={
            "cartridge": ex, "question_text": OFFBANK[ex], "working": OFFBANK_WORK[ex], "attempt_key": f"k{who}off00001"}))
        # repair loop: fix the mistake on a fresh twin
        ms = c.get(f"/v1/learning/mistakes?cartridge={ex}", headers=h).json().get("mistakes", [])
        if i < 3 and ms:
            mid = ms[0]["id"]
            nx = c.post(f"/v1/learning/mistakes/{mid}/next", headers=h).json()
            item = nx.get("item")
            if item:
                q = c.app.state.learning.next_item(sid, mid)       # the same served item: an unanswered one is re-served
                a = q.answer
                right = a.get("choice") or a.get("choices") or str(a.get("value"))
                step(who, "twin_answer", c.post(f"/v1/learning/mistakes/{mid}/answer", headers=h,
                                                json={"item_id": item["id"], "response": right}))
        if i < 2 and ms:
            for k in range(3):                                  # keep going: the next step after a fixed twin
                nx = c.post(f"/v1/learning/mistakes/{mid}/next", headers=h).json()
                item = nx.get("item")
                found.setdefault("next_after_twin", []).append((who, (nx.get("mistake") or {}).get("next_step", {}).get("action"), bool(item)))
                if not item:
                    break
                q = c.app.state.learning.next_item(sid, mid)
                a = q.answer
                right = a.get("choice") or a.get("choices") or str(a.get("value"))
                step(who, f"loop_answer_{k}", c.post(f"/v1/learning/mistakes/{mid}/answer", headers=h,
                                                     json={"item_id": item["id"], "response": right}))
        # the decision screen (upgrade_view)
        step(who, "upgrade_decision", c.get("/v1/upgrade/decision", headers=h))
    # direct: a day-7 return for two students and one payment
    f = c.app.state.funnel
    for ex, i, sid, _h in students[:2]:
        created = datetime.now(timezone.utc) - timedelta(days=9)
        with db.tx() as cx:
            cx.execute("UPDATE accounts SET created=? WHERE id=?", (created.strftime("%Y-%m-%d %H:%M:%S"), sid))
            cx.execute("INSERT INTO learning_events(id, student, cartridge, kind, correct, independent, at) VALUES (?,?,?,?,?,?,?)",
                       (f"ev_dry{i}{ex[:3]}", sid, ex, "attempt:practice", 1, 1, (created + timedelta(days=8)).isoformat()))
        f.sync(sid)
    c.app.state.billing.on_paid(students[0][2], "1-month prep pass", "2099-01-01")      # direct: no gateway in a dry run
    for _ex, _i, sid, _h in students:
        f.sync(sid)

    # the ten events, counted per subject straight from the tables
    names = ["demo_start", "demo_complete", "signup", "baseline_done", "first_check", "first_repair_success",
             "transfer_success", "day7_return", "upgrade_view", "paid"]
    for n in names:
        a = db.one("SELECT COUNT(DISTINCT subject) n FROM funnel_events WHERE event=?", (n,))["n"]
        b = db.one("SELECT COUNT(DISTINCT subject) n FROM funnel_outcomes WHERE outcome=?", (n,))["n"]
        found["events"][n] = int(a) + int(b)
    rep = c.get("/v1/admin/funnel", headers={"X-Admin-Token": "t" * 24}).json()
    found["admin_funnel"] = [(s["event"], s["students"]) for s in rep.get("steps", [])]
    found["controls"] = {
        "events_for_no_research_adult": db.one("SELECT COUNT(*) n FROM funnel_events WHERE subject=?", (f.key(c_nores[0]),))["n"],
        "events_for_minor": db.one("SELECT COUNT(*) n FROM funnel_events WHERE subject=?", (f.key(c_minor[0] or ""),))["n"]}
    ar = AR.build_report(db, min_cell=5)
    found["abstention_default_min_cell5"] = [(x["exam"], x["source"], x["students"], x["suppressed"], x.get("share_abstained"))
                                             for x in ar["cells"]]
    found["abstention_consented_students"] = ar["consented_students"]
    found["abstention_table"] = AR.format_table(ar)
    found["diagnostics_done"] = db.one("SELECT COUNT(*) n FROM sessions WHERE mode='diagnostic' AND finished=1")["n"]
    found["diagnostics_started"] = db.one("SELECT COUNT(*) n FROM sessions WHERE mode='diagnostic'")["n"]
    tm = {}
    for x in log:
        tm.setdefault(x["step"], []).append(x["seconds"])
    found["seconds_by_step"] = {k: {"n": len(v), "median": sorted(v)[len(v) // 2], "max": max(v)} for k, v in tm.items()}
    tally: dict = {}
    for r in db.all("SELECT result_json FROM check_attempts WHERE input_mode='typed' AND result_json IS NOT NULL"):
        j = json.loads(r["result_json"])
        q = j.get("question") or {}
        k = f"{q.get('exam')}|{'bank' if q.get('question_id') else 'off_bank'}|{j.get('verdict')}"
        tally[k] = tally.get(k, 0) + 1
    found["check_verdicts"] = dict(sorted(tally.items()))
    found["offbank_seconds"] = [x["seconds"] for x in log if x["step"] == "typed_check_offbank"]
    found["baseline_done_per_state"] = {str(k): found["baseline_state"].count(k) for k in set(found["baseline_state"])}
    found["steps"] = {k: sum(1 for x in log if x["step"] == k and x["ok"]) for k in dict.fromkeys(x["step"] for x in log)}
    found["failed_steps"] = [x for x in log if not x["ok"]]
    print(json.dumps(found, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
