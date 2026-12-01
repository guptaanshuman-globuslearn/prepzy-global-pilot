"""CMS staff sign-in and staff administration routes (docs/48_CMS.md section 3).

    POST /v1/cms/auth/sign-in  {email,password}  -> {stage:"enroll", otpauth_uri, secret} | {stage:"totp"}
    POST /v1/cms/auth/totp     {code}            -> {stage:"full", staff, must_change_password}
    POST /v1/cms/auth/password {current,new}     -> {ok, must_change_password:false}
    POST /v1/cms/auth/sign-out                   -> {ok}
    GET  /v1/cms/me                              -> {staff, must_change_password}
    GET  /v1/cms/staff                           -> {staff:[...]}                     (staff.manage)
    POST /v1/cms/staff {email,name,role,exams}   -> {staff, temporary_password}       (staff.manage)
    PUT  /v1/cms/staff/{id} {name?,role?,exams?,active?} -> {staff}                   (staff.manage)
    POST /v1/cms/staff/{id}/reset                -> {staff, temporary_password}       (staff.manage)

Session tokens travel only in the `prepzy_staff` cookie (or the X-Staff-Token request header), never in a
JSON body. The partial (second-factor pending) and full sessions use the same cookie name.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from prepzy_check.cms_auth import (COOKIE, PARTIAL_SECONDS, SESSION_SECONDS, StaffAuthError, StaffConflict,
                                   StaffForbidden, StaffLocked, temporary_password)


class SignInBody(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=200)


class TotpBody(BaseModel):
    code: str = Field(min_length=1, max_length=20)


class PasswordBody(BaseModel):
    current: str = Field(min_length=1, max_length=200)
    new: str = Field(min_length=1, max_length=400)


class NewStaffBody(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    name: str = Field(default="", max_length=120)
    role: str = Field(min_length=1, max_length=20)
    exams: list[str] = Field(default_factory=list, max_length=50)


class UpdateStaffBody(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    role: str | None = Field(default=None, max_length=20)
    exams: list[str] | None = Field(default=None, max_length=50)
    active: bool | None = None


class DevSignInBody(BaseModel):
    role: str = Field(max_length=20)


def client_ip(request: Request) -> str:
    # The socket peer, as app_routes.client_ip: X-Forwarded-For is never read here; behind a load
    # balancer security.ClientIPMiddleware (PREPZY_TRUSTED_PROXIES) has already put the real client here.
    return request.client.host if request.client else "unknown"


def _set_cookie(response: Response, token: str, max_age: int) -> None:
    response.set_cookie(COOKIE, token, max_age=max_age, httponly=True, secure=True, samesite="strict", path="/")


def _locked(exc: StaffLocked) -> HTTPException:
    return HTTPException(status_code=429, detail="too many attempts: try again later",
                         headers={"Retry-After": str(exc.retry_after)})


def build_cms_auth_router(ctx) -> APIRouter:
    r = APIRouter()
    auth = ctx.auth

    # ------------------------------------------------------------ sign-in
    @r.post("/v1/cms/auth/sign-in")
    def sign_in(body: SignInBody, request: Request, response: Response) -> dict:
        try:
            step = auth.sign_in(body.email, body.password, client_ip(request))
        except StaffLocked as exc:
            raise _locked(exc) from exc
        except StaffAuthError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        _set_cookie(response, step.token, PARTIAL_SECONDS)
        response.headers["Cache-Control"] = "no-store"
        if step.stage == "enroll":
            return {"stage": "enroll", "otpauth_uri": step.otpauth_uri, "secret": step.secret}
        return {"stage": "totp"}

    # ------------------------------------------------------------ development sign-in (never in production)
    def _dev_login_on() -> bool:
        import os
        on = (os.environ.get("PREPZY_CMS_DEV_LOGIN") or "").strip().lower() in {"1", "true", "yes", "on"}
        return on and (os.environ.get("PREPZY_ENV") or "").strip().lower() != "production"

    @r.get("/v1/cms/auth/dev")
    def dev_status() -> dict:
        """Whether one-click development sign-in is offered. Public: it reveals only on/off and the role names."""
        from prepzy_check.cms_roles import ROLES
        return {"enabled": _dev_login_on(), "roles": list(ROLES) if _dev_login_on() else []}

    @r.post("/v1/cms/auth/dev-sign-in")
    def dev_sign_in(body: DevSignInBody, request: Request, response: Response) -> dict:
        """PREPZY_CMS_DEV_LOGIN=1, outside production only: sign in as a demo staff member of `role` (created on
        first use, all exams, an unusable random password), straight to a full session. Audited."""
        if not _dev_login_on():
            raise HTTPException(status_code=404, detail="Not Found")
        auth.check_csrf(request, True)              # the CMS page's X-CMS header, as for every write
        from prepzy_check.cms_roles import ROLES
        if body.role not in ROLES:
            raise HTTPException(status_code=422, detail=f"role must be one of {', '.join(ROLES)}")
        email = f"demo-{body.role}@prepzy.test"
        row = auth.db.one("SELECT id FROM staff_users WHERE email=?", (email,))
        if row is None:
            import secrets as _secrets
            staff = auth.create_staff(email, _secrets.token_urlsafe(24) + "aA1!", body.role,
                                      [] if body.role == "admin" else ["*"], name=f"Demo {body.role}",
                                      created_by="dev-sign-in")
            staff_id = staff.id
        else:
            staff_id = row["id"]
        token = auth._open_session(staff_id, stage="full")
        auth.audit(staff_id, "auth.dev_sign_in", detail=f"role={body.role} ip={client_ip(request)}")
        _set_cookie(response, token, SESSION_SECONDS)
        response.headers["Cache-Control"] = "no-store"
        return {"stage": "full", "staff": auth.get(staff_id).public(), "must_change_password": False}

    @r.post("/v1/cms/auth/totp")
    def totp(body: TotpBody, request: Request, response: Response) -> dict:
        token, from_cookie = auth.token_of(request)
        if not token:
            raise HTTPException(status_code=401, detail="sign in with your password first")
        auth.check_csrf(request, from_cookie)
        try:
            full, staff, must_change = auth.verify_totp(token, body.code, client_ip(request))
        except StaffLocked as exc:
            raise _locked(exc) from exc
        except StaffAuthError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        _set_cookie(response, full, SESSION_SECONDS)
        return {"stage": "full", "staff": staff.public(), "must_change_password": must_change}

    @r.post("/v1/cms/auth/password")
    def change_password(body: PasswordBody, request: Request) -> dict:
        auth.current(request, allow_pending_password=True)
        token, _ = auth.token_of(request)
        try:
            auth.change_password(token, body.current, body.new, client_ip(request))
        except StaffLocked as exc:
            raise _locked(exc) from exc
        except StaffAuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, "must_change_password": False}

    @r.post("/v1/cms/auth/sign-out")
    def sign_out(request: Request, response: Response) -> dict:
        token, from_cookie = auth.token_of(request)
        try:
            s, _ = auth._rows(token)               # any stage: a half-finished sign-in can be abandoned
        except StaffAuthError as exc:
            raise HTTPException(status_code=401, detail="staff sign-in required") from exc
        auth.check_csrf(request, from_cookie)
        auth.sign_out(token)
        auth.audit(s["staff_id"], "auth.sign_out")
        response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="strict")
        return {"ok": True}

    @r.get("/v1/cms/me")
    def me(request: Request) -> dict:
        staff = auth.require(request, "content.view", allow_pending_password=True)
        return {"staff": staff.public(), "must_change_password": auth.must_change_password(staff.id)}

    # ------------------------------------------------------------ staff administration
    @r.get("/v1/cms/staff")
    def list_staff(request: Request) -> dict:
        auth.require(request, "staff.manage")
        return {"staff": auth.list_staff()}

    @r.post("/v1/cms/staff")
    def create_staff(body: NewStaffBody, request: Request, response: Response) -> dict:
        actor = auth.require(request, "staff.manage")
        temp = temporary_password()
        try:
            staff = auth.create_staff(body.email, temp, body.role, body.exams, name=body.name,
                                      created_by=actor.id, must_change_password=True)
        except (StaffAuthError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        response.headers["Cache-Control"] = "no-store"
        return {"staff": auth.admin_view(staff.id), "temporary_password": temp}

    @r.put("/v1/cms/staff/{staff_id}")
    def update_staff(staff_id: str, body: UpdateStaffBody, request: Request) -> dict:
        actor = auth.require(request, "staff.manage")
        try:
            row = auth.update_staff(actor.id, staff_id, name=body.name, role=body.role, exams=body.exams,
                                    active=body.active)
        except StaffForbidden as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except StaffConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except StaffAuthError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"staff": row}

    @r.post("/v1/cms/staff/{staff_id}/reset")
    def reset_staff(staff_id: str, request: Request, response: Response) -> dict:
        actor = auth.require(request, "staff.manage")
        try:
            temp, row = auth.reset_staff(actor.id, staff_id)
        except StaffForbidden as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except StaffAuthError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        response.headers["Cache-Control"] = "no-store"
        return {"staff": row, "temporary_password": temp}

    return r
