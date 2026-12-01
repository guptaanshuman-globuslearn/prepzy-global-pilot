"""The web app has a specific, kind, actionable message for every backend error code.

The backend half is tests/test_error_codes.py (every raise site gets a registered code). This is the
other half: it parses web/app.html's error table and fails when a code has no UI mapping.
"""

import json
import re
from pathlib import Path

from _errscan import raise_sites
from prepzy_check import errors
from prepzy_check.sso import REASONS

HTML = (Path(__file__).resolve().parents[1] / "web" / "app.html").read_text(encoding="utf-8")
ACTIONS = {"signin", "plans", "consent", "age", "retry", "reload", "photo", "typed", "settings", "home", "mocks",
           "forgot", "none"}


def ui_table() -> dict:
    m = re.search(r'<script type="application/json" id="error-table">(.*?)</script>', HTML, re.S)
    assert m, "web/app.html must carry its error table as <script type=application/json id=error-table>"
    return json.loads(m.group(1))


def test_every_backend_code_has_a_ui_message():
    table = ui_table()
    missing = sorted(set(errors.CODES) - set(table))
    assert not missing, f"web/app.html #error-table has no entry for: {missing}"
    used = sorted({s["code"] for s in raise_sites() if s["code"]})
    assert not [c for c in used if c not in table], "a code raised in the backend has no UI message"


def test_every_single_sign_on_failure_reason_has_a_ui_message():
    table = ui_table()
    assert not [r for r in REASONS if "sso_" + r not in table], "add sso_<reason> to the UI table"


def test_ui_entries_are_complete_kind_and_actionable():
    table = ui_table()
    for code, e in table.items():
        assert e.get("title") and e.get("message"), code
        assert e.get("kind") in ("toast", "modal", "inline"), code
        assert e["message"].rstrip()[-1] in ".?!", f"{code}: messages are full sentences"
        assert e.get("action") in ACTIONS, (code, e.get("action"))
        if e["action"] != "none":
            assert e.get("label"), f"{code}: an action needs a button label"
        assert set(re.findall(r"\{(\w+)\}", e["message"])) <= {"when", "wait", "detail"}, code   # {detail}: a server reason written for students (upload_rejected)
        assert "!!" not in e["message"] and not e["message"].isupper(), code
        assert not re.search(r"\b(you failed|your fault|invalid input|illegal|forbidden)\b", e["message"], re.I), code
    # client-side-only conditions the browser itself detects
    assert {"offline", "unknown", "timeout", "photo_heic"} <= set(table)


def test_the_cases_the_brief_names_say_the_right_thing():
    t = ui_table()
    assert "{when}" in t["quota_exceeded"]["message"] and t["quota_exceeded"]["action"] == "plans"
    assert "{wait}" in t["rate_limited"]["message"]
    assert t["session_expired"]["action"] == "signin" and t["session_expired"]["kind"] == "modal"
    assert t["consent_required"]["action"] == "consent" and "parent or guardian" in t["consent_required"]["message"]
    assert "type your working" in t["reader_not_configured"]["message"].lower()
    assert "HEIC" in t["photo_heic"]["title"] and "JPEG" in t["photo_heic"]["message"]
    assert t["gone"]["action"] == "reload"
    assert t["server_error"]["action"] == "retry" and t["service_unavailable"]["action"] == "retry"
    assert t["offline"]["action"] == "retry"


def test_every_action_in_the_table_is_implemented_by_the_page():
    m = re.search(r"const ACTIONS=\{(.*?)\n(?:async function|const )", HTML, re.S)
    assert m, "ACTIONS handler table not found in web/app.html"
    implemented = set(re.findall(r"(?:^|[,{])\s*(\w+):", m.group(1)))
    needed = {e["action"] for e in ui_table().values()} - {"none"}
    assert needed <= implemented, f"actions with no handler: {sorted(needed - implemented)}"
    # inline errors link straight to the page for these
    assert {"signin", "plans", "consent", "age", "forgot", "settings", "home", "mocks"} <= set(
        re.findall(r'(\w+):"#[a-z/]+"', re.search(r"const ACTION_HREF=\{(.*?)\}", HTML, re.S).group(1)))


def test_codes_named_in_the_scripts_exist_in_the_table():
    table = ui_table()
    script = HTML.split('id="error-table">', 1)[1].split("</script>", 1)[1]
    named = set(re.findall(r'new ApiErr\("(\w+)"', script)) | set(re.findall(r"\bERR\.(\w+)", script)) \
        | set(re.findall(r'\bfailure\("(\w+)"', script)) | set(re.findall(r'\bERR\["(\w+)"\]', script))
    named |= {m for m in re.findall(r'STATUS_CODE=\{(.*?)\}', script, re.S) for m in re.findall(r':"(\w+)"', m)}
    named |= set(re.findall(r'statusCode\(.*?\)\s*:\s*"(\w+)"', script))
    assert named, "expected the page to name some codes"
    assert not [c for c in named if c not in table], sorted(c for c in named if c not in table)
