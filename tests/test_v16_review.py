"""v0.16 adversarial review of v0.15: one regression test per confirmed defect (docs/39_V015_REVIEW.md)."""
from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone
import time

import pytest

from prepzy_check.db import Store


def _md(tmp_path, cases):
    import json
    import subprocess
    from pathlib import Path
    html = (Path(__file__).resolve().parents[1] / "web/app.html").read_text(encoding="utf-8")
    block = html.split("/*MD:BEGIN*/")[1].split("/*MD:END*/")[0]
    js = tmp_path / "md.js"
    js.write_text("const esc=(s)=>String(s).replace(/[&<>\"']/g,(c)=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c]));\n"
                  + block + "\nconst cases=" + json.dumps(cases) + ";\nconsole.log(JSON.stringify(cases.map(md)));",
                  encoding="utf-8")
    return json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)


def test_markdown_links_keep_underscores_and_stars_and_never_become_active_content(tmp_path):
    out = _md(tmp_path, ["[x](https://a.com/_a_b_)", "[x](https://a.com/*b*/c)", "[`c`](https://a.com)", "`a*b*c` and _it_",
                         "[click](javascript:alert(1))", "[a](https://e.com/\"onmouseover=\"alert(1))",
                         "[f](https://en.wikipedia.org/wiki/Function_(mathematics))", "\u0000 0 \u0000", "<img src=x onerror=1> [x](https://ok.org)"])
    assert 'href="https://a.com/_a_b_"' in out[0] and "<em>" not in out[0]
    assert 'href="https://a.com/*b*/c"' in out[1] and "<em>" not in out[1]
    assert "<code>c</code></a>" in out[2] and "\u0000" not in out[2]
    assert "<code>a*b*c</code>" in out[3] and "<em>it</em>" in out[3]
    assert "javascript:" not in out[4] and "href" not in out[4] and out[4] == "<p>click</p>"
    from html.parser import HTMLParser

    class Attrs(HTMLParser):
        def __init__(self):
            super().__init__()
            self.names = set()

        def handle_starttag(self, tag, attrs):
            self.names |= {n for n, _ in attrs}

    for rendered in out:
        p = Attrs()
        p.feed(rendered)
        assert p.names <= {"href", "target", "rel"}, (rendered, p.names)      # no injected on* attribute
    assert 'href="https://en.wikipedia.org/wiki/Function_(mathematics)"' in out[6]
    assert "\u0000" not in out[7]
    assert "<img" not in out[8] and "&lt;img" in out[8]


# ------------------------------------------------------------------ exams: state integrity and the clock
def _mocks():
    from prepzy_check.cartridge import load_all
    from prepzy_check.mocks import Mocks
    from prepzy_check.practice import Practice
    carts = load_all(__import__("pathlib").Path(__file__).resolve().parents[1] / "cartridges", include_unserved=True)
    store = Store(":memory:")
    return Mocks(store, carts, Practice(store, carts)), store


def test_parallel_answers_in_one_exam_are_all_kept():
    """State is one JSON document loaded, edited and saved per request; parallel requests erased
    each other (32 of 60 bursts of six answers lost at least one)."""
    import random
    mocks, _ = _mocks()
    for trial in range(15):
        v = mocks.create_mock("s1", "sat_math", rng=random.Random(trial))
        mid, items = v["id"], v["section"]["items"][:6]
        threads = [threading.Thread(target=lambda i=i: mocks.answer("s1", mid, i["id"], "A", seconds=1)) for i in items]
        [t.start() for t in threads]
        [t.join() for t in threads]
        assert len(mocks._load("s1", mid)["sections"][0]["answers"]) == len(items), trial


def test_an_answer_sent_after_the_time_limit_is_not_counted():
    import json
    import random
    from datetime import datetime, timedelta, timezone
    from prepzy_check.mocks import MockError
    mocks, store = _mocks()
    v = mocks.create_mock("s1", "sat_math", rng=random.Random(1))
    mid, first, second = v["id"], v["section"]["items"][0], v["section"]["items"][1]
    mocks.answer("s1", mid, first["id"], "A", seconds=2)                      # in time: counted
    st = mocks._load("s1", mid)
    st["sections"][0]["started"] = (datetime.now(timezone.utc) - timedelta(minutes=90)).isoformat()   # past the limit
    mocks._save(mid, st)
    with pytest.raises(MockError, match="time is up"):
        mocks.answer("s1", mid, second["id"], "B", seconds=2)
    st = mocks._load("s1", mid)
    assert st["sections"][0]["answers"] == {first["id"]: "A"}                 # the late answer is not stored
    assert st["sections"][0]["timed_out"] is True and st["pause"] is not None  # and the section was submitted


# ------------------------------------------------------------------ score maths
def test_gmat_totals_always_end_in_5_and_snap_to_the_nearest_reportable_score():
    """Totals were rounded to a multiple of 10 (then +5 in mocks), so practice screens showed 500,
    390, 620 (impossible GMAT scores) or a value up to 10 points from the nearest real one."""
    from prepzy_check.scoring import snap_gmat_total
    last = 0
    for k in range(0, 60001):
        x = 205 + k * 0.01
        got = snap_gmat_total(x)
        assert got % 10 == 5 and 205 <= got <= 805 and got >= last
        assert abs(got - x) <= 5 + 1e-9, (x, got)          # nearest of 205, 215, ..., 805
        last = got
    assert snap_gmat_total(100) == 205 and snap_gmat_total(900) == 805
    assert snap_gmat_total(505) == 505 and snap_gmat_total(509.9) == 505 and snap_gmat_total(510.1) == 515


def test_planner_gmat_estimate_with_no_answers_is_the_centre_of_the_quant_scale():
    from prepzy_check import intelligence as I
    from prepzy_check.cartridge import load_all
    carts = load_all(__import__("pathlib").Path(__file__).resolve().parents[1] / "cartridges", include_unserved=True)
    store = Store(":memory:")
    planner = I.StudyPlanner(store, carts, I.ConceptModel(store, carts), I.Goals(store))
    cur = planner.current("nobody", "gmat")
    for v in [cur["estimate"], *cur["range"]]:
        assert 60 <= v <= 90, cur                              # GMAT Quant section scale
    assert cur["estimate"] == 75                               # the centre of the scale


def test_act_composite_rounds_halves_up():
    from prepzy_check.scoring import half_up
    assert [half_up(x) for x in (25.5, 26.5, 26.49, 27.0, 0.5)] == [26, 27, 26, 27, 1]


# ------------------------------------------------------------------ sign-up enumeration
def test_signup_does_the_same_hashing_work_for_new_and_registered_addresses(monkeypatch):
    """A registered address skipped the ~30 ms password hash, a timing oracle on 'is this person a
    Prepzy user' that defeated the identical 202 reply."""
    from prepzy_check import verification as V
    from prepzy_check.accounts import Accounts
    store = Store(":memory:")
    acc = Accounts(store, b"s" * 32)
    ver = V.Verification(store, acc)
    acc.sign_up("known@b.co", "longpass1")
    calls = []
    real = V._hash
    monkeypatch.setattr(V, "_hash", lambda *a, **k: calls.append(1) or real(*a, **k))
    assert ver.start_signup(email="known@b.co", password="longpass1")[0] == "exists"
    n_exists = len(calls)
    assert ver.start_signup(email="fresh@b.co", password="longpass1")[0] == "new"
    assert n_exists == 1 and len(calls) - n_exists == 1


# ------------------------------------------------------------------ Mathpix reader
def _mathpix(lines, status=200, payload=None):
    import io

    import httpx
    from PIL import Image
    from prepzy_check.plugins import MathpixReader
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(buf, "JPEG")
    body = payload if payload is not None else {"line_data": [{"type": "math", "text": t, "confidence": 0.95, "included": True}
                                                              for t in lines]}
    reader = MathpixReader("id", "key", transport=httpx.MockTransport(lambda r: httpx.Response(status, json=body)))
    from engine.providers.base import ImageInput
    return reader, [ImageInput(data=buf.getvalue(), media_type="image/jpeg")]


@pytest.mark.parametrize("latex", [
    r"x = 5 \text{ thousand}",                 # the word changes the value; dropping it gave x = 5
    r"x = \pm 5",                              # became "+- 5" (read as -5 by a parser)
    r"x = 5 \quad y = 6",                      # two statements fused into "x = 5 y = 6"
    r"\text{Answer: } A",                      # prose read as the variable A
    r"(i) & 4x - 3y & 4",                      # a table row read as one expression
    r"\binom{5}{2}", r"\sum_{i=1}^{3} i", r"3 \neq 4", r"\overline{AB}",   # unknown LaTeX
])
def test_mathpix_lines_the_converter_cannot_read_exactly_are_left_for_the_student(latex):
    """The reader used the bare LaTeX-to-text step, which silently drops or rewrites such lines; the
    guarded converter the engine uses for every other reader returns None (the student confirms)."""
    reader, imgs = _mathpix([latex])
    working, _ = reader.read(imgs)
    sym = working.steps[0].sympy
    assert sym is None or ("or" in sym and latex == r"x = \pm 5"), (latex, sym)
    assert "+-" not in (sym or "") and sym != "x = 5" and sym != "A"


def test_mathpix_still_reads_plain_working_exactly():
    reader, imgs = _mathpix([r"\frac{x}{2} + 3 = 7", r"x^{2} - 5x + 6 = 0", r"2x \geq 4", r"50\%"])
    steps = reader.read(imgs)[0].steps
    assert [s.sympy for s in steps] == ["((x)/(2)) + 3 = 7", "x^2 - 5x + 6 = 0", "2x >= 4", "(50/100)"]


@pytest.mark.parametrize("payload", [[], {"line_data": [["not", "an", "object"]]}, {"error": "x", "error_info": "plain string"},
                                     {"line_data": [{"text": "x=1", "confidence": "high"}]}])
def test_mathpix_malformed_replies_are_provider_errors_not_crashes(payload):
    """A reply of an unexpected shape raised AttributeError/TypeError, which the photo route does not
    catch as a provider failure (500, and the student's check unit was not refunded)."""
    from engine.providers.base import ProviderError
    reader, imgs = _mathpix([], payload=payload)
    with pytest.raises(ProviderError):
        reader.read(imgs)


def test_mathpix_secrets_never_appear_in_errors():
    import httpx
    from engine.providers.base import ProviderError, ImageInput
    from prepzy_check.plugins import MathpixReader
    reader, imgs = _mathpix([])

    def boom(request):
        raise httpx.ConnectTimeout("timed out talking to api.mathpix.com", request=request)

    reader = MathpixReader("APPID-SECRET", "APPKEY-SECRET", transport=httpx.MockTransport(boom))
    with pytest.raises(ProviderError) as exc:
        reader.read(imgs)
    assert "APPID-SECRET" not in str(exc.value) and "APPKEY-SECRET" not in str(exc.value)
    down = MathpixReader("APPID-SECRET", "APPKEY-SECRET", transport=httpx.MockTransport(lambda r: httpx.Response(401, text="bad key APPKEY-SECRET")))
    with pytest.raises(ProviderError) as exc:
        down.read(imgs)
    assert "APPKEY-SECRET" not in str(exc.value)



def test_photo_check_unit_is_refunded_when_the_reader_fails_in_an_unexpected_way(monkeypatch):
    """Only ProviderError/ValueError/NoReaderError refunded the check unit; any other reader failure
    was a 500 that kept the student's unit."""
    from fastapi.testclient import TestClient
    from prepzy_check.api import create_app

    class Broken:
        name = "broken"

        def read(self, images, question_text=None):
            raise RuntimeError("reader exploded")

    monkeypatch.setenv("PREPZY_AUTH_SECRET", "q" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")
    store = Store(":memory:")
    app = create_app(serve_web=False, db=store, reader=Broken())
    c = TestClient(app, raise_server_exceptions=False)
    tok = c.post("/v1/auth/signup", json={"email": "p@b.co", "password": "longpass1", "country": "US",
                                          "exam": "sat_math", "birth_year": 1990}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    before = c.get("/v1/me", headers=h).json()["entitlement"]["used_today"]["check"]
    r = c.post("/v1/check/photo/preview", headers=h, data={"cartridge": "sat_math", "question_text": "2x=4"},
               files=[("photos", ("w.jpg", b"\xff\xd8\xff", "image/jpeg"))])
    assert r.status_code == 500
    assert c.get("/v1/me", headers=h).json()["entitlement"]["used_today"]["check"] == before


# ------------------------------------------------------------------ chat retention, export, erasure (coverage the v0.15 tests lacked)
def test_chat_older_than_30_days_is_purged_and_newer_is_kept_and_export_and_erasure_cover_it():
    from prepzy_check import retention
    from prepzy_check.erasure import erase_student, export_student
    store = Store(":memory:")
    with store.tx() as c:
        for days, text in ((45, "old"), (31, "just over"), (29, "recent"), (0, "today")):
            c.execute("INSERT INTO assistant_messages(student, thread, role, content, created) "
                      "VALUES ('s1','th_a','user',?, ?)",
                          (text, (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")))
        c.execute("INSERT INTO assistant_messages(student, thread, role, content) VALUES ('s2','th_b','user','other')")
    out = retention.purge_expired(store)
    assert out["assistant_messages"] == 2
    kept = [r["content"] for r in store.all("SELECT content FROM assistant_messages WHERE student='s1' ORDER BY id")]
    assert kept == ["recent", "today"]
    exported = export_student(store, None, "s1")["tables"]["assistant_messages"]
    assert [r["content"] for r in exported] == ["recent", "today"]
    erase_student(store, None, "s1", b"k" * 32)
    assert store.one("SELECT COUNT(*) n FROM assistant_messages WHERE student='s1'")["n"] == 0
    assert store.one("SELECT COUNT(*) n FROM assistant_messages WHERE student='s2'")["n"] == 1   # nobody else's


# ------------------------------------------------------------------ study plan edge cases
def test_plan_with_a_test_date_in_the_past_says_so_instead_of_showing_one_day_to_go():
    """A stored test date that has since passed was clamped to 'days_to_test: 1', the same as a test
    tomorrow, and the plan carried on as if the test were still ahead."""
    from datetime import date, timedelta
    from prepzy_check import intelligence as I
    from prepzy_check.cartridge import load_all
    carts = load_all(__import__("pathlib").Path(__file__).resolve().parents[1] / "cartridges", include_unserved=True)
    store = Store(":memory:")
    goals = I.Goals(store)
    planner = I.StudyPlanner(store, carts, I.ConceptModel(store, carts), goals)
    goals.set("s1", "sat", 650, (date.today() + timedelta(days=10)).isoformat(), 6)
    soon = planner.plan("s1", today=date.today() + timedelta(days=9))          # test tomorrow
    assert soon["days_to_test"] == 1 and soon["test_date_passed"] is False and "message" not in soon
    gone = planner.plan("s1", today=date.today() + timedelta(days=30))         # test was 20 days ago
    assert gone["days_to_test"] == 0 and gone["test_date_passed"] is True and "passed" in gone["message"]
    assert len(gone["weeks"]) == 1 and len(gone["today"]) <= 3                  # still a usable, finite plan
    import json
    assert json.loads(json.dumps(gone, default=str))


def test_ask_prepzy_replies_typeset_maths_with_the_same_rules_as_mx(tmp_path):
    """S4 (freeze brief): maths in Ask Prepzy replies uses mx's rules; code spans and links stay untouched."""
    out = _md(tmp_path, ["Solve x^2 - 5x = 0, so x <= 5.", "- a_1 + a_{2}\n- sqrt(16)", "Use `x^2` literally",
                         "**Key:** $\\dfrac{3}{4}$ of 25\\pi", "A jacket costs $40."])
    assert "x<sup>2</sup>" in out[0] and "≤" in out[0]
    assert "a<sub>1</sub>" in out[1] and "a<sub>2</sub>" in out[1] and "mroot" in out[1]
    assert "<code>x^2</code>" in out[2] and "<sup>" not in out[2]
    assert "<strong>Key:</strong>" in out[3] and "mfrac" in out[3] and "π" in out[3]
    assert "$40" in out[4]
