"""TOEFL speaking practice and listening playback: the page's rules match the Python reference, the
endpoints behave, and nothing in the speaking flow can reach a server."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prepzy_check import toefl_speaking as ts
from prepzy_check.api import create_app
from prepzy_check.db import Store

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "web" / "app.html"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node runs the page's pure blocks")


def _block(name: str) -> str:
    html = APP.read_text(encoding="utf-8")
    a, b = html.index(f"/*{name}:BEGIN*/"), html.index(f"/*{name}:END*/")
    return html[a:b]


def _node(script: str):
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


VECTORS = [
    ("The library is open until ten o'clock tonight.", "the library is open until 10 o'clock tonight"),
    ("The library is open until ten o'clock tonight.", "library open until ten tonight please"),
    ("The campus shuttle runs every fifteen minutes.", "The campus shuttle runs every 15 minutes"),
    ("Please bring your student card to the front desk.", ""),
    ("Class starts at 9:30 on Friday.", "class starts at nine thirty on friday"),
    ("Please send me an email.", "Please, please send me an email now!"),
]


@needs_node
def test_page_alignment_matches_the_python_reference():
    js = _block("SPEAK") + f"\nconst V={json.dumps(VECTORS)};" \
        "process.stdout.write(JSON.stringify(V.map(([e,h])=>{const a=spkAlign(e,h);" \
        "return {accuracy:a.accuracy,matched:a.matched,missed:a.missed,extra:a.extra,exp:a.expected,got:a.heard,label:a.label}})))"
    got = _node(js)
    for (exp, heard), g in zip(VECTORS, got):
        ref = ts.align(exp, heard)
        assert (g["accuracy"], g["matched"], g["missed"], g["extra"]) == (ref["accuracy"], ref["matched"], ref["missed"], ref["extra"])
        assert g["exp"] == ref["expected"] and g["got"] == ref["heard"] and g["label"] == ref["label"]
    assert got[0]["accuracy"] == 100 and got[3]["accuracy"] == 0 and got[4]["accuracy"] == 100


def test_alignment_reports_missed_and_extra_words():
    a = ts.align("Please bring your student card.", "please bring card now")
    assert [x["w"] for x in a["expected"] if x["state"] == "missed"] == ["your", "student"]
    assert [x["w"] for x in a["heard"] if x["state"] == "extra"] == ["now"]
    assert a["accuracy"] == 60 and "not a TOEFL score" in a["label"]


CHECK_VECTORS = [
    ("I like to study in the library because it is quiet and I can focus on my desk work " * 2, 44, ["study", "library", "quiet", "zzz"]),
    ("um uh you know I mean kind of like study", 20, ["study", "place"]),
    ("", 0, ["study"]),
]


@needs_node
def test_page_interview_checklist_matches_the_python_reference():
    js = _block("SPEAK") + f"\nconst V={json.dumps(CHECK_VECTORS)};" \
        "process.stdout.write(JSON.stringify(V.map(([t,s,k])=>spkChecklist(t,s,k))))"
    for (t, s, k), g in zip(CHECK_VECTORS, _node(js)):
        ref = ts.interview_checklist(t, s, k)
        assert g["words"] == ref["words"] and g["fillers"] == ref["fillers"] and g["keywords_hit"] == ref["keywords_hit"]
        assert [(c["check"], c["ok"], c["detail"]) for c in g["checks"]] == [(c["check"], c["ok"], c["detail"]) for c in ref["checks"]]
        assert "band" not in json.dumps(g).lower().replace("no band", "")


def test_interview_checklist_never_gives_a_band_or_score():
    c = ts.interview_checklist("I study in a quiet library room " * 12, 45, ["study", "library", "quiet"])
    assert set(c) == {"words", "fillers", "keywords_hit", "checks", "label"}
    assert all(x["ok"] for x in c["checks"])


FAKE = r"""
const mk=(name,lang)=>({name,lang});
const voices=[mk("Microsoft David","en-US"),mk("Microsoft Zira","en-US"),mk("Google Deutsch","de-DE"),mk("Samantha","en-US")];
const spoken=[];
class U{constructor(t){this.text=t}}
const synth={getVoices:()=>voices,cancel(){},addEventListener(){},speak(u){spoken.push({text:u.text,voice:u.voice&&u.voice.name,pitch:u.pitch});setTimeout(()=>u.onend&&u.onend(),0)}};
"""


@needs_node
def test_prepzytts_gives_each_speaker_a_distinct_voice_and_plays_in_order():
    js = _block("TTS") + FAKE + """
const turns=[{speaker:"Student",text:"Hi. Is this the right room?",voice:"f"},{speaker:"Professor",text:"Yes, come in.",voice:"m"},{speaker:"Student",text:"Thanks!",voice:"f"}];
const t=prepzyTTS({turns,synth,Utterance:U,turnPauseMs:0,voiceWaitMs:0});
t.play().then((r)=>process.stdout.write(JSON.stringify({r,spoken,sup:t.supported()})));"""
    out = _node(js)
    assert out["r"] == "done" and out["sup"] is True
    assert [s["text"] for s in out["spoken"]] == ["Hi.", "Is this the right room?", "Yes, come in.", "Thanks!"]
    voices = {s["text"]: s["voice"] for s in out["spoken"]}
    assert voices["Hi."] == voices["Thanks!"] == "Microsoft Zira"
    assert voices["Yes, come in."] == "Microsoft David"          # distinct, gender-matched, English only
    assert all(s["voice"] != "Google Deutsch" for s in out["spoken"])


@needs_node
def test_prepzytts_reuses_with_a_pitch_shift_when_voices_run_out_and_stop_cancels():
    js = _block("TTS") + """
const voices=[{name:"Only One",lang:"en-GB"}];
const p=prepzyTTS.pickVoices(voices,[{name:"A",voice:"f"},{name:"B",voice:"m"}]);
const spoken=[];class U{constructor(t){this.text=t}}
const synth={getVoices:()=>voices,cancel(){},addEventListener(){},speak(u){spoken.push(u.text)}};   // never ends
const t=prepzyTTS({turns:[{speaker:"A",text:"One. Two.",voice:"f"}],synth,Utterance:U,voiceWaitMs:0});
const pr=t.play();setTimeout(()=>{t.stop();pr.then((r)=>process.stdout.write(JSON.stringify({a:p.A,b:p.B,r,n:spoken.length,none:prepzyTTS({synth:null,Utterance:null,Audio:null}).supported()})))},20);"""
    out = _node(js)
    assert out["a"]["pitch"] != out["b"]["pitch"] and out["a"]["voice"]["name"] == out["b"]["voice"]["name"] == "Only One"
    assert out["r"] == "stopped" and out["n"] == 1 and out["none"] is False


@needs_node
def test_prepzytts_uses_vendor_audio_when_given_and_rejects_without_support():
    js = _block("TTS") + """
class A{constructor(u){this.u=u;A.last=u}play(){setTimeout(()=>this.onended(),0);return Promise.resolve()}pause(){}}
const t=prepzyTTS({audioUrl:"/audio/x.mp3",Audio:A,synth:null,Utterance:null});
t.play().then((r)=>prepzyTTS({synth:null,Utterance:null,Audio:null}).play().catch((e)=>process.stdout.write(JSON.stringify({r,url:A.last,err:e.message}))));"""
    out = _node(js)
    assert out == {"r": "done", "url": "/audio/x.mp3", "err": "unsupported"}


def test_speaking_page_never_records_or_uploads_audio():
    html = APP.read_text(encoding="utf-8")
    start = html.index("/* ---------------- Speaking: everything runs in this page")
    end = html.index("\n}\n", html.index("function interviewRun(")) + 3
    code = html[start:end].replace('await api("/v1/toefl/speaking")', "")      # prompts only: nothing is sent
    assert not re.search(r"MediaRecorder|getUserMedia|AudioContext|FormData|\bapi\(|\bpost\(|fetch\(|XMLHttpRequest|sendBeacon", code)
    assert "Practice feedback, not a TOEFL score." in html and "SpeechRecognition" in html
    assert "Prepzy never receives" in ts.public_speaking()["privacy"]


def test_all_speaking_prompts_are_original_and_complete():
    assert [len(s["sentences"]) for s in ts.REPEAT_SETS] == [7, 7]
    assert all(len(s["questions"]) == 4 for s in ts.INTERVIEW_SETS)
    texts = [x for s in ts.REPEAT_SETS for x in s["sentences"]] + [q["text"] for s in ts.INTERVIEW_SETS for q in s["questions"]]
    assert len(texts) == len(set(texts))
    assert ts.INTERVIEW_SECONDS == 45


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    c = TestClient(create_app(serve_web=False, db=Store(":memory:")))
    r = c.post("/v1/auth/signup", json={"email": "t@b.co", "password": "longpass1", "country": "US",
                                         "exam": "toefl_english", "exam_date": "2027-03-13"})
    return c, {"Authorization": "Bearer " + r.json()["token"]}


def test_speaking_endpoint_is_public_and_carries_no_scores(client):
    c, _ = client
    r = c.get("/v1/toefl/speaking")
    assert r.status_code == 200 and r.json()["interview_seconds"] == 45
    assert "band" not in json.dumps(r.json()).lower()


def test_toefl_mock_endpoints_play_once_and_block_practice_replay(client):
    c, h = client
    assert c.post("/v1/mocks/toefl?section=listening").status_code in (401, 403)
    assert c.get("/v1/mocks/toefl", headers=h).json()["listening"]["available"] is True
    mid = c.post("/v1/mocks/toefl?section=listening", headers=h).json()["id"]
    view = c.get(f"/v1/mocks/{mid}", headers=h).json()
    stim = view["section"]["items"][0]["stimulus"]
    assert stim["type"] == "listening_audio" and "transcript" not in json.dumps(view)
    aid = stim["audio_id"]
    assert c.get(f"/v1/toefl/audio/{aid}", headers=h).status_code == 409        # script stays sealed during the exam
    first = c.post(f"/v1/mocks/{mid}/play", headers=h, json={"audio_id": aid})
    assert first.status_code == 200 and first.json()["turns"] and first.json()["play_once"] is True
    again = c.post(f"/v1/mocks/{mid}/play", headers=h, json={"audio_id": aid})
    assert again.status_code >= 400
    assert c.get(f"/v1/mocks/{mid}", headers=h).json()["section"]["toefl"]["played"] == [aid]
    assert c.post(f"/v1/mocks/{mid}/play", headers=h, json={"audio_id": "nope"}).status_code >= 400


@needs_node
def test_speaking_mic_waits_for_ai_consent_like_the_ask_mic():
    """T5: the Speaking mic (browser speech service, an outside service) refuses to start until the account is
    cleared for the AI features: the same `typed_check` gate as the Ask Prepzy mic. Unknown features count as no."""
    html = APP.read_text(encoding="utf-8")
    a = html.index("const SPK_NOCONSENT=")
    b = html.index("const spkMarked=", a)
    code = html[a:b]
    js = ("let made=0;class ASK_SR{constructor(){made++}start(){}};let S={};const document={documentElement:{lang:'en'}};\n" + code + "\n"
          "const out={};const tryIt=(me)=>{S.me=me;try{spkListen({continuous:false,onText(){},onError(){},onEnd(){}});return 'started'}"
          "catch(e){return e.message}};\n"
          "out.unknown=tryIt(null);out.blocked=tryIt({features:{typed_check:false}});out.madeBefore=made;"
          "out.cleared=tryIt({features:{typed_check:true}});out.made=made;console.log(JSON.stringify(out));")
    assert _node(js) == {"unknown": "consent", "blocked": "consent", "madeBefore": 0, "cleared": "started", "made": 1}
    # every way into the microphone on the Speaking screens checks the gate first, with the plain message
    for marker in ('if(rec)rec.onclick=()=>{', '$("#go").onclick=()=>{', "const startRec=async()=>{"):
        at = html.index(marker)
        assert "spkCleared()" in html[at:at + 200] and "SPK_NOCONSENT" in html[at:at + 260], marker
    assert "cleared for the AI features" in html[a:a + 400]
