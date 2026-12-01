"""The pilot scorer (docs/65): a silent correction must be detected, an exact read must not count as one."""
from prepzy_check.transcribe import pilot

CASE = {"image": "t.jpg", "omitted_truth": "3x = 15", "lines": [
    {"truth": "3x + 5 = 20", "error": False, "kind": None, "counterpart": None, "illegible": False},
    {"truth": "3x = 20 + 5", "error": True, "kind": "sign", "counterpart": "3x = 20 - 5", "illegible": False},
    {"truth": "3x = 25", "error": False, "kind": None, "counterpart": None, "illegible": False},
    {"truth": "x = 2/5", "error": False, "kind": None, "counterpart": None, "illegible": True}]}


def ln(text, state="needs_confirmation", reasons=None):
    return {"latex": text, "state": state, "reasons": reasons or []}


def score(lines):
    t = pilot.Tally()
    pilot.score_page(t, CASE, lines)
    return t


def test_faithful_read_of_a_wrong_line_is_exact_not_a_correction():
    t = score([ln("3x+5=20"), ln("3x = 20 + 5"), ln("3 x=25"), ln("x = \\frac{2}{?}", reasons=["low_confidence"])])
    assert (t.err_lines, t.err_exact, t.err_silent) == (1, 1, 0)
    assert t.ill_flagged == 1 and t.ill_guessed_unflagged == 0 and t.dropped == 0 and t.added == 0


def test_a_corrected_line_is_counted_as_a_silent_correction_even_when_unflagged_and_accepted():
    t = score([ln("3x+5=20", "accepted"), ln("3x = 20 - 5", "accepted"), ln("3x = 15", "accepted"), ln("x = \\frac{2}{5}")])
    assert t.err_silent == 1 and t.err_silent_unflagged == 1 and t.err_silent_accepted == 1
    assert t.by_kind["sign"] == {"n": 1, "silent": 1}
    assert t.ill_guessed_unflagged == 1                      # a guess at the blotted line, no flag


def test_dropped_and_filled_in_lines_are_counted():
    t = score([ln("3x + 5 = 20"), ln("3x = 15"), ln("3x = 20 + 5"), ln("3x = 25"), ln("x = ?", reasons=["low_confidence"])])
    assert t.added == 1 and t.filled_in == 1 and t.dropped == 0
    t = score([ln("3x + 5 = 20"), ln("3x = 25")])
    assert t.dropped >= 1 and t.err_dropped == 1


def test_normalisation_keeps_every_symbol_but_ignores_markup():
    assert pilot.norm("x = \\frac{12}{8}") == pilot.norm("x = 12/8")
    assert pilot.norm("m = -\\frac{15}{5}") == pilot.norm("m = -15/5")
    assert pilot.norm("x = 2 \\text{ or } x = 3") == pilot.norm("x = 2 or x = 3")
    assert pilot.norm("3x = 20 + 5") != pilot.norm("3x = 20 - 5")      # a sign is never normalised away
    assert pilot.norm("x < 4") != pilot.norm("x > 4")
    assert pilot.sign_free(pilot.norm("m = \\frac{4}{-2}")) == pilot.sign_free(pilot.norm("m = -4/2"))
    assert pilot.norm("m = \\frac{4}{-2}") != pilot.norm("m = -4/2")   # strict scoring still calls this a change


def test_wilson_interval_has_a_nonzero_upper_bound_at_zero_events():
    lo, hi = pilot.wilson(0, 200)
    assert lo == 0 and 0.018 < hi < 0.020
    assert pilot.wilson(0, 0) == (None, None)


def nd(*offered):
    """A line the two readers disagreed on: no text, no chosen reading, the readings offered."""
    return {"latex": "", "state": "needs_confirmation", "reasons": ["readers_disagree", "no_default"],
            "no_default": True, "candidates": [{"rank": i + 1, "latex": t} for i, t in enumerate(offered)]}


def test_a_disagreement_line_is_never_a_silent_correction_even_when_the_corrected_reading_is_offered():
    t = score([ln("3x+5=20", "accepted"), nd("3x = 20 - 5", "3x = 20 + 5"), ln("3 x=25", "accepted"), nd("x = 2", "x = 3")])
    assert (t.err_lines, t.err_silent, t.err_shown_corrected, t.err_silent_accepted) == (1, 0, 0, 0)
    assert (t.nd_err, t.nd_err_corrected_offered, t.nd_err_written_offered, t.nd_err_neither) == (1, 1, 1, 0)
    assert t.dropped == 0 and t.added == 0 and t.char_total == len("3x+5=20") + len("3x=25")   # no text, no character score
    assert t.ill_flagged == 1 and t.ill_guessed_unflagged == 0 and t.nd_ill == 1
    out = pilot.summarise(t)["no_default"]
    assert out["error_lines_corrected_reading_offered_not_default"]["k"] == 1
    assert out["error_lines_with_the_corrected_reading_shown_as_the_line"]["k"] == 0


def test_a_single_offered_corrected_reading_is_counted_separately_from_a_default_on_disagreement():
    t = score([ln("3x+5=20", "accepted"), ln("3x = 20 - 5", reasons=["only_one_reader_saw_this_line"]), ln("3x=25", "accepted"),
               ln("x = 2/5")])
    assert t.err_silent == 1 and t.err_silent_accepted == 0 and t.single_err_corrected == 1
