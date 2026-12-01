"""CMS control-plane routes (docs/48 section 11): control room, settings registry, two-person change queue and
per-student limit overrides. Every handler calls `ctx.auth.require` first (401/403 before any body is read)."""
from __future__ import annotations

import json
from typing import Any, Callable

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from prepzy_check.cms_control import ControlError, ControlPlane
from prepzy_check.cms_roles import PermissionDenied
from prepzy_check.cms_settings import CmsSettings, SettingsError
from prepzy_check.errors import ApiError


async def _json(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        raise ApiError(422, "invalid_input", "the request body is not valid JSON") from None
    if not isinstance(data, dict):
        raise ApiError(422, "invalid_input", "the request body must be a JSON object")
    return data


_CODES = {403: "forbidden", 404: "not_found", 409: "conflict", 422: "invalid_input"}


def _int(value: Any, default: int, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(value)))
    except (TypeError, ValueError):
        return default


def build_cms_control_router(ctx) -> APIRouter:
    r = APIRouter(prefix="/v1/cms")
    alloc = ctx.extras["allocation"]
    plane = ControlPlane(ctx.store, ctx.auth, alloc, ctx.extras)
    ctx.extras["control_plane"] = plane

    def settings() -> CmsSettings:
        got = ctx.extras.get("cms_settings")
        if got is None:
            got = ctx.extras["cms_settings"] = CmsSettings(ctx.store)
        return got

    def run(fn: Callable[[], Any]) -> Any:
        try:
            return fn()
        except ControlError as exc:
            raise ApiError(exc.status, _CODES.get(exc.status, "invalid_input"), exc.message) from None

    @r.get("/control")
    def control(request: Request) -> dict:
        staff = ctx.auth.require(request, "control.view")
        return run(lambda: plane.overview(staff))

    # ------------------------------------------------------------------ settings registry
    @r.get("/settings")
    def settings_get(request: Request) -> dict:
        staff = ctx.auth.require(request, "settings.view")
        return settings().view(staff.can)

    @r.put("/settings")
    async def settings_put(request: Request) -> dict:
        staff = ctx.auth.require(request, "limits.manage")      # each setting names its own permission too
        body = await _json(request)
        try:
            view, changes = settings().update(body, staff)
        except PermissionDenied as exc:
            raise ApiError(403, "forbidden", str(exc)) from None
        except SettingsError as exc:
            raise ApiError(422, "invalid_input", str(exc)) from None
        ctx.auth.audit(staff.id, "settings.update", "", "", json.dumps(
            {k: {"from": a, "to": b} for k, (a, b) in changes.items()}, sort_keys=True))
        return view

    # ------------------------------------------------------------------ two-person change requests
    @r.get("/changes")
    def changes(request: Request) -> dict:
        staff = ctx.auth.require(request, "content.view")
        if not (staff.can("changes.request") or staff.can("changes.decide") or staff.can("audit.view")):
            raise ApiError(403, "forbidden", f"your role ({staff.role}) cannot see change requests")
        q = request.query_params
        return run(lambda: plane.listing(staff, q.get("status") or None, _int(q.get("page"), 1, 1, 100000),
                                         _int(q.get("per_page"), 50, 1, 200)))

    @r.post("/changes")
    async def change_request(request: Request) -> dict:
        staff = ctx.auth.require(request, "changes.request")
        b = await _json(request)
        return run(lambda: plane.request(staff, b.get("kind"), b.get("cartridge"), b.get("items"), b.get("reason")))

    @r.post("/changes/{rid}/decide")
    async def change_decide(rid: int, request: Request) -> dict:
        staff = ctx.auth.require(request, "changes.decide")
        b = await _json(request)
        return await run_in_threadpool(lambda: run(lambda: plane.decide(staff, rid, b.get("decision"), b.get("note"))))

    @r.post("/changes/{rid}/withdraw")
    def change_withdraw(rid: int, request: Request) -> dict:
        staff = ctx.auth.require(request, "changes.request")
        return run(lambda: plane.withdraw(staff, rid))

    # ------------------------------------------------------------------ per-student overrides (brief 4.6d)
    @r.get("/limits/overrides")
    def overrides_get(request: Request) -> dict:
        ctx.auth.require(request, "limits.manage")
        return plane.override_list(request.query_params.get("student") or None)

    @r.put("/limits/overrides")
    async def overrides_put(request: Request) -> dict:
        staff = ctx.auth.require(request, "limits.manage")
        b = await _json(request)
        return run(lambda: plane.override_set(staff, b.get("student"), b.get("kind"), b.get("daily_limit"),
                                              b.get("reason"), b.get("days")))

    @r.delete("/limits/overrides")
    async def overrides_delete(request: Request) -> dict:
        staff = ctx.auth.require(request, "limits.manage")
        b = await _json(request)
        return run(lambda: plane.override_clear(staff, b.get("student"), b.get("kind")))

    # ------------------------------------------------------------------ guardian consent recorded by staff (pilot)
    @r.post("/students/guardian-consent")
    async def guardian_consent_record(request: Request) -> dict:
        """Closed pilot: a parent or guardian signed the consent form when the student was invited (on paper or a
        signed PDF). The Owner records it here instead of the email link. The same consent text and version as the
        email flow are stored, with who recorded it and the form reference, so the student's AI features follow the
        same rules (consent.student_status) and the guardian or student can still withdraw it. Under-13s and
        adults are refused: under-13 consent never unlocks outside AI, and adults need none."""
        staff = ctx.auth.require(request, "consent.record")
        b = await _json(request)
        import hashlib
        import secrets
        from datetime import datetime, timezone
        from prepzy_check import consent

        email = str(b.get("student_email") or "").strip().lower()
        name = " ".join(str(b.get("guardian_name") or "").split())[:80]
        g_email = str(b.get("guardian_email") or "").strip().lower()
        form_ref = " ".join(str(b.get("form_reference") or "").split())[:200]
        if b.get("signed_form_seen") is not True:
            raise ApiError(422, "invalid_input", "confirm that you have seen the guardian's signed consent form")
        if len(name) < 2 or "@" not in g_email or len(form_ref) < 3:
            raise ApiError(422, "invalid_input", "enter the guardian's full name, email and the signed form's reference")
        row = ctx.store.one("SELECT id FROM accounts WHERE email=?", (email,))
        if row is None:
            raise ApiError(404, "not_found", "no student account with that email")
        sid = row["id"]
        status = consent.student_status(ctx.store, sid)
        if status == consent.UNDER_13:
            raise ApiError(409, "consent_not_applicable", "students under 13 never use outside AI, even with consent")
        if status != consent.NEEDS_CONSENT:
            raise ApiError(409, "consent_not_applicable",
                           "this account does not need guardian approval (adult, unknown age, or already approved)")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        sha = lambda t: hashlib.sha256(t.encode("utf-8")).hexdigest()                   # noqa: E731
        cid = "gcn_" + secrets.token_urlsafe(12)
        with ctx.store.tx() as c:
            c.execute("INSERT INTO guardian_consents(id, student, request_id, guardian_email_hash, guardian_name, "
                      "confirmed_at, ip_hash, text_version, text_sha256) VALUES (?,?,?,?,?,?,?,?,?)",
                      (cid, sid, "staff:" + staff.id, sha(g_email), name, now, "staff_recorded:" + sha(form_ref),
                       consent.CONSENT_TEXT_VERSION, sha(consent.consent_text())))
            c.execute("UPDATE accounts SET guardian_consent_at=? WHERE id=?", (now, sid))
        ctx.auth.audit(staff.id, "guardian_consent_recorded", item_id=sid,
                       detail=f"form {form_ref}; guardian {name}; text {consent.CONSENT_TEXT_VERSION}")
        return {"student": sid, "consent_id": cid, "state": consent.student_status(ctx.store, sid),
                "text_version": consent.CONSENT_TEXT_VERSION}

    # ------------------------------------------------------------------ pilot monitor (closed pilot)
    @r.get("/pilot/students")
    def pilot_students(request: Request) -> dict:
        """Closed pilot: one row per student who signed up in the window, with what they did. Identifies students,
        so it needs `support.lookup` (Owner or Support) and every view is written to the audit log. Check verdicts are
        counted per day in check_outcomes (migration 0031, counts only), so every column covers the whole window."""
        staff = ctx.auth.require(request, "support.lookup")
        from datetime import datetime, timedelta, timezone

        from prepzy_check import consent
        days = _int(request.query_params.get("days"), 30, 1, 365)
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        db = ctx.store
        accts = db.all("SELECT id, email, name, exam, birth_year, created, email_verified_at FROM accounts "
                       "WHERE created >= ? ORDER BY created DESC LIMIT 500", (since,))

        def count(sql: str, sid: str) -> int:
            row = db.one(sql, (sid,))
            return int(row["n"] or 0) if row else 0

        undecided_verdicts = ("needs_review", "no_answer", "confirm_reading")
        since_day = since[:10]
        rows, totals = [], {"students": 0, "checks": 0, "undecided": 0, "uploads": 0, "reports_open": 0,
                            "ai_usd": 0.0}
        verdict_mix: dict[str, int] = {}
        for a in accts:
            sid = a["id"]
            practice = db.one("SELECT COUNT(*) n, COALESCE(SUM(correct),0) ok, MAX(at) last FROM attempts "
                              "WHERE student=?", (sid,))
            checks = count("SELECT COALESCE(SUM(n),0) n FROM usage WHERE student=? AND kind='check'", sid)
            uploads = db.one("SELECT COUNT(*) n, MAX(created) last FROM tx_submissions WHERE student=?", (sid,))
            reports = count("SELECT COUNT(*) n FROM item_reports WHERE student=? AND status='open'", sid)
            verdict_reports = count("SELECT COUNT(*) n FROM check_verdict_reports WHERE student=?", sid)
            # AI cost metered per call (ai_cost.py); handwriting reads are not yet attributed per student (pending)
            ai_usd = count("SELECT COALESCE(SUM(cost_micro_usd),0) n FROM llm_usage WHERE student=?", sid) / 1e6
            # Mathpix bills per request and returns no cost: each read is a tx_runs row; list price US$0.002 (D28c)
            ai_usd += count("SELECT COUNT(*) n FROM tx_runs WHERE student=? AND (reader LIKE 'mathpix%' OR reader = 'consensus')", sid) * 0.002
            undecided = 0
            for c in db.all("SELECT verdict, SUM(n) n FROM check_outcomes WHERE student=? AND day >= ? GROUP BY verdict",
                            (sid, since_day)):
                verdict_mix[c["verdict"]] = verdict_mix.get(c["verdict"], 0) + int(c["n"] or 0)
                if c["verdict"] in undecided_verdicts:
                    undecided += int(c["n"] or 0)
            last = max([x for x in (practice["last"], uploads["last"], a["created"]) if x] or [""])
            status = consent.student_status(db, sid)
            rows.append({"student": sid, "email": a["email"], "name": a["name"] or "", "exam": a["exam"] or "",
                         "signed_up": a["created"], "email_verified": bool(a["email_verified_at"]),
                         "ai_status": status, "practice_answers": int(practice["n"] or 0),
                         "practice_correct": int(practice["ok"] or 0), "checks": checks,
                         "undecided": undecided, "uploads": int(uploads["n"] or 0), "reports_open": reports,
                         "ai_usd": round(ai_usd, 4), "verdict_reports": verdict_reports, "last_active": last})
            totals["students"] += 1
            totals["checks"] += checks
            totals["undecided"] += undecided
            totals["uploads"] += int(uploads["n"] or 0)
            totals["reports_open"] += reports
            totals["verdict_reports"] = totals.get("verdict_reports", 0) + verdict_reports
            totals["ai_usd"] += ai_usd
        ctx.auth.audit(staff.id, "pilot_monitor_viewed", detail=f"{len(rows)} students, {days} days")
        totals["ai_usd"] = round(totals["ai_usd"], 4)
        return {"days": days, "totals": totals, "verdicts": verdict_mix, "students": rows,
                "note": "Counts cover sign-ups in the window; verdicts are daily counts (no working is stored)."}

    @r.get("/pilot/verdict-reports")
    def pilot_verdict_reports(request: Request) -> dict:
        """"This verdict looks wrong" reports with the working that was judged (Owner, Support; audited)."""
        staff = ctx.auth.require(request, "support.lookup")
        rows = ctx.store.all("SELECT v.id, v.created, v.cartridge, v.question_id, v.input_mode, v.verdict, v.working, "
                             "v.note, v.status, a.email FROM check_verdict_reports v LEFT JOIN accounts a ON a.id = "
                             "v.student ORDER BY v.created DESC LIMIT 300")
        ctx.auth.audit(staff.id, "verdict_reports_viewed", detail=f"{len(rows)} reports")
        return {"reports": [dict(x) for x in rows]}

    @r.get("/pilot/metrics")
    def pilot_metrics(request: Request) -> dict:
        """Closed-pilot numbers for staff (analytics.read): handwriting friction, check outcomes by input mode and the
        mistake-fixing loop. Aggregates only, no student is named. Groups under analytics.MIN_CELL stay hidden unless
        the Owner turned on the audited setting `pilot.small_cells`; then this route alone shows them (with n)."""
        staff = ctx.auth.require(request, "analytics.read")
        from datetime import datetime, timedelta, timezone

        from prepzy_check import analytics
        from prepzy_check.learning_metrics import adults, learning_loop
        days = _int(request.query_params.get("days"), 30, 1, 365)
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        small = bool(settings().get("pilot.small_cells"))
        token = analytics._PILOT_MIN_CELL.set(1 if small else None)
        try:
            db = ctx.store
            # review fixes: adults only (possible minors and unknown ages are never counted, as in learning_metrics),
            # and every group is hidden on its own when fewer than min_cell() students stand behind it
            ad = adults(db, datetime.now(timezone.utc))
            mc = analytics.min_cell()
            subs = [s for s in db.all("SELECT id, student, status, created FROM tx_submissions WHERE created >= ?",
                                      (since,)) if s["student"] in ad]
            pages = sum(1 for p in db.all("SELECT student FROM tx_pages WHERE created >= ?", (since,))
                        if p["student"] in ad)
            uploaders = len({s["student"] for s in subs})
            auto = confirmed = corrected = chosen = lines_read = 0
            for sub in subs:
                vs = db.all("SELECT version_no, lines_json FROM tx_versions WHERE submission_id=? ORDER BY version_no",
                            (sub["id"],))
                if not vs:
                    continue
                first, last = json.loads(vs[0]["lines_json"] or "[]"), json.loads(vs[-1]["lines_json"] or "[]")
                lines_read += len(first)
                auto += sum(1 for ln in first if ln.get("state") == "accepted")
                confirmed += sum(1 for ln in last if ln.get("state") == "confirmed" and ln.get("source") == "reader")
                corrected += sum(1 for ln in last if ln.get("source") == "student_entered")
                chosen += sum(1 for ln in last if ln.get("source") == "student_selected")
            stale = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
            abandoned = sum(1 for sub in subs if sub["status"] == "review" and sub["created"] < stale)
            since_day = since[:10]
            outcome_rows = [x for x in db.all("SELECT student, input_mode, verdict, SUM(n) n FROM check_outcomes "
                                              "WHERE day >= ? GROUP BY student, input_mode, verdict", (since_day,))
                            if x["student"] in ad]
            cancelled = sum(int(x["n"]) for x in outcome_rows if x["verdict"] == "tx_cancelled")
            outcomes: dict[str, dict[str, int]] = {}
            mode_students: dict[str, set] = {}
            for x in outcome_rows:
                if x["verdict"] != "tx_cancelled":
                    o = outcomes.setdefault(x["input_mode"], {})
                    o[x["verdict"]] = o.get(x["verdict"], 0) + int(x["n"])
                    mode_students.setdefault(x["input_mode"], set()).add(x["student"])
            outcomes = {m: v for m, v in outcomes.items() if len(mode_students.get(m, ())) >= mc}   # per-group hiding
            checks = sum(sum(v.values()) for v in outcomes.values())   # after hiding: totals never reveal a hidden group
            # watch list: abstention ("take another look") by exam section and input mode, with n and a 95% interval
            from prepzy_check.intelligence import wilson
            try:
                ex_rows = [x for x in db.all("SELECT student, cartridge, input_mode, verdict, SUM(n) n FROM "
                                             "check_outcomes_exam WHERE day >= ? GROUP BY student, cartridge, "
                                             "input_mode, verdict", (since_day,)) if x["student"] in ad]
            except Exception:                          # noqa: BLE001 - before migration 0034
                ex_rows = []
            cells: dict[tuple[str, str], list[int]] = {}
            cell_students: dict[tuple[str, str], set] = {}
            for x in ex_rows:
                if x["verdict"] == "tx_cancelled":
                    continue
                cell_students.setdefault((x["cartridge"], x["input_mode"]), set()).add(x["student"])
                c = cells.setdefault((x["cartridge"], x["input_mode"]), [0, 0])
                c[1] += int(x["n"])
                if x["verdict"] == "abstain":
                    c[0] += int(x["n"])
            abstention = []
            for (cid, mode_), (k, n) in sorted(cells.items()):
                if len(cell_students[(cid, mode_)]) < mc:
                    continue                                   # a group under min_cell() students stays hidden
                lo, hi = wilson(k, n)
                abstention.append({"exam": cid, "input_mode": mode_, "abstained": k, "checks": n,
                                   "rate": round(k / n, 4) if n else None, "interval": [round(lo, 4), round(hi, 4)]})
            reported = sum(1 for x in db.all("SELECT student FROM check_verdict_reports WHERE created >= ?", (since,))
                           if x["student"] in ad)
            n_students = len({x["student"] for x in outcome_rows if x["verdict"] != "tx_cancelled"})
            hidden = n_students < analytics.min_cell()
            friction = {"submissions": len(subs), "pages_per_submission": round(pages / len(subs), 2) if subs else None,
                        "lines_read": lines_read, "lines_auto_accepted": auto, "lines_confirmed": confirmed,
                        "lines_corrected_by_typing": corrected, "lines_chosen_from_reading": chosen,
                        "abandoned_after_a_day": abandoned, "cancelled": cancelled}
            out = {"days": days, "small_cells_shown": small,
                   "students_with_checks": n_students if n_students >= mc else f"<{mc}",
                   "friction": None if (hidden or uploaders < mc) else friction,
                   "outcomes_by_mode": None if hidden else outcomes,
                   "abstention_by_exam_and_mode": None if hidden else abstention,
                   "verdict_reported_wrong": None if hidden else {"reports": reported, "checks": checks,
                                                                   "share": round(reported / checks, 4) if checks else None},
                   "loop": learning_loop(db, weeks=max(1, days // 7), cartridges=ctx.cartridges),
                   "note": (f"Hidden: fewer than {analytics.MIN_CELL} students (turn on Settings > Pilot: show groups "
                            "smaller than 5).") if hidden else "Aggregates only; no student is named."}
        finally:
            analytics._PILOT_MIN_CELL.reset(token)
        ctx.auth.audit(staff.id, "pilot_metrics_viewed", detail=f"{days} days; small cells {'on' if small else 'off'}")
        return out

    return r
