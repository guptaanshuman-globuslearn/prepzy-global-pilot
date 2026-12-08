"""v0.22.1 transcription reliability fixes (docs/54 §9). Each test reproduces a defect found in review and shows
that the bad reading is now rejected or sent to the student, never accepted silently.

Readers here are scripted; every image is drawn by Pillow. Nothing in this file says anything about how well a
real reader reads real handwriting.
"""

from __future__ import annotations

import io
import json

import pytest
from PIL import Image, ImageDraw, ImageFilter

from engine.domain.models import BoundingBox, ParsedWorking, Step
from engine.providers.base import ProviderError, UsageLog
from prepzy_check.transcribe import ingest, pipeline
from prepzy_check.transcribe.consensus import ConsensusReader, reading_key


# ------------------------------------------------------------------ helpers
def _png(size=(1200, 900), colour=(250, 250, 250), blur=0.0, lines=True) -> bytes:
    im = Image.new("RGB", size, colour)
    if lines:
        d = ImageDraw.Draw(im)
        for i in range(0, size[0], 37):
            d.line([(i, 0), (size[0] - i, size[1])], fill=(20, 20, 20), width=3)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def _pages(**kw):
    return ingest.ingest([_png(**kw)])[1]


class Fixed:
    """A reader that returns fixed lines: (latex, confidence[, sympy[, bbox y[, (bbox x, width)]]])."""

    def __init__(self, name, lines, exc=None):
        self.name, self.lines, self.exc = name, lines, exc

    def read(self, images, q=None):
        if self.exc:
            raise self.exc
        steps = []
        for i, ln in enumerate(self.lines):
            latex, conf = ln[0], ln[1]
            sympy = ln[2] if len(ln) > 2 else None
            y = ln[3] if len(ln) > 3 else None
            x, w = ln[4] if len(ln) > 4 else (.1, .5)
            box = BoundingBox(x=x, y=y, w=w, h=.08) if y is not None else None
            steps.append(Step(index=i, latex=latex, sympy=sympy, read_confidence=conf, bbox=box))
        return ParsedWorking(question_text=q, steps=steps), UsageLog(calls=[])


def read(primary_lines, verifier_lines, **page_kw):
    reader = ConsensusReader(Fixed("vision_llm", primary_lines), Fixed("mathpix", verifier_lines))
    return pipeline.read_pages(reader, _pages(**page_kw), None, env={})[0].lines


# ------------------------------------------------------------------ 1. multiplication is never dropped
@pytest.mark.parametrize("a,b", [("2*3", "23"), ("a*b", "ab"), ("2 3", "23"), ("2 \\times 3", "23"),
                                 ("2\\cdot 3", "23"), ("2(3)", "23"), ("x*y = 6", "xy = 6")])
def test_reading_key_keeps_multiplication_distinct(a, b):
    assert reading_key(a) != reading_key(b)


@pytest.mark.parametrize("a,b", [("2 \\times 3", "2 \\cdot 3"), ("2×3", "2*3"), ("2·3", "2\\times 3"),
                                 ("3x + 5 = 20", "3 x+5=20"), ("x^{2}", "x^2"), ("\\frac{25}{3}", "25/3")])
def test_reading_key_treats_the_same_writing_as_the_same(a, b):
    assert reading_key(a) == reading_key(b)


def test_two_times_three_against_twenty_three_goes_to_the_student():
    """Before the fix the two readings had the same key, so `2*3 = 6` read by one reader and `23 = 6` by the
    other was accepted without asking."""
    lines = read([("2 \\times 3 = 6", .99)], [("23=6", .99)])
    assert lines[0]["state"] == "needs_confirmation" and "readers_disagree" in lines[0]["reasons"]
    assert {c["latex"] for c in lines[0]["candidates"]} == {"23=6"}         # D40: the model's reading is not offered


def test_a_times_b_against_ab_goes_to_the_student():
    lines = read([("a \\cdot b = 6", .99)], [("ab=6", .99)])
    assert lines[0]["state"] == "needs_confirmation"


# ------------------------------------------------------------------ 2. line-count mismatch keeps every line
def test_verifier_only_line_is_kept_and_reviewed_when_the_primary_has_fewer_lines():
    lines = read([("3x + 5 = 20", .99), ("x = 5", .99)],
                 [("3 x+5=20", .99), ("3 x=15", .99), ("x=5", .99)])
    extra = next(ln for ln in lines if "3 x=15" in [c["latex"] for c in ln["candidates"]])   # not discarded
    assert extra["latex"] == "" and extra["no_default"]              # offered, never preselected (fermat_41_62)
    assert extra["state"] == "needs_confirmation" and "only_one_reader_saw_this_line" in extra["reasons"]
    assert lines.index(extra) == 1                                   # in its place on the page
    assert lines[0]["state"] == "accepted" and lines[2]["state"] == "accepted"


def test_primary_only_line_is_kept_and_reviewed_when_the_primary_has_more_lines():
    lines = read([("3x + 5 = 20", .99), ("3x = 15", .99), ("x = 5", .99)],
                 [("3 x+5=20", .99), ("x=5", .99)])
    texts = [ln["latex"] for ln in lines]
    assert texts == ["3x + 5 = 20", "", "x = 5"]                    # the model-only line is not filled in
    assert lines[1]["state"] == "needs_confirmation" and "only_one_reader_saw_this_line" in lines[1]["reasons"]
    assert lines[0]["state"] == "accepted" and lines[2]["state"] == "accepted"


def test_alignment_uses_position_when_both_readers_give_one():
    """The primary misses line 1 and the texts differ, so text alone cannot pair them; the boxes can."""
    lines = read([("3x = 1S", .99, None, .40), ("x = 5", .99, None, .60)],
                 [("3 x+5=20", .99, None, .20), ("3 x=15", .99, None, .40), ("x=5", .99, None, .60)])
    texts = [ln["latex"] for ln in lines]
    assert texts == ["", "", "x = 5"]          # Mathpix-only line and disagreement: nothing chosen (docs/65 s6)
    assert "3 x=15" in [c["latex"] for c in lines[1]["candidates"]]   # paired by position, shown together
    assert lines[1]["state"] == "needs_confirmation" and lines[0]["state"] == "needs_confirmation"


# ------------------------------------------------------------------ 3. a model-inferred left-hand side never reaches the checker
def test_continuation_hands_off_the_literal_line_not_the_models_completed_statement():
    """The model is asked for a machine form; for `= 2x + 6` it may answer `y = 2x + 6`. That left-hand side is the
    model's inference, not what the student wrote or confirmed."""
    lines = read([("y = 2(x + 3)", .99, "y = 2*(x + 3)"), ("= 2x + 6", .99, "y = 2*x + 6")],
                 [("y=2(x+3)", .99), ("=2 x+6", .99)])
    cont = lines[1]
    assert cont["checkable"].replace(" ", "").startswith("=")         # what was written
    assert "y" not in cont["checkable"]
    assert cont["model_interpretation"] == "y = 2*x + 6"               # kept as evidence, never handed off
    assert pipeline.handoff_text(pipeline.version_lines(lines))[1].replace(" ", "").startswith("=")


def test_model_machine_form_is_never_used_even_when_it_differs_quietly():
    lines = read([("x = 5", .99, "x = 6")], [("x=5", .99)])           # model 'fixed' the line in its sympy field
    assert lines[0]["checkable"].replace(" ", "") == "x=5"
    assert lines[0]["model_interpretation"] == "x = 6"


# ------------------------------------------------------------------ 4. one reader is never enough on its own
@pytest.mark.parametrize("name", ["mathpix", "vision_llm", "transcript"])
def test_single_reader_lines_always_need_the_student_even_at_high_confidence(name):
    lines = pipeline.read_pages(Fixed(name, [("3x + 5 = 20", 0.999)]), _pages(), None, env={})[0].lines
    assert lines[0]["state"] == "needs_confirmation" and "single_reader" in lines[0]["reasons"]


def test_consensus_with_a_failed_reader_is_a_single_reader():
    reader = ConsensusReader(Fixed("vision_llm", [("x = 1", .99)]), Fixed("mathpix", [], exc=ProviderError("down")))
    lines = pipeline.read_pages(reader, _pages(), None, env={})[0].lines
    assert lines[0]["state"] == "needs_confirmation" and "single_reader" in lines[0]["reasons"]


# ------------------------------------------------------------------ 5. image quality flags reach the decision
@pytest.mark.parametrize("page_kw,flag", [
    ({"size": (500, 400)}, "low_resolution"),
    ({"blur": 8}, "may_be_blurry"),
    ({"colour": (25, 25, 25), "lines": False}, "too_dark"),
])
def test_each_quality_flag_sends_the_page_to_the_student(page_kw, flag):
    pages = _pages(**page_kw)
    assert flag in pages[0].quality["flags"]
    lines = read([("x = 1", .99)], [("x=1", .99)], **page_kw)
    assert lines[0]["state"] == "needs_confirmation"
    assert "page_quality" in lines[0]["reasons"] and flag in lines[0]["quality_flags"]


def test_a_clear_page_with_agreeing_readers_is_accepted():
    assert read([("x = 1", .99)], [("x=1", .99)])[0]["state"] == "accepted"


# ------------------------------------------------------------------ 7-9. API: exams, failed uploads, Mathpix fixtures
@pytest.fixture()
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.setenv("PREPZY_TRANSCRIPTION_V2", "1")
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    from fastapi.testclient import TestClient
    from prepzy_check.api import create_app
    from prepzy_check.db import Store
    from prepzy_check.skill_profile import ProfileStore
    reader = Fixed("transcript", [("x = 1", .99)])
    db = Store(":memory:")
    app = create_app(reader=reader, db=db, store=ProfileStore(tmp_path / "p", b"profile-secret-reliability-xx"))
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post("/v1/auth/signup", json={"email": "rel@example.test", "password": "CorrectHorse9!",
                                             "birth_year": 1990})
    return client, db, reader, r.json()["student_id"], {"Authorization": "Bearer " + r.json()["token"]}


def _upload(client, h, cartridge="sat_math"):
    return client.post("/v1/transcriptions", headers=h, data={"cartridge": cartridge},
                       files=[("files", ("p.png", _png(), "image/png"))])


@pytest.mark.parametrize("cartridge", ["sat_rw", "lsat", "act_math", "gmat_di"])
def test_only_the_quantitative_sections_accept_handwriting(api, cartridge):
    """The non-maths sections (and ACT Math) were removed: an upload for one is refused and nothing is stored."""
    client, db, _, sid, h = api
    r = _upload(client, h, cartridge)
    assert r.status_code == 422
    assert db.one("SELECT COUNT(*) n FROM tx_submissions WHERE student=?", (sid,))["n"] == 0


@pytest.mark.parametrize("cartridge", ["sat_math", "gre_quant", "gmat_quant"])
def test_the_quantitative_sections_do(api, cartridge):
    client, *_, h = api
    assert _upload(client, h, cartridge).status_code == 200


def test_a_failed_read_deletes_the_pages_now_and_keeps_only_the_refund_record(api):
    client, db, reader, sid, h = api
    reader.exc = ProviderError("down")
    assert _upload(client, h).status_code == 503
    row = db.one("SELECT status, unit_state FROM tx_submissions WHERE student=?", (sid,))
    assert (row["status"], row["unit_state"]) == ("failed", "refunded")
    for table in ("tx_assets", "tx_pages", "tx_runs", "tx_candidates", "tx_versions"):
        assert db.one(f"SELECT COUNT(*) n FROM {table} WHERE student=?", (sid,))["n"] == 0, table


def test_mathpix_fixture_with_prose_and_maths_on_shared_rows():
    import httpx
    from pathlib import Path
    from engine.providers.base import ImageInput
    from prepzy_check.plugins import MathpixReader
    fixture = json.loads((Path(__file__).parent / "fixtures" / "mathpix" / "word_data_mixed.json").read_text())
    reader = MathpixReader("i", "k", transport=httpx.MockTransport(lambda r: httpx.Response(200, json=fixture)))
    working, _ = reader.read([ImageInput(data=_png(), media_type="image/png")])
    texts = [s.latex for s in working.steps]
    assert texts == ["Solve for x : 3 x+5=20", "Subtract 5 from both sides", "3 x=15", "so x=5"]
    assert working.steps[1].sympy is None                              # prose stays prose
    assert working.steps[2].sympy is not None                         # maths is checkable
    assert all(s.bbox is not None for s in working.steps)
    assert working.steps[0].read_confidence == pytest.approx(0.62)     # the row's weakest item


def test_the_reader_prompt_no_longer_asks_the_model_to_invent_a_left_hand_side():
    from pathlib import Path
    prompt = (Path(__file__).resolve().parents[1] / "src" / "engine" / "prompts" / "read_working.md").read_text()
    assert "full statement it implies" not in prompt
    assert "Never add a left-hand side the student did not write" in prompt


# ---------------------------------------------------------------- legacy reader path: engine/pipeline/transcription.py
# v0.22.1 (approved change to transcription.py): the direct photo path (VisionReader -> reconcile -> checker) checks
# the converted literal reading, never the model's own plain form.

def _reconcile(latex, sympy, conf=0.95):
    from engine.domain.models import ParsedWorking, Step
    from engine.pipeline.transcription import reconcile
    working, report = reconcile(ParsedWorking(steps=[Step(index=0, latex=latex, sympy=sympy,
                                                         read_confidence=conf)]))
    return working.steps[0], report


def test_reconcile_never_hands_on_an_inferred_left_hand_side():
    step, report = _reconcile("= 2x + 6", "y = 2*x + 6")
    assert step.sympy == "= 2x + 6"                       # was "y = 2*x + 6" before v0.22.1
    assert report.model_interpretations == {0: "y = 2*x + 6"}


def test_reconcile_lowers_confidence_when_the_model_fixed_a_mistake():
    step, report = _reconcile("3x = 14", "3*x = 15")
    assert step.sympy == "3x = 14" and step.read_confidence <= 0.5 and report.disagreements == [0]


def test_reconcile_keeps_full_confidence_for_a_formatting_difference_only():
    step, report = _reconcile("3x = 15", "3*x = 15")
    assert step.sympy == "3x = 15" and step.read_confidence == 0.95 and not report.disagreements


def test_reconcile_asks_when_only_the_model_form_is_machine_readable():
    step, report = _reconcile("x^2 \\text{ hmm}", "x**2")
    assert step.sympy == "x**2" and step.read_confidence <= 0.5 and report.model_form_only == [0]
    from engine.config import Settings
    assert step.read_confidence < Settings().read_confirm_threshold   # the engine asks the student


def test_photo_path_checker_receives_the_literal_continuation_not_the_model_completion():
    from engine.pipeline.reader import VisionReader
    from engine.providers.base import ModelResponse
    from prepzy_check.checker import Checker, CheckRequest

    class Fake:
        def complete_json(self, **_):
            return ModelResponse(payload={"steps": [
                {"index": 0, "latex": "y = 2(x + 3)", "sympy": "y = 2*(x + 3)", "read_confidence": 0.97},
                {"index": 1, "latex": "= 2x + 6", "sympy": "y = 2*x + 6", "read_confidence": 0.97}]})

    checker = Checker({}, reader=VisionReader(Fake()))
    read = checker.read_working(CheckRequest(cartridge="sat_math", images=[b"page"]), None)
    assert read.lines[1] == "= 2x + 6"
    assert not (read.sympy[1] or "").replace(" ", "").startswith("y=")



# ---------------------------------------------------------------- review round 2 (v0.22.1): three reproduced issues
# Each test below failed against commit a817c9f.

# 1. a sign inside brackets is meaning, not markup
@pytest.mark.parametrize("a,b", [("(-3)^2", "-3^2"), ("(-x)^2", "-x^2"), ("(-3)^{2}", "-3^{2}"),
                                 ("(-2)^3 = -8", "-2^3 = -8"), ("x-(-3)", "x--3"), ("2(-3)", "2-3")])
def test_reading_key_keeps_the_scope_of_a_sign(a, b):
    assert reading_key(a) != reading_key(b)


@pytest.mark.parametrize("a,b", [("(x)^2", "x^2"), ("2^{(-3)}", "2^{-3}"), ("2^{(-3)}", "2^(-3)"),
                                 ("x = (-3)", "x = -3"), ("(-3)^{2}", "(-3)^2")])
def test_reading_key_still_drops_brackets_that_change_nothing(a, b):
    assert reading_key(a) == reading_key(b)


def test_minus_three_squared_read_two_ways_goes_to_the_student():
    lines = read([("(-3)^2 = 9", .99)], [("-3^2=9", .99)])
    assert lines[0]["state"] == "needs_confirmation" and "readers_disagree" in lines[0]["reasons"]
    assert {c["latex"] for c in lines[0]["candidates"]} == {"-3^2=9"}


# 2. a difference the engine cannot settle is uncertainty, not agreement
def test_reconcile_asks_when_the_difference_cannot_be_settled():
    from engine.pipeline.transcription import _same_line
    assert _same_line("= 2x + 6", "y = 2*x + 6") is None          # the engine cannot decide this pair
    step, report = _reconcile("= 2x + 6", "y = 2*x + 6")
    assert step.sympy == "= 2x + 6" and step.read_confidence <= 0.5
    assert report.unresolved == [0] and report.disagreements == []
    from engine.config import Settings
    assert step.read_confidence < Settings().read_confirm_threshold


def test_photo_path_asks_about_an_unsettled_difference():
    from engine.pipeline.reader import VisionReader
    from engine.providers.base import ModelResponse
    from prepzy_check.checker import Checker, CheckRequest

    class Fake:
        def complete_json(self, **_):
            return ModelResponse(payload={"steps": [
                {"index": 0, "latex": "y = 2(x + 3)", "sympy": "y = 2*(x + 3)", "read_confidence": 0.97},
                {"index": 1, "latex": "= 2x + 6", "sympy": "y = 2*x + 6", "read_confidence": 0.97}]})

    read = Checker({}, reader=VisionReader(Fake())).read_working(
        CheckRequest(cartridge="sat_math", images=[b"page"]), None)
    assert read.confidence[0] == 0.97 and read.confidence[1] <= 0.5


# 3. two columns: lines on the same row in different columns are different lines
LEFT, RIGHT = (.05, .40), (.55, .40)


def test_lines_in_different_columns_are_never_paired():
    from prepzy_check.transcribe.consensus import align
    p = [Step(index=0, latex="x = 1", bbox=BoundingBox(x=.05, y=.1, w=.4, h=.05)),
         Step(index=1, latex="y = 7", bbox=BoundingBox(x=.55, y=.1, w=.4, h=.05))]
    v = [Step(index=0, latex="y = 1", bbox=BoundingBox(x=.55, y=.1, w=.4, h=.05))]
    pairs = [(a and a.latex, b and b.latex) for a, b in align(p, v)]
    assert ("x = 1", "y = 1") not in pairs                     # before the fix: paired across the columns
    assert ("y = 7", "y = 1") in pairs                         # same column, same row: paired (and disagree)


def test_two_column_page_never_accepts_a_line_on_the_other_columns_reading():
    """Left column x = 1, x = 2; right column x = 1 (a different working) on row 2 only. The verifier missed the
    left column's second line. Nothing from the right column may confirm a left-column line."""
    lines = read([("x = 1", .99, None, .10, LEFT), ("x = 2", .99, None, .30, LEFT)],
                 [("x=1", .99, None, .10, LEFT), ("x=2", .99, None, .30, RIGHT)])
    assert lines[0]["latex"] == "x = 1" and lines[0]["state"] == "accepted"   # same column, row and reading
    left2 = [ln for ln in lines if ln["state"] != "accepted"]
    assert left2 and all("only_one_reader_saw_this_line" in ln["reasons"] and ln["latex"] == "" for ln in left2)
    assert len(left2) == 2                                       # both one-reader lines are kept and asked about


# 1b. SAT / ACT / GRE / GMAT notation sweep (v0.22.1): two readings that mean different things must never share a key,
# or two readers that disagree would be counted as agreeing. Signs, digits, exponent and fraction scope, roots,
# absolute value, relations, percent, degrees, intervals, functions, logs, subscripts, counting and geometry.
# (a, b): different meanings -> must have different keys
EXAM_NOTATION_DIFFERENT = [
 # signs and brackets
 ("(-3)^2","-3^2"),("(-x)^2","-x^2"),("(-2)^3 = -8","-2^3 = -8"),("x-(-3)","x--3"),("2(-3)","2-3"),
 ("-(x+3)","(-x+3)"),("2(x+3)","2x+3"),("(x+1)(x-1)","(x+1)-(x-1)"),("(x+1)^2","x+1^2"),("-x^2","(-x)^2"),
 # multiplication and digits
 ("9 ÷ 3","9 × 3"),("9 ÷ 3","93"),("5.5 + 2.5","5 \\cdot 5 + 2 \\cdot 5"), ("2*3","23"),("a*b","ab"),("2 3","23"),("2 \\times 3","23"),("2\\cdot 3","23"),("3\\times 10^4","310^4"),
 ("1.5","15"),("0.5","05"),("1,000","1000"),("(1,2)","12"),("3:4","34"),
 # exponents
 ("x^2y","x^{2y}"),("e^{2x}","e^2x"),("2^{x+1}","2^x+1"),("x^{2}+1","x^{2+1}"),("x^{-1}","x-1"),
 ("10^{-2}","10-2"),("x^{1/2}","x^1/2"),("2^{3^2}","(2^3)^2"),("2^{10}","2^1 0"),("x^{2y}","x^{2}y"),
 # fractions and division
 ("\\frac{1}{2}x","\\frac{1}{2x}"),("\\frac{a+b}{c}","a+\\frac{b}{c}"),("a/bc","a/(bc)"),("\\frac{a}{b}c","\\frac{a}{bc}"),
 ("\\frac{x}{2}+1","\\frac{x}{2+1}"),("1/(x+1)","1/x+1"),("\\frac{1}{x}+1","\\frac{1}{x+1}"),("\\frac{3}{4}","3 4"),
 ("2\\frac{1}{2}","\\frac{21}{2}"),("2\\frac{1}{2}","2"),("\\frac{2}{3}","\\frac{3}{2}"),
 # roots and absolute value
 ("\\sqrt{x+1}","\\sqrt{x}+1"),("\\sqrt[3]{8}","\\sqrt{8}"),("3\\sqrt{2}","\\sqrt{32}"),("\\sqrt{2}x","\\sqrt{2x}"),
 ("|x-3|","x-3"),("|-3|","-3"),("|x|-3","|x-3|"),
 # relations
 ("x<5","x\\le 5"),("x\\leq 5","x<5"),("x\\ge 5","x>5"),("x \\neq 5","x = 5"),("x < 5","x > 5"),
 ("5!=120","5 \\neq 120"),("x \\approx 3","x = 3"),("x=\\pm 3","x=3"),("x \\geq -2","x \\geq 2"),
 # percent, degrees, units, intervals
 ("50\\%","50"),("30^\\circ","30"),("(2,3]","[2,3]"),("(2,3)","[2,3]"),
 # functions, logs, trig
 ("f(x+1)","f(x)+1"),("f'(x)","f(x)"),("\\sin^2 x","\\sin x^2"),("\\log_2 8","\\log 28"),("\\log_{2}8","\\log 8"),
 ("\\ln x^2","(\\ln x)^2"),("f(g(x))","f(x)g(x)"),
 # subscripts, sequences, counting, geometry
 ("x_1","x1"),("x_{12}","x_1 2"),("a_n","an"),("a_{n+1}","a_n+1"),("5!","5"),("\\binom{5}{2}","52"),
 ("\\pi r^2","\\pi r 2"),("4\\pi","4"),("2\\pi r","2 r"),("\\overline{AB}","AB"),("\\angle ABC","ABC"),
 ("0.\\overline{3}","0.3"),
]
# same thing written differently -> should match (a split only causes extra asking, never a wrong acceptance)
EXAM_NOTATION_SAME = [
 ("x \\le 5","x\\leq 5"),("x≤5","x \\leq 5"),("x \\ge 5","x≥5"),("x \\neq 5","x≠5"),("x\\ne 5","x \\neq 5"),
 ("\\frac{1}{2}","1/2"),("(x+1)","x+1"),("x^{2}","x^2"),("2 \\cdot 3","2×3"),("2 \\times 3","2*3"),
 ("(x)^2","x^2"),("2^{(-3)}","2^{-3}"),("x = (-3)","x = -3"),("\\frac{25}{3}","25/3"),("3x + 5 = 20","3 x+5=20"),
 ("9 ÷ 3","9 \\div 3"),("9 ÷ 3","9/3"),("(8 + 4) ÷ 2","(8+4) \\div 2"),("50 ÷ (5 + 5) × 4","50/(5+5)*4"), ("\\left|x\\right|","|x|"),("x^{10}","x^10"),("\\pi","π"),("−3","-3"),
 ("\\frac{a+b}{c}","(a+b)/c"),("\\sqrt{x}","\\sqrt x"),
]


@pytest.mark.parametrize("a,b", EXAM_NOTATION_DIFFERENT)
def test_exam_notation_with_different_meanings_never_shares_a_key(a, b):
    assert reading_key(a) != reading_key(b)


@pytest.mark.parametrize("a,b", EXAM_NOTATION_SAME)
def test_exam_notation_for_the_same_thing_shares_a_key(a, b):
    assert reading_key(a) == reading_key(b)


@pytest.mark.parametrize("model,ocr", [("x^{2y} = 9", "x^2y=9"), ("a/(bc) = 1", "a/bc=1"), ("e^{2x} = 1", "e^2x=1"),
                                       ("5! = 120", "5 \\neq 120")])
def test_scope_and_relation_disagreements_go_to_the_student(model, ocr):
    lines = read([(model, .99)], [(ocr, .99)])
    assert lines[0]["state"] == "needs_confirmation" and "readers_disagree" in lines[0]["reasons"]


# ---------------------------------------------------------------- red marks (v0.22.1, measured on real exam pages)
def _marked_png(red=True, dots=False) -> bytes:
    img = Image.new("RGB", (1200, 1600), (250, 250, 250)); d = ImageDraw.Draw(img)
    for i in range(12):
        d.text((120, 120 + i * 110), "3x + 5 = 20   x = 5", fill=(20, 40, 160))
        d.line((110, 160 + i * 110, 900, 160 + i * 110), fill=(30, 50, 170), width=4)        # blue student ink
    if red:
        for i in range(12):                                                                   # a teacher's ticks
            d.line((950, 150 + i * 110, 975, 175 + i * 110), fill=(230, 27, 27), width=6)
            d.line((975, 175 + i * 110, 1030, 110 + i * 110), fill=(230, 27, 27), width=6)
        d.ellipse((900, 40, 1100, 140), outline=(230, 27, 27), width=6)                       # a circled score
    if dots:
        for i in range(6):
            d.point((300 + i * 40, 900), fill=(255, 0, 0))                                    # stray editing marks
    out = io.BytesIO(); img.save(out, "PNG"); return out.getvalue()


def test_a_page_with_a_teachers_red_marks_is_flagged_and_every_line_is_asked():
    _, pages = ingest.ingest([_marked_png(red=True)])
    assert "red_marks" in pages[0].quality["flags"]
    lines = read([("x = 5", .99, None, .1)], [("x=5", .99, None, .1)], **{})  # clear page: accepted
    assert lines[0]["state"] == "accepted"
    reading = pipeline.read_pages(ConsensusReader(Fixed("vision_llm", [("x = 5", .99)]), Fixed("mathpix", [("x=5", .99)])),
                                  pages, None, env={})[0]
    assert reading.lines[0]["state"] == "needs_confirmation" and "page_quality" in reading.lines[0]["reasons"]


def test_blue_ink_and_a_few_stray_red_pixels_are_not_red_marks():
    for data in (_marked_png(red=False), _marked_png(red=False, dots=True)):
        _, pages = ingest.ingest([data])
        assert "red_marks" not in pages[0].quality["flags"]
