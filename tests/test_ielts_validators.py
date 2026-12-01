"""v0.16 IELTS: the key validators reject a key the script or passage cannot prove."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from prepzy_check import ielts_tests as it
from prepzy_check.cartridge import load_cartridge
from prepzy_check.content_audit import ContentAudit, audit_question

ROOT = Path(__file__).resolve().parents[1]
I, T, M, X, TF = it.I, it.T, it.M, it.X, it.TF

TURNS = [("Clerk", "My name is Hargreaves and I live on Alder Road."),
         ("Caller", "The fee is £45. Sorry, it's £48 a month now. The class is on Saturday, not Friday.")]


def listening(groups, turns=TURNS):
    return {"id": "t-x", "module": "listening", "title": "x",
            "parts": [{"part": 1, "title": "p", "turns": turns, "groups": groups}]}


def rows_of(groups, turns=TURNS):
    return it.compile_test(listening(groups, turns), set())


def completion_group(**over):
    item1 = I(1, "Hargreaves", "My name is Hargreaves", traps=[
        T("Hargreves", "spelling", "Hargreves drops an a from the surname that the clerk gives.")])
    item2 = I(2, "£48", "it's £48 a month now.", aliases=["£48 a month"],
              variants=[{"text": "48", "kind": "number_format"}],
              traps=[T("£45", "mentioned_then_changed", "£45 is the old fee that the speaker corrects at once.")])
    g = it.completion("form_completion", "Name: {1}\nFee: {2}", [item1, item2], words=2, number_ok=True)
    g.update(over)
    return g


def problems(rows):
    return [m for r in rows for m in it.validate_row(r)]


def test_word_limit_counts_words_and_one_number():
    assert it.count_answer("14 March") == (1, 1)
    assert it.count_answer("well-known author") == (2, 0)           # a hyphenated word is one word
    assert it.limit_text(2, True) == "NO MORE THAN TWO WORDS AND/OR A NUMBER"
    assert it.limit_text(1, False) == "ONE WORD ONLY"
    assert it.within_limit("14 March", 2, True) and not it.within_limit("14 March", 2, False)
    assert not it.within_limit("the old pool", 2, True)
    assert not it.within_limit("", 2, True)


def test_a_sound_completion_row_passes_and_states_its_limit():
    rows = rows_of([completion_group()])
    assert problems(rows) == []
    assert "NO MORE THAN TWO WORDS AND/OR A NUMBER" in rows[0]["stimulus"]["instruction"]
    assert rows[1]["answer"]["text"] == "£48"


def test_completion_answer_not_found_verbatim_in_the_script_is_rejected():
    g = completion_group()
    g["items"][0]["answer"] = "Hargrave"                       # a prefix of the name, not a word of the script
    msgs = problems(rows_of([g]))
    assert any("word-bounded" in m for m in msgs)
    g = completion_group()
    g["items"][1]["answer"], g["items"][1]["span"] = "£49", "it's £48 a month now."
    assert any("not found verbatim" in m or "word-bounded" in m for m in problems(rows_of([g])))


def test_completion_span_must_be_verbatim():
    g = completion_group()
    g["items"][0]["span"] = "My name is Hargreaves and I work on Alder Road."
    assert any("cited span is not verbatim" in m for m in problems(rows_of([g])))


def test_completion_answers_over_the_word_limit_are_rejected():
    g = completion_group()
    g["items"][1]["aliases"] = ["it's £48 a month now"]        # 4 words and a number
    assert any("breaks the word limit" in m for m in problems(rows_of([g])))


def test_spelling_and_number_variants_are_listed_and_checked():
    g = completion_group()
    g["items"][0]["aliases"] = ["Hargraves"]                   # not in the script, not a listed variant
    assert any("neither in the source nor a listed variant" in m for m in problems(rows_of([g])))
    g["items"][0]["variants"] = [{"text": "Hargraves", "kind": "spelling"}]
    assert problems(rows_of([g])) == []
    g["items"][0]["variants"] = [{"text": "Hargraves", "kind": "spelling"}, {"text": "Smith", "kind": "spelling"}]
    g["items"][0]["aliases"] = ["Hargraves", "Smith"]
    assert any("not a near spelling" in m for m in problems(rows_of([g])))
    g = completion_group()
    g["items"][1]["variants"] = [{"text": "49", "kind": "number_format"}]
    assert any("does not equal" in m for m in problems(rows_of([g])))
    g = completion_group()
    g["items"][1]["variants"] = [{"text": "forty-eight", "kind": "number_format"}]
    g["items"][1]["aliases"] = []
    assert problems(rows_of([g])) == []


def test_traps_must_be_wrong_answers_the_script_supports():
    g = completion_group()
    g["items"][1]["traps"] = [T("£48 a month", "wrong_detail", "The fee phrase repeats the accepted answer exactly.")]
    assert any("is an accepted answer" in m for m in problems(rows_of([g])))
    g = completion_group()
    g["items"][1]["traps"] = [T("£99", "mentioned_then_changed", "A fee that the speaker never actually mentions at all.")]
    assert any("not something the source says" in m for m in problems(rows_of([g])))
    g = completion_group()
    g["items"][0]["traps"] = []
    assert any("no traps" in m for m in problems(rows_of([g])))
    g = completion_group()
    g["items"][1]["traps"] = [T("£45", "too_long", "The old fee is far too long as an answer here.")]
    assert any("must contain the answer and exceed the limit" in m for m in problems(rows_of([g])))


def mc_group(**flaw_over):
    flaws = {"B": ("contradicted", "Friday is named as the wrong day, so the class is not on Friday.", "not Friday"),
             "C": ("unsupported", "No other day is ever offered by the clerk or the caller at all.")}
    flaws.update(flaw_over)
    item = M(3, "On which day is the class held?", {"A": "On Saturdays", "B": "On Fridays", "C": "On Mondays"}, "A",
             "The class is on Saturday, not Friday.", ["The class is on Saturday", "Saturdays"],
             "The caller says the class is on Saturday and not on Friday.", flaws)
    return it.choice_group("listening_multiple_choice", [item], instruction="Choose the correct letter.")


def test_a_sound_choice_row_passes_and_traps_mirror_flaws():
    rows = rows_of([mc_group()])
    assert problems(rows) == []
    assert {t["answer"] for t in rows[0]["traps"]} == {"B", "C"}


def test_choice_key_span_must_be_verbatim_and_linked():
    g = mc_group()
    g["items"][0]["span"] = "The class is on Sunday."
    assert any("cited span is not verbatim" in m for m in problems(rows_of([g])))
    g = mc_group()
    g["items"][0]["link"] = ["on Sunday", "Saturdays"]
    assert any("link" in m for m in problems(rows_of([g])))


def test_every_distractor_needs_a_labelled_flaw_with_a_verbatim_span_when_required():
    g = mc_group()
    del g["items"][0]["flaws"]["C"]
    assert any("flaws cover" in m for m in problems(rows_of([g])))
    g = mc_group(B=("contradicted", "Friday is named as the wrong day, so the class is not on Friday.", "not Thursday"))
    assert any("not verbatim" in m for m in problems(rows_of([g])))
    g = mc_group(B=("contradicted", "Friday is named as the wrong day, so the class is not on Friday."))
    assert any("needs a span" in m for m in problems(rows_of([g])))
    g = mc_group(B=("nonsense", "Friday is named as the wrong day, so the class is not on Friday."))
    assert any("unknown flaw type" in m or "KeyError" in m for m in _safe(g))


def _safe(g):
    try:
        return problems(rows_of([g]))
    except KeyError as exc:
        return [f"KeyError {exc}"]


def test_a_distractor_may_not_copy_five_words_of_the_script():
    g = mc_group()
    g["items"][0]["options"]["B"] = "Sorry, it's £48 a month now"
    assert any("copies five or more words" in m for m in problems(rows_of([g])))


PASSAGE = [("A", "The river was straightened in 1950. Several farmers feared that they would lose land."),
           ("B", "The flood peak was 15 centimetres lower. Engineers praised the scheme.")]


def reading(groups):
    return {"id": "r-x", "module": "reading", "title": "x", "parts": [{"part": 1, "title": "p", "paragraphs": PASSAGE, "groups": groups}]}


def rrows(groups):
    return it.compile_test(reading(groups), set())


def test_tfng_keys_are_tied_to_spans():
    ok = it.tf_group("tfng", [
        TF(1, "The river was changed in the 1950s.", "true", "The river was straightened in 1950.", link=["straightened in 1950", "changed in the 1950s"]),
        TF(2, "All farmers welcomed the plan.", "false", "Several farmers feared that they would lose land.", flip=["welcomed", "feared"]),
        TF(3, "The scheme won a national prize.", "not_given", "Engineers praised the scheme.", topic=["Engineers praised the scheme."], absent=["prize"])])
    assert problems(rrows([ok])) == []
    bad_ng = copy.deepcopy(ok)
    bad_ng["items"][2]["absent"] = ["scheme"]                   # a term that IS in the passage
    assert any("appears in the passage" in m for m in problems(rrows([bad_ng])))
    bad_false = copy.deepcopy(ok)
    bad_false["items"][1]["flip"] = ["welcomed", "praised"]     # not in the cited span
    assert any("FALSE/NO key needs flip" in m for m in problems(rrows([bad_false])))
    bad_true = copy.deepcopy(ok)
    bad_true["items"][0]["link"] = ["straightened in 1960", "changed in the 1950s"]
    assert any("TRUE/YES key needs link" in m for m in problems(rrows([bad_true])))
    bad_topic = copy.deepcopy(ok)
    bad_topic["items"][2]["topic"] = ["The mayor praised the scheme."]
    assert any("NOT GIVEN key needs topic" in m for m in problems(rrows([bad_topic])))


def test_matching_information_span_must_lie_in_the_named_paragraph():
    opts = {"A": "Paragraph A", "B": "Paragraph B"}
    g = it.matching_group("info", opts, [
        X(1, "a reference to a change in water levels", "B", "The flood peak was 15 centimetres lower.", ["15 centimetres lower", "water levels"]),
        X(2, "a worry among landowners", "A", "Several farmers feared that they would lose land.", ["feared that they would lose land", "worry among landowners"])],
        instruction="Which paragraph?", topics={"A": "the river", "B": "the flood"})
    assert problems(rrows([g])) == []
    g["items"][0]["key"] = "A"                                   # span lives in B, key says A
    msgs = problems(rrows([g]))
    assert any("not inside paragraph A" in m for m in msgs)


def test_headings_need_the_span_in_the_stated_region():
    opts = {"A": "A scheme praised by engineers", "B": "A river that was altered", "C": "A prize for the scheme"}
    g = it.matching_group("headings", opts, [
        X(1, "Paragraph A", "B", "The river was straightened in 1950.", ["straightened in 1950", "river that was altered"], region="A"),
        X(2, "Paragraph B", "A", "Engineers praised the scheme.", ["Engineers praised the scheme", "praised by engineers"], region="B")],
        instruction="Choose headings.", distractors={"C": ("unsupported", "no paragraph mentions any prize, so this heading fits none of them at all.")})
    assert problems(rrows([g])) == []
    g["items"][1]["region"] = "A"
    assert any("not inside paragraph A" in m for m in problems(rrows([g])))


def test_the_content_audit_runs_the_ielts_validator_on_loaded_rows():
    cart = load_cartridge(ROOT / "cartridges" / "ielts_english", include_generated=False, include_unserved=True)
    row = rows_of([completion_group()])[0]
    good = cart.item_to_question(row)
    audit = ContentAudit()
    audit_question(cart, good, audit)
    assert [e for e in audit.errors if e.code == "ielts_key_invalid"] == []
    row["answer"]["text"] = "Hargrave"
    row["key_check"]["accepted"] = ["Hargrave"]
    bad = cart.item_to_question(row)
    audit = ContentAudit()
    audit_question(cart, bad, audit)
    assert any(e.code == "ielts_key_invalid" for e in audit.errors)


def test_numbering_and_length_rules_for_a_whole_test():
    t = listening([completion_group()])
    msgs = it.validate_test(t)
    assert any("numbered 1..40" in m for m in msgs)
    assert any("a listening test has four parts" in m for m in msgs)


def test_plan_and_flow_figures_are_deterministic_svg_data_uris():
    spec = {"width": 200, "height": 100, "places": [{"x": 10, "y": 10, "w": 50, "h": 30, "letter": "A"}]}
    a, b = it.render_plan(spec), it.render_plan(spec)
    assert a == b and a.startswith("data:image/svg+xml;base64,")
    flow = it.render_flow("Process", ["Step one (1) ____", "Step two"])
    assert flow.startswith("data:image/svg+xml;base64,") and len(flow) > 200
