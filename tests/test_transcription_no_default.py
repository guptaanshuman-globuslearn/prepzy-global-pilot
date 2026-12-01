"""No default on disagreement (docs/65 section 6, docs/54 section 2).

When the two readers (an OpenAI vision model and Mathpix) read a line differently, Prepzy does not choose a
reading for the student: the line has no text, both readings are offered in an order that does not depend on
the vendor, `confirm` is refused, and only `choose`, `edit` or `remove` lets the line through. Readers are
scripted and images are drawn by Pillow; nothing here says anything about real handwriting.
"""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from engine.domain.models import BoundingBox, ParsedWorking, Step
from engine.providers.base import UsageLog
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore
from prepzy_check.transcribe import ingest, pipeline
from prepzy_check.transcribe.consensus import ConsensusReader


def _png() -> bytes:
    im = Image.new("RGB", (1200, 900), (250, 250, 250))
    d = ImageDraw.Draw(im)
    for i in range(0, 1200, 37):
        d.line([(i, 0), (1200 - i, 900)], fill=(20, 20, 20), width=3)
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


class Fixed:
    def __init__(self, name, lines):
        self.name, self.lines = name, lines

    def read(self, images, q=None):
        steps = [Step(index=i, latex=t, sympy=None, read_confidence=c,
                      bbox=BoundingBox(x=.1, y=.1 + .2 * i, w=.5, h=.1) if self.name == "mathpix" else None)
                 for i, (t, c) in enumerate(self.lines)]
        return ParsedWorking(question_text=q, steps=steps), UsageLog(calls=[])


def read(primary, verifier):
    pages = ingest.ingest([_png()])[1]
    return pipeline.read_pages(ConsensusReader(Fixed("vision_llm", primary), Fixed("mathpix", verifier)),
                               pages, None, env={})[0].lines


WRITTEN, CORRECTED = "9x - 4 = 12", "8x - 4 = 12"       # the student wrote 9x; the model's prior says 8x


def test_a_disagreeing_line_carries_no_chosen_reading():
    line = read([(CORRECTED, .99)], [(WRITTEN, .97)])[0]
    assert line["state"] == "needs_confirmation"
    assert line["latex"] == "" and line["checkable"] is None and line["chosen_rank"] is None
    assert line["no_default"] is True and {"readers_disagree", "no_default"} <= set(line["reasons"])
    # D40: only the verifier's (Mathpix) reading is offered; the vision model's may be the corrected line
    assert {c["latex"] for c in line["candidates"]} == {WRITTEN} and all(c["reader"] != "primary" for c in line["candidates"])
    assert pipeline.handoff_text([line]) == [""][:0] or pipeline.handoff_text([line]) == []


def test_the_vision_models_competing_reading_is_never_offered():
    a = read([(CORRECTED, .99)], [(WRITTEN, .97)])[0]["candidates"]
    b = read([(WRITTEN, .99)], [(CORRECTED, .97)])[0]["candidates"]
    assert [c["latex"] for c in a] == [WRITTEN] and [c["latex"] for c in b] == [CORRECTED]   # Mathpix's, only
    assert [c["rank"] for c in a] == [1]


def test_confidence_cannot_buy_a_default():
    line = read([(CORRECTED, 1.0)], [(WRITTEN, 1.0)])[0]
    assert line["state"] == "needs_confirmation" and line["latex"] == ""


def test_agreement_still_accepts_and_a_single_reader_line_still_asks():
    assert read([(WRITTEN, .99)], [("9 x - 4=12", .98)])[0]["state"] == "accepted"
    only = read([(WRITTEN, .99), ("x = 2", .99)], [(WRITTEN, .98)])
    assert only[1]["state"] == "needs_confirmation" and "only_one_reader_saw_this_line" in only[1]["reasons"]
    assert only[1]["no_default"] and only[1]["latex"] == "" and only[1]["candidates"] == []   # model-only: typed


def test_confirm_of_a_disagreeing_line_is_refused_but_choose_edit_and_remove_work():
    line = read([(CORRECTED, .99)], [(WRITTEN, .97)])[0]
    cands = {line["key"]: line["candidates"]}
    prev = [dict(line)]
    with pytest.raises(pipeline.ConfirmationError, match="no reading is chosen for you"):
        pipeline.apply_confirmations(prev, cands, [{"key": line["key"], "action": "confirm"}])
    wrote = next(c["rank"] for c in line["candidates"] if c["latex"] == WRITTEN)
    chosen = pipeline.apply_confirmations(prev, cands, [{"key": line["key"], "action": "choose", "rank": wrote}])[0]
    assert chosen["latex"] == WRITTEN and chosen["state"] == "confirmed" and chosen["source"] == "student_selected"
    assert not chosen["no_default"]
    typed = pipeline.apply_confirmations(prev, cands, [{"key": line["key"], "action": "edit", "text": "9x - 4 = 15"}])[0]
    assert typed["latex"] == "9x - 4 = 15" and typed["source"] == "student_entered" and not typed["no_default"]
    gone = pipeline.apply_confirmations(prev, cands, [{"key": line["key"], "action": "remove"}])[0]
    assert gone["state"] == "removed"
    assert prev[0]["state"] == "needs_confirmation"                    # the previous version is untouched


def test_a_version_with_a_disagreeing_line_is_not_ready_until_the_student_picks():
    lines = read([("3x = 15", .99), (CORRECTED, .99)], [("3x = 15", .99), (WRITTEN, .97)])
    assert pipeline.version_status(lines) == "needs_confirmation"
    cands = {ln["key"]: ln["candidates"] for ln in lines}
    after = pipeline.apply_confirmations(lines, cands, [{"key": "p0-l1", "action": "choose", "rank": 1}])
    assert pipeline.version_status(after) == "accepted"
    assert pipeline.handoff_text(after)[1] in {WRITTEN, CORRECTED}      # whichever the STUDENT chose, and only that


def test_the_student_app_preselects_no_reading():
    html = open("web/app.html", encoding="utf-8").read()
    start = html.index("async function renderTranscription")
    block = html[start:start + 12000]
    assert 'value="r${c.rank}"' in block and 'value="r${c.rank}" ${' not in block     # no `checked` on a reading
    assert 'rank===1&&!l.no_default' in block


# ------------------------------------------------------------------ end to end through the API
@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.setenv("PREPZY_TRANSCRIPTION_V2", "1")
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    from prepzy_check.api import create_app
    reader = ConsensusReader(Fixed("vision_llm", [("3x = 15", .99), (CORRECTED, .99)]),
                             Fixed("mathpix", [("3x = 15", .99), (WRITTEN, .97)]))
    app = create_app(reader=reader, db=Store(":memory:"),
                     store=ProfileStore(tmp_path / "p", b"profile-secret-transcription-x"))
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post("/v1/auth/signup", json={"email": "nd@example.test", "password": "CorrectHorse9!", "birth_year": 1990})
    assert r.status_code == 200, r.text
    return client, {"Authorization": "Bearer " + r.json()["token"]}, app


def test_api_refuses_confirm_and_check_until_the_student_chooses(world, monkeypatch):
    client, h, app = world
    checked = []
    real = app.state.checker.check
    monkeypatch.setattr(app.state.checker, "check", lambda req: checked.append(req) or real(req))
    r = client.post("/v1/transcriptions", headers=h, data={"cartridge": "sat_math", "question_id": "sat-alg-001"},
                    files=[("files", ("p.png", _png(), "image/png"))])
    assert r.status_code == 200, r.text
    body = r.json()
    tid, line = body["id"], body["lines"][1]
    assert body["lines"][0]["state"] == "accepted" and not body["ready_to_check"]
    assert line["state"] == "needs_confirmation" and line["latex"] == "" and line["no_default"] is True
    # D40: only the verifier's (Mathpix) reading is offered; the vision model's may be the corrected line
    assert {c["latex"] for c in line["candidates"]} == {WRITTEN}
    assert client.post(f"/v1/transcriptions/{tid}/check", headers=h, json={"version": 1}).status_code == 409
    bad = client.post(f"/v1/transcriptions/{tid}/confirm", headers=h,
                      json={"version": 1, "actions": [{"key": "p0-l1", "action": "confirm"}]})
    assert bad.status_code == 422 and "no reading is chosen for you" in bad.text
    assert checked == []
    rank = next(c["rank"] for c in line["candidates"] if c["latex"] == WRITTEN)
    ok = client.post(f"/v1/transcriptions/{tid}/confirm", headers=h,
                     json={"version": 1, "actions": [{"key": "p0-l1", "action": "choose", "rank": rank}]})
    assert ok.status_code == 200, ok.text
    assert ok.json()["ready_to_check"] and ok.json()["lines"][1]["latex"] == WRITTEN
    res = client.post(f"/v1/transcriptions/{tid}/check", headers=h, json={"version": 2})
    assert res.status_code == 200, res.text
    assert [t.replace(" ", "") for t in checked[0].working_text.splitlines()] == ["3x=15", "9x-4=12"]


def test_the_daily_monitor_does_not_count_a_student_choice_on_a_disagreement_as_a_correction():
    import json
    from prepzy_check.flags import disagreement_counts, transcription_counts
    db = Store(":memory:")
    v1 = [{"key": "a", "latex": "x=1"}, {"key": "b", "latex": "", "no_default": True},
          {"key": "c", "latex": "", "no_default": True}]
    v2 = [{"key": "a", "latex": "x=1"}, {"key": "b", "latex": "y=3", "source": "student_selected"},
          {"key": "c", "latex": "z=9", "source": "student_entered"}]
    with db.tx() as c:
        for n, lines in ((1, v1), (2, v2)):
            c.execute("INSERT INTO tx_versions(submission_id, student, version_no, method, actor, lines_json, "
                      "parser_version, status) VALUES ('s1','st',?, 'm','a',?, 'p','ok')", (n, json.dumps(lines)))
    assert transcription_counts(db) == (1, 0)          # only the machine's own reading is read; none was changed
    assert disagreement_counts(db) == (2, 1)           # two disagreements; the student typed one of them


def test_a_block_the_student_also_confirmed_line_by_line_reaches_the_checker_once():
    """Pilot smoke test finding 16: the same working must not be checked twice."""
    lines = [{"state": "confirmed", "latex": "x + 1 = 5\nx = 4"}, {"state": "confirmed", "latex": "x + 1 = 5"},
             {"state": "confirmed", "latex": "x = 4"}, {"state": "confirmed", "latex": "x = 4"}]
    assert pipeline.handoff_text(lines) == ["x + 1 = 5", "x = 4", "x = 4"]          # a line written twice stays
    alone = [{"state": "confirmed", "latex": "x + 1 = 5\nx = 4"}]
    assert pipeline.handoff_text(alone) == ["x + 1 = 5\nx = 4"]                    # a block on its own stays


def test_whole_page_review_confirms_the_page_text_in_one_step():
    """D40 / Aitemir's question 3: the student corrects the whole page once; unchanged lines stay 'reader',
    edited or added lines are the student's own, and every line is confirmed and ready to check."""
    prev = read([(WRITTEN, .99), ("x = 2", .99)], [("9 x - 4=12", .98)])
    out = pipeline.apply_confirmations(prev, {}, [{"key": "page", "action": "replace_text",
                                                   "text": "9x - 4 = 12\n9x = 16\n\n"}])
    assert [(ln["latex"], ln["source"], ln["state"]) for ln in out] == [
        ("9x - 4 = 12", "reader", "confirmed"), ("9x = 16", "student_entered", "confirmed")]
    assert pipeline.version_status(out) != "needs_confirmation"
    with pytest.raises(pipeline.ConfirmationError):
        pipeline.apply_confirmations(prev, {}, [{"key": "page", "action": "replace_text", "text": "  \n"}])


class Down:
    name = "mathpix"

    def read(self, images, q=None):
        from engine.providers.base import ProviderError
        raise ProviderError("provider down")


def test_when_mathpix_is_down_vision_only_lines_are_never_filled_or_offered():
    """Code review, 1 Dec 2026: with one reader down, every line is a one-reader line. A vision-only line must not be
    pre-filled, offered or confirmable (D40), and the whole-page review must not silently drop it."""
    pages = ingest.ingest([_png()])[1]
    lines = pipeline.read_pages(ConsensusReader(Fixed("vision_llm", [(CORRECTED, .99)]), Down()), pages, None,
                                env={})[0].lines
    line = lines[0]
    assert line["latex"] == "" and line["checkable"] is None and line["candidates"] == [] and line["no_default"]
    assert pipeline.handoff_text(lines) == []
    with pytest.raises(pipeline.ConfirmationError):
        pipeline._replace_text(lines + [{"latex": "x = 2", "state": "accepted"}], "x = 2")
