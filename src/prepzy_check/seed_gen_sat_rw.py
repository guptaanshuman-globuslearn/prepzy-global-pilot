"""SAT Reading and Writing: seed-spec driven generation of NEW items (owner decision, 17 Nov 2026).

    python -m prepzy_check.seed_gen_sat_rw --plan                      # offline: seeds, topics, planned calls
    python -m prepzy_check.seed_gen_sat_rw --dry-run --seeds-limit 3   # 3 seeds, one attempt each, scratch file
    python -m prepzy_check.seed_gen_sat_rw --target 300 --cap-usd 15   # full run
    python -m prepzy_check.seed_gen_sat_rw --summary                   # rewrite reports/seeds/sat_rw_summary.md

What this is. `reports/seeds/sat_rw_seeds.jsonl` holds abstract SEED SPECS (skill, question type, genre area, the
reasoning demanded, distractor patterns, difficulty) written after reading free public SAT practice pages. No source
passage, stem or choice is stored anywhere in the repository. A drafter model writes an ORIGINAL passage and question
on a fresh topic chosen by code (never the seed's topic); a different model solves it blind and judges it; code gates
decide the rest. Accepted items go to `cartridges/sat_rw/generated/seedgen2026.jsonl`.

Honest label (verbal keys cannot be proven by code): "model-generated, model-confirmed (two models), not
code-verified". Never "human-verified" or "official". Every item carries provenance: seed_id, source_name, source_url,
the drafter and confirmer snapshot ids, and a content-sha.

Hidden from students. Items are written with `review_status: "model_confirmed_unreviewed"`. The cartridge loader serves
only `approved` lines, so the file is not loaded, not counted, and not shown anywhere; sat_rw also stays out of
`catalog.LIVE` (coming soon). Promoting the file later is a deliberate step: set the status to approved after human
review, then rebuild the site (the generated site derives its counts from `load_all`).

Code gates (in order): schema, evidence contract (`english_reading.validate_entailment_item` for reading items), the
real cartridge loader on the item, length bounds, reading-level sanity, near-copy against the seed's shingle hashes
(reject more than 10% overlap), duplicates against the bank and the run. Then the two-model check.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import random
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from prepzy_check import misconceptions
from prepzy_check.cartridge import CartridgeError, _question, load_cartridge
from prepzy_check.english_reading import FLAWS, READING_FOCUS, eval_claim, table_text
from prepzy_check.family_gen import BudgetExceeded, Client, Spend

ROOT = Path(__file__).resolve().parents[2]
CART = ROOT / "cartridges" / "sat_rw"
SEEDS = ROOT / "reports" / "seeds" / "sat_rw_seeds.jsonl"
SUMMARY = ROOT / "reports" / "seeds" / "sat_rw_summary.md"
OUT = CART / "generated" / "seedgen2026.jsonl"
DRY_OUT = ROOT / "reports" / "seeds" / "sat_rw_dry_run_items.jsonl"
LEDGER = ROOT / "reports" / "generation" / "spend_seed_sat_rw.jsonl"
DECISIONS = ROOT / "reports" / "generation" / "seed_sat_rw_decisions.jsonl"
CACHE = ROOT / "reports" / "generation" / "cache_seed_sat_rw"

DRAFTER = "gpt-6-luna"                    # owner's choice (17 Nov 2026), undated: the resolved snapshot id is logged
CONFIRMER = "gpt-5.4-2026-03-05"
DRAFT_VERSION = "seedgen-sat-rw-draft-2026-11-17.2"   # .2: no seed reasoning sent, code-chosen variants, echo gate
CONFIRM_VERSION = "seedgen-sat-rw-confirm-2026-11-17.1"
CAP_USD = Decimal("15")
# Hard-target mode (owner request, 17 Nov 2026): dated drafter, second judge, one-step proxy, own ledger and cap.
DRAFTER_HARD = "gpt-5.5-2026-04-23"
MINI = "gpt-5.4-mini-2026-03-17"
CAP_HARD = Decimal("12")
LEDGER_HARD = ROOT / "reports" / "generation" / "spend_seed_sat_rw_hard.jsonl"
HARD_PREFIX = "sat-rw-sg26h"
LABEL = "model-generated, model-confirmed (two models), not code-verified"
STATUS = "model_confirmed_unreviewed"
OVERLAP_LIMIT = 0.10
STOP_ID_PREFIX = "sat-rw-sg26"

# skill -> (kind, entailment focus, task_type). kind: conv | synth | reading | quant
KINDS = {
    "sat.rw.subject_verb_agreement": ("conv", None, "subject_verb_agreement"),
    "sat.rw.sentence_boundaries": ("conv", None, "sentence_boundaries"),
    "sat.rw.verb_tense": ("conv", None, "verb_tense"),
    "sat.rw.pronoun_agreement": ("conv", None, "pronoun_agreement"),
    "sat.rw.modifier_placement": ("conv", None, "modifier_placement"),
    "sat.rw.punctuation": ("conv", None, "punctuation"),
    "sat.rw.transitions": ("conv", None, "transitions"),
    "sat.rw.rhetorical_synthesis": ("synth", None, "rhetorical_synthesis"),
    "sat.rw.central_ideas": ("reading", "central_idea", "central_ideas"),
    "sat.rw.inferences": ("reading", "inference", "inference"),
    "sat.rw.command_evidence_text": ("reading", "evidence_textual", "command_of_evidence_text"),
    "sat.rw.command_evidence_quant": ("quant", "evidence_quantitative", "command_of_quantitative_evidence"),
    "sat.rw.words_context": ("reading", "words_in_context", "words_in_context"),
    "sat.rw.text_structure": ("reading", "purpose_structure", "text_structure_purpose"),
    "sat.rw.cross_text": ("reading", "cross_text", "cross_text_connection"),
}
assert all(f in READING_FOCUS for _, f, _ in KINDS.values() if f)

# fresh topics: chosen by code, never the seed's own topic area
TOPICS = [
    "how tide pools stay stable", "a city that reintroduced trams", "a violinist restoring an old instrument",
    "bees and urban rooftop gardens", "the history of public libraries in a small country", "a study of sleep and memory in students",
    "salt marshes and flood protection", "a potter reviving a glaze technique", "a mountain village adopting solar power",
    "how medieval monasteries kept records", "a lighthouse keeper's diary", "microplastics in river sediment",
    "a translator working on an old epic", "why some bridges hum in wind", "a school garden that changed lunch menus",
    "bird migration timing and warming springs", "a cartographer redrawing a delta", "early radio drama in rural areas",
    "freshwater mussels as water filters", "a chess prodigy's training habits", "street food markets and local economies",
    "a glassblowing apprenticeship", "how coral nurseries are built", "a dialect that is regaining speakers",
    "volcanic soil and vineyards", "a sculptor working in ice", "a survey of commuters who switched to bicycles",
    "the invention of the printing house in a trading port", "a botanist cataloguing alpine flowers", "light pollution and sea turtles",
    "a weaver's cooperative abroad", "railway timetables and the standardising of local time", "a clinic using drones for supplies",
    "lichens as air-quality indicators", "a documentary filmmaker and a fishing community", "the economics of second-hand clothing",
    "an astronomer's backyard observatory", "how glaciers record past climate", "a poet translating her own work",
    "a bakery's sourdough cultures", "wetland birds and rice farming", "a historian studying ship cargo lists",
    "a robotics club building a sea-glider", "why certain frogs call in chorus", "a museum digitising fragile letters",
    "tea cultivation at high altitude", "a playwright adapting a folk tale", "desert ants and navigation",
    "a municipal program for composting", "the acoustics of old theatres", "a nurse-led study of hand-washing signs",
    "a stonemason repairing a cathedral", "kelp farming and local jobs", "a young mathematician's notebook",
    "a river that changed its course", "the spread of a new crop variety", "a choir that rehearses online",
    "a pilot study on classroom plants and attention", "an architect reusing factory buildings", "paper-making from agricultural waste",
]

SKILL_DESC = {
    "sat.rw.subject_verb_agreement": "Standard English Conventions, Form/Structure/Sense: a blank in 1-3 sentences where the verb must agree with its true subject (intervening phrases, inversion, compound or collective subjects).",
    "sat.rw.sentence_boundaries": "Standard English Conventions, Boundaries: joining or separating clauses (comma splice, run-on, fragment, semicolon, conjunction).",
    "sat.rw.verb_tense": "Standard English Conventions, Form/Structure/Sense: tense, aspect and sequence of verbs set by cues in the text.",
    "sat.rw.pronoun_agreement": "Standard English Conventions, Form/Structure/Sense: pronoun number, case and clear reference (antecedent agreement, its/it's/their).",
    "sat.rw.modifier_placement": "Standard English Conventions, Form/Structure/Sense: dangling or misplaced modifiers; the opening phrase must describe the grammatical subject that follows.",
    "sat.rw.punctuation": "Standard English Conventions, Boundaries: colons, dashes, commas for nonessential elements, apostrophes, semicolons.",
    "sat.rw.transitions": "Expression of Ideas, Transitions: the logical relationship (contrast, cause, example, sequence, addition) between two adjacent ideas; choices are transition words or phrases.",
    "sat.rw.rhetorical_synthesis": "Expression of Ideas, Rhetorical Synthesis: a student's bulleted notes (4-6) and a stated rhetorical goal; the key combines the relevant notes to meet that goal.",
    "sat.rw.central_ideas": "Information and Ideas, Central Ideas and Details: main idea or a specific stated detail of a 40-130 word text.",
    "sat.rw.inferences": "Information and Ideas, Inferences: a short text ending in a blank; the key is what logically completes it.",
    "sat.rw.command_evidence_text": "Information and Ideas, Command of Evidence (textual): a short text with a claim or hypothesis; choices are findings or quotations; the key most directly supports (or undermines, if asked) the claim.",
    "sat.rw.command_evidence_quant": "Information and Ideas, Command of Evidence (quantitative): a short context plus a small data table; the key is a claim the table supports, with at least one distractor that the table contradicts.",
    "sat.rw.words_context": "Craft and Structure, Words in Context: a short text with one blank; choices are single words or short phrases; context clues force one meaning and tone.",
    "sat.rw.text_structure": "Craft and Structure, Text Structure and Purpose: the main purpose, the overall structure, or the function of one sentence within the text.",
    "sat.rw.cross_text": "Craft and Structure, Cross-Text Connections: two short texts labelled Text 1 and Text 2 separated by a blank line; the question asks how one author would respond to, or relate to, the other.",
}

# ---------------------------------------------------------------------- text helpers
_W = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def words(text: str) -> list[str]:
    return _W.findall(text.casefold())


def shingles(text: str, n: int = 5) -> set[str]:
    """sha256 of every n-word shingle of the normalised text (the seed's near-copy fingerprint)."""
    w = words(text)
    return {hashlib.sha256(" ".join(w[i:i + n]).encode()).hexdigest()[:16] for i in range(len(w) - n + 1)}


def _syllables(word: str) -> int:
    word = re.sub(r"[^a-z]", "", word.casefold())
    if not word:
        return 0
    groups = re.findall(r"[aeiouy]+", word)
    n = len(groups) - (1 if word.endswith("e") and not word.endswith("le") and len(groups) > 1 else 0)
    return max(1, n)


def fk_grade(text: str) -> float:
    sents = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    ws = words(text)
    if not sents or not ws:
        return 0.0
    syll = sum(_syllables(w) for w in ws)
    return 0.39 * len(ws) / len(sents) + 11.8 * syll / len(ws) - 15.59


def item_text(item: dict) -> str:
    stim = item.get("stimulus") or {}
    parts = [str(stim.get("passage") or ""), *map(str, stim.get("notes") or []), str(item.get("question", "")),
             *map(str, (item.get("choices") or {}).values())]
    return "\n".join(p for p in parts if p)


def content_sha(item: dict) -> str:
    return hashlib.sha256(json.dumps({k: item[k] for k in ("question", "choices", "answer", "stimulus") if k in item},
                                     sort_keys=True, ensure_ascii=False).encode()).hexdigest()


# ---------------------------------------------------------------------- seeds
def load_seeds(path: Path = SEEDS) -> list[dict]:
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    for r in rows:
        for k in ("seed_id", "source_name", "source_url", "retrieved_on", "skill", "question_type",
                  "passage_genre_topic", "reasoning_demanded", "distractor_patterns", "difficulty", "shingle_hashes"):
            if k not in r:
                raise ValueError(f"{r.get('seed_id')}: seed spec lacks {k}")
        if r["skill"] not in KINDS:
            raise ValueError(f"{r['seed_id']}: unknown skill {r['skill']}")
    return rows


def pick_topic(seed: dict, attempt: int) -> str:
    """A topic code chooses: deterministic per (seed, attempt), and sharing no content word with the seed's own."""
    banned = {w for w in words(seed["passage_genre_topic"]) if len(w) > 3}
    rng = random.Random(f"{seed['seed_id']}/{attempt}")
    pool = [t for t in TOPICS if not (banned & set(words(t)))]
    return rng.choice(pool)


# ---------------------------------------------------------------------- prompts
HARD_COMMON = ("HARD TARGET. This must be an item that a strong student can miss, not a clean textbook case: dense or technical register, "
               "longer inferential distance (the key needs two or more reasoning steps, never a single lookup or paraphrase), and two near-plausible "
               "wrong options that each fail on ONE precise detail of the text (a qualifier, a scope word, a direction, an agent). "
               "No wrong option may be silly or off-topic. Still exactly one defensible key.")
HARD_RUBRIC = {
    "sat.rw.subject_verb_agreement": "Put a long intervening phrase or clause (12+ words, containing a nearer noun of the opposite number) between subject and verb, or use an inverted or less common structure.",
    "sat.rw.sentence_boundaries": "Use a less common convention: a semicolon before a conjunctive adverb, a fragment hiding behind a long modifier, or a long dependent clause making a run-on hard to spot.",
    "sat.rw.verb_tense": "Make tense depend on a distant cue (a date or sequence two sentences away), or require perfect aspect versus simple past in a layered timeline.",
    "sat.rw.pronoun_agreement": "Use an antecedent separated by intervening nouns of different number, or a collective noun, so the nearest noun is a trap.",
    "sat.rw.modifier_placement": "Use a long opening phrase and a subject that is a plausible but wrong agent next to the comma; the right agent comes later.",
    "sat.rw.punctuation": "Use a less common convention (colon versus dash after a long clause, nonessential element containing commas, appositive with its own punctuation).",
    "sat.rw.transitions": "The relationship is implicit across a two-sentence gap and two connectors are each almost right (for example concession versus contrast).",
    "sat.rw.rhetorical_synthesis": "Notes include several attractive facts; the key must combine exactly the two notes the goal needs, in the right relation, and two options each use one wrong note or miss the goal's qualifier.",
    "sat.rw.central_ideas": "Dense 110-130 word text with a qualification or counter-claim; wrong options are too narrow or overgeneralise by one qualifier; the key needs the whole argument.",
    "sat.rw.inferences": "The completion follows only after combining two stated facts; wrong options extend one fact beyond what the text licenses.",
    "sat.rw.command_evidence_text": "The best evidence is not the most obvious: the tempting option matches topic words but tests a different variable; the key addresses the exact mechanism or comparison in the claim.",
    "sat.rw.command_evidence_quant": "Use a table where the tempting claim uses the largest raw numbers but the claim needs a change, ratio or rank across columns; two distractors each misread one cell.",
    "sat.rw.words_context": "A technical or less common word fixed by a subtle contrast; two options are near-synonyms differing in connotation or degree.",
    "sat.rw.text_structure": "Dense text where a middle sentence qualifies or redirects; two options describe a real feature of the text that is not its function.",
    "sat.rw.cross_text": "Both texts are required: Text 2 partly agrees with and partly challenges Text 1; wrong options credit Text 2 with the wrong degree of agreement or attribute Text 1's view to it.",
}

# Code-chosen sub-patterns: they spread the items of one skill over the skill's range, and they replace the seed's own
# "reasoning demanded", which names source specifics and must never reach the drafter.
VARIANTS = {
    "sat.rw.subject_verb_agreement": ["subject separated from its verb by a prepositional phrase", "inverted order (there is/are, or a fronted phrase)", "compound subject joined by and or or", "collective noun subject", "relative clause whose verb must agree with its antecedent", "indefinite pronoun subject (none, either, neither, everyone)", "subject followed by an appositive or parenthetical"],
    "sat.rw.sentence_boundaries": ["comma splice versus semicolon", "run-on fixed by a coordinating conjunction", "fragment versus complete sentence", "semicolon before a conjunctive adverb", "dependent clause versus independent clause"],
    "sat.rw.verb_tense": ["past perfect for an earlier past event", "present perfect with a since/for cue", "future or conditional sequence", "consistent present tense when describing a work or a general fact", "tense set by a date or time adverbial"],
    "sat.rw.pronoun_agreement": ["pronoun agreeing in number with a collective or singular antecedent", "who versus whom, or subject versus object case", "its versus it's versus their versus they're", "unclear reference with two possible antecedents", "reflexive versus personal pronoun"],
    "sat.rw.modifier_placement": ["dangling opening participial phrase", "misplaced modifier that should sit beside the noun it describes", "opening infinitive phrase needing the right agent", "opening appositive or adjective phrase"],
    "sat.rw.punctuation": ["colon after a complete clause introducing a list or explanation", "commas around a nonessential phrase", "possessive apostrophe with plural noun", "dash or parenthetical pair that must match", "no punctuation needed between a verb and its object"],
    "sat.rw.transitions": ["contrast", "cause and result", "addition", "sequence in time", "concession", "restating or clarifying", "example"],
    "sat.rw.rhetorical_synthesis": ["goal: emphasise a difference between two things", "goal: introduce a topic to readers unfamiliar with it", "goal: explain a method", "goal: highlight a date or a time span", "goal: compare two cases using both sets of notes", "goal: present a result and its significance", "goal: name a category and an example"],
    "sat.rw.central_ideas": ["main idea of a text that states a view then qualifies it", "main idea of a text reporting a finding", "a specific detail the text gives as the reason for something", "main idea of a text describing a person's approach"],
    "sat.rw.inferences": ["logical completion from a cause stated earlier", "completion that follows from a comparison", "completion that follows from a study's limitation", "completion that states what a result implies for practice"],
    "sat.rw.command_evidence_text": ["a finding that would support a stated hypothesis", "a finding that would weaken a stated claim", "a quotation that best illustrates a claim about a character or work", "a finding that rules out an alternative explanation"],
    "sat.rw.command_evidence_quant": ["compare two rows across all columns", "pick the claim that uses the largest change", "claim about a trend that rises or falls", "claim that correctly reads one cell and compares it with another"],
    "sat.rw.words_context": ["a precise adjective for a described attitude", "a verb showing how strongly a claim is held", "a noun naming a role from the details given", "a word whose contrast with an earlier clause fixes its meaning", "an academic term fixed by an example in the text"],
    "sat.rw.text_structure": ["function of one underlined-style sentence (quote the sentence in the question)", "main purpose of the whole text", "overall structure: claim, then complication, then resolution", "how a middle sentence qualifies the first"],
    "sat.rw.cross_text": ["Text 2's likely response to Text 1's claim", "points on which the two texts agree and differ", "how Text 2 extends the idea in Text 1", "Text 2 offering a counterexample to Text 1"],
}
ECHO_IGNORE = frozenset("which choice completes text most logical precise word phrase question item reading writing standard english conventions notes goal "
                        "student writer based texts author response claim finding table data information about from that this with their".split())


def pick_variant(seed: dict, attempt: int) -> str:
    return random.Random(f"v/{seed['seed_id']}/{attempt}").choice(VARIANTS[seed["skill"]])


def echo_gate(item: dict, seed: dict) -> None:
    """The item must not echo the seed's own content: two or more distinctive words of its genre or reasoning is a reject."""
    src = {w for w in words(" ".join([seed["passage_genre_topic"], seed["reasoning_demanded"]])) if len(w) >= 6} - ECHO_IGNORE
    src -= set(words(SKILL_DESC[seed["skill"]]))
    hit = sorted(src & set(words(item_text(item))))
    if len(hit) >= 2:
        raise Reject("seed_echo", "item reuses seed-specific words: " + ", ".join(hit[:4]))

CLAIM_DSL = ('claim dicts over table cells, cell = [row_name, column_name]: {"kind":"gt","a":cell,"b":cell} | {"kind":"lt",...} | '
             '{"kind":"pct_change","a":cell,"b":cell,"value":number,"tol":number} | {"kind":"ratio","a":cell,"b":cell,"value":number,"tol":number} | '
             '{"kind":"max_in_col","col":column,"row":row} | {"kind":"min_in_col",...} | {"kind":"rises","row":row} | {"kind":"falls","row":row} | '
             '{"kind":"gt_every","a":row,"b":row} | {"kind":"and","all":[claims]}')

DRAFT_SYSTEM = """You write ORIGINAL practice questions in the style of the digital SAT Reading and Writing section.
Hard rules:
- Write a brand-new passage and question on the topic you are given. Do not reproduce, adapt or paraphrase any existing test item; you are given only an abstract description of a skill, never a source text.
- All facts are plausible but may be invented; never quote real people or real publications.
- Exactly four answer options: one key and three wrong options. Wrong options must be wrong for a specific, stateable reason and must follow the listed distractor patterns where they fit.
- The key must be defensible from the text alone; a careful reader must find exactly one best answer.
- No option may copy five or more consecutive words from the passage.
- Return one JSON object only, with the fields requested. No markdown."""

SCHEMAS = {
    "conv": '{"text": "1-3 sentences containing exactly one blank written ___ (for transitions: the blank sits where the transition word goes; for modifier items the blank is the part after the opening phrase)", '
            '"stem": "the question stem, e.g. Which choice completes the text so that it conforms to the conventions of Standard English?", '
            '"key": "text that fills the blank correctly", "wrongs": [{"text": "...", "misconception": "<one id from the allowed list>", "why": "specific reason this option is wrong, at least 8 words"}, x3], '
            '"rationale": "why the key is right, at least 12 words"}',
    "synth": '{"goal": "the writer\'s rhetorical goal, ending with: Which choice most effectively uses relevant information from the notes to accomplish this goal?", "notes": ["4 to 6 short factual notes"], '
             '"key": "one sentence that accomplishes the goal using the right notes", "wrongs": [{"text": "...", "misconception": "<one id from the allowed list>", "why": "reason, at least 8 words"}, x3], '
             '"rationale": "why the key meets the goal, at least 12 words"}',
    "reading": '{"title": "3-5 words", "passage": "the passage (words limit below; for cross-text: Text 1, a blank line, Text 2, each starting with the label on its own line)", '
               '"question": "the stem (no passage inside it)", "key": "the correct option", "key_spans": ["1-2 sentences copied CHARACTER FOR CHARACTER from the passage (same punctuation, same blank marker) that make the key right; for words-in-context, the sentence containing the blank"], '
               '"rationale": "why the key is right, at least 12 words", "wrongs": [{"text": "...", "flaw": "one of: too_broad, too_narrow, contradicted, unsupported, wrong_scope", '
               '"span": "an exact passage sentence that exposes the flaw (REQUIRED for contradicted, too_narrow, wrong_scope; else null)", "note": "why this option is wrong, at least 8 words, unique"}, x3]}  '
               'Use at least two different flaw types. The key must restate the idea in new words (not copy a span).',
    "quant": '{"title": "3-5 words", "intro": "1-2 sentences of context naming the table", "table": {"title": "Table 1. ...", "row_header": "...", "columns": ["2-4 column names"], '
             '"rows": {"row name": [numbers, one per column], "...": [...]}} (3-4 rows), "question": "e.g. Which choice most effectively uses data from the table to support the claim that ...?", '
             '"key": "the option, a sentence quoting data", "key_claim": <claim true of the table>, "key_spans": ["exact text from intro or table title line"], "rationale": "at least 12 words", '
             '"wrongs": [{"text": "...", "flaw": "contradicted|unsupported|wrong_scope|too_broad", "span": "an exact line copied from the intro or the table (rows read like Annex | 40 | 52); REQUIRED for contradicted/wrong_scope; else null", "note": "at least 8 words, unique", "claim": <claim FALSE of the table, or null if not computable>}, x3]}  '
             'At least one wrong option must carry a computable false claim. Claim format: ' + CLAIM_DSL,
}
LIMITS = {"reading": "passage 40-130 words (cross-text: 40-150 words in total)", "quant": "intro 15-60 words",
          "conv": "text 12-70 words", "synth": "4-6 notes of 6-18 words each"}


def draft_user(seed: dict, topic: str, variant: str, hard: bool = False) -> tuple[str, str]:
    kind, _focus, _tt = KINDS[seed["skill"]]
    allowed = ""
    if kind in {"conv", "synth"}:
        ids = [m.id for m in misconceptions.for_skill(seed["skill"])]
        allowed = f"\nAllowed misconception ids for the wrong options: {', '.join(ids)}."
    if seed["skill"] == "sat.rw.cross_text":
        allowed += "\nkey_spans MUST hold exactly two strings: one sentence copied verbatim from Text 1 and one from Text 2. Wrong options need at least two different flaw types. The key must reuse some distinctive words from those sentences."
    user = (f"Skill: {SKILL_DESC[seed['skill']]}\nQuestion type to imitate (abstract): {seed['question_type']}\n"
            f"Specific pattern this item must test: {variant}\n"
            f"Distractor patterns to use where they fit: {'; '.join(seed['distractor_patterns'])}\n"
            f"Target difficulty: {seed['difficulty']}\nNEW topic (use this, not any other): {topic}\n"
            f"Names: invent varied, uncommon names or use none; never use Mara, Lina, Lena, Venn or Voss.\nLength: {LIMITS[kind]}.{allowed}\n\nReturn JSON with exactly this shape:\n{SCHEMAS[kind]}")
    if hard:
        user += f"\n\n{HARD_COMMON}\nSkill-specific hard design: {HARD_RUBRIC[seed['skill']]}"
    return DRAFT_SYSTEM, user


SOLVE_SYSTEM = ("You are an expert SAT Reading and Writing tutor. Solve the question using only the text. "
                'Return JSON: {"answer": "A|B|C|D", "ambiguity": "none|two_defensible|none_defensible", "confidence": 0-1, '
                '"reasoning": "at most 50 words"}. Answer with the single best option.')
JUDGE_SYSTEM = ("You review a draft SAT Reading and Writing item against the digital SAT standard. Be strict. Return JSON: "
                '{"single_defensible_answer": true|false, "level": "below|at|above" (versus the stated difficulty on the real digital SAT), '
                '"distractors_wrong_for_stated_reason": true|false, "wrong_options_with_problems": ["letters"], "issues": "at most 40 words"}.')


def render_for_model(item: dict) -> str:
    stim = item.get("stimulus") or {}
    parts = []
    if stim.get("passage"):
        parts.append(str(stim["passage"]))
    if stim.get("notes"):
        parts.append("Notes:\n" + "\n".join("- " + str(n) for n in stim["notes"]))
    parts.append(str(item["question"]))
    parts.append("\n".join(f"{k}. {v}" for k, v in sorted(item["choices"].items())))
    return "\n\n".join(parts)


def judge_user(item: dict) -> str:
    notes = {t["answer"]: t["why"] for t in item["traps"]}
    return (f"Stated difficulty: {item['difficulty']}\n\n{render_for_model(item)}\n\nKeyed answer: {item['answer']['choice']}\n"
            f"Key rationale: {item['solution'][0]}\nStated reasons the other options are wrong: {json.dumps(notes)}")


# ---------------------------------------------------------------------- building and gating
class Reject(Exception):
    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}")
        self.reason, self.detail = reason, detail


def _s(x: Any, lo: int = 1, hi: int = 600) -> str:
    if not isinstance(x, str) or not (lo <= len(x.strip()) <= hi):
        raise Reject("schema", "text field missing or out of range")
    return x.strip()


def _wrongs(d: dict) -> list[dict]:
    w = d.get("wrongs")
    if not isinstance(w, list) or len(w) != 3 or not all(isinstance(x, dict) for x in w):
        raise Reject("choice_count", "need exactly three wrong options")
    return w


def build_item(seed: dict, draft: dict, qid: str, meta: dict) -> dict:
    """Turn a drafter reply into an item dict (raises Reject). The code, not the model, shuffles the options."""
    from prepzy_check.english_reading import reading_item
    skill = seed["skill"]
    kind, focus, task_type = KINDS[skill]
    area = seed["content_area"]
    difficulty = seed["difficulty"]
    wr = _wrongs(draft)
    key = _s(draft.get("key"), 1, 300)
    rationale = _s(draft.get("rationale"), 20, 600)
    texts = [key, *[_s(w.get("text"), 1, 300) for w in wr]]
    if len({" ".join(t.casefold().split()) for t in texts}) != 4:
        raise Reject("one_key", "duplicate option text")
    template = f"sat.rw.seedgen2026.{task_type}"
    try:
        if kind in {"reading", "quant"}:
            title = _s(draft.get("title"), 2, 60)
            spans = draft.get("key_spans")
            if not isinstance(spans, list) or not spans or not all(isinstance(x, str) for x in spans):
                raise Reject("schema", "key_spans")
            claims = None
            table = None
            if kind == "quant":
                table = draft.get("table")
                if not isinstance(table, dict) or not isinstance(table.get("rows"), dict) or not isinstance(table.get("columns"), list):
                    raise Reject("schema", "table")
                for name, vals in table["rows"].items():
                    if not isinstance(vals, list) or len(vals) != len(table["columns"]) or not all(isinstance(v, (int, float)) for v in vals):
                        raise Reject("schema", "table row shape")
                table.setdefault("row_header", "")
                passage = _s(draft.get("intro"), 20, 500) + "\n\n" + table_text(table)
                claims = {key: draft.get("key_claim")}
                for w in wr:
                    if w.get("claim"):
                        claims[w["text"].strip()] = w["claim"]
                try:
                    if not eval_claim(table, claims[key]):
                        raise Reject("key_claim_false", "the key claim is not true of the table")
                except (KeyError, ValueError, TypeError, IndexError) as exc:
                    raise Reject("claim_dsl", f"{type(exc).__name__}") from exc
            else:
                passage = _s(draft.get("passage"), 80, 1500)
            wrongs = []
            for w in wr:
                flaw = w.get("flaw")
                if flaw not in FLAWS:
                    raise Reject("schema", "flaw label")
                wrongs.append((w["text"].strip(), flaw, w.get("span") if isinstance(w.get("span"), str) else None,
                               _s(w.get("note"), 20, 400)))
            try:
                item = reading_item(qid, "SAT", area, skill, task_type, focus, title, passage,
                                    _s(draft.get("question"), 10, 400), key, spans, rationale, wrongs,
                                    difficulty=difficulty, table=table, claims=claims, template=template)
            except ValueError as exc:
                raise Reject("evidence_contract", str(exc)[:200]) from exc
        else:
            item = _build_plain(seed, draft, qid, key, wr, rationale, template, kind, task_type, area, difficulty)
    except KeyError as exc:
        raise Reject("schema", f"missing {exc}") from exc
    item["review_status"] = STATUS
    item["provenance"] = {
        "source": "original_author", "template": template, "label": LABEL, "pipeline": "seed_gen_sat_rw",
        "seed_id": seed["seed_id"], "source_name": seed["source_name"], "source_url": seed["source_url"],
        "retrieved_on": seed["retrieved_on"], "drafter": meta["drafter"], "drafter_snapshot": meta["drafter_snapshot"],
        "confirmer": meta["confirmer"], "confirmer_snapshot": meta.get("confirmer_snapshot"),
        "assigned_topic": meta["topic"], "variant": meta.get("variant"), "draft_version": DRAFT_VERSION, "confirm_version": CONFIRM_VERSION,
        "code_verified": False, "human_verified": False, "official": False}
    return item


def _build_plain(seed, draft, qid, key, wr, rationale, template, kind, task_type, area, difficulty) -> dict:
    skill = seed["skill"]
    allowed = {m.id: m for m in misconceptions.for_skill(skill)}
    traps_in = []
    for w in wr:
        mid = w.get("misconception")
        if mid not in allowed:
            raise Reject("schema", f"misconception id {mid!r} not allowed for {skill}")
        traps_in.append((w["text"].strip(), mid, _s(w.get("why"), 25, 400)))
    order = [key, *[t[0] for t in traps_in]]
    random.Random(qid).shuffle(order)
    choices = {"ABCD"[i]: t for i, t in enumerate(order)}
    letter = {t: k for k, t in choices.items()}
    if kind == "conv":
        text = _s(draft.get("text"), 20, 600)
        if text.count("___") != 1:
            raise Reject("schema", "text needs exactly one blank")
        question = f"{_s(draft.get('stem'), 15, 200)}\n\n{text}"
        stimulus = None
    else:
        goal = _s(draft.get("goal"), 25, 400)
        notes = draft.get("notes")
        if not isinstance(notes, list) or not 4 <= len(notes) <= 6 or not all(isinstance(n, str) and n.strip() for n in notes):
            raise Reject("schema", "notes")
        question, stimulus = goal, {"type": "notes", "notes": [n.strip() for n in notes]}
    item = {
        "id": qid, "exam": "SAT", "content_area": area, "skill": skill, "task_type": task_type,
        "answer_format": "multiple_choice_one", "question": question, "choices": choices,
        "answer": {"choice": letter[key]}, "solution": [rationale, "Check each option against the specific rule or goal named in the question."],
        "traps": [{"answer": letter[t], "error_type": allowed[m].error_type, "why": why, "corrected_step": rationale, "misconception": m}
                  for t, m, why in traps_in],
        "difficulty": difficulty, "key_check": {"type": "template_answer", "correct_text": key, "template": template},
    }
    if stimulus:
        item["stimulus"] = stimulus
    return item


_manifest_cache: dict = {}


def loader_check(item: dict) -> None:
    """The real cartridge loader's schema (and evidence contract) applied to the item as if it were served."""
    if "m" not in _manifest_cache:
        _manifest_cache["m"] = json.loads((CART / "cartridge.json").read_text(encoding="utf-8"))
    try:
        _question({k: v for k, v in item.items() if k != "review_status"}, _manifest_cache["m"], "seedgen")
    except CartridgeError as exc:
        raise Reject("loader_schema", str(exc)[:200]) from exc


def length_gate(item: dict, seed: dict) -> None:
    kind = KINDS[item["skill"]][0]
    stim = item.get("stimulus") or {}
    if kind == "reading" and not 30 <= len(words(str(stim.get("passage", "")))) <= 190:
        raise Reject("length", "passage outside 30-190 words")
    if kind == "conv" and not 8 <= len(words(item["question"])) <= 110:
        raise Reject("length", "conventions text outside bounds")
    if kind == "synth" and not 25 <= sum(len(words(n)) for n in stim.get("notes", [])) <= 140:
        raise Reject("length", "notes outside bounds")
    for k, v in item["choices"].items():
        if not 1 <= len(words(v)) <= 40:
            raise Reject("length", f"option {k} outside 1-40 words")
    if len(words(item["question"])) > 130:
        raise Reject("length", "stem too long")


def level_sanity(item: dict) -> None:
    """Reading-level sanity: prose long enough to grade must sit between school grade 5 and 21 (SAT prose is grade 9-14)."""
    prose = str((item.get("stimulus") or {}).get("passage", "")) if KINDS[item["skill"]][0] == "reading" else ""
    if len(words(prose)) >= 40:
        g = fk_grade(prose)
        if not 5.0 <= g <= 21.0:
            raise Reject("reading_level", f"Flesch-Kincaid grade {g:.1f}")


def near_copy_gate(item: dict, seed: dict) -> dict:
    mine = shingles(item_text(item))
    src = set(seed.get("shingle_hashes") or [])
    if not src:
        return {"checked": False, "overlap": None}
    frac = len(mine & src) / max(1, len(mine))
    if frac > OVERLAP_LIMIT:
        raise Reject("near_copy", f"{frac:.0%} of 5-word shingles match the source")
    return {"checked": True, "overlap": round(frac, 4)}


class Bank:
    """Existing sat_rw items plus everything accepted so far: the duplicate gate."""

    def __init__(self, extra_files: tuple[Path, ...] = ()):
        self.lock = threading.Lock()
        self.sigs: list[tuple[set[str], str]] = []
        self.exact: set[str] = set()
        cart = load_cartridge(CART)
        for q in cart.questions.values():
            self._add_text(" ".join([q.question, str((q.stimulus or {}).get("passage", "")), *q.choices.values()]),
                           " | ".join(sorted(q.choices.values())))
        for f in extra_files:
            if f.exists():
                for line in f.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        it = json.loads(line)
                        self._add_text(item_text(it), " | ".join(sorted(it["choices"].values())))

    def _add_text(self, text: str, choice_key: str) -> None:
        self.sigs.append((shingles(text, 4), choice_key))
        self.exact.add(" ".join(words(text)))

    def check_and_add(self, item: dict, *, add: bool = True) -> None:
        text = item_text(item)
        ck = " | ".join(sorted(item["choices"].values()))
        mine = shingles(text, 4)
        with self.lock:
            if " ".join(words(text)) in self.exact:
                raise Reject("duplicate", "identical text")
            for sig, other_ck in self.sigs:
                jac = len(mine & sig) / len(mine | sig) if mine and sig else 0.0
                if jac >= 0.5 or (other_ck == ck and jac >= 0.3):
                    raise Reject("duplicate", "near-identical wording to an existing item")
            if add:
                self._add_text(text, ck)


# ---------------------------------------------------------------------- the model steps
class Ledger:
    def __init__(self, path: Path):
        self.path, self.lock = path, threading.Lock()

    def write(self, task: str, role: str, seed_id: str, meta: dict) -> None:
        if meta.get("cached") or "error" in meta:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        row = {"at": meta["at"], "task": task, "role": role, "seed_id": seed_id, "model": meta["model"],
               "resolved_snapshot": meta["snapshot"], "input_tokens": meta["input_tokens"],
               "output_tokens": meta["output_tokens"], "usd": meta["usd"]}
        with self.lock, self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")


def decide(path: Path, lock: threading.Lock, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with lock, path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **row}) + "\n")


SOLVE_MINI_SYSTEM = SOLVE_SYSTEM.replace('"reasoning": "at most 50 words"}', '"steps": integer count of distinct reasoning steps needed, "reasoning": "at most 50 words"}')


def confirm(item: dict, seed: dict, confirmer: Client, ledger: Ledger, mini: Client | None = None) -> tuple[dict, dict]:
    """Blind solve, then judgement. Returns (verdict, meta). Raises Reject on any disagreement.
    With `mini` (hard targets): a cheap blind solve first (a correct answer reached in one step rejects the item as not hard),
    and the label drops only when BOTH judges say 'below'; it is never relabelled on one judge."""
    blind = {k: v for k, v in item.items() if k not in {"answer", "traps", "solution", "evidence", "key_check", "provenance"}}
    extra: dict = {}
    if mini is not None:
        ms, m0 = mini.ask("solve_mini", SOLVE_MINI_SYSTEM, render_for_model(blind), CONFIRM_VERSION + ".solvemini")
        ledger.write("solve_mini", "mini_solver", seed["seed_id"], m0)
        if ms is None:
            raise Reject("confirmer_error", m0.get("error", "no reply"))
        right = str(ms.get("answer", "")).strip().upper() == item["answer"]["choice"]
        try:
            steps = int(ms.get("steps"))
        except (TypeError, ValueError):
            steps = 0
        extra["mini_solver"] = {"model": MINI, "snapshot": m0["snapshot"], "correct": right, "steps": steps}
        item["provenance"]["mini_solver"] = extra["mini_solver"]
        if right and steps <= 1:
            raise Reject("one_step_hard", "a small blind solver got it right in one step")
    sol, m1 = confirmer.ask("solve", SOLVE_SYSTEM, render_for_model(blind), CONFIRM_VERSION + ".solve")
    ledger.write("solve", "confirmer", seed["seed_id"], m1)
    if sol is None:
        raise Reject("confirmer_error", m1.get("error", "no reply"))
    if str(sol.get("answer", "")).strip().upper() != item["answer"]["choice"]:
        raise Reject("confirmer_disagrees", f"confirmer chose {sol.get('answer')}, key is {item['answer']['choice']}")
    if sol.get("ambiguity") != "none":
        raise Reject("ambiguous", str(sol.get("ambiguity")))
    jud, m2 = confirmer.ask("judge", JUDGE_SYSTEM, judge_user(item), CONFIRM_VERSION + ".judge")
    ledger.write("judge", "confirmer", seed["seed_id"], m2)
    if jud is None:
        raise Reject("confirmer_error", m2.get("error", "no reply"))
    if jud.get("single_defensible_answer") is not True:
        raise Reject("not_single_defensible", str(jud.get("issues", ""))[:160])
    level = jud.get("level")
    order = ["easy", "medium", "hard"]
    if level not in {"below", "at", "above"}:
        raise Reject("level_" + str(level), "no level verdict")
    target = item["difficulty"]
    item["provenance"]["target_difficulty"] = target
    if mini is not None:                                                    # two-judge policy: both must say below
        second = None
        if level == "below":
            second, m3 = mini.ask("judge_mini", JUDGE_SYSTEM, judge_user(item), CONFIRM_VERSION + ".judgemini")
            ledger.write("judge_mini", "mini_judge", seed["seed_id"], m3)
        both_below = level == "below" and bool(second) and second.get("level") == "below"
        item["provenance"]["level_judgements"] = {CONFIRMER: level, MINI: (second or {}).get("level")}
        if both_below:
            if target == "easy":
                raise Reject("level_below", str(jud.get("issues", ""))[:160])
            item["difficulty"] = order[order.index(target) - 1]
    else:
        shift = {"below": -1, "at": 0, "above": 1}[level]
        final = order[max(0, min(2, order.index(target) + shift))]
        if level == "below" and target == "easy":
            raise Reject("level_below", str(jud.get("issues", ""))[:160])  # easier than an easy SAT item: not at exam level
        item["difficulty"] = final                                          # the judge's level sets the label (one step at most)
    if jud.get("distractors_wrong_for_stated_reason") is not True:
        raise Reject("distractor_reason", str(jud.get("issues", ""))[:160])
    return {"solve": sol, "judge": jud}, {"snapshot": m2["snapshot"]}


def attempt(seed: dict, n: int, a: dict) -> str:
    """One draft of one seed, gated and confirmed. Returns the outcome label. `a` carries the shared run objects."""
    topic = pick_topic(seed, n)
    hard = a.get("hard", False)
    if hard:
        seed = {**seed, "difficulty": "hard"}
    qid = f"{HARD_PREFIX if hard else STOP_ID_PREFIX}-{seed['skill'].split('.')[-1]}-{seed['seed_id'][-3:]}-{n:02d}"
    base = {"seed_id": seed["seed_id"], "skill": seed["skill"], "difficulty": seed["difficulty"], "attempt": n, "topic": topic,
            "item_id": qid, "mode": "hard" if hard else "standard"}
    try:
        system, user = draft_user(seed, topic, pick_variant(seed, n), hard)
        draft, m = a["drafter"].ask("draft", system, user, DRAFT_VERSION)
        a["ledger"].write("draft", "drafter", seed["seed_id"], m)
        if draft is None:
            raise Reject("drafter_error", m.get("error", "no JSON"))
        meta = {"drafter": DRAFTER_HARD if hard else DRAFTER, "drafter_snapshot": m["snapshot"], "confirmer": CONFIRMER, "topic": topic, "variant": pick_variant(seed, n)}
        item = build_item(seed, draft, qid, meta)
        length_gate(item, seed)
        level_sanity(item)
        echo_gate(item, seed)
        loader_check(item)
        item["provenance"]["near_copy_gate"] = near_copy_gate(item, seed)
        a["bank"].check_and_add(item, add=False)           # cheap check before the paid confirmer calls
        verdict, cmeta = confirm(item, seed, a["confirmer"], a["ledger"], a.get("mini"))
        a["bank"].check_and_add(item)                      # and again, atomically, before it is kept
        item["provenance"]["confirmer_snapshot"] = cmeta["snapshot"]
        item["provenance"]["confirmer_verdict"] = {"answer": verdict["solve"].get("answer"), "level": verdict["judge"].get("level"),
                                                   "confidence": verdict["solve"].get("confidence")}
        item["provenance"]["content_sha256"] = content_sha(item)
    except Reject as r:
        decide(DECISIONS if not a["dry"] else DRY_OUT.with_suffix(".decisions.jsonl"), a["dlock"],
               {**base, "outcome": "rejected", "reason": r.reason, "detail": r.detail[:200]})
        return r.reason
    with a["wlock"]:
        a["out"].parent.mkdir(parents=True, exist_ok=True)
        with a["out"].open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")
        if not hard or item["difficulty"] == "hard":
            a["accepted"][item["skill"]] += 1
    decide(DECISIONS if not a["dry"] else DRY_OUT.with_suffix(".decisions.jsonl"), a["dlock"], {**base, "outcome": "accepted"})
    return "accepted"


def run(args: argparse.Namespace, *, transport=None) -> dict:
    seeds = load_seeds()
    if args.seeds_limit:
        by_skill: dict[str, list] = collections.defaultdict(list)
        for s in seeds:
            by_skill[s["skill"]].append(s)
        spread = [k for k in ("sat.rw.subject_verb_agreement", "sat.rw.words_context", "sat.rw.rhetorical_synthesis",
                              "sat.rw.command_evidence_quant", "sat.rw.transitions") if k in by_skill]
        seeds = [by_skill[k][0] for k in spread[: args.seeds_limit]]        # one seed per skill, across the formats
    out = DRY_OUT if args.dry_run else OUT
    if args.dry_run and out.exists():
        out.unlink()
    spend = Spend(Decimal(str(args.cap_usd)), None)                  # cap enforcement; entries go to our own ledger
    cache = CACHE
    hard = bool(getattr(args, "hard", False))
    a = {"drafter": Client(DRAFTER_HARD if hard else DRAFTER, spend, cache, effort="low", transport=transport),
         "mini": Client(MINI, spend, cache, effort="low", transport=transport) if hard else None, "hard": hard,
         "confirmer": Client(CONFIRMER, spend, cache, effort="low", transport=transport),
         "ledger": Ledger(LEDGER_HARD if hard else LEDGER), "bank": Bank((OUT,) if not args.dry_run else ()), "dlock": threading.Lock(),
         "wlock": threading.Lock(), "out": out, "dry": args.dry_run, "accepted": collections.Counter()}
    if not args.dry_run:                                              # resume: earlier accepted items count toward the quotas
        for it in _jsonl(OUT):
            if not hard or (it["difficulty"] == "hard" and it["id"].startswith(HARD_PREFIX)):
                a["accepted"][it["skill"]] += 1
    queue = [(s, n) for n in range(args.attempts_per_seed) for s in seeds]
    reasons: collections.Counter = collections.Counter()
    stop = threading.Event()

    quota = -(-args.target // len(KINDS)) if args.target else 0          # accepted items per skill: even spread

    def job(pair):
        if stop.is_set() or (args.target and sum(a["accepted"].values()) >= args.target):
            return
        if quota and a["accepted"][pair[0]["skill"]] >= quota:
            return
        try:
            reasons[attempt(pair[0], pair[1], a)] += 1
        except BudgetExceeded:
            stop.set()
            reasons["budget_stop"] += 1

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(job, queue))
    return {"reasons": dict(reasons), "accepted": dict(a["accepted"]), "spent_usd": str(spend.spent),
            "snapshots": {"drafter": a["drafter"].snapshot, "confirmer": a["confirmer"].snapshot,
                          "mini": a["mini"].snapshot if a["mini"] else None}, "out": str(out)}


# ---------------------------------------------------------------------- summary
def _jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def summary_markdown() -> str:
    seeds, items, dec, led = _jsonl(SEEDS), _jsonl(OUT), _jsonl(DECISIONS), _jsonl(LEDGER) + _jsonl(LEDGER_HARD)
    spent = sum(Decimal(r["usd"]) for r in led)
    snaps = collections.defaultdict(set)
    for r in led:
        snaps[r["model"]].add(r["resolved_snapshot"])
    acc = sum(1 for d in dec if d["outcome"] == "accepted")
    rej = collections.Counter(d["reason"] for d in dec if d["outcome"] == "rejected")
    skills = sorted({s["skill"] for s in seeds} | {i["skill"] for i in items})
    diffs = ("easy", "medium", "hard")
    L = ["# SAT Reading and Writing: seed-spec generation summary", "",
         f"Label for every item: **{LABEL}**. Not human-verified, not official. Items are saved in "
         "`cartridges/sat_rw/generated/seedgen2026.jsonl` with `review_status: model_confirmed_unreviewed`, so the loader does not serve "
         "them; `sat_rw` stays out of `catalog.LIVE` (coming soon) and no public page counts them.", "",
         "## Seeds", f"- Seed specs: **{len(seeds)}** in `reports/seeds/sat_rw_seeds.jsonl` (abstract specs only; no source text stored).",
         "- Sources (names): " + "; ".join(sorted({s["source_name"] for s in seeds})) + ".",
         f"- Seeds with shingle hashes: {sum(1 for s in seeds if s['shingle_hashes'])} of {len(seeds)}. Where there are none, the near-copy gate "
         "could not run against the source (the source text was not retrievable as raw text here); the topic is assigned by code and the "
         "drafter is never shown source text.", "", "## Items"]
    if not items and not dec:
        L += ["- **No generation run has been made yet**: 0 items, US$0.00 spent. The session's egress policy answered 403 to every connection to "
              "`api.openai.com` (the policy was not circumvented), so neither the 3-seed dry run nor the full run could start. The pipeline, "
              "gates and tests are in place and pass against a mocked API. Run it once the host is allowed: "
              "`set -a; . ~/.secrets/prepzy.env; set +a; PYTHONPATH=src python -m prepzy_check.seed_gen_sat_rw --dry-run`.", ""]
    L += [f"- Accepted items: **{len(items)}**; attempts logged: {len(dec)}; acceptance rate: "
          f"{(acc / len(dec) * 100):.1f}%" if dec else "- Acceptance rate: not available (no attempts)", "",
          "| Skill | easy | medium | hard | total | seeds |", "|---|---|---|---|---|---|"]
    for sk in skills:
        c = collections.Counter(i["difficulty"] for i in items if i["skill"] == sk)
        L.append(f"| {sk} | {c['easy']} | {c['medium']} | {c['hard']} | {sum(c.values())} | {sum(1 for s in seeds if s['skill'] == sk)} |")
    L += ["", "## Rejects by reason"] + ([f"- {k}: {v}" for k, v in rej.most_common()] or ["- none logged"])
    L += ["", "## Spend and models", f"- Spend: US${spent:.4f} of a US$15 cap (ledger `reports/generation/spend_seed_sat_rw.jsonl`, {len(led)} calls).",
          f"- Drafter: `{DRAFTER}` (undated alias; resolved snapshot ids seen: {', '.join(sorted(snaps.get(DRAFTER, []))) or 'none yet'}).",
          f"- Confirmer and judge: `{CONFIRMER}` (resolved ids seen: {', '.join(sorted(snaps.get(CONFIRMER, []))) or 'none yet'}).", ""]
    hd = [d for d in dec if d.get("mode") == "hard"]
    hi = [i for i in items if i["id"].startswith(HARD_PREFIX)]
    if hd:
        hrej = collections.Counter(d["reason"] for d in hd if d["outcome"] == "rejected")
        hspend = sum(Decimal(r["usd"]) for r in _jsonl(LEDGER_HARD))
        mini = [i["provenance"]["mini_solver"] for i in hi if "mini_solver" in i["provenance"]]
        L += ["", "## Hard-target run (drafter `" + DRAFTER_HARD + "`, rubric per skill, two judges, one-step proxy)",
              f"- Attempts: {len(hd)}; accepted {len(hi)} of which labelled hard {sum(1 for i in hi if i['difficulty'] == 'hard')}, "
              f"medium {sum(1 for i in hi if i['difficulty'] == 'medium')} (both judges said below: one step down); acceptance {len(hi) / len(hd) * 100:.1f}%.",
              f"- Label policy: the target label stays unless BOTH `{CONFIRMER}` and `{MINI}` say below; both judgements are in each item's provenance.",
              f"- One-step proxy: a hard target is rejected when the blind `{MINI}` solver is right with at most one reasoning step: "
              f"{hrej.get('one_step_hard', 0)} rejects ({hrej.get('one_step_hard', 0) / max(1, len(hd)) * 100:.1f}% of attempts). "
              f"Among accepted hard-mode items the small solver was right on {sum(1 for m in mini if m['correct'])} of {len(mini)} "
              f"({sum(1 for m in mini if m['correct']) / max(1, len(mini)) * 100:.0f}%), so solver accuracy still does not separate difficulty.",
              "- Hard-run rejects: " + ", ".join(f"{k} {v}" for k, v in hrej.most_common()),
              f"- Hard-run spend: US${hspend:.4f} of a US$12 cap (`reports/generation/spend_seed_sat_rw_hard.jsonl`); "
              f"resolved ids: drafter {', '.join(sorted({r['resolved_snapshot'] for r in _jsonl(LEDGER_HARD) if r['role'] == 'drafter'}))}."]
    L += ["", "## Honest notes",
          "- **Difficulty labels are not calibrated.** They come from the drafter's target, the judges and a rubric; real difficulty can only be "
          "calibrated with real student response data (item statistics). Solver accuracy and judge opinions are weak proxies.",
          "- The first 302 items were labelled by a single strict judge that moved labels down one step, so they skew easy; the hard-target "
          "run above adds items under the two-judge policy. Existing items were not deleted or relabelled.",
          "- Resumed twice (usage-limit stop, then sparse skills: cross-text key spans, per-skill quotas); the reply cache and the duplicate "
          "gate made the re-runs idempotent. The acceptance rate counts every logged attempt, duplicates from replayed cached drafts included.",
          "- The drafter's reported id is the alias `gpt-6-luna` itself (the API returned no dated snapshot), so that is what is logged.",
          "- No shingle hashes (see Seeds), so the near-copy gate was inactive; the seed-echo gate and code-assigned topics were used instead.",
          "- Model-confirmed only: no human has reviewed these items. They stay unreviewed and unserved."]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--plan", action="store_true")
    p.add_argument("--summary", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--seeds-limit", type=int, default=0, help="dry runs: number of skills (one seed each)")
    p.add_argument("--attempts-per-seed", type=int, default=12)
    p.add_argument("--target", type=int, default=0)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--hard", action="store_true", help="hard targets: gpt-5.5 drafter, rubric, two judges, one-step proxy")
    p.add_argument("--hard-per-skill", type=int, default=6)
    p.add_argument("--cap-usd", type=float, default=None)
    a = p.parse_args(argv)
    if a.cap_usd is None:
        a.cap_usd = float(CAP_HARD if a.hard else CAP_USD)
    if a.cap_usd > float(CAP_HARD if a.hard else CAP_USD):
        p.error("cap exceeded for this job")
    if a.hard and not a.target:
        a.target = a.hard_per_skill * len(KINDS)
    if a.plan:
        seeds = load_seeds()
        print(json.dumps({"seeds": len(seeds), "per_skill": collections.Counter(s["skill"] for s in seeds),
                          "calls_per_attempt": 3, "max_attempts": len(seeds) * a.attempts_per_seed}, indent=1))
        return 0
    if a.summary:
        SUMMARY.write_text(summary_markdown(), encoding="utf-8")
        print(f"wrote {SUMMARY}")
        return 0
    if not os.environ.get("OPENAI_API_KEY"):
        p.error("OPENAI_API_KEY is not set (load it inside the command: set -a; . ~/.secrets/prepzy.env; set +a)")
    if a.dry_run:
        a.seeds_limit, a.attempts_per_seed = a.seeds_limit or 3, 1
    res = run(a)
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
