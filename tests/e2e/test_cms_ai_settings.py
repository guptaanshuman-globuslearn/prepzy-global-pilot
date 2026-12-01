"""CMS AI settings (web/cms.html, docs/48 section 9) in a real browser against the REAL /v1/cms/ai/* backend
(cms_ai_routes.py, ai_routing.py). test_cms_ui.py covers the same screen with mocked routes only.

As an admin: the catalog and the feature list, "key configured" badges, a feature moved to another pinned and
priced model (saved, with a history entry), the server's 422 for an unpinned model, a feature switched off, a
generation route for one exam and content area, Generate with the fake provider (job listed, draft revisions
linked and openable). An approver sees the configuration read-only; a writer has no AI settings at all.
No console or CSP errors and no horizontal overflow at 1280 and 390 px.

The provider is the session's fake (conftest.FakeLLM); nothing leaves the machine. The API key is a made-up
value in the environment of the test server: the routes only ever say whether one is set.
"""

from __future__ import annotations

import json
import re

import pytest
from conftest import E2E_MODEL, no_horizontal_overflow
from playwright.sync_api import expect
from test_cms_ui import check_page, ctx_for, new_staff, real_errors, sign_in  # noqa: F401 (ctx_for is a fixture)

pytestmark = pytest.mark.e2e

HAIKU = "claude-haiku-4-5-20251001"                # pinned, priced, chat: a valid choice for assistant_chat
UNPINNED = "claude-sonnet-latest"                  # in the catalog (PREPZY_AI_CATALOG) but a floating alias
SKILL = "linear_equations_one_variable"
AI_TABLES = ("ai_feature_config", "ai_feature_history", "ai_generation_routes", "ai_generation_jobs")


def gen_item(n: int, c: int, valid: bool = True) -> dict:
    """A generated multiple-choice item that passes the CMS validation pipeline (as tests/test_v19_ai_config.py)."""
    total = n * 9 + c
    return {"content_area": "Algebra", "skill": SKILL, "answer_format": "multiple_choice",
            "question": f"A plumber charges a flat fee of {c} dollars plus {n} dollars per metre of pipe. A job cost "
                        f"{total} dollars. If {n}m + {c} = {total}, how many metres m of pipe were used?",
            "choices": {"A": "8", "B": "9", "C": str((total + c) / n), "D": str(total - c)},
            "answer": {"choice": "B" if valid else "E"}, "key_values": {"m": 9}, "givens": [f"{n}*m + {c} = {total}"],
            "solution": [f"{n}m + {c} = {total}", f"{n}m = {total - c} (subtract {c} from both sides)", "m = 9",
                         "Answer: B"],
            "faster_method": f"Try the choices: {n}(9) + {c} = {total}, so B.",
            "traps": [{"answer": "C", "error_type": "slip", "why": f"{c} was added to {total} instead of subtracted "
                       "when it moved across the = sign.", "corrected_step": f"{n}m = {total} - {c} = {total - c}",
                       "trap_values": [(total + c) / n], "misconception": "lin.move_term_keeps_sign"},
                      {"answer": "D", "error_type": "strategy", "why": f"The working stopped at {n}m = {total - c}; "
                       f"the question asks for m, so divide by {n}.", "corrected_step": f"m = {total - c}/{n} = 9",
                       "misconception": "lin.stopped_early"}],
            "difficulty": "easy"}


def _wipe(routing):
    with routing.db.tx() as c:
        for t in AI_TABLES:
            c.execute(f"DELETE FROM {t}")
        routing._bump(c)
    routing._instances.clear()
    routing.reload()


@pytest.fixture()
def ai_backend(server_app, fake_llm, monkeypatch):
    """The real AI configuration backend with: an Anthropic key set and no OpenAI key, one unpinned model in the
    catalog, and the fake provider answering generation calls. Every CMS choice made by a test is removed
    afterwards, so the other journeys keep the start-up (environment) model."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-e2e-never-shown-0123456789")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("PREPZY_LLM", raising=False)
    monkeypatch.delenv("PREPZY_LLM_MODEL", raising=False)
    monkeypatch.setenv("PREPZY_AI_CATALOG",
                       json.dumps({UNPINNED: {"provider": "anthropic", "capabilities": ["chat", "vision"]}}))
    routing = server_app.state.ai_routing

    class Routed:
        """What the factory builds for a CMS-chosen model: the session fake under that model id."""

        def __init__(self, provider, model):
            self.name, self.model = provider, model

        def __getattr__(self, name):
            return getattr(fake_llm, name)

    monkeypatch.setattr(routing, "factory", lambda provider, model, *, temperature=None, env=None: Routed(provider, model))
    sent = []

    def complete_json(*, system, prompt, images=None, max_tokens=2000):
        from engine.providers.base import ModelResponse
        sent.append(prompt)
        payload = {"items": [gen_item(4, 7), gen_item(5, 3), gen_item(6, 2, valid=False)]}
        return ModelResponse(payload, fake_llm._usage(), json.dumps(payload))

    monkeypatch.setattr(fake_llm, "complete_json", complete_json, raising=False)
    _wipe(routing)
    routing.generation_prompts = sent
    yield routing
    _wipe(routing)


def feature_row(pg, label):
    return pg.get_by_role("row").filter(has=pg.get_by_role("rowheader", name=re.compile("^" + re.escape(label))))


def test_admin_configures_ai_against_the_real_backend(live_server, server_app, ctx_for, ai_backend):
    routing = ai_backend
    admin_staff, admin = new_staff(server_app, "admin", exams=("*",), name="Ada Admin")
    pg = ctx_for(1280)
    sign_in(pg, live_server, admin)
    assert pg.get_by_role("navigation").get_by_role("link", name="AI settings").count() == 1
    pg.goto(live_server + "/cms#/ai")
    expect(pg.locator("main h1")).to_have_text("AI settings")

    # ---- catalog: providers, whether each key is set (never the key), capabilities
    providers = pg.get_by_role("region", name="Providers")
    expect(providers).to_contain_text("Anthropic")
    expect(providers.get_by_text("key configured: yes")).to_have_count(1)        # Anthropic
    expect(providers.get_by_text("key configured: no")).to_have_count(1)         # OpenAI
    expect(providers).to_contain_text("on device, no server call")
    expect(providers).to_contain_text("chat, vision")
    assert "sk-e2e" not in pg.content()

    # ---- features: all nine, the environment default with its key badge
    table = pg.get_by_role("table", name="Features")
    expect(table.locator("tbody tr")).to_have_count(len(__import__("prepzy_check.ai_routing", fromlist=["FEATURES"]).FEATURES))
    for label in ("Study assistant chat", "Ask about this question", "Photo reading", "English writing scoring",
                  "Text to speech", "Speech to text", "Question generation"):
        expect(table).to_contain_text(label)
    chat = feature_row(pg, "Study assistant chat")
    expect(chat).to_contain_text(E2E_MODEL)
    expect(chat).to_contain_text("environment")
    expect(chat.locator(".badge-key")).to_have_text("key configured")
    expect(feature_row(pg, "Text to speech")).to_contain_text("On the device (browser)")
    check_page(pg, "ai features 1280", allow=(401,))

    # ---- an unpinned model: the server's 422 is shown, nothing is saved
    pg.get_by_role("button", name="Change Study assistant chat").click()
    dlg = pg.get_by_role("dialog", name="AI for Study assistant chat")
    options = dlg.get_by_label("Model").locator("option").all_inner_texts()
    assert any(o.startswith(HAIKU) and "$1/$5 per M tokens" in o and "lacks" not in o for o in options), options
    assert any(o.startswith(UNPINNED) and "(not pinned)" in o for o in options), options
    assert "browser" not in dlg.get_by_label("Provider").locator("option").evaluate_all("(o) => o.map((x) => x.value)")
    dlg.get_by_label("Model").select_option(UNPINNED)
    dlg.get_by_role("button", name="Save").click()
    expect(dlg.get_by_role("alert")).to_contain_text("not a pinned model id")
    expect(dlg.get_by_role("alert")).to_contain_text("floating alias")
    assert routing.resolve("assistant_chat").source == "env"

    # ---- a provider with no key is refused too, with the name of the variable (never a value)
    dlg.get_by_label("Provider").select_option("openai")
    dlg.get_by_role("button", name="Save").click()
    expect(dlg.get_by_role("alert")).to_contain_text("OPENAI_API_KEY is not set on the server")

    # ---- another pinned, priced model: saved, shown, in the history
    dlg.get_by_label("Provider").select_option("anthropic")
    dlg.get_by_label("Model").select_option(HAIKU)
    dlg.get_by_label("Temperature").fill("0.2")
    dlg.get_by_role("button", name="Save").click()
    expect(dlg).to_have_count(0)
    expect(pg.locator("#flash")).to_contain_text("Study assistant chat now uses Anthropic / " + HAIKU)
    expect(chat).to_contain_text(HAIKU)
    expect(chat).to_contain_text("CMS")
    expect(chat).to_contain_text("temperature 0.2")
    expect(chat).to_contain_text("Ada Admin")
    res = routing.resolve("assistant_chat")
    assert (res.provider, res.model, res.params, res.source) == ("anthropic", HAIKU, {"temperature": 0.2}, "cms")
    pg.get_by_role("button", name="History of Study assistant chat").click()
    hist = pg.get_by_role("dialog", name="History: Study assistant chat")
    expect(hist.locator("tbody tr")).to_have_count(1)
    expect(hist.locator("tbody tr")).to_contain_text("Anthropic / " + HAIKU)
    expect(hist.locator("tbody tr")).to_contain_text("Ada Admin")
    check_page(pg, "ai history 1280", allow=(401, 422))
    pg.keyboard.press("Escape")
    expect(hist).to_have_count(0)

    # ---- a feature switched off
    pg.get_by_role("button", name="Change English writing scoring").click()
    dlg = pg.get_by_role("dialog", name="AI for English writing scoring")
    dlg.get_by_label("Provider").select_option("off")
    dlg.get_by_role("button", name="Save").click()
    expect(dlg).to_have_count(0)
    scoring = feature_row(pg, "English writing scoring")
    expect(scoring).to_contain_text("Off (code-built answers only)")
    expect(scoring).not_to_contain_text(E2E_MODEL)
    assert routing.resolve("english_scoring").calls_a_server is False
    # and one left configured but disabled
    pg.get_by_role("button", name="Change Ask about this question").click()
    dlg = pg.get_by_role("dialog", name="AI for Ask about this question")
    dlg.get_by_label("Enabled").uncheck()
    dlg.get_by_role("button", name="Save").click()
    expect(dlg).to_have_count(0)
    expect(feature_row(pg, "Ask about this question")).to_contain_text("disabled")
    assert routing.resolve("ask_question").enabled is False

    # ---- a generation route for one exam and content area
    pg.get_by_role("tab", name="Generation routes").click()
    panel = pg.get_by_role("tabpanel")
    expect(panel).to_contain_text("No routes: question generation is off.")
    panel.get_by_role("button", name="Add route").click()
    route = panel.get_by_role("group", name="Route 1")
    route.get_by_label("Exam").select_option("sat_math")
    route = panel.get_by_role("group", name="Route 1")                 # the card is redrawn for the exam's areas
    route.get_by_label("Content area").select_option("Algebra")
    route.get_by_label("Model").select_option(E2E_MODEL)
    route.get_by_label("Items per run (max)").fill("3")
    route.get_by_label("Items per run (max)").dispatch_event("change")
    panel.get_by_role("button", name="Save all routes").click()
    expect(panel.get_by_text("Routes saved.")).to_be_visible()
    saved = routing.routes()
    assert len(saved) == 1 and (saved[0]["cartridge"], saved[0]["content_area"], saved[0]["skill"]) == \
        ("sat_math", "Algebra", "*")
    assert (saved[0]["provider"], saved[0]["model"], saved[0]["max_items_per_run"], saved[0]["daily_item_cap"]) == \
        ("anthropic", E2E_MODEL, 3, 50)
    route = panel.get_by_role("group", name=f"Route 1 (#{saved[0]['id']})")
    expect(route).to_be_visible()
    # a saved route (which now carries the server's read-only fields) can be edited and saved again,
    # and a second route added with nothing chosen but the defaults is accepted
    route.get_by_label("Items per day (cap)").fill("40")
    route.get_by_label("Items per day (cap)").dispatch_event("change")
    panel.get_by_role("button", name="Add route").click()
    panel.get_by_role("button", name="Save all routes").click()
    expect(panel.get_by_text("Routes saved.")).to_be_visible()
    expect(panel.get_by_role("group")).to_have_count(2)
    saved = {r["cartridge"]: r for r in routing.routes()}
    assert saved["sat_math"]["daily_item_cap"] == 40 and saved["*"]["model"]
    # a refused list shows the server's reasons per field
    panel.get_by_role("group", name=re.compile("^Route 2")).get_by_label("Items per run (max)").fill("500")
    panel.get_by_role("group", name=re.compile("^Route 2")).get_by_label("Items per run (max)").dispatch_event("change")
    panel.get_by_role("button", name="Save all routes").click()
    expect(panel.get_by_role("alert")).to_contain_text("routes[1].max_items_per_run: a whole number from 1 to 50")
    panel.get_by_role("button", name="Remove route 2").click()
    panel.get_by_role("button", name="Save all routes").click()
    expect(panel.get_by_text("Routes saved.")).to_be_visible()
    assert len(routing.routes()) == 1
    check_page(pg, "ai routes 1280", allow=(401, 422))

    # ---- generate with the fake provider: drafts linked, the bad item rejected with the reason
    pg.get_by_role("tab", name="Generate").click()
    panel = pg.get_by_role("tabpanel")
    panel.get_by_label("Exam").select_option("sat_math")
    panel.get_by_label("Content area").select_option("Algebra")
    panel.get_by_label("Skill").select_option(SKILL)
    panel.get_by_label("How many").fill("3")
    panel.get_by_label("Instructions (optional)").fill("Word problems, no calculator.")
    panel.get_by_role("button", name="Generate drafts").click()
    expect(panel.get_by_role("status").or_(panel.locator(".msg.ok")).first).to_be_visible()
    expect(panel.locator(".msg.ok")).to_contain_text("2 drafts created, 1 rejected")
    job_id = re.search(r"Job (job-[0-9a-f]+)", panel.locator(".msg.ok").inner_text()).group(1)
    expect(panel.locator(".msg.ok")).to_contain_text("failed validation")
    links = panel.locator(".msg.ok").get_by_role("link")
    expect(links).to_have_count(2)
    rev_ids = [int(t.lstrip("#")) for t in links.all_inner_texts()]
    assert "Word problems, no calculator." in routing.generation_prompts[-1]
    check_page(pg, "ai generate 1280", allow=(401, 422))

    # ---- the job is listed, with its draft revisions linked and the person who ran it
    pg.get_by_role("tab", name="Jobs").click()
    panel = pg.get_by_role("tabpanel")
    job = panel.get_by_role("row").filter(has_text=job_id)
    expect(job).to_have_count(1)
    expect(job).to_contain_text("sat_math · Algebra · " + SKILL)
    expect(job).to_contain_text(E2E_MODEL)
    expect(job).to_contain_text("done")
    expect(job).to_contain_text("Ada Admin")
    expect(job).to_contain_text("$0.003")                        # 400 in + 150 out tokens at $3 / $15 per million
    for rid in rev_ids:
        expect(job.get_by_role("link", name=f"#{rid}")).to_have_attribute("href", f"#/revision/{rid}")
    check_page(pg, "ai jobs 1280", allow=(401, 422))

    # ---- a linked draft opens: a draft by this admin, written by the AI helper, awaiting review
    job.get_by_role("link", name=f"#{rev_ids[0]}").click()
    expect(pg.locator("main h1")).to_contain_text(str(rev_ids[0]))
    expect(pg.locator("main")).to_contain_text("A plumber charges a flat fee")
    expect(pg.locator("main")).to_contain_text("draft")
    rev = server_app.state.cms.extras["content"]
    row = routing.db.one("SELECT state, author FROM content_revisions WHERE id=?", (rev_ids[0],))
    assert rev is not None and row["state"] == "draft" and row["author"] == admin_staff.id
    check_page(pg, "generated draft 1280", allow=(401, 422))

    # ---- the same screen at 390 px: every tab fits
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.goto(live_server + "/cms#/ai")
    expect(feature_row(pg, "Study assistant chat")).to_contain_text(HAIKU)
    check_page(pg, "ai features 390", allow=(401, 422))
    pg.get_by_role("button", name="Change Study assistant chat").click()
    dlg = pg.get_by_role("dialog", name="AI for Study assistant chat")
    expect(dlg.get_by_label("Model")).to_have_value(HAIKU)
    assert no_horizontal_overflow(pg)
    assert dlg.evaluate("(d) => d.getBoundingClientRect().right <= window.innerWidth + 1 && d.scrollWidth <= d.clientWidth + 1")
    pg.keyboard.press("Escape")
    for tab in ("Generation routes", "Generate", "Jobs"):
        pg.get_by_role("tab", name=tab).click()
        expect(pg.get_by_role("tabpanel").locator(".loading")).to_have_count(0)
        check_page(pg, f"ai {tab} 390", allow=(401, 422))
    assert not real_errors(pg, allow=(401, 422)), pg.errors


def test_approver_sees_ai_settings_read_only(live_server, server_app, ctx_for, ai_backend):
    routing = ai_backend
    admin_staff, _ = new_staff(server_app, "admin", exams=("*",), name="Ada Admin")
    routing.set_feature("assistant_chat", {"provider": "anthropic", "model": HAIKU}, admin_staff.id)
    routing.set_routes({"routes": [{"cartridge": "sat_math", "content_area": "Algebra", "provider": "anthropic",
                                    "model": E2E_MODEL}]}, admin_staff.id, server_app.state.cms.cartridges)
    _, approver = new_staff(server_app, "approver", name="Priya Approver")
    pg = ctx_for(390, 844)
    sign_in(pg, live_server, approver)
    me = pg.evaluate("() => fetch('/v1/cms/me', {credentials: 'same-origin'}).then((r) => r.json())")
    perms = set(me["staff"]["permissions"])
    assert {"ai.view", "ai.generate"} <= perms and "ai.configure" not in perms, me
    pg.goto(live_server + "/cms#/ai")
    expect(pg.locator("main h1")).to_have_text("AI settings")
    chat = feature_row(pg, "Study assistant chat")
    expect(chat).to_contain_text(HAIKU)
    expect(chat.locator(".badge-key")).to_have_text("key configured")
    expect(pg.get_by_role("button", name=re.compile("^Change "))).to_have_count(0)
    expect(pg.get_by_role("button", name=re.compile("^History of "))).to_have_count(len(__import__("prepzy_check.ai_routing", fromlist=["FEATURES"]).FEATURES))
    pg.get_by_role("button", name="History of Study assistant chat").click()
    expect(pg.get_by_role("dialog").locator("tbody tr")).to_have_count(1)
    pg.keyboard.press("Escape")
    check_page(pg, "approver ai features 390", allow=(401,))
    pg.get_by_role("tab", name="Generation routes").click()
    panel = pg.get_by_role("tabpanel")
    route = panel.get_by_role("group", name=re.compile("^Route 1"))
    expect(route.get_by_label("Content area")).to_have_value("Algebra")
    expect(route.get_by_label("Model")).to_have_value(E2E_MODEL)
    for label in ("Exam", "Content area", "Skill", "Provider", "Model", "Items per run (max)", "Items per day (cap)",
                  "Enabled"):
        expect(route.get_by_label(label)).to_be_disabled()
    for name in ("Add route", "Save all routes", "Remove route 1"):
        expect(panel.get_by_role("button", name=name)).to_have_count(0)
    check_page(pg, "approver ai routes 390", allow=(401,))
    pg.get_by_role("tab", name="Jobs").click()
    expect(pg.get_by_role("tabpanel")).to_contain_text("No generation jobs yet.")
    check_page(pg, "approver ai jobs 390", allow=(401,))
    # the server agrees: a configuration write from this session is refused
    status = pg.evaluate("""() => fetch('/v1/cms/ai/features/assistant_chat', {method: 'PUT', credentials: 'same-origin',
        headers: {'X-CMS': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({provider: 'off', model: ''})})
        .then((r) => r.status)""")
    assert status == 403
    assert routing.resolve("assistant_chat").model == HAIKU


def test_writer_has_no_ai_settings(live_server, server_app, ctx_for, ai_backend):
    _, writer = new_staff(server_app, "writer")
    pg = ctx_for(1280)
    sign_in(pg, live_server, writer)
    expect(pg.get_by_role("navigation").get_by_role("link").first).to_be_visible()
    expect(pg.get_by_role("navigation").get_by_role("link", name="AI settings")).to_have_count(0)
    pg.goto(live_server + "/cms#/ai")
    expect(pg.locator("main h1")).to_have_text("Not available")
    expect(pg.locator("main")).to_contain_text("Your role cannot use this section.")
    assert not any("/v1/cms/ai/" in u for u in pg.urls)
    check_page(pg, "writer no ai", allow=(401,))
    assert pg.evaluate("() => fetch('/v1/cms/ai/catalog', {credentials: 'same-origin'}).then((r) => r.status)") == 403
