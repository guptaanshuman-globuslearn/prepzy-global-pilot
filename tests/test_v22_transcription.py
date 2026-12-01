"""v0.22 maths handwriting transcription (transcribe/, docs/54).

Every image here is synthetic (drawn by Pillow); no student data is used. The reader is scripted, so the
tests show what this layer does with a reading, not how good any real reader is.
"""

from __future__ import annotations

import hashlib
import io
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from engine.domain.models import BoundingBox, ParsedWorking, Step
from engine.providers.base import ProviderError, UnreadableInputError, UsageLog
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore
from prepzy_check.transcribe import ingest, pipeline, store as txstore, structure


# ------------------------------------------------------------------ fixtures
def _image(fmt="JPEG", size=(1200, 900), orientation=None, colour=(250, 250, 250)) -> bytes:
    im = Image.new("RGB", size, colour)
    d = ImageDraw.Draw(im)
    for i in range(0, size[0], 37):                      # some edges, so it is not flagged as blurry
        d.line([(i, 0), (size[0] - i, size[1])], fill=(20, 20, 20), width=3)
    d.rectangle([size[0] // 10, size[1] // 10, size[0] // 10 + 40, size[1] // 10 + 20], fill=(0, 200, 0))   # green marker (v0.22.1: red now means "teacher marks")
    out = io.BytesIO()
    kw = {}
    if orientation:
        exif = Image.Exif()
        exif[0x0112] = orientation
        kw["exif"] = exif.tobytes()
    im.save(out, format=fmt, **kw)
    return out.getvalue()


def _pdf(pages=2) -> bytes:
    ims = [Image.open(io.BytesIO(_image("PNG", (850, 1100)))).convert("RGB") for _ in range(pages)]
    out = io.BytesIO()
    ims[0].save(out, format="PDF", save_all=True, append_images=ims[1:])
    return out.getvalue()


class ScriptedReader:
    """Returns the scripted lines for each call, in order. Records what it was given."""
    name = "transcript"

    def __init__(self, pages: list):
        self.pages = list(pages)
        self.contexts: list = []

    def read(self, images, question_text=None):
        self.contexts.append(question_text)
        script = self.pages.pop(0)
        if isinstance(script, Exception):
            raise script
        steps = [Step(index=i, **s) for i, s in enumerate(script)]
        return ParsedWorking(question_text=question_text, steps=steps), UsageLog(calls=[])


def S(latex, conf=0.99, sympy=None, alternatives=(), bbox=None, readers=None):
    return {"latex": latex, "sympy": sympy, "read_confidence": conf, "alternatives": list(alternatives),
            "bbox": bbox, "readers": readers or {}}


# ------------------------------------------------------------------ ingest
@pytest.mark.parametrize("fmt,media", [("JPEG", "image/jpeg"), ("PNG", "image/png"), ("WEBP", "image/webp")])
def test_photo_formats_keep_the_original_bytes_and_hash(fmt, media):
    data = _image(fmt)
    assets, pages = ingest.ingest([data])
    assert assets[0].data == data and assets[0].media_type == media
    assert assets[0].sha256 == hashlib.sha256(data).hexdigest()
    assert len(pages) == 1 and max(pages[0].view_width, pages[0].view_height) <= ingest.VIEW_MAX_SIDE
    assert pages[0].view[:2] == b"\xff\xd8"          # the reader always gets a JPEG view


def test_heic_is_read_when_the_codec_is_installed():
    if not ingest.HEIC_SUPPORTED:
        pytest.skip("pillow-heif is not installed here (production installs it from requirements.lock)")
    data = _image("HEIF")
    assets, pages = ingest.ingest([data])
    assert assets[0].media_type == "image/heic" and pages[0].view_width > 0


def test_pdf_pages_become_pages_with_a_points_frame():
    assets, pages = ingest.ingest([_pdf(3)])
    assert assets[0].media_type == "application/pdf" and assets[0].page_count == 3
    assert [p.source_page for p in pages] == [0, 1, 2]
    assert pages[0].transform["frame"] == "pdf_points"
    x, y = ingest.view_to_original(pages[0].transform, pages[0].view_width, pages[0].view_height)
    assert abs(x - pages[0].original_width) < 2 and abs(y - pages[0].original_height) < 2


@pytest.mark.parametrize("bad,msg", [([], "at least one"), ([b""], "empty"), ([b"hello"], "could not be opened"),
                                     ([b"x"] * 11, "at most 10 files")])
def test_unusable_uploads_are_refused_with_a_message(bad, msg):
    with pytest.raises(ingest.IngestError, match=msg):
        ingest.ingest(bad)


def test_too_many_pages_are_refused():
    with pytest.raises(ingest.IngestError):
        ingest.ingest([_pdf(6), _pdf(6)])


def test_gif_is_refused_even_though_pillow_can_open_it():
    with pytest.raises(ingest.IngestError, match="JPEG, PNG, WebP, HEIC"):
        ingest.ingest([_image("GIF")])


@pytest.mark.parametrize("orientation", range(1, 9))
def test_every_exif_orientation_maps_view_points_back_to_the_original(orientation):
    data = _image("JPEG", (1200, 800), orientation=orientation)
    _, pages = ingest.ingest([data])
    raw = Image.open(io.BytesIO(data)).convert("RGB")
    # the green marker sits at (120..160, 80..100) in the raw (stored) pixels: find it on the view
    view = Image.open(io.BytesIO(pages[0].view)).convert("RGB")
    reds = [(x, y) for x in range(0, view.width, 2) for y in range(0, view.height, 2)
            if view.getpixel((x, y))[1] > 150 and view.getpixel((x, y))[0] < 80]
    assert reds, "marker not found on the view"
    cx = sum(p[0] for p in reds) / len(reds)
    cy = sum(p[1] for p in reds) / len(reds)
    ox, oy = ingest.view_to_original(pages[0].transform, cx, cy)
    assert raw.getpixel((int(ox), int(oy)))[1] > 150, (orientation, ox, oy)
    assert 110 <= ox <= 170 and 70 <= oy <= 110, (orientation, ox, oy)


def test_quality_flags_never_change_the_page():
    small = _image("PNG", (500, 400))
    _, pages = ingest.ingest([small])
    assert "low_resolution" in pages[0].quality["flags"]
    assert (pages[0].view_width, pages[0].view_height) == (500, 400)


# ------------------------------------------------------------------ pipeline rules
def _pages(n=1):
    return ingest.ingest([_image("PNG") for _ in range(n)])[1]


def test_literal_reading_is_first_and_alternatives_come_only_from_the_reader():
    reader = ScriptedReader([[S("x^2 = 9", 0.6, alternatives=["x2 = 9"])]])
    line = pipeline.read_pages(reader, _pages(), None)[0].lines[0]
    assert [c["latex"] for c in line["candidates"]] == ["x^2 = 9", "x2 = 9"]
    assert line["candidates"][0]["rank"] == 1 and line["state"] == "needs_confirmation"
    # v0.22.1: a single reader is never enough on its own, so "single_reader" joins the reader's own doubts
    assert set(line["reasons"]) == {"low_confidence", "several_readings", "single_reader"}
    assert line["candidates"][1]["score_type"] == "reader_alternative"


def test_question_text_is_not_sent_to_the_reader_unless_turned_on():
    reader = ScriptedReader([[S("x = 5")], [S("x = 5")]])
    pipeline.read_pages(reader, _pages(), "Solve 3x = 15", env={})
    pipeline.read_pages(reader, _pages(), "Solve 3x = 15", env={"PREPZY_TRANSCRIPTION_QUESTION_CONTEXT": "1"})
    assert reader.contexts == [None, "Solve 3x = 15"]


def test_a_confident_single_reader_is_still_asked_and_maths_without_a_form_says_so():
    """v0.22.1: this test used to require "accepted" for a 0.97 single-reader line; uncalibrated confidence is no
    longer enough on its own (docs/54 §9)."""
    reader = ScriptedReader([[S("3x = 15", 0.97), S("x = 5 \\text{ thousand}", 0.97)]])
    lines = pipeline.read_pages(reader, _pages(), None, env={})[0].lines
    assert lines[0]["state"] == "needs_confirmation" and lines[0]["reasons"] == ["single_reader"]
    assert lines[1]["state"] == "needs_confirmation" and "not_machine_readable" in lines[1]["reasons"]


def test_unreadable_page_is_kept_as_unreadable_not_invented():
    reader = ScriptedReader([UnreadableInputError("nothing there")])
    r = pipeline.read_pages(reader, _pages(), None)[0]
    assert r.status == "unreadable" and r.lines == []
    assert pipeline.version_status([], 1) == "unreadable"


def test_measured_anchor_maps_to_the_original_frame():
    pages = ingest.ingest([_image("JPEG", (1200, 800), orientation=6)])[1]
    reader = ScriptedReader([[S("x = 1", bbox=BoundingBox(x=0.1, y=0.1, w=0.2, h=0.05))]])
    reader.name = "mathpix"
    a = pipeline.read_pages(reader, pages, None)[0].lines[0]["anchor"]
    assert a["kind"] == "measured" and len(a["original_polygon"]) == 4
    for x, y in a["original_polygon"]:
        assert 0 <= x <= 1200 and 0 <= y <= 800


def test_vision_box_is_labelled_as_the_models_estimate():
    reader = ScriptedReader([[S("x = 1", bbox=BoundingBox(x=0.1, y=0.1, w=0.2, h=0.05))]])
    reader.name = "vision_llm"
    assert pipeline.read_pages(reader, _pages(), None)[0].lines[0]["anchor"]["kind"] == "model_estimated"


def test_confirmations_make_a_new_list_and_never_touch_the_previous_one():
    prev = [{"key": "p0-l0", "page": 0, "line": 0, "latex": "x2 = 9", "checkable": None, "state":
             "needs_confirmation", "reasons": ["low_confidence"], "source": "reader", "chosen_rank": 1}]
    cands = {"p0-l0": [{"rank": 1, "latex": "x2 = 9", "checkable": None},
                       {"rank": 2, "latex": "x^2 = 9", "checkable": "x**2 = 9"}]}
    frozen = json.dumps(prev)
    new = pipeline.apply_confirmations(prev, cands, [{"key": "p0-l0", "action": "choose", "rank": 2},
                                                     {"key": "p0-l0", "action": "insert_after", "text": "x = 3"}])
    assert json.dumps(prev) == frozen
    assert new[0]["latex"] == "x^2 = 9" and new[0]["source"] == "student_selected"
    assert new[1]["latex"] == "x = 3" and new[1]["source"] == "student_entered"
    with pytest.raises(pipeline.ConfirmationError):
        pipeline.apply_confirmations(prev, cands, [{"key": "p0-l0", "action": "choose", "rank": 9}])


def test_structure_keeps_what_was_written():
    assert structure.structure("3x = 14")["sides"][0] == {"op": "*", "args": [{"num": "3"}, {"sym": "x"}]}
    assert structure.structure("2 + 3")["expr"]["op"] == "+"         # not evaluated to 5
    assert structure.structure("= 2x + 6")["status"] == "failed"
    assert structure.structure("__import__('os')")["status"] == "failed"
    assert structure.structure(None)["status"] == "prose"


# ------------------------------------------------------------------ routes, end to end
@pytest.fixture()
def app_world(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.setenv("PREPZY_TRANSCRIPTION_V2", "1")
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    from prepzy_check.api import create_app
    reader = ScriptedReader([])
    db = Store(":memory:")
    app = create_app(reader=reader, db=db, store=ProfileStore(tmp_path / "p", b"profile-secret-transcription-x"))
    client = TestClient(app, raise_server_exceptions=False)

    def account(email):
        r = client.post("/v1/auth/signup", json={"email": email, "password": "CorrectHorse9!",
                                                 "birth_year": 1990})
        assert r.status_code == 200, r.text
        return r.json()["student_id"], {"Authorization": "Bearer " + r.json()["token"]}
    return client, db, reader, account, app


def _upload(client, headers, n=1, qid="sat-alg-001"):
    files = [("files", (f"p{i}.png", _image("PNG"), "image/png")) for i in range(n)]
    return client.post("/v1/transcriptions", headers=headers, data={"cartridge": "sat_math", "question_id": qid},
                       files=files)


def _used(db, sid):
    return db.one("SELECT COALESCE(SUM(n),0) n FROM usage WHERE student=? AND kind='check'", (sid,))["n"]


def test_routes_are_off_unless_the_flag_is_set(app_world, monkeypatch):
    client, _, _, account, _ = app_world
    _, h = account("off@example.test")
    monkeypatch.setenv("PREPZY_TRANSCRIPTION_V2", "0")
    assert _upload(client, h).status_code == 404
    assert client.get("/v1/transcriptions/abc", headers=h).status_code == 404


def test_uncertain_line_blocks_the_check_until_the_student_resolves_it(app_world, monkeypatch):
    client, db, reader, account, app = app_world
    sid, h = account("flow@example.test")
    checked = []
    real_check = app.state.checker.check
    monkeypatch.setattr(app.state.checker, "check", lambda req: checked.append(req) or real_check(req))
    reader.pages = [[S("3x = 15", 0.97), S("x = 5", 0.55, alternatives=["x = 6"])]]
    r = _upload(client, h)
    assert r.status_code == 200, r.text
    body = r.json()
    tid = body["id"]
    assert body["version"] == 1 and body["version_status"] == "needs_confirmation" and not body["ready_to_check"]
    assert [ln["state"] for ln in body["lines"]] == ["needs_confirmation", "needs_confirmation"]   # one reader
    assert body["lines"][1]["candidates"][0]["latex"] == "x = 5"          # literal reading first
    assert body["originals"][0]["sha256"] and body["runs"][0]["reader"] == "transcript"
    assert _used(db, sid) == 1

    # the checker is not reachable while a line is uncertain
    assert client.post(f"/v1/transcriptions/{tid}/check", headers=h, json={"version": 1}).status_code == 409
    assert checked == []

    r = client.post(f"/v1/transcriptions/{tid}/confirm", headers=h,
                    json={"version": 1, "actions": [{"key": "p0-l0", "action": "confirm"},
                                                    {"key": "p0-l1", "action": "confirm"}]})
    assert r.status_code == 200, r.text
    assert r.json()["version"] == 2 and r.json()["ready_to_check"]
    assert r.json()["lines"][1]["latex"] == "x = 5" and r.json()["lines"][1]["source"] == "reader"

    # stale version numbers are refused
    stale = client.post(f"/v1/transcriptions/{tid}/confirm", headers=h,
                        json={"version": 1, "actions": [{"key": "p0-l1", "action": "confirm"}]})
    assert stale.status_code == 409

    res = client.post(f"/v1/transcriptions/{tid}/check", headers=h, json={"version": 2})
    assert res.status_code == 200, res.text
    assert len(checked) == 1
    assert [t.replace(" ", "") for t in checked[0].working_text.splitlines()] == ["3x=15", "x=5"]
    assert res.json()["transcription"]["version"] == 2
    again = client.post(f"/v1/transcriptions/{tid}/check", headers=h, json={"version": 2})
    assert again.json() == res.json() and len(checked) == 1 and _used(db, sid) == 1

    # an edit makes a new version and the earlier result stale
    r = client.post(f"/v1/transcriptions/{tid}/confirm", headers=h,
                    json={"version": 2, "actions": [{"key": "p0-l1", "action": "edit", "text": "x = 6"}]})
    assert r.json()["version"] == 3 and r.json()["result"] is None
    hand = db.all("SELECT version_no, stale FROM tx_handoffs")
    assert [(x["version_no"], x["stale"]) for x in hand] == [(2, 1)]
    hist = db.all("SELECT version_no, method, actor FROM tx_versions ORDER BY version_no")
    assert [(x["version_no"], x["actor"]) for x in hist] == [(1, "reader"), (2, "student"), (3, "student")]


def test_no_silent_correction_of_a_students_mistakes(app_world, monkeypatch):
    """Wrong sign, dropped term, wrong exponent and a wrong equation are kept exactly as read, and nothing
    that knows the answer is consulted while reading or confirming."""
    client, db, reader, account, app = app_world
    _, h = account("adv@example.test")
    import engine.pipeline.disambiguate as dis

    def forbidden(*a, **k):
        raise AssertionError("answer-aware code consulted during transcription")
    monkeypatch.setattr(dis, "plausible_misreading", forbidden)
    monkeypatch.setattr(app.state.checker, "check", forbidden)
    wrong = ["3x = 14", "2x - 3 = 2x + 3", "x^3 = 9", "(x + 2)^2 = x^2 + 4"]
    reader.pages = [[S(t, 0.99) for t in wrong]]
    body = _upload(client, h).json()
    assert [ln["latex"] for ln in body["lines"]] == wrong
    assert all(ln["candidates"][0]["latex"] == t for ln, t in zip(body["lines"], wrong))
    stored = json.loads(db.one("SELECT lines_json FROM tx_versions WHERE version_no=1")["lines_json"])
    assert [ln["latex"] for ln in stored] == wrong
    cands = db.all("SELECT latex FROM tx_candidates ORDER BY id")
    assert [c["latex"] for c in cands] == wrong        # no generated "corrected" candidates


def test_a_failed_read_returns_the_unit_and_keeps_no_transcript(app_world):
    client, db, reader, account, _ = app_world
    sid, h = account("fail@example.test")
    reader.pages = [ProviderError("down")]
    r = _upload(client, h)
    assert r.status_code == 503
    assert _used(db, sid) == 0
    row = db.one("SELECT status, unit_state FROM tx_submissions WHERE student=?", (sid,))
    assert (row["status"], row["unit_state"]) == ("failed", "refunded")
    assert db.one("SELECT COUNT(*) n FROM tx_versions WHERE student=?", (sid,))["n"] == 0


def test_another_student_cannot_see_or_change_a_transcription(app_world):
    client, _, reader, account, _ = app_world
    _, h1 = account("one@example.test")
    _, h2 = account("two@example.test")
    reader.pages = [[S("x = 1")]]
    tid = _upload(client, h1).json()["id"]
    assert client.get(f"/v1/transcriptions/{tid}", headers=h2).status_code == 404
    assert client.get(f"/v1/transcriptions/{tid}/pages/0", headers=h2).status_code == 404
    assert client.post(f"/v1/transcriptions/{tid}/confirm", headers=h2,
                       json={"version": 1, "actions": [{"key": "p0-l0", "action": "confirm"}]}).status_code == 404
    page = client.get(f"/v1/transcriptions/{tid}/pages/0", headers=h1)
    assert page.status_code == 200 and page.headers["content-type"] == "image/jpeg"
    assert "no-store" in page.headers["cache-control"]


def test_multi_page_upload_keeps_each_line_on_its_page(app_world):
    client, _, reader, account, _ = app_world
    _, h = account("multi@example.test")
    reader.pages = [[S("2x + 1 = 7")], [S("2x = 6"), S("x = 3")]]
    body = _upload(client, h, n=2).json()
    assert [(ln["page"], ln["key"]) for ln in body["lines"]] == [(0, "p0-l0"), (1, "p1-l0"), (1, "p1-l1")]
    assert len(body["pages"]) == 2 and len(body["runs"]) == 2


def test_export_and_erasure_include_transcriptions_and_retention_deletes_whole_submissions(app_world):
    client, db, reader, account, _ = app_world
    sid, h = account("keep@example.test")
    reader.pages = [[S("x = 1")]]
    _upload(client, h)
    from prepzy_check import erasure, retention
    exported = json.dumps(erasure.export_student(db, None, sid))
    for t in txstore.TABLES:
        assert t in exported, t
    old = (datetime.now(timezone.utc) - timedelta(days=31)).strftime("%Y-%m-%d %H:%M:%S")
    with db.tx() as c:
        c.execute("UPDATE tx_submissions SET created=?", (old,))
    out = retention.purge_expired(db)
    assert out["tx_submissions"] == 1 and out["tx_assets"] == 1
    for t in txstore.TABLES:
        assert db.one(f"SELECT COUNT(*) n FROM {t}")["n"] == 0, t


# ------------------------------------------------------------------ benchmark metrics
def test_benchmark_counts_a_confident_misreading_as_a_silent_alteration(tmp_path):
    from prepzy_check.transcribe import benchmark
    for name in ("a.png", "b.png", "c.png"):
        (tmp_path / name).write_bytes(_image("PNG"))
    (tmp_path / "m.json").write_text(json.dumps([
        {"image": "a.png", "truth": ["3x = 14", "x = 14/3"]},      # read right, accepted
        {"image": "b.png", "truth": ["x^2 = 9"]},                   # read wrong but confident: the bad case
        {"image": "c.png", "truth": ["x = 1", "y = 2"]}]))          # line count differs: not scored
    # v0.22.1: measured through the two-reader gate; both readers make the same misreading on page b, which is
    # exactly the case the metric must still count
    from prepzy_check.transcribe.consensus import ConsensusReader
    model = ScriptedReader([[S("3x = 14"), S("x = 14/3", 0.4)], [S("x2 = 9", 0.99)], [S("x = 1")]])
    ocr = ScriptedReader([[S("3 x=14"), S("x=14 / 3", 0.9)], [S("x2=9", 0.99)], [S("x=1")]])
    out = benchmark.run(ConsensusReader(model, ocr), tmp_path / "m.json", accept=0.85)
    assert out["lines_scored"] == 3 and out["line_count_mismatch"] == 1
    assert out["silent_alteration_rate"] == round(1 / 3, 4)
    assert out["unnecessary_confirmations"] == 1.0          # "x = 14/3" was right but asked about


# ------------------------------------------------------------------ v0.22.1 Mathpix rows + two-reader consensus
def test_mathpix_word_data_rows_become_one_line_each_with_their_own_box():
    """Measured live: line_data returned a 3-line page as one \\begin{array} line; word_data gives rows."""
    import httpx
    from engine.providers.base import ImageInput
    from prepzy_check.plugins import MathpixReader
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"word_data": [
            {"type": "math", "text": "3 x+5=20", "cnt": [[76, 60], [372, 60], [372, 112], [76, 112]], "confidence": 1},
            {"type": "math", "text": "x=25 / 3", "cnt": [[76, 320], [286, 320], [286, 372], [76, 372]], "confidence": .9},
            {"type": "math", "text": "3 x=25", "cnt": [[77, 190], [269, 190], [269, 242], [77, 242]], "confidence": .8},
            {"type": "text", "text": "so", "cnt": [[10, 330], [60, 330], [60, 365], [10, 365]], "confidence": .7}]})
    reader = MathpixReader("i", "k", transport=httpx.MockTransport(handler))
    w, _ = reader.read([ImageInput(data=_image("JPEG", (1000, 500)), media_type="image/jpeg")])
    assert seen["body"].get("include_word_data") is True and "include_line_data" not in seen["body"]
    assert [s.latex for s in w.steps] == ["3 x+5=20", "3 x=25", "so x=25 / 3"]       # rows, top to bottom
    assert w.steps[2].read_confidence == pytest.approx(0.7)                            # lowest item in the row
    assert all(s.bbox is not None for s in w.steps)


def test_an_equation_stack_from_line_data_is_split_into_rows():
    from prepzy_check.plugins import _split_arrays
    rows = _split_arrays([{"text": r"\begin{array}{l}3 x+5=20 \\ 3 x=25 \\ x=25 / 3\end{array}", "confidence": .9}])
    assert [r["text"] for r in rows] == ["3 x+5=20", "3 x=25", "x=25 / 3"] and rows[0]["cnt"] is None


class _Fixed:
    def __init__(self, name, lines, exc=None):
        self.name, self.lines, self.exc = name, lines, exc

    def read(self, images, q=None):
        if self.exc:
            raise self.exc
        return ParsedWorking(question_text=q, steps=[
            Step(index=i, latex=t, sympy=None, read_confidence=c,
                 bbox=BoundingBox(x=.1, y=.1 + .2 * i, w=.3, h=.1) if self.name == "mathpix" else None)
            for i, (t, c) in enumerate(self.lines)]), UsageLog(calls=[])


def test_consensus_accepts_only_lines_both_readers_read_the_same():
    from prepzy_check.transcribe.consensus import ConsensusReader
    model = _Fixed("vision_llm", [("x + 7 = 5", .99), ("3x = 15", .99), ("x = \\frac{25}{3}", .99)])
    mathpix = _Fixed("mathpix", [("x+1=5", .97), ("3 x=15", .98), ("x=\\frac{25}{3}", .95)])
    lines = pipeline.read_pages(ConsensusReader(model, mathpix), _pages(), None, env={})[0].lines
    assert [ln["state"] for ln in lines] == ["needs_confirmation", "accepted", "accepted"]
    assert lines[0]["latex"] == "" and "readers_disagree" in lines[0]["reasons"]       # no reading is chosen for the student
    assert lines[0]["chosen_rank"] is None and lines[0]["no_default"] is True
    assert {c["latex"] for c in lines[0]["candidates"]} == {"x+1=5"}      # D40: only Mathpix's reading is offered
    assert len(lines[1]["candidates"]) == 1                                             # same reading, other markup
    assert lines[1]["anchor"]["kind"] == "measured"                                     # position from Mathpix


def test_consensus_asks_about_every_line_when_a_reader_fails_or_line_counts_differ():
    from prepzy_check.transcribe.consensus import ConsensusReader
    ok = _Fixed("vision_llm", [("x = 1", .99), ("y = 2", .99)])
    down = _Fixed("mathpix", [], exc=ProviderError("down"))
    lines = pipeline.read_pages(ConsensusReader(ok, down), _pages(), None, env={})[0].lines
    assert all(ln["state"] == "needs_confirmation" and "single_reader" in ln["reasons"] for ln in lines)
    short = _Fixed("mathpix", [("x=1", .99)])
    lines = pipeline.read_pages(ConsensusReader(ok, short), _pages(), None, env={})[0].lines
    # v0.22.1: the line both readers saw can be accepted; the one only the primary saw is kept and asked about
    assert [(ln["latex"], ln["state"]) for ln in lines] == [("x = 1", "accepted"), ("", "needs_confirmation")]
    assert lines[1]["no_default"] and lines[1]["candidates"] == []      # model-only line: typed by the student
    assert "only_one_reader_saw_this_line" in lines[1]["reasons"]
    both_down = ConsensusReader(_Fixed("vision_llm", [], exc=ProviderError("a")), down)
    with pytest.raises(ProviderError):
        pipeline.read_pages(both_down, _pages(), None, env={})


def test_agreement_is_textual_and_never_evaluates():
    from prepzy_check.transcribe.consensus import reading_key
    assert reading_key("x^{2} - 5 x") == reading_key("x^2 - 5x")
    assert reading_key("2^{x+1}=32") != reading_key("2^{x+7}=32")
    assert reading_key("x = 12") != reading_key("x = \\frac{1}{2}")
    assert reading_key("2 + 3") != reading_key("5")                       # same value, different writing
    assert reading_key("0.8P = 40") != reading_key("0.8p = 40")           # case matters


def test_discarding_an_upload_deletes_it_now(app_world):
    client, db, reader, account, _ = app_world
    sid, h = account("discard@example.test")
    _, h2 = account("other-discard@example.test")
    reader.pages = [[S("x = 1")]]
    tid = _upload(client, h).json()["id"]
    assert client.delete(f"/v1/transcriptions/{tid}", headers=h2).status_code == 404     # not theirs
    assert client.delete(f"/v1/transcriptions/{tid}", headers=h).json() == {"deleted": True}
    for t in txstore.TABLES:
        assert db.one(f"SELECT COUNT(*) n FROM {t} WHERE student=?", (sid,))["n"] == 0, t
    assert client.get(f"/v1/transcriptions/{tid}", headers=h).status_code == 404


# ------------------------------------------------------------------ on-screen pad: raw strokes kept as an original
def _ink(pages=1, points=None):
    pts = points if points is not None else [[100, 100, 0, 0.5], [180, 140, 16, 0.6], [260, 120, 33, 0.5]]
    return json.dumps({"format": "prepzy-ink-1", "frame": [1000, 1400],
                       "pages": [{"strokes": [{"tool": "pen", "device": "touch", "points": pts}]}
                                 for _ in range(pages)]}).encode()


def test_ink_record_is_kept_unchanged_beside_the_rendered_page():
    ink = _ink()
    assets, pages = ingest.ingest([_image("PNG"), ink])
    assert len(pages) == 1                                         # the record is not a page itself
    kept = [a for a in assets if a.media_type == ingest.INK_MEDIA_TYPE]
    assert len(kept) == 1 and kept[0].data == ink and kept[0].sha256 == hashlib.sha256(ink).hexdigest()


@pytest.mark.parametrize("bad", [
    b'{"format": "prepzy-ink-1", "frame": [1000, 1400], "pages": []}',
    b'{"format": "prepzy-ink-1", "frame": [0, 1400], "pages": [{"strokes": []}]}',
    b'{"format": "prepzy-ink-1", "frame": [1000, 1400], "pages": [{"strokes": [{"points": [["x", 1]]}]}]}',
    b'{"format": "prepzy-ink-1", "frame": [1000, 1400], "pages": [{"strokes": []}, {"strokes": []}]}',
])
def test_malformed_or_mismatched_ink_is_refused(bad):
    with pytest.raises(ingest.IngestError):
        ingest.ingest([_image("PNG"), bad])


def test_ink_alone_is_not_enough_and_only_one_record_is_accepted():
    with pytest.raises(ingest.IngestError):
        ingest.ingest([_ink()])
    with pytest.raises(ingest.IngestError):
        ingest.ingest([_image("PNG"), _ink(), _ink()])


def test_written_on_screen_upload_is_stored_as_ink(app_world):
    client, db, reader, account, _ = app_world
    sid, h = account("ink@example.test")
    reader.pages = [[S("x = 1")]]
    files = [("files", ("page1.png", _image("PNG"), "image/png")),
             ("files", ("ink.json", _ink(), "application/json"))]
    body = client.post("/v1/transcriptions", headers=h, data={"cartridge": "sat_math"}, files=files).json()
    assert body["modality"] == "ink" and len(body["pages"]) == 1
    assert ingest.INK_MEDIA_TYPE in [o["media_type"] for o in body["originals"]]


def test_the_checker_receives_exactly_the_confirmed_text_even_when_it_is_odd(app_world, monkeypatch):
    """What the student confirmed or typed is what is checked: unusual spacing, symbols and a deliberately wrong line are kept, byte for byte."""
    client, db, reader, account, app = app_world
    _, h = account("exact@example.test")
    seen = []
    real = app.state.checker.check
    monkeypatch.setattr(app.state.checker, "check", lambda req: seen.append(req.working_text) or real(req))
    reader.pages = [[S("3x = 15", 0.97, alternatives=["3x = 16"]), S("x = 5", 0.4)]]
    tid = _upload(client, h).json()["id"]
    odd = "x   =  5 ≠ 6   (I wrote this)"
    r = client.post(f"/v1/transcriptions/{tid}/confirm", headers=h, json={"version": 1, "actions": [
        {"key": "p0-l0", "action": "choose", "rank": 1}, {"key": "p0-l1", "action": "edit", "text": odd}]})
    assert r.status_code == 200 and r.json()["ready_to_check"], r.text
    confirmed = [ln["latex"] for ln in r.json()["lines"]]
    assert client.post(f"/v1/transcriptions/{tid}/check", headers=h, json={"version": 2}).status_code == 200
    assert seen == ["\n".join(confirmed)], (seen, confirmed)
    assert confirmed[1] == odd


def test_no_fake_or_test_reader_exists_in_the_product_code():
    import re
    from pathlib import Path
    src = Path(__file__).resolve().parents[1] / "src"
    hits = [str(p.relative_to(src)) for p in src.rglob("*.py")
            if re.search(r"class\s+(?:Fake|Mock|Stub|Scripted)\w*Reader|PREPZY_FAKE_READER|fake_reader", p.read_text(encoding="utf-8"))]
    assert hits == [], hits
