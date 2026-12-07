"""End-to-end browser tests (Playwright, Chromium). Run with `pytest -m e2e tests/e2e` (excluded from the
default run by pyproject addopts). One live server per session on a free port, with a fresh SQLite file.

Fixtures:
  live_server -> base URL (http://127.0.0.1:PORT); app at live_server.app via `server_app` fixture
  browser     -> a Chromium browser (session)
  page        -> a new page per test, 390x844 light by default; use `page_for(width, dark)` for others
  console_errors -> list collecting console errors and CSP violations for the current page
"""

from __future__ import annotations

import os
import socket
import threading
import time

import pytest

pytestmark = pytest.mark.e2e


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


E2E_MODEL = "claude-sonnet-4-5-20250929"          # a pinned, priced id, so metering behaves as in production


class FakeLLM:
    """A model provider the tests drive: it never leaves the machine. `reply` is what Ask Prepzy says, `delay`
    how long the model "thinks" (seconds), `fail` makes the next calls raise as a provider outage would."""
    name = "anthropic"
    model = E2E_MODEL

    def __init__(self):
        self.reset()

    def reset(self):
        self.reply = ("**Ratios** first. Write the parts, then scale them.\n\n1. Add the parts\n2. Divide the "
                      "total by that sum\n3. Multiply each part\n\n" + "Keep the units next to every number. " * 12)
        self.delay, self.fail, self.calls, self.prompts = 0.0, False, 0, []

    def _usage(self):
        from engine.providers.base import ModelUsage
        return ModelUsage(input_tokens=400, output_tokens=150, provider="anthropic", model=E2E_MODEL)

    def complete_text(self, *, system, prompt, max_tokens=800):
        from engine.providers.base import ModelResponse, ProviderError
        self.calls += 1
        self.prompts.append(prompt)
        if self.delay:
            time.sleep(self.delay)
        if self.fail:
            raise ProviderError("e2e: provider down")
        return ModelResponse({}, self._usage(), self.reply)

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
        from engine.providers.base import ModelResponse, ProviderError
        self.calls += 1
        if self.fail:
            raise ProviderError("e2e: provider down")
        return ModelResponse({"steps": [], "message": "Look at the first step again. What changes?",
                              "final_answer": None}, self._usage())


E2E_ENV = ("PREPZY_AI_DAILY_CAP_USD", "PREPZY_AI_MONTHLY_CAP_USD", "PREPZY_AI_TOKENS_DAILY_FREE",
           "PREPZY_AI_TOKENS_MONTHLY_FREE", "PREPZY_AI_TOKENS_DAILY_PAID", "PREPZY_AI_TOKENS_MONTHLY_PAID")


@pytest.fixture(scope="session")
def fake_llm_session():
    return FakeLLM()


@pytest.fixture()
def fake_llm(fake_llm_session):
    """The server's model, reset before and after each test (and the AI cost settings with it: the app reads
    them from the environment on every call, so a test can set os.environ[...] to exhaust a budget or a cap)."""
    saved = {k: os.environ.get(k) for k in E2E_ENV}
    fake_llm_session.reset()
    yield fake_llm_session
    fake_llm_session.reset()
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


@pytest.fixture(scope="session")
def server_app(tmp_path_factory, fake_llm_session):
    os.environ.setdefault("PREPZY_AUTH_SECRET", "e2e-secret-" + "x" * 24)
    os.environ.setdefault("PREPZY_ADMIN_TOKEN", "e2e-admin-token-0123456789")
    os.environ.setdefault("PREPZY_SIGNUP_MODE", "instant")
    os.environ.setdefault("PREPZY_LIMITS_PROFILE", "standard")   # the published daily limits, as in production
    from prepzy_check import ai_cost, app_routes
    from prepzy_check.api import create_app
    app_routes.SIGNUPS_PER_IP_PER_HOUR = 100_000          # every test signs up from 127.0.0.1
    from prepzy_check.db import Store
    from prepzy_check.plugins import VisionLLMReader
    from prepzy_check.skill_profile import ProfileStore
    tmp = tmp_path_factory.mktemp("e2e")
    db = Store(str(tmp / "e2e.db"))
    llm = ai_cost.MeteredProvider(fake_llm_session)       # as api._app_from_env: the photo reader shares it
    return create_app(store=ProfileStore(tmp, b"0123456789abcdef-secret"), serve_web=True, db=db, llm=llm,
                      reader=VisionLLMReader(llm))


@pytest.fixture(scope="session")
def live_server(server_app):
    import uvicorn
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(server_app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(200):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    t.join(timeout=10)


@pytest.fixture(scope="session")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        # PREPZY_E2E_CHANNEL=msedge (or chrome) uses an installed browser instead of Playwright's own Chromium
        channel = os.environ.get("PREPZY_E2E_CHANNEL") or None
        b = p.chromium.launch(channel=channel)
        yield b
        b.close()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Remember whether the test body failed, so `page_for` keeps the Playwright trace of a failure."""
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call":
        item.e2e_failed = rep.failed


@pytest.fixture()
def page_for(browser, request):
    """With PREPZY_E2E_TRACE_DIR set (the CI `e2e` job), every context records a Playwright trace and the
    trace of a failed test is kept there as <test>-<n>.zip (open with `playwright show-trace`)."""
    pages = []
    trace_dir = os.environ.get("PREPZY_E2E_TRACE_DIR")

    def make(width=390, height=844, dark=False):
        ctx = browser.new_context(viewport={"width": width, "height": height},
                                  color_scheme="dark" if dark else "light")
        if trace_dir:
            ctx.tracing.start(screenshots=True, snapshots=True)
        pg = ctx.new_page()
        pg.errors = []
        pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        pages.append(ctx)
        return pg
    yield make
    failed = getattr(request.node, "e2e_failed", False)
    for n, c in enumerate(pages):
        if trace_dir:
            if failed:
                os.makedirs(trace_dir, exist_ok=True)
                safe = "".join(ch if ch.isalnum() else "_" for ch in request.node.name)[:80]
                c.tracing.stop(path=os.path.join(trace_dir, f"{safe}-{n}.zip"))
            else:
                c.tracing.stop()
        c.close()


@pytest.fixture()
def page(page_for):
    return page_for()


class FakePayHttp:
    """Stands in for Stripe and Razorpay's HTTP APIs (billing.Billing._http): records each request and answers as
    the provider would for a new Checkout Session / Order. Nothing leaves the machine."""

    def __init__(self, base):
        self.base, self.requests = base, []

    def post(self, url, **kw):
        self.requests.append({"url": url, **kw})

        class R:
            status_code = 200

            def json(_self):
                if "stripe.com" in url:
                    return {"id": "cs_test_e2e", "url": self.base + "/healthz?stripe_checkout=cs_test_e2e"}
                return {"id": "order_e2e123"}
        return R()


@pytest.fixture()
def payments(server_app, live_server):
    """Payments switched on for one test, with the provider calls faked (test keys only)."""
    billing = server_app.state.billing
    saved_env, saved_http = dict(billing.env), billing._http
    fake = FakePayHttp(live_server)
    billing.env.update(STRIPE_SECRET_KEY="sk_test_e2e", RAZORPAY_KEY_ID="rzp_test_e2e",
                       RAZORPAY_KEY_SECRET="e2e-secret", PREPZY_PUBLIC_URL=live_server)
    billing._http = fake
    yield fake
    billing.env, billing._http = saved_env, saved_http


_n = [0]


def new_account(live_server, *, birth_year=1995, country="US", **extra) -> dict:
    """An account made through the API: {"token", "refresh_token", "student_id", "email"}."""
    import json
    import urllib.request
    _n[0] += 1
    email = f"e2e{_n[0]}-{int(time.time() * 1000) % 100000}@example.test"
    body = {"email": email, "password": "longpass1", "name": "Asha Rao", "birth_year": birth_year,
            "country": country, **extra}
    req = urllib.request.Request(live_server + "/v1/auth/signup", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        out = json.loads(r.read())
    return {**out, "email": email}


def call(live_server, token, method, path, body=None):
    import json
    import urllib.request
    req = urllib.request.Request(live_server + path, method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")


def sign_in(pg, live_server, account, *, exam="sat_math", route="/app"):
    """Open the web app already signed in as `account`. The app keeps the refresh token in localStorage (pz_rt)
    and the access token in sessionStorage (pz_at), exactly as it does after a real sign-in."""
    pg.goto(live_server + "/favicon.ico")
    pg.evaluate("""([t, r, exam]) => { sessionStorage.setItem('pz_at', t); if (r) localStorage.setItem('pz_rt', r);
        localStorage.setItem('pz_exam', exam); }""", [account["token"], account.get("refresh_token"), exam])
    pg.goto(live_server + route)


def no_horizontal_overflow(pg) -> bool:
    return pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
