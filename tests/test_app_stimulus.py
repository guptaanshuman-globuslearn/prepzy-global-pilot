"""Every stimulus shape in the question banks renders in the app, and nothing hostile gets through."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "web" / "app.html"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node runs the renderer sandbox")


def render(items):
    r = subprocess.run(["node", str(ROOT / "tests" / "stim_harness.js"), str(APP)],
                       input=json.dumps(items), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def bank_stimuli():
    """One example per distinct (type, keys) shape found in every shipped question bank."""
    seen = {}
    for f in sorted((ROOT / "cartridges").rglob("*.json*")):
        rows = []
        try:
            if f.suffix == ".jsonl":
                rows = [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
            else:
                d = json.loads(f.read_text())
                rows = d.get("questions", []) if isinstance(d, dict) else d
        except (ValueError, OSError):
            continue
        for q in rows:
            s = q.get("stimulus") if isinstance(q, dict) else None
            if isinstance(s, dict):
                seen.setdefault((s.get("type"), tuple(sorted(s))), q)
    return seen


def test_every_shape_in_the_banks_renders_something():
    shapes = bank_stimuli()
    assert len(shapes) >= 6, "expected the English stimulus shapes to be present in cartridges/"
    types = {t for t, _ in shapes}
    assert {"passage", "notes", "reading_text", "cloze_passage", "word_tiles", "segmented_passage"} <= types
    out = render([{"stimulus": q["stimulus"]} for q in shapes.values()])
    empty = [k for k, h in zip(shapes, out) if not h.strip()]
    assert not empty, f"these stimulus shapes render nothing in the app: {empty}"
    assert not [h for h in out if h.startswith("THROW")]


def test_every_individual_bank_stimulus_renders_without_raw_markup():
    stim = []
    for q in bank_stimuli().values():
        stim.append(q["stimulus"])
    # also the real passages, all of them (tables and cross-text pairs live inside passage text)
    for f in sorted((ROOT / "cartridges").rglob("*.jsonl")):
        for line in f.read_text().splitlines():
            if line.strip():
                s = json.loads(line).get("stimulus")
                if isinstance(s, dict):
                    stim.append(s)
    out = render([{"stimulus": s} for s in stim])
    for s, h in zip(stim, out):
        assert not h.startswith("THROW"), s
        assert h.strip(), s
        assert "<script" not in h.lower() and "onerror" not in h.lower()


def test_cross_text_pairs_become_two_cards_and_tables_become_tables():
    out = render([
        {"stimulus": {"type": "passage", "title": "T", "passage": "Text 1\nAlpha is true.\n\nText 2\nBeta disagrees."}},
        {"stimulus": {"type": "passage", "title": "T", "passage": "Caption here\nYear | A | B\n2019 | 1 | 2\n2020 | 3 | 4\n\nA closing sentence."}},
    ])
    assert out[0].count('class="xtext"') == 2 and "Text 1" in out[0] and "Text 2" in out[0]
    t = out[1]
    assert "<table" in t and "<caption>Caption here</caption>" in t and t.count('<th scope="col">') == 3
    assert t.count("<tr>") == 3 and "A closing sentence." in t and "tablewrap" in t


def test_notes_blanks_and_cloze_are_marked_up():
    out = render([
        {"stimulus": {"type": "notes", "notes": ["one", "two", "three"]}},
        {"stimulus": {"type": "reading_text", "title": "R", "passage": "He (1) ______ and she (2) ______."}},
        {"stimulus": {"type": "cloze_passage", "passage": "A [1] reco____ of [2] histo____."}},
        {"stimulus": {"type": "word_tiles", "instruction": "Put the words in order."}},
    ])
    assert out[0].count("<li>") == 3 and 'class="notes"' in out[0]
    assert out[1].count('class="blank"') == 2
    assert out[2].count('class="blank"') == 2 and "[1] reco____" in out[2]
    assert "Put the words in order." in out[3]


def test_hostile_content_is_escaped_and_remote_images_are_refused():
    evil = '<img src=x onerror=alert(1)><script>alert(2)</script>"\''
    out = render([
        {"stimulus": {"type": "passage", "title": evil, "passage": evil}},
        {"stimulus": {"type": "notes", "notes": [evil]}},
        {"stimulus": {"type": "passage", "passage": "x", "table": {"caption": evil, "headers": [evil], "rows": [[evil, evil]]}}},
        {"stimulus": {"type": "passage", "passage": "x", "figure": {"src": "https://evil.example/p.png", "alt": "a"}}},
        {"stimulus": {"type": "passage", "passage": "x", "figure": {"src": "javascript:alert(1)", "alt": "a"}}},
        {"stimulus": {"type": "passage", "passage": "x", "figure": {"src": "//evil.example/p.png", "alt": "a"}}},
        {"stimulus": {"type": "passage", "passage": "x", "figure": {"src": "/icons/icon-192.png", "alt": "ok"}}},
    ])
    for h in out[:3]:
        assert "<script" not in h and "<img" not in h and "&lt;script&gt;" in h
    assert "<img" not in out[3] and "<img" not in out[4] and "<img" not in out[5]
    assert '<img src="/icons/icon-192.png"' in out[6]


def test_missing_or_odd_stimuli_never_crash():
    odd = [{}, {"stimulus": None}, {"stimulus": "text"}, {"stimulus": {}}, {"stimulus": {"type": "future_kind"}},
           {"stimulus": {"type": "passage", "passage": None}}, {"stimulus": {"type": "notes", "notes": "nope"}},
           {"stimulus": {"type": "passage", "passage": "x", "table": {"rows": "bad"}}},
           {"stimulus": {"type": "matching", "prompts": ["a", "b"]}}, {"stimulus": {"type": "matching", "prompts": {"1": "a"}}}]
    out = render(odd)
    assert not [h for h in out if h.startswith("THROW")]
    assert out[0] == out[1] == out[2] == out[3] == out[4] == ""
    assert "a" in out[8] and "<li>" in out[8] and "1." in out[9]


def test_listening_audio_and_cloze_letters_render():
    out = render([
        {"stimulus": {"type": "listening_audio", "audio_id": "lis-x-1", "title": "Listening", "play_once": True}},
        {"stimulus": {"type": "cloze_passage", "passage": "A [1] reco___ of [2] histo__ here."}},
        {"stimulus": {"type": "word_tiles", "context": "Anna asks where the book is.", "instruction": "Use every tile."}},
    ])
    assert 'data-audio="lis-x-1"' in out[0] and "data-tts-play" in out[0] and "script" not in out[0].lower()
    assert "[1] reco___" in out[1] and "[2] histo__" in out[1] and "3 more letters" in out[1]
    assert "Anna asks where the book is." in out[2]
