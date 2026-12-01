"""Writing workspace: timed essay practice for every exam that has a writing task (v0.15).

GRE Analyze an Issue, ACT Writing, LSAT Argumentative Writing, IELTS Writing Task 1 and Task 2,
and TOEFL Write an Email and Academic Discussion. The prompts are original and follow the
published task formats in content/exam_specs.json (time, minimum length, what the task asks).

What it does: a timed editor, drafts saved on the server, and a deterministic checklist the
student can trust (word count against the task's minimum or guide, paragraphing, whether the
response engages the prompt's key terms, sentence variety, timing). What it does NOT do: give a
score or band. Essay scores are calibration-locked (docs/37 §5): no band is shown until model
feedback agrees with a human-scored set, so nothing here pretends to be one.
"""
from __future__ import annotations

import re
import secrets
from typing import Any

from prepzy_check.db import Store

# id, exam, task, minutes, min_words (None = guidance only), guide_words, prompt, instructions,
# key terms (the prompt's own words a response should engage), figure (IELTS Task 1)
PROMPTS: list[dict[str, Any]] = [
    {"id": "gre-issue-01", "exam": "GRE", "task": "Analyze an Issue", "minutes": 30, "min_words": None,
     "guide_words": [450, 650],
     "prompt": "Communities benefit more from investing in public libraries than from investing in new sports facilities.",
     "instructions": "Write a response in which you discuss the extent to which you agree or disagree with the statement "
                     "and explain your reasoning. Consider ways in which the statement might or might not hold true.",
     "terms": ["librar", "sport", "communit", "invest"]},
    {"id": "gre-issue-02", "exam": "GRE", "task": "Analyze an Issue", "minutes": 30, "min_words": None,
     "guide_words": [450, 650],
     "prompt": "Students learn more from failing at a difficult task than from succeeding at an easy one.",
     "instructions": "Discuss the extent to which you agree or disagree, addressing the most compelling reasons or "
                     "examples that could be used to challenge your position.",
     "terms": ["fail", "difficult", "succeed", "learn"]},
    {"id": "act-writing-01", "exam": "ACT", "task": "Writing", "minutes": 40, "min_words": None,
     "guide_words": [450, 700],
     "prompt": "Many towns are replacing printed bus timetables with apps. Perspective 1: apps give riders live, accurate "
               "information. Perspective 2: printed timetables keep transit open to people without smartphones. "
               "Perspective 3: a town should keep both until everyone can use the app.",
     "instructions": "Evaluate multiple perspectives on the issue, state and develop your own perspective, and explain "
                     "the relationship between your perspective and those given.",
     "terms": ["timetable", "app", "rider", "smartphone", "perspective"]},
    {"id": "lsat-aw-01", "exam": "LSAT", "task": "Argumentative Writing", "minutes": 35, "min_words": None,
     "guide_words": [350, 600],
     "prompt": "A city council must decide whether to convert a downtown parking garage into affordable housing. Supporters "
               "say housing near jobs reduces commuting; local businesses say losing parking will reduce customers.",
     "instructions": "Write an argument for the course of action you think the council should take. Address the strongest "
                     "considerations on the other side. (On test day 15 minutes of prewriting analysis come first.)",
     "terms": ["garage", "housing", "parking", "business", "council"]},
    {"id": "ielts-task1-01", "exam": "IELTS", "task": "Academic Writing Task 1", "minutes": 20, "min_words": 150,
     "guide_words": [150, 200],
     "prompt": "The chart shows the share of journeys made by bus, bicycle and car in a fictional city in 2010 and 2025.",
     "instructions": "Summarise the information by selecting and reporting the main features, and make comparisons where "
                     "relevant.",
     "terms": ["bus", "bicycle", "car", "2010", "2025"],
     "chart": {"kind": "bar", "title": "Share of journeys (%)", "categories": ["Bus", "Bicycle", "Car"],
               "series": [{"name": "2010", "values": [34, 8, 58]}, {"name": "2025", "values": [41, 19, 40]}],
               "y_label": "Share of journeys (%)", "labels": True}},
    {"id": "ielts-task2-01", "exam": "IELTS", "task": "Writing Task 2", "minutes": 40, "min_words": 250,
     "guide_words": [250, 320],
     "prompt": "Some people believe that university education should be free for every student. Others think students should "
               "pay part of the cost.",
     "instructions": "Discuss both views and give your own opinion. Give reasons for your answer and include relevant "
                     "examples from your own knowledge or experience.",
     "terms": ["universit", "free", "cost", "student", "pay"]},
    {"id": "toefl-email-01", "exam": "TOEFL iBT", "task": "Write an Email", "minutes": 7, "min_words": None,
     "guide_words": [100, 150],
     "prompt": "You borrowed a book from your professor and accidentally spilled coffee on it.",
     "instructions": "Write an email to your professor. In your email, explain what happened, apologise, and suggest how you "
                     "will fix the problem.",
     "terms": ["book", "coffee", "sorry", "replace"]},
    {"id": "toefl-discussion-01", "exam": "TOEFL iBT", "task": "Academic Discussion", "minutes": 10, "min_words": 100,
     "guide_words": [100, 140],
     "prompt": "Professor: Should cities spend more on planting trees or on building new parks? Student A thinks trees along "
               "streets help more people every day. Student B thinks parks give space for exercise and events.",
     "instructions": "Contribute to the discussion with your own opinion and support it. Respond to at least one student.",
     "terms": ["tree", "park", "cit", "student"]},
    {"id": "toefl-email-02", "exam": "TOEFL iBT", "task": "Write an Email", "minutes": 7, "min_words": None,
     "guide_words": [100, 150], "prompt": 'You ordered a used textbook from an online campus marketplace, but the copy that arrived has several pages missing.',
     "instructions": 'Write an email to the seller. In your email, describe the problem, explain why you need the book before an upcoming exam, and ask the seller for a solution.',
     "terms": ['book', 'page', 'exam', 'replac']},
    {"id": "toefl-email-03", "exam": "TOEFL iBT", "task": "Write an Email", "minutes": 7, "min_words": None,
     "guide_words": [100, 150], "prompt": "You volunteer at a community garden, but you must miss next week's shift because of a family event.",
     "instructions": 'Write an email to the volunteer coordinator. In your email, explain why you cannot come, suggest someone who could cover your shift, and offer a way to make up the time.',
     "terms": ['shift', 'family', 'cover', 'time']},
    {"id": "toefl-email-04", "exam": "TOEFL iBT", "task": "Write an Email", "minutes": 7, "min_words": None,
     "guide_words": [100, 150], "prompt": 'Your roommate often plays loud music late at night, and it is affecting your sleep before your exams.',
     "instructions": 'Write an email to your roommate. In your email, describe the problem, explain how it affects you, and propose a compromise.',
     "terms": ['music', 'sleep', 'night', 'quiet']},
    {"id": "toefl-email-05", "exam": "TOEFL iBT", "task": "Write an Email", "minutes": 7, "min_words": None,
     "guide_words": [100, 150], "prompt": 'You attended a guest lecture by a professor you have not met, and you would like to take part in their research.',
     "instructions": 'Write an email to the professor. In your email, introduce yourself, explain what interested you about the lecture, and ask whether there are opportunities for students to help.',
     "terms": ['lecture', 'research', 'interest', 'opportunit']},
    {"id": "toefl-email-06", "exam": "TOEFL iBT", "task": "Write an Email", "minutes": 7, "min_words": None,
     "guide_words": [100, 150], "prompt": 'The campus gym has changed its hours, and it now closes before your evening class ends.',
     "instructions": 'Write an email to the gym manager. In your email, explain the difficulty, request a change, and suggest a practical alternative.',
     "terms": ['gym', 'hours', 'class', 'evening']},
    {"id": "toefl-email-07", "exam": "TOEFL iBT", "task": "Write an Email", "minutes": 7, "min_words": None,
     "guide_words": [100, 150], "prompt": 'Your scholarship letter spells your name incorrectly and lists the wrong field of study.',
     "instructions": 'Write an email to the financial aid office. In your email, point out the errors, ask for a corrected letter, and ask whether your first payment will be delayed.',
     "terms": ['name', 'scholarship', 'correct', 'payment']},
    {"id": "toefl-discussion-02", "exam": "TOEFL iBT", "task": "Academic Discussion", "minutes": 10, "min_words": 100,
     "guide_words": [100, 140], "prompt": 'Professor: Many universities are moving exams from paper to computers. Should every exam be taken on a computer? Student A: Computer exams give faster feedback and are easier to adapt for students who need extra support. Student B: Writing by hand helps me remember material, and screens make it easier to be distracted.',
     "instructions": "Contribute to the discussion with your own opinion and support it. Respond to at least one student.",
     "terms": ['exam', 'comput', 'paper', 'student']},
    {"id": "toefl-discussion-03", "exam": "TOEFL iBT", "task": "Academic Discussion", "minutes": 10, "min_words": 100,
     "guide_words": [100, 140], "prompt": 'Professor: Some cities are considering banning private cars from their downtown areas. Is this a good idea? Student A: Fewer cars would mean cleaner air and safer streets for walkers and cyclists. Student B: Many shops depend on customers who drive, and people with disabilities may find it much harder to get downtown.',
     "instructions": "Contribute to the discussion with your own opinion and support it. Respond to at least one student.",
     "terms": ['car', 'downtown', 'city', 'air']},
    {"id": "toefl-discussion-04", "exam": "TOEFL iBT", "task": "Academic Discussion", "minutes": 10, "min_words": 100,
     "guide_words": [100, 140], "prompt": 'Professor: Is it better for first-year students to live on campus or off campus? Student A: Living on campus builds friendships and saves time getting to class. Student B: Living off campus is usually cheaper and teaches students to manage their own household.',
     "instructions": "Contribute to the discussion with your own opinion and support it. Respond to at least one student.",
     "terms": ['campus', 'live', 'cost', 'student']},
    {"id": "toefl-discussion-05", "exam": "TOEFL iBT", "task": "Academic Discussion", "minutes": 10, "min_words": 100,
     "guide_words": [100, 140], "prompt": 'Professor: Should secondary schools start later in the morning? Student A: Teenagers need more sleep, so a later start would help them pay attention. Student B: A later start would disrupt after-school activities and make family schedules harder to manage.',
     "instructions": "Contribute to the discussion with your own opinion and support it. Respond to at least one student.",
     "terms": ['school', 'sleep', 'morning', 'student']},
    {"id": "toefl-discussion-06", "exam": "TOEFL iBT", "task": "Academic Discussion", "minutes": 10, "min_words": 100,
     "guide_words": [100, 140], "prompt": 'Professor: Should museums offer free admission to everyone? Student A: Free admission lets more people learn from museums, including those who cannot afford a ticket. Student B: Ticket sales pay for the care of fragile objects, and without them the quality of exhibits would fall.',
     "instructions": "Contribute to the discussion with your own opinion and support it. Respond to at least one student.",
     "terms": ['museum', 'free', 'admission', 'fund']},
    {"id": "toefl-discussion-07", "exam": "TOEFL iBT", "task": "Academic Discussion", "minutes": 10, "min_words": 100,
     "guide_words": [100, 140], "prompt": 'Professor: Should every university require a course on personal finance? Student A: Skills like budgeting and saving matter to every graduate, whatever their major. Student B: Students can learn these skills on their own, and a required course would take time away from their main subjects.',
     "instructions": "Contribute to the discussion with your own opinion and support it. Respond to at least one student.",
     "terms": ['financ', 'course', 'budget', 'student']},
]
BY_ID = {p["id"]: p for p in PROMPTS}
SCHEMA = ("CREATE TABLE IF NOT EXISTS essays (id TEXT PRIMARY KEY, student TEXT NOT NULL, prompt_id TEXT NOT NULL, "
          "text TEXT NOT NULL DEFAULT '', seconds REAL NOT NULL DEFAULT 0, submitted INTEGER NOT NULL DEFAULT 0, "
          "created TEXT NOT NULL DEFAULT (datetime('now')), updated TEXT NOT NULL DEFAULT (datetime('now')))")
MAX_CHARS = 12_000


class WritingError(ValueError):
    pass


def public_prompt(p: dict[str, Any]) -> dict[str, Any]:
    out = {k: p[k] for k in ("id", "exam", "task", "minutes", "min_words", "guide_words", "prompt", "instructions")}
    if p.get("chart"):
        from prepzy_check.charts import figure
        out["figure"] = figure(p["chart"])
    return out


def checklist(prompt: dict[str, Any], text: str, seconds: float | None = None) -> dict[str, Any]:
    """Deterministic, explainable checks. Not a score."""
    words = re.findall(r"[A-Za-z0-9'’-]+", text)
    n = len(words)
    paras = [p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if len(s.split()) >= 2]
    lens = [len(s.split()) for s in sentences]
    low = text.lower()
    terms = prompt.get("terms", [])
    hit = [t for t in terms if t.lower() in low]
    lo, hi = prompt["guide_words"]
    checks = []
    if prompt.get("min_words"):
        checks.append({"check": "length", "ok": n >= prompt["min_words"],
                       "detail": f"{n} words; the task asks for at least {prompt['min_words']}."})
    else:
        checks.append({"check": "length", "ok": lo <= n <= hi * 1.3,
                       "detail": f"{n} words; strong responses to this task are usually about {lo}-{hi} words."})
    want_paras = 1 if prompt["minutes"] <= 10 else 4 if prompt["minutes"] >= 30 else 3
    checks.append({"check": "paragraphs", "ok": len(paras) >= want_paras,
                   "detail": f"{len(paras)} paragraph(s); aim for at least {want_paras} so each idea has its own space."})
    checks.append({"check": "engages the prompt", "ok": len(hit) >= max(1, len(terms) - 1),
                   "detail": f"Mentions {len(hit)} of the prompt's {len(terms)} key ideas"
                             + ("" if len(hit) >= max(1, len(terms) - 1) else
                                f"; consider addressing: {', '.join(t for t in terms if t not in hit)}") + "."})
    if len(lens) >= 4:
        mean = sum(lens) / len(lens)
        spread = (sum((x - mean) ** 2 for x in lens) / len(lens)) ** 0.5
        checks.append({"check": "sentence variety", "ok": spread >= 4,
                       "detail": f"Sentences average {mean:.0f} words (spread {spread:.0f}); mixing short and long "
                                 "sentences reads more clearly."})
    if seconds is not None:
        checks.append({"check": "timing", "ok": seconds <= prompt["minutes"] * 60,
                       "detail": f"Written in {seconds / 60:.0f} of {prompt['minutes']} minutes."})
    return {"words": n, "paragraphs": len(paras), "checks": checks,
            "note": "These checks are counted by code and explain themselves. They are not a score: essay bands stay "
                    "off until our feedback is shown to agree with human examiners."}


class Writing:
    def __init__(self, store: Store) -> None:
        self.db = store
        with self.db.tx() as c:
            c.execute(SCHEMA)

    def start(self, student: str, prompt_id: str) -> dict[str, Any]:
        if prompt_id not in BY_ID:
            raise WritingError("unknown prompt")
        eid = "es_" + secrets.token_hex(8)
        with self.db.tx() as c:
            c.execute("INSERT INTO essays(id, student, prompt_id) VALUES (?,?,?)", (eid, student, prompt_id))
        return self.get(student, eid)

    def save(self, student: str, eid: str, text: str, seconds: float, submit: bool = False) -> dict[str, Any]:
        if len(text) > MAX_CHARS:
            raise WritingError(f"essays are limited to {MAX_CHARS:,} characters")
        row = self.db.one("SELECT submitted FROM essays WHERE id=? AND student=?", (eid, student))
        if row is None:
            raise KeyError(eid)
        if row["submitted"]:
            raise WritingError("this essay is already submitted")
        with self.db.tx() as c:
            c.execute("UPDATE essays SET text=?, seconds=?, submitted=?, updated=datetime('now') WHERE id=? AND student=?",
                      (text, max(0.0, float(seconds)), int(submit), eid, student))
        return self.get(student, eid)

    def get(self, student: str, eid: str) -> dict[str, Any]:
        row = self.db.one("SELECT * FROM essays WHERE id=? AND student=?", (eid, student))
        if row is None:
            raise KeyError(eid)
        p = BY_ID[row["prompt_id"]]
        out = {"id": row["id"], "prompt": public_prompt(p), "text": row["text"], "seconds": row["seconds"],
               "submitted": bool(row["submitted"]), "updated": row["updated"]}
        if row["text"]:
            out["checklist"] = checklist(p, row["text"], row["seconds"] if row["submitted"] else None)
        return out

    def history(self, student: str) -> list[dict[str, Any]]:
        return [{"id": r["id"], "prompt_id": r["prompt_id"], "exam": BY_ID[r["prompt_id"]]["exam"],
                 "task": BY_ID[r["prompt_id"]]["task"], "submitted": bool(r["submitted"]), "updated": r["updated"],
                 "words": len(re.findall(r"[A-Za-z0-9'’-]+", r["text"]))}
                for r in self.db.all("SELECT id, prompt_id, submitted, updated, text FROM essays WHERE student=? "
                                     "ORDER BY updated DESC LIMIT 50", (student,))]
