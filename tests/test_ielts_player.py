"""IELTS Listening player: Web Speech playback from stored scripts, exam play-once, audio_url path."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "web" / "app.html"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node runs the player harness")

VOICES = [{"name": "Google US English", "lang": "en-US"}, {"name": "Daniel", "lang": "en-GB"},
          {"name": "Karen", "lang": "en-AU"}, {"name": "Samantha", "lang": "en-US"},
          {"name": "Thomas", "lang": "fr-FR"}, {"name": "Serena", "lang": "en-GB"}]


def _stim():
    row = json.loads((ROOT / "cartridges/ielts_english/generated/ielts_listening2026.jsonl").read_text().splitlines()[0])
    return row["stimulus"]


@pytest.fixture(scope="module")
def out():
    r = subprocess.run(["node", str(ROOT / "tests" / "listen_harness.js"), str(APP)],
                       input=json.dumps({"stim": _stim(), "voices": VOICES}), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_each_speaker_gets_a_distinct_voice_preferring_british_then_australian_then_american(out):
    a = out["assign"]
    assert len(set(a.values())) == len(a) == 2
    assert a["Receptionist"] == "Serena"           # female, en-GB ranked first
    assert a["Caller"] == "Daniel"                  # male, en-GB
    assert "Thomas" not in a.values()               # non-English voices are never chosen
    assert {p["voice"] for p in out["plan"]} == {"Serena", "Daniel"}
    pitches = {p["speaker"]: p["pitch"] for p in out["plan"]}
    assert pitches["Receptionist"] != pitches["Caller"]


def test_with_one_voice_speakers_still_differ_by_pitch_and_with_none_the_default_voice_is_used(out):
    pitches = {v[1] for v in out["assignOne"].values()}
    assert len(pitches) == 2 and all(v[0] == "Google US English" for v in out["assignOne"].values())
    assert all(v is None for v in out["assignNone"].values())


def test_exam_mode_prereads_then_plays_once_and_claims_the_play_on_the_server(out):
    assert out["examPre"][0] == "preread" and out["examPre"][1] == 30 and out["examPre"][2] == [1]
    assert out["examStillPre"] == ["preread", 0]
    assert out["examPlaying"] == ["playing", True]
    assert out["examAfter"][0] == "checking" and 25 <= out["examAfter"][1] <= 30   # check pause after the part
    assert out["examDone"] == "done"
    assert out["examReplay"][0] == "blocked" and out["examReplay"][1] == 1      # no second claim, no second play
    assert "Start" not in out["examPanel"] and "data-ls=\"start\"" not in out["examPanel"]
    assert out["examPauseIgnored"] == "blocked"


def test_a_server_refusal_blocks_playback(out):
    assert out["denied"][0] == "blocked" and out["denied"][1] == 0 and "already played" in out["denied"][2]


def test_practice_mode_allows_skip_pause_resume_stop_and_replay(out):
    assert out["pracPre"] == "preread" and out["pracSkipped"] == ["playing", True]
    assert "Pause" in out["pracPanel"] and out["pracPaused"] == "paused" and out["pracResumed"] == "playing"
    assert out["pracDone"] == "done"
    assert out["pracReplay"] == ["playing", 0] and out["pracStopped"] == "idle"   # practice never claims a play


def test_unsupported_browser_gets_a_clear_message_and_no_play_is_claimed(out):
    state, msg, claims = out["unsupported"]
    assert state == "unsupported" and "cannot play the recording" in msg and claims == 0
    assert "cannot play the recording" in out["unsupportedPanel"]


def test_a_hosted_audio_url_is_preferred_over_browser_speech(out):
    assert out["hosted"] == ["playing", 1, "/audio/t01-p1.mp3", 0]
    assert out["hostedDone"] == "done"
    assert out["hostedNoAudio"] == "unsupported"


def test_each_part_is_a_separate_play_in_exam_mode(out):
    assert out["part2"][0] == [1, 2]


def test_the_page_never_renders_turns_while_the_test_runs_but_does_in_review():
    r = subprocess.run(["node", str(ROOT / "tests" / "stim_harness.js"), str(APP)],
                       input=json.dumps([{"stimulus": _stim()}]), capture_output=True, text=True, timeout=60)
    html = json.loads(r.stdout)[0]
    assert 'class="listen"' in html and "Riverside Leisure Centre, good morning" not in html
    assert "<script" not in html.lower()
