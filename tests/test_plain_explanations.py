"""D37: approved plain-language rewrites replace only the text a student reads; the verified original stays in the
Question for every check, and PREPZY_PLAIN_EXPLANATIONS=0 shows the originals again."""
import json
from types import SimpleNamespace

from prepzy_check import plain_explanations as pe


def _setup(tmp_path, monkeypatch):
    d = tmp_path / "sat_math" / "review"
    d.mkdir(parents=True)
    (d / "explanations_plain.jsonl").write_text(json.dumps(
        {"id": "q1", "solution": ["Divide both sides by 4 first: x = 3.", "Answer: B"],
         "traps": {"C": "If you forget the 4 hours, you get 7."}}) + "\n", encoding="utf-8")
    monkeypatch.setattr(pe, "_root", lambda: str(tmp_path))
    pe._load.cache_clear()
    trap_c = SimpleNamespace(answer="C", why="4 hours were left out, giving 7", corrected_step="4x = 12")
    return SimpleNamespace(id="q1", solution=["4x = 12", "x = 3", "Answer: B"], question="4x = 12. What is x?",
                           choices={"A": "2", "B": "3", "C": "7", "D": "12"}, traps=(trap_c,), correct_choices={"B"})


def test_the_student_reads_the_rewrite_and_the_original_is_untouched(tmp_path, monkeypatch):
    q = _setup(tmp_path, monkeypatch)
    assert pe.solution(q)[0].startswith("Divide both sides")
    assert q.solution == ["4x = 12", "x = 3", "Answer: B"]                # checks still read the verified original
    assert pe.trap_why(q, "C", "old note") == "If you forget the 4 hours, you get 7."
    assert pe.trap_why(q, "D", "old note") == "old note"                  # no rewrite for D: the original
    assert pe.solution(SimpleNamespace(id="other", solution=["a"])) == ["a"]


def test_the_switch_shows_the_originals(tmp_path, monkeypatch):
    q = _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("PREPZY_PLAIN_EXPLANATIONS", "0")
    assert pe.solution(q) == q.solution and pe.trap_why(q, "C", "old note") == "old note"
