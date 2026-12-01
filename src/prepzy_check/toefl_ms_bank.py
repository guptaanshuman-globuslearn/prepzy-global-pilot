"""Assembles the authored TOEFL multistage bank (Reading, Listening, Build a Sentence set).

``build_toefl_ms()`` is pure and deterministic; ``extend_manifest`` adds the Listening content area
and skills to the generated toefl_english manifest. Called from ``english_bank.build_english_files``
so the committed JSONL stays reproducible (scripts/build_english_banks.py --check).
"""
from __future__ import annotations

import json
from typing import Any

from prepzy_check.toefl_ms import bs_item
from prepzy_check.toefl_ms_listening import build_listening
from prepzy_check.toefl_ms_reading import build_reading

BS_SET = "toefl-ms-a-bs"
# (context shown above the tiles, tiles in the correct order, difficulty)
BS_ROWS = [
    ("Why were you late to the meeting?", ["I missed", "the bus", "because my alarm", "did not ring."], "easy"),
    ("What did the professor say about the exam?", ["She said", "that the test", "would cover", "only the first", "four chapters."], "medium"),
    ("Where can I find the printing room?", ["It is", "on the second floor,", "next to", "the main library."], "easy"),
    ("Did you enjoy the field trip?", ["Yes, I did,", "although the weather", "was colder", "than we expected."], "medium"),
    ("How long have you lived in this city?", ["I have lived", "here since", "I started", "university."], "medium"),
    ("Could you tell me when the library opens?", ["The library", "opens at", "nine o'clock", "on weekdays."], "easy"),
    ("What are you planning to study next year?", ["I am thinking", "about studying", "marine biology", "because I love", "the ocean."], "medium"),
    ("Why did the team change its method?", ["The results", "were inconsistent,", "so the team", "repeated the experiment", "with larger samples."], "hard"),
    ("Do you know who left this notebook?", ["I am not sure,", "but I think", "it belongs to", "the student", "who sat here."], "hard"),
    ("What should I do if the website stops working?", ["You should", "contact the help desk", "and describe", "exactly", "what happened."], "hard"),
]


def build_build_a_sentence() -> list[dict[str, Any]]:
    rows = [bs_item(f"{BS_SET}-{i:02d}", ctx, tiles, set_id=BS_SET, set_pos=i, difficulty=d)
            for i, (ctx, tiles, d) in enumerate(BS_ROWS, 1)]
    for r in rows:                       # a set of ten, every order is code-checked on load
        assert r["key_check"]["expected_text"] == " ".join(
            r["choices"][k] for k in r["answer"]["order"])
    return rows


_KIND = {"lr": "recording", "con": "conversation", "ann": "announcement", "tal": "talk",
         "cw": "paragraph", "dl": "text", "ap": "passage"}
_CTW_TITLE = {"router-cw1": "community garden", "lower-cw1": "museum visit", "lower-cw2": "learning to cook",
              "upper-cw1": "medieval fairs", "upper-cw2": "sleep and memory"}


def _label(item: dict[str, Any]) -> str:
    """A neutral label that names the item without revealing a recording's content."""
    parts = item["id"].split("-")[4:]           # toefl-ms-a-<module>-<kind>-...
    module, kind = item["id"].split("-")[3], parts[0] if parts else ""
    if kind.startswith("cw"):
        return f"Paragraph: {_CTW_TITLE[f'{module}-{kind}']}"
    if kind in {"lr"}:
        return f"{module.title()} recording {int(parts[-1])}"
    stim = item.get("stimulus") or {}
    if stim.get("type") == "passage":
        return f"Passage: {stim['title']}"
    return f"{module.title()} {_KIND.get(kind, kind)} {parts[-2][1:] if len(parts) > 2 else ''}".strip()


def build_toefl_ms() -> list[dict[str, Any]]:
    rows = build_reading() + build_listening() + build_build_a_sentence()
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["question"]] = counts.get(r["question"], 0) + 1
    for r in rows:                       # the bank keeps every stem distinct (content/INGESTION_SPEC.md)
        if counts[r["question"]] > 1:
            r["question"] = f"{r['question']} ({_label(r)})"
    assert len({r["question"] for r in rows}) == len(rows)
    return rows


def extend_manifest(text: str) -> str:
    m = json.loads(text)
    if "Listening" not in m["content_areas"]:
        m["content_areas"].append("Listening")
    m["skills"].update({
        "toefl.listening.choose_a_response": {"name": "Listen and Choose a Response", "content_area": "Listening"},
        "toefl.listening.conversation": {"name": "Listen to a Conversation", "content_area": "Listening"},
        "toefl.listening.announcement": {"name": "Listen to an Announcement", "content_area": "Listening"},
        "toefl.listening.academic_talk": {"name": "Listen to an Academic Talk", "content_area": "Listening"},
    })
    m["version"] = "2026.11-multistage1"
    m["name"] = "TOEFL English — multistage Reading and Listening, Build a Sentence"
    m["source_note"] = (m["source_note"] + " v0.16 adds one original multistage Form A (router + easier + harder "
                        "module) for Reading and Listening and a ten-item Build a Sentence set; "
                        "see docs/41_TOEFL_V016.md.")
    return json.dumps(m, indent=2, ensure_ascii=False) + "\n"
