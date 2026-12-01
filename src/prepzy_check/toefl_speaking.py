"""TOEFL iBT Speaking practice content and the reference scoring rules (January 2026 format).

Format (content/exam_specs.json, ETS pages checked 2026-11-09): Listen and Repeat (7 sentences, 8-12
seconds to repeat each) and Take an Interview (4 questions, 45 seconds each).

Everything here is ON-DEVICE practice. Prepzy never receives audio. The browser turns speech into
text (``SpeechRecognition``) and web/app.html scores that text with the same rules as this module;
tests/test_toefl_speaking.py runs both on shared vectors, so the page and this reference cannot
drift apart. The functions below exist for those tests and for any future server-side checking of
*text* a student chooses to submit. They produce practice feedback, never a TOEFL score or band.

* Listen and Repeat: word-level alignment of what the recogniser heard against the sentence
  (longest common subsequence). Accuracy = expected words matched / expected words. Missed and extra
  words are listed. Speech recognition errors count against the student, so this is a rough guide.
* Take an Interview: a checklist only: length (words spoken), on-topic keywords, and fillers.
"""
from __future__ import annotations

import math
import re
from typing import Any

FEEDBACK_LABEL = "Practice feedback, not a TOEFL score."
INTERVIEW_SECONDS = 45
REPEAT_SECONDS = (8, 12)
MIN_WORDS_INTERVIEW = 60          # about 45 seconds at a slow conversational pace
MAX_FILLER_SHARE = 0.05
MIN_KEYWORDS = 2

REPEAT_SETS: list[dict[str, Any]] = [
    {"id": "toefl-repeat-set-a", "title": "Listen and Repeat: set A", "sentences": [
        "The library is open until ten o'clock tonight.",
        "Please bring your student card to the front desk.",
        "The science lecture has been moved to the large auditorium.",
        "Our class will visit the botanical garden on Friday morning.",
        "If you have any questions about the assignment, please send me an email.",
        "The campus shuttle runs every fifteen minutes between the dormitories and the main gate.",
        "Although the registration deadline is next week, I recommend that you choose your courses as soon as possible."]},
    {"id": "toefl-repeat-set-b", "title": "Listen and Repeat: set B", "sentences": [
        "The cafeteria serves lunch from noon until two.",
        "Students must return their laboratory equipment before leaving.",
        "The guest speaker will arrive at the auditorium this afternoon.",
        "Please remember to submit your research proposal by the end of the week.",
        "The museum offers a discount to anyone who shows a valid student identification.",
        "Because of the construction work, visitors should use the north entrance until the end of the month.",
        "Researchers have found that regular sleep improves memory, concentration, and overall academic performance."]},
]

INTERVIEW_SETS: list[dict[str, Any]] = [
    {"id": "toefl-interview-set-a", "title": "Take an Interview: study habits", "questions": [
        {"text": "Tell me about a place where you like to study, and explain why it works well for you.",
         "keywords": ["study", "place", "quiet", "library", "room", "focus", "concentrat", "home", "desk"]},
        {"text": "Describe a time when you worked on a group project. What was your role?",
         "keywords": ["group", "project", "team", "role", "responsib", "partner", "together", "task", "member"]},
        {"text": "Some people prefer to study early in the morning, while others study late at night. Which do you prefer, and why?",
         "keywords": ["morning", "night", "prefer", "energy", "focus", "tired", "because", "schedule", "early"]},
        {"text": "What advice would you give to a new student about managing time at university?",
         "keywords": ["advice", "time", "plan", "schedule", "deadline", "balance", "priorit", "calendar", "organi"]}]},
    {"id": "toefl-interview-set-b", "title": "Take an Interview: technology and learning", "questions": [
        {"text": "What is one technology that has made your daily life easier? Explain how.",
         "keywords": ["technolog", "phone", "computer", "app", "easier", "save", "help", "internet", "daily"]},
        {"text": "Describe a person who has influenced the way you think about learning.",
         "keywords": ["teacher", "parent", "friend", "influence", "learn", "taught", "inspire", "example", "encourag"]},
        {"text": "Do you think students should be required to take classes outside their main subject? Why or why not?",
         "keywords": ["subject", "class", "require", "broad", "main", "skills", "opportunit", "interest", "because"]},
        {"text": "If you could improve one thing about your school or community, what would it be and how would you do it?",
         "keywords": ["improve", "school", "communit", "would", "change", "build", "idea", "help", "plan"]}]},
    {"id": "toefl-interview-set-c", "title": "Take an Interview: places and traditions", "questions": [
        {"text": "Talk about a place you have visited that you would recommend to others.",
         "keywords": ["visit", "place", "recommend", "beautiful", "trip", "city", "see", "food", "people"]},
        {"text": "Describe a tradition in your family or community and explain why it matters.",
         "keywords": ["tradition", "family", "communit", "celebrat", "festival", "together", "matter", "important", "year"]},
        {"text": "Some people learn best by reading, while others learn by doing. How do you learn best?",
         "keywords": ["read", "learn", "doing", "practice", "example", "best", "hands", "notes", "remember"]},
        {"text": "How do you usually deal with a difficult problem when nobody is available to help?",
         "keywords": ["problem", "solve", "difficult", "try", "search", "think", "step", "solution", "calm"]}]},
]

FILLERS = ("um", "uh", "er", "erm", "ah", "hmm")
FILLER_PHRASES = ("you know", "i mean", "kind of", "sort of")

_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty", 6: "sixty", 7: "seventy", 8: "eighty", 9: "ninety"}


def _round(x: float) -> int:
    """Round half up, like JavaScript's Math.round, so the page and this reference agree exactly."""
    return math.floor(x + 0.5)


def _num_words(n: int) -> list[str]:
    if n < 20:
        return [_ONES[n]]
    tens, one = divmod(n, 10)
    return [_TENS[tens]] + ([_ONES[one]] if one else [])


def normalise(text: str) -> list[str]:
    """Lower-case word tokens; digits become words (0-99) because recognisers often write numbers as
    digits; '9:30' becomes 'nine thirty'; punctuation and capitalisation never count."""
    text = text.casefold().replace("’", "'")
    out: list[str] = []
    for tok in re.findall(r"[a-z]+(?:'[a-z]+)?|\d+(?::\d+)?", text):
        if tok[0].isdigit():
            for part in tok.split(":"):
                n = int(part)
                out.extend(_num_words(n) if n < 100 else [part])
        else:
            out.append(tok)
    return out


def align(expected: str, heard: str) -> dict[str, Any]:
    """Word-level diff of ``heard`` against ``expected`` by longest common subsequence."""
    a, b = normalise(expected), normalise(heard)
    n, m = len(a), len(b)
    lcs = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            lcs[i][j] = lcs[i + 1][j + 1] + 1 if a[i] == b[j] else max(lcs[i + 1][j], lcs[i][j + 1])
    exp: list[dict[str, str]] = []
    got: list[dict[str, str]] = []
    i = j = 0
    while i < n and j < m:
        if a[i] == b[j]:
            exp.append({"w": a[i], "state": "ok"})
            got.append({"w": b[j], "state": "ok"})
            i += 1
            j += 1
        elif lcs[i + 1][j] >= lcs[i][j + 1]:
            exp.append({"w": a[i], "state": "missed"})
            i += 1
        else:
            got.append({"w": b[j], "state": "extra"})
            j += 1
    exp += [{"w": w, "state": "missed"} for w in a[i:]]
    got += [{"w": w, "state": "extra"} for w in b[j:]]
    matched = sum(1 for x in exp if x["state"] == "ok")
    return {"accuracy": _round(100 * matched / n) if n else 0, "expected": exp, "heard": got,
            "matched": matched, "missed": sum(1 for x in exp if x["state"] == "missed"),
            "extra": sum(1 for x in got if x["state"] == "extra"), "label": FEEDBACK_LABEL}


def count_fillers(tokens: list[str]) -> int:
    text = " ".join(tokens)
    return sum(1 for t in tokens if t in FILLERS) + sum(text.count(p) for p in FILLER_PHRASES)


def interview_checklist(transcript: str, seconds: float, keywords: list[str]) -> dict[str, Any]:
    """Length, on-topic keywords and fillers. No band, no score."""
    tokens = normalise(transcript)
    words = len(tokens)
    hit = sorted({k for k in keywords if any(t.startswith(k) for t in tokens)})
    fillers = count_fillers(tokens)
    share = fillers / words if words else 0.0
    checks = [
        {"check": "length", "ok": words >= MIN_WORDS_INTERVIEW,
         "detail": f"{words} words in {_round(seconds)} seconds; aim for about {MIN_WORDS_INTERVIEW} or more "
                   f"in {INTERVIEW_SECONDS} seconds."},
        {"check": "on-topic keywords", "ok": len(hit) >= MIN_KEYWORDS,
         "detail": f"Used {len(hit)} of this question's {len(keywords)} topic words"
                   + (f" ({', '.join(hit)})." if hit else ".")
                   + ("" if len(hit) >= MIN_KEYWORDS else " Link your answer more clearly to the question.")},
        {"check": "fillers", "ok": share <= MAX_FILLER_SHARE,
         "detail": f"{fillers} filler{'s' if fillers != 1 else ''} (um, uh, you know...); "
                   f"{_round(100 * share)}% of your words."},
    ]
    return {"words": words, "fillers": fillers, "keywords_hit": hit, "checks": checks, "label": FEEDBACK_LABEL}


def public_speaking() -> dict[str, Any]:
    """What the page needs: prompts and topic words. No audio, no scores."""
    return {"label": FEEDBACK_LABEL, "interview_seconds": INTERVIEW_SECONDS, "repeat_seconds": list(REPEAT_SECONDS),
            "min_interview_words": MIN_WORDS_INTERVIEW, "min_keywords": MIN_KEYWORDS,
            "max_filler_share": MAX_FILLER_SHARE,
            "repeat_sets": REPEAT_SETS, "interview_sets": INTERVIEW_SETS,
            "privacy": "Prepzy never receives, uploads or stores your audio. Your browser may use its own "
                       "speech-to-text service to turn what you say into text; only that text stays in this page."}
