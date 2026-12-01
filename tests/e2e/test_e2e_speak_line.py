"""T5: "Speak a line" writes spoken maths as written maths (spokenMaths), and the student can still edit the line."""

import pytest

from conftest import new_account, sign_in

pytestmark = pytest.mark.e2e

FAKE_SPEECH = """window.SpeechRecognition = class {
  start() { setTimeout(() => { this.onresult && this.onresult({results: [[{transcript: 'x squared plus three x equals ten'}]]});
    this.onend && this.onend(); }, 20); }
  stop() {} abort() {}
};"""


def test_speak_a_line_adds_written_maths_the_student_can_edit(live_server, page_for, fake_llm):
    page = page_for(width=390, height=900)
    page.add_init_script(FAKE_SPEECH)
    sign_in(page, live_server, new_account(live_server), route="#check")
    page.wait_for_selector("#typedmode")
    page.click("#typedmode")
    page.wait_for_selector("#speakline")
    page.click("#speakline")
    page.wait_for_function("() => document.querySelector('#working').value.includes('x^2')")
    assert page.input_value("#working") == "x^2 + 3x = 10"
    assert "added \"x^2 + 3x = 10\"" in page.text_content("#speakhint")
    page.fill("#working", "x^2 + 3x = 11")                    # still an ordinary, editable line
    assert page.input_value("#working") == "x^2 + 3x = 11"
    assert not [e for e in page.errors if "Failed to load resource" not in e]
