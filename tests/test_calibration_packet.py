"""Freeze brief Q1: the human difficulty-calibration packet and comparison (scripts/calibration_packet.py)."""
import csv
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("calibration_packet", ROOT / "scripts" / "calibration_packet.py")
cp = importlib.util.module_from_spec(_spec)
sys.modules["calibration_packet"] = cp
_spec.loader.exec_module(cp)


@pytest.fixture(scope="module")
def gmat():
    return cp.open_questions(exams=("gmat_quant",))["gmat_quant"]


def test_sampling_is_deterministic_and_stratified(gmat):
    a = cp.sample(gmat, per_band=4, seed=7, exam="gmat_quant")
    b = cp.sample(list(reversed(gmat)), per_band=4, seed=7, exam="gmat_quant")
    assert [q.id for q in a] == [q.id for q in b]
    assert sorted(q.difficulty for q in a) == ["easy"] * 4 + ["hard"] * 4 + ["medium"] * 4
    assert len({q.id for q in a}) == 12
    c = cp.sample(gmat, per_band=4, seed=8, exam="gmat_quant")
    assert [q.id for q in c] != [q.id for q in a]


def test_rater_packet_has_no_answer_key(gmat, tmp_path):
    items = cp.sample(gmat, per_band=3, seed=1, exam="gmat_quant")
    d = cp.write_packet("gmat_quant", items, tmp_path, seed=1, per_band=3)
    packet = (d / "packet.md").read_text()
    key = (d / "key.md").read_text()
    for q in items:
        assert q.id in packet and q.id in key
        assert q.display_answer() in key
        for step in q.solution:
            if len(step) > 25:              # short lines ("x = 5") can coincide with question text
                assert step not in packet, (q.id, step)
    assert "Solutions" not in packet and "Key" not in packet.split("\n", 3)[0]
    with (d / "form.csv").open() as fh:
        rows = list(csv.reader(fh))
    assert tuple(rows[0]) == cp.FORM_COLUMNS
    assert [r[0] for r in rows[1:]] == [q.id for q in items]


def test_committed_packets_carry_no_key():
    for exam in cp.OPEN_EXAMS:
        packet = (ROOT / "reports/calibration_packet" / exam / "packet.md").read_text()
        assert "Answer:" not in packet and "## Solutions" not in packet


def test_weighted_kappa_on_known_examples():
    L = ["easy", "medium", "hard"]
    assert cp.weighted_kappa(L, L) == pytest.approx(1.0)
    # rater b reverses rater a: maximal disagreement on a balanced design
    assert cp.weighted_kappa(L, list(reversed(L))) == pytest.approx(-1.0)
    # hand-computed: a = E,E,M,H; b = E,M,M,M. Observed weighted disagreement 0.25+0.25 = 0.5;
    # rows E2 M1 H1, cols E1 M3 H0; expected = .25*2*3/4 + .25*1*1/4 + 1*1*1/4 + .25*1*3/4 = 0.875
    a, b = ["easy", "easy", "medium", "hard"], ["easy", "medium", "medium", "medium"]
    assert cp.weighted_kappa(a, b) == pytest.approx(1 - 0.5 / 0.875)
    assert cp.weighted_kappa(["easy"] * 3, ["easy"] * 3) is None
    assert cp.exact_share(a, b) == pytest.approx(0.5)


def _form(path, rows):
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cp.FORM_COLUMNS)
        for item_id, level, comment in rows:
            w.writerow([item_id, level, 3, 3, 3, 90, "yes", comment])
    return path


def test_compare_lists_disagreements_and_changes_nothing(gmat, tmp_path):
    items = cp.sample(gmat, per_band=2, seed=3, exam="gmat_quant")
    flip = {"easy": "hard", "medium": "medium", "hard": "easy"}
    r1 = _form(tmp_path / "rater_a.csv", [(q.id, flip[q.difficulty], "too wordy") for q in items]
               + [("no-such-item", "easy", "")])
    r2 = _form(tmp_path / "rater_b.csv", [(q.id, q.difficulty, "") for q in items])
    before = {q.id: q.difficulty for q in items}
    questions = {q.id: ("gmat_quant", q) for q in gmat}
    res = cp.compare(cp.read_ratings([r1, r2]), questions)
    assert res["_unknown"]["ids"] == ["no-such-item"]
    g = res["gmat_quant"]
    assert g["n_items"] == len(items)
    assert g["tables"]["label vs rater_b"].exact == 1.0
    assert g["inter"]["rater_a vs rater_b"].n == len(items)
    flipped = [d["item_id"] for d in g["disagreements"] if d["label_gap"] == 2]
    assert set(flipped) == {q.id for q in items if q.difficulty != "medium"}
    assert [d["item_id"] for d in g["disagreements"]][:len(flipped)] == flipped   # largest first
    md = cp.disagreements_md("gmat_quant", g)
    assert "Inter-rater agreement" in md and flipped[0] in md and "too wordy" in md
    assert {q.id: q.difficulty for q in items} == before


def test_cli_compare_writes_disagreements(gmat, tmp_path):
    items = cp.sample(gmat, per_band=1, seed=5, exam="gmat_quant")
    r = _form(tmp_path / "solo.csv", [(q.id, "hard", "") for q in items])
    assert cp.main(["compare", "--ratings", str(r), "--out", str(tmp_path / "out")]) == 0
    text = (tmp_path / "out/gmat_quant/disagreements.md").read_text()
    assert "label vs human (all raters)" in text and "Inter-rater" not in text


def test_invalid_rating_is_refused(tmp_path):
    r = _form(tmp_path / "bad.csv", [("x", "very hard", "")])
    with pytest.raises(SystemExit):
        cp.read_ratings([r])
