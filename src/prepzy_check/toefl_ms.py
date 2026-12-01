"""TOEFL iBT (January 2026 format) multistage practice items: builders and validators.

Format facts come from content/exam_specs.json (official ETS pages, checked 2026-11-09, see
docs/35 and docs/41): Reading and Listening are multistage (a router module, then an easier or a
harder second module); Reading holds Complete the Words, Read in Daily Life and Read an Academic
Passage; Listening holds Choose a Response, Conversation, Announcement and Academic Talk, each
recording played once; Writing opens with Build a Sentence.

Authoring rules enforced by code here (never by the author):
* a key is never typed as a letter: the author gives the correct text and the wrong texts, code
  shuffles them from the item id and derives the keyed letter;
* Complete the Words: the author marks whole words with ``[[word]]``; code derives the printed
  prefix and the missing letters, checks the paragraph length (70-100 words), exactly ten gaps,
  that no two gaps touch and that every gap is a real alphabetic word of five or more letters;
* Reading MC items go through ``english_reading.reading_item`` (entailment_v2: key tied to exact
  cited spans, every distractor flaw-labelled, no verbatim copying);
* Listening MC items carry the transcript in ``evidence`` (never in the public stimulus) and the
  same discipline: key tied to a cited transcript span, every distractor flaw-labelled with its
  own note, at least two flaw types, no copying of the transcript by the key;
* Build a Sentence: the author gives the answer sentence as ordered tiles; code assigns ids so the
  correct order is never T1..Tn and rebuilds the sentence from the keyed order.
"""
from __future__ import annotations

import math
import random
import re
from typing import Any, Sequence

from prepzy_check import misconceptions
from prepzy_check.english_reading import (FLAWS, FLAW_MISCONCEPTION, SPAN_REQUIRED, reading_item,
                                          shared_run)

EXAM = "TOEFL"
SKILL_CTW = "toefl.reading.complete_the_words"
SKILL_DAILY = "toefl.reading.read_in_daily_life"
SKILL_ACAD = "toefl.reading.read_academic_passage"
SKILL_BS = "toefl.writing.build_sentence"
SKILL_L_RESPONSE = "toefl.listening.choose_a_response"
SKILL_L_CONVERSATION = "toefl.listening.conversation"
SKILL_L_ANNOUNCEMENT = "toefl.listening.announcement"
SKILL_L_TALK = "toefl.listening.academic_talk"

MODULES = ("router", "lower", "upper")
LISTEN_FOCUS = ("response", "main_idea", "detail", "inference", "purpose", "attitude", "organization")
LISTEN_CONTRACT = "listening_v1"
FORM = "A"

# Verified counts (exam_specs.json): Reading 30 Complete the Words + 5-15 Daily Life + 5-15 Academic
# Passage = about 50; Listening 15-19 Choose a Response, 10 Conversation, 6-10 Announcement,
# 8-16 Academic Talk = about 47. Items per paragraph/passage and per module are this product's plan.
READING_RANGES = {"complete_the_words": (30, 30), "read_in_daily_life": (5, 15), "read_an_academic_passage": (5, 15)}
LISTENING_RANGES = {"listen_and_choose_a_response": (15, 19), "listen_to_a_conversation": (10, 10),
                    "listen_to_an_announcement": (6, 10), "listen_to_an_academic_talk": (8, 16)}


def _words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9'’-]+", text)


# ------------------------------------------------------------------------ Complete the Words
_MARK = re.compile(r"\[\[([A-Za-z]+)\]\]")


def split_word(word: str) -> tuple[str, str]:
    """The printed prefix and the missing letters: the first half (rounded up) is shown."""
    cut = math.ceil(len(word) / 2)
    return word[:cut], word[cut:]


def ctw_item(qid: str, text: str, *, module: str, set_id: str, set_pos: int,
             difficulty: str = "medium") -> dict[str, Any]:
    marked = _MARK.findall(text)
    plain = _MARK.sub(lambda m: m.group(1), text)
    n_words = len(_words(plain))
    if len(marked) != 10:
        raise ValueError(f"{qid}: Complete the Words needs exactly 10 gaps, got {len(marked)}")
    if not 70 <= n_words <= 100:
        raise ValueError(f"{qid}: paragraph must be 70-100 words, got {n_words}")
    if len({w.casefold() for w in marked}) != 10:
        raise ValueError(f"{qid}: a word is damaged twice")
    if any(len(w) < 5 for w in marked):
        raise ValueError(f"{qid}: every damaged word needs five or more letters")
    if re.search(r"\]\]\W{0,3}\[\[", text):
        raise ValueError(f"{qid}: two damaged words touch")
    first_sentence_end = re.search(r"[.!?]", plain).end()
    if _MARK.search(text).start() < first_sentence_end:
        raise ValueError(f"{qid}: the first sentence must stay intact")
    counter = iter(range(1, 11))
    key_check: list[dict[str, str]] = []

    def blank(m: re.Match) -> str:
        i = next(counter)
        prefix, suffix = split_word(m.group(1))
        key_check.append({"prefix": prefix, "suffix": suffix, "word": m.group(1)})
        return f"[{i}] {prefix}" + "_" * len(suffix)

    passage = _MARK.sub(blank, text)
    for c in key_check:
        if c["prefix"] + c["suffix"] != c["word"]:
            raise ValueError(f"{qid}: gap does not reconstruct {c['word']!r}")
    parts = [c["suffix"] for c in key_check]
    step = "Type only the missing letters of each word, in gap order; gap 1 is " \
           f"'{key_check[0]['prefix']}' + '{key_check[0]['suffix']}'."
    traps = [
        {"answer": "|".join(c["word"] for c in key_check).casefold(), "error_type": "slip",
         "why": f"Entering the whole word ('{key_check[0]['word']}') instead of its missing letters "
                f"('{key_check[0]['suffix']}') repeats the prefix '{key_check[0]['prefix']}' already printed in gap 1.",
         "corrected_step": step, "misconception": "eng.toefl.cloze.retyped_prefix"},
        {"answer": "|".join(parts[1:] + parts[:1]).casefold(), "error_type": "slip",
         "why": f"Answers are scored in gap order; shifting every answer one gap left puts '{parts[1]}' in gap 1, "
                f"where '{key_check[0]['word']}' needs '{parts[0]}'.",
         "corrected_step": step, "misconception": "eng.toefl.cloze.gap_order_shift"},
    ]
    return {
        "id": qid, "exam": EXAM, "content_area": "Reading", "skill": SKILL_CTW, "task_type": "complete_the_words",
        "answer_format": "word_completion",
        "question": "Type the missing letters of each damaged word, in numbered order.",
        "answer": {"parts": parts}, "key_check": key_check,
        "stimulus": {"type": "cloze_passage", "passage": passage},
        "solution": [f"{i}. {c['word']} (missing letters: {c['suffix']})" for i, c in enumerate(key_check, 1)],
        "traps": traps, "difficulty": difficulty, "set_id": set_id, "set_pos": set_pos,
        "provenance": {"source": "original_author", "template": "toefl.complete_the_words.authored.v1",
                       "form": FORM, "module": module},
    }


# ------------------------------------------------------------------------ Reading MC
def reading_mc(qid: str, kind: str, title: str, passage: str, question: str, focus: str, key: str,
               spans: Sequence[str], rationale: str, wrongs: Sequence[tuple], *, module: str,
               set_id: str, set_pos: int, difficulty: str) -> dict[str, Any]:
    daily = kind == "daily"
    item = reading_item(
        qid, EXAM, "Reading", SKILL_DAILY if daily else SKILL_ACAD,
        "read_in_daily_life" if daily else "read_an_academic_passage", focus, title, passage, question,
        key, spans, rationale, wrongs, difficulty=difficulty, template="toefl.reading.authored.v1")
    item["set_id"], item["set_pos"] = set_id, set_pos
    item["provenance"] = {"source": "original_author", "template": "toefl.reading.authored.v1",
                          "form": FORM, "module": module}
    return item


# ------------------------------------------------------------------------ Listening MC
Turn = tuple[str, str]       # (speaker, text)


def validate_listening_item(item: dict[str, Any]) -> None:
    """Raise ValueError unless the item meets the listening_v1 contract (see module docstring)."""
    ev = item.get("evidence") or {}
    if ev.get("contract") != LISTEN_CONTRACT or ev.get("focus") not in LISTEN_FOCUS:
        raise ValueError("listening evidence needs contract listening_v1 and a known focus")
    turns = ev.get("transcript") or []
    if not turns or not all(isinstance(t, dict) and t.get("speaker") and str(t.get("text", "")).strip() for t in turns):
        raise ValueError("listening item needs a transcript of speaker turns")
    script = " ".join(t["text"] for t in turns)
    choices = {k: v for k, v in item["choices"].items()}
    if len(choices) != 4:
        raise ValueError("TOEFL listening items need exactly four options")
    key = item["answer"]["choice"]
    keys = ev.get("keys") or {}
    if set(keys) != {key}:
        raise ValueError("evidence.keys must cover exactly the keyed option")
    info = keys[key]
    if not info.get("spans") or not all(any(s in t["text"] for t in turns) for s in info["spans"]):
        raise ValueError("key must cite exact transcript spans")
    if len(str(info.get("rationale", "")).split()) < 8:
        raise ValueError("key needs a written rationale of at least 8 words")
    if shared_run(choices[key], script, 6):
        raise ValueError("the key repeats 6+ consecutive words of the recording")
    flaws = ev.get("flaws") or {}
    if set(flaws) != set(choices) - {key}:
        raise ValueError("every distractor needs a flaw label")
    notes = set()
    for letter, f in flaws.items():
        if f.get("type") not in FLAWS:
            raise ValueError(f"distractor {letter}: unknown flaw type")
        note = str(f.get("note", "")).strip()
        if len(note.split()) < 6 or note.casefold() in notes:
            raise ValueError(f"distractor {letter} needs its own flaw note")
        notes.add(note.casefold())
        if f["type"] in SPAN_REQUIRED and not (isinstance(f.get("span"), str) and f["span"] in script):
            raise ValueError(f"distractor {letter} ({f['type']}) must cite the transcript span that exposes the flaw")
        if f.get("span") is not None and f["span"] not in script:
            raise ValueError(f"distractor {letter} cites a span not in the transcript")
    if len({f["type"] for f in flaws.values()}) < 2:
        raise ValueError("distractors must show at least two different flaw types")
    traps = {t["answer"]: t for t in item["traps"]}
    for letter, f in flaws.items():
        t = traps.get(letter)
        if not t or t["why"] != f["note"]:
            raise ValueError(f"distractor {letter} must have a trap whose explanation is its flaw note")
        if t["misconception"] != FLAW_MISCONCEPTION[f["type"]]:
            raise ValueError(f"distractor {letter}: misconception must match flaw {f['type']!r}")
    stim = item.get("stimulus") or {}
    if stim.get("type") != "listening_audio" or "transcript" in stim or "script" in stim:
        raise ValueError("the public stimulus must be listening_audio and must not carry the transcript")
    if (item.get("provenance") or {}).get("source") != "original_author":
        raise ValueError("listening item must have original provenance")


def listen_item(qid: str, kind: str, audio_id: str, speakers: dict[str, str], turns: Sequence[Turn],
                question: str, focus: str, key: str, spans: Sequence[str], rationale: str,
                wrongs: Sequence[tuple], *, module: str, set_id: str | None, set_pos: int,
                difficulty: str, title: str = "") -> dict[str, Any]:
    """Wrong tuples: (text, flaw, span | None, note). ``speakers`` maps a name to 'f' or 'm'."""
    skill, task = {"response": (SKILL_L_RESPONSE, "listen_and_choose_a_response"),
                   "conversation": (SKILL_L_CONVERSATION, "listen_to_a_conversation"),
                   "announcement": (SKILL_L_ANNOUNCEMENT, "listen_to_an_announcement"),
                   "talk": (SKILL_L_TALK, "listen_to_an_academic_talk")}[kind]
    if len(wrongs) != 3:
        raise ValueError(f"{qid}: needs three distractors")
    if {s for s, _ in turns} - set(speakers):
        raise ValueError(f"{qid}: a turn has no declared speaker")
    texts = [key, *[w[0] for w in wrongs]]
    if len({t.casefold() for t in texts}) != 4:
        raise ValueError(f"{qid}: duplicate option text")
    order = list(texts)
    random.Random(qid).shuffle(order)
    choices = {"ABCD"[i]: t for i, t in enumerate(order)}
    letter = {t: k for k, t in choices.items()}
    traps = []
    for text, flaw, _span, note in wrongs:
        misc = FLAW_MISCONCEPTION[flaw]
        traps.append({"answer": letter[text], "error_type": misconceptions.get(misc).error_type, "why": note,
                      "corrected_step": f"{rationale} Evidence: “{spans[0]}”", "misconception": misc})
    item: dict[str, Any] = {
        "id": qid, "exam": EXAM, "content_area": "Listening", "skill": skill, "task_type": task,
        "answer_format": "multiple_choice_one", "question": question, "choices": choices,
        "answer": {"choice": letter[key]},
        "solution": [rationale, f"The recording says: {spans[0]}"],
        "stimulus": {"type": "listening_audio", "audio_id": audio_id, "title": title or task.replace("_", " ").title(),
                     "kind": kind, "speakers": speakers, "audio_url": None, "play_once": True},
        "evidence": {"contract": LISTEN_CONTRACT, "focus": focus,
                     "transcript": [{"speaker": s, "text": t} for s, t in turns],
                     "keys": {letter[key]: {"spans": list(spans), "rationale": rationale}},
                     "flaws": {letter[w[0]]: {"type": w[1], "span": w[2], "note": w[3]} for w in wrongs}},
        "traps": traps, "difficulty": difficulty,
        "key_check": {"type": "template_answer", "correct_text": key, "template": "toefl.listening.authored.v1"},
        "provenance": {"source": "original_author", "template": "toefl.listening.authored.v1",
                       "form": FORM, "module": module},
    }
    if set_id:
        item["set_id"], item["set_pos"] = set_id, set_pos
    validate_listening_item(item)
    return item


# ------------------------------------------------------------------------ Build a Sentence
def bs_item(qid: str, context: str, tiles: Sequence[str], *, set_id: str, set_pos: int,
            difficulty: str) -> dict[str, Any]:
    """``tiles`` in the correct order. Code assigns ids so that the key is never T1..Tn."""
    if not 4 <= len(tiles) <= 8 or len({t.casefold() for t in tiles}) != len(tiles):
        raise ValueError(f"{qid}: 4-8 distinct tiles")
    rng = random.Random(qid)
    shuffled = list(tiles)
    while shuffled == list(tiles):
        rng.shuffle(shuffled)
    choices = {f"T{i + 1}": t for i, t in enumerate(shuffled)}
    id_of = {t: k for k, t in choices.items()}
    order = [id_of[t] for t in tiles]
    sentence = " ".join(tiles)
    t = list(tiles)
    swap = list(order)
    swap[1], swap[2] = swap[2], swap[1]
    rot = order[1:] + order[:1]
    step = f"Build the sentence in this order: {sentence}"
    traps = [
        {"answer": ",".join(swap), "error_type": "concept", "misconception": "eng.toefl.order.verb_before_subject",
         "why": f"Swapping '{t[1]}' and '{t[2]}' breaks the phrase order: '{t[0]} {t[2]} {t[1]}' is not a grammatical way to continue the sentence.",
         "corrected_step": step},
        {"answer": ",".join(rot), "error_type": "concept", "misconception": "eng.toefl.order.clause_misplaced",
         "why": f"Moving the opening group '{t[0]}' to the end leaves '{t[1]}' to start the reply and strands '{t[0]}' after '{t[-1]}'.",
         "corrected_step": step},
    ]
    return {
        "id": qid, "exam": EXAM, "content_area": "Writing", "skill": SKILL_BS, "task_type": "build_sentence",
        "answer_format": "word_order",
        "question": "Move the word groups into the correct order to complete the reply.",
        "choices": choices, "answer": {"order": order}, "key_check": {"expected_text": sentence},
        "stimulus": {"type": "word_tiles", "context": context, "instruction": "Use every tile exactly once."},
        "solution": [sentence], "traps": traps, "difficulty": difficulty, "set_id": set_id, "set_pos": set_pos,
        "provenance": {"source": "original_author", "template": "toefl.build_sentence.authored.v1", "form": FORM},
    }


# ------------------------------------------------------------------------ playback payload
def audio_payload(q: Any) -> dict[str, Any]:
    """What a client needs to voice one recording: the speaker turns with a voice hint ('f' or 'm'),
    or ``audio_url`` once vendor audio exists. Only called for a recording being played."""
    stim = q.stimulus or {}
    turns = (q.evidence or {}).get("transcript") or []
    return {"audio_id": stim.get("audio_id"), "audio_url": stim.get("audio_url"), "play_once": True,
            "turns": [{"speaker": t["speaker"], "text": t["text"],
                       "voice": (stim.get("speakers") or {}).get(t["speaker"], "f")} for t in turns]}
