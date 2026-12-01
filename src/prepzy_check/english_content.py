"""Code-verifiable English item templates and evidence-anchored passage generation.

All seed material here is original. LLM passage authoring is an optional content-authoring
operation: the model supplies prose and a structured fact ledger, while this module constructs
answer choices and rejects any item whose supporting/contradicting spans do not meet the
literal evidence contract. This is lexical evidence validation, not a general semantic-NLI proof.
"""
from __future__ import annotations

import hashlib
import random
import re
from typing import Any

from engine.providers.base import ModelProvider


PASSAGE_SYSTEM = """You are an original educational-passage author. Create entirely new, factual, low-stakes
academic passages for practice. Do not quote, reproduce, imitate, recall, or paraphrase any
published textbook, website, test, or official examination question. Do not include real people,
private data, or sensitive personal information. Return JSON only. Do not write answer choices.
Every fact must be stated explicitly and literally in one exact supporting sentence. The code will
construct questions and answer choices from your structured facts; do not infer unstated answers."""


def _norm(value: str) -> str:
    return " ".join(str(value).strip().casefold().split())


def validate_passage_item(item: dict[str, Any]) -> None:
    """Raise ValueError unless a passage key and every distractor are span-grounded.

    The builder creates all choices from the fact ledger; this second check makes the contract
    enforceable at cartridge load/audit time too. It intentionally rejects ambiguous evidence.
    """
    stimulus = item.get("stimulus") or {}
    if stimulus.get("type") != "passage" or not isinstance(stimulus.get("passage"), str):
        raise ValueError("passage item needs stimulus.type='passage' and passage text")
    passage = stimulus["passage"]
    evidence = item.get("evidence") or {}
    value = evidence.get("fact_value")
    support = evidence.get("support_span")
    claims = evidence.get("claims") or {}
    contradiction_spans = evidence.get("contradiction_spans") or {}
    choices = {str(k).upper(): str(v) for k, v in (item.get("choices") or {}).items()}
    answer = item.get("answer") or {}
    correct = str(answer.get("choice", "")).upper()
    if not all(isinstance(x, str) and x.strip() for x in (value, support)):
        raise ValueError("passage evidence needs non-empty fact_value and support_span")
    if support not in passage or value.casefold() not in support.casefold():
        raise ValueError("support_span must occur exactly in the passage and contain fact_value")
    expected_min = 5 if str(item.get("exam", "")).upper() in {"GRE", "GMAT"} else 4
    if len(choices) < expected_min or correct not in choices or set(claims) != set(choices):
        raise ValueError(f"passage evidence must map every one of at least {expected_min} choices")
    if set(contradiction_spans) != set(choices) - {correct}:
        raise ValueError("every distractor must have exactly one contradiction span")
    if _norm(claims[correct]) != _norm(value):
        raise ValueError("the correct choice claim must equal fact_value")
    if _norm(choices[correct]) != _norm(value):
        raise ValueError("the correct choice text must equal fact_value")
    seen = {_norm(value)}
    for label, claim in claims.items():
        if _norm(choices[label]) != _norm(claim):
            raise ValueError(f"choice {label} does not match its structured claim")
        if label == correct:
            continue
        claim_n = _norm(claim)
        if not claim_n or claim_n in seen or claim_n in _norm(passage):
            raise ValueError(f"distractor {label} is duplicated or appears in the passage")
        seen.add(claim_n)
        span = contradiction_spans[label]
        if span not in passage or value.casefold() not in span.casefold():
            raise ValueError(f"distractor {label} lacks an exact contradictory evidence span")
        if claim_n in _norm(span):
            raise ValueError(f"contradiction span does not contradict distractor {label}")
    provenance = item.get("provenance") or {}
    if provenance.get("source") not in {"original_author", "original_template"}:
        raise ValueError("passage item must have original_author/original_template provenance")


def passage_items(bundle: dict[str, Any], *, exam: str, provider: str, model: str,
                  start_index: int = 0) -> list[dict[str, Any]]:
    """Turn model-authored passage + fact ledger into objective MC items; never use model keys."""
    mapping = {
        "sat_rw": ("SAT", "Information and Ideas", "sat.rw.central_ideas", 25, 150),
        "act_english": ("ACT", "Reading: Key Ideas and Details", "act.reading.key_ideas", 60, 260),
        "gre_verbal": ("GRE", "Reading Comprehension", "gre.verbal.reading_comprehension", 60, 260),
        "gmat_verbal": ("GMAT", "Reading Comprehension", "gmat.verbal.rc.detail", 80, 300),
        "ielts_english": ("IELTS", "Reading", "ielts.reading.multiple_choice", 80, 300),
        "toefl_english": ("TOEFL", "Reading", "toefl.reading.read_academic_passage", 60, 250),
    }
    if exam not in mapping:
        raise ValueError(f"unsupported English cartridge: {exam}")
    exam_name, area, skill, lo, hi = mapping[exam]
    title = str(bundle.get("title", "Original practice passage")).strip()[:120]
    passage = str(bundle.get("passage", "")).strip()
    words = re.findall(r"\b[\w'-]+\b", passage)
    if not lo <= len(words) <= hi:
        raise ValueError(f"passage must contain {lo}-{hi} words; received {len(words)}")
    facts = bundle.get("facts")
    if not isinstance(facts, list) or not 1 <= len(facts) <= 5:
        raise ValueError("each passage must have between one and five structured facts")
    output: list[dict[str, Any]] = []
    letters = "ABCDE" if exam in {"gre_verbal", "gmat_verbal"} else "ABCD"
    distractor_count = len(letters) - 1
    for offset, fact in enumerate(facts):
        if not isinstance(fact, dict):
            raise ValueError("every fact must be a JSON object")
        label = str(fact.get("label", "")).strip()
        value = str(fact.get("value", "")).strip()
        support = str(fact.get("support_span", "")).strip()
        distractors = fact.get("distractors")
        if not label or not value or not support or not isinstance(distractors, list) or len(distractors) != distractor_count:
            raise ValueError(f"each fact needs label, value, exact support_span and {distractor_count} distractors")
        if support not in passage or value.casefold() not in support.casefold():
            raise ValueError("fact support_span is not an exact passage span containing value")
        values = [value, *[str(d).strip() for d in distractors]]
        if any(not v for v in values) or len({_norm(v) for v in values}) != len(letters):
            raise ValueError("correct and distractor values must be distinct non-empty strings")
        passage_n = _norm(passage)
        for d in values[1:]:
            if _norm(d) in passage_n:
                raise ValueError("a distractor value occurs in the passage; cannot prove contradiction")
        seed = int(hashlib.sha256(f"{exam}|{title}|{offset}|{value}".encode()).hexdigest()[:8], 16)
        rng = random.Random(seed)
        shuffled = list(values)
        rng.shuffle(shuffled)
        choices = {letters[i]: shuffled[i] for i in range(len(letters))}
        correct = next(k for k, v in choices.items() if _norm(v) == _norm(value))
        qid_hash = hashlib.sha256(f"{passage}|{label}|{value}".encode()).hexdigest()[:12]
        item = {
            "id": f"{exam}-passage-{start_index + offset:04d}-{qid_hash}",
            "exam": exam_name,
            "content_area": area,
            "skill": skill,
            "answer_format": "multiple_choice_one",
            "question": f"According to the passage, what was {label}?",
            "choices": choices,
            "answer": {"choice": correct},
            "solution": [f"The passage states: {support}"],
            "stimulus": {"type": "passage", "title": title, "passage": passage},
            "evidence": {
                "fact_value": value,
                "support_span": support,
                "claims": dict(choices),
                "contradiction_spans": {k: support for k in choices if k != correct},
            },
            "traps": [
                {"answer": k, "error_type": "misread",
                 "why": f"The passage explicitly states {value!r}; {v!r} is not supported.",
                 "corrected_step": f"Return to this sentence: {support}",
                 "misconception": "eng.reading.detail_substitution"}
                for k, v in choices.items() if k != correct
            ],
            "difficulty": "medium",
            "provenance": {"source": "original_author", "provider": provider,
                           "model": model, "method": "llm_draft_plus_code_fact_ledger"},
        }
        validate_passage_item(item)
        output.append(item)
    return output


def draft_passage_items(provider: ModelProvider, *, exam: str, count: int = 1,
                        start_index: int = 0) -> list[dict[str, Any]]:
    """Ask the configured provider for original prose, then independently validate/build items."""
    if count < 1 or count > 10:
        raise ValueError("count must be between 1 and 10")
    model = str(getattr(provider, "model", "pinned-model"))
    distractor_count = 4 if exam in {"gre_verbal", "gmat_verbal"} else 3
    prompt = (
        f"Create exactly {count} distinct original academic mini-passages for {exam}. "
        "Use short passages appropriate to the exam's reading task; passage length is checked by code. "
        f"Return JSON with a passages array. Each passage has a title, passage and facts array; "
        f"each fact has label, value, support_span and a distractors array of exactly {distractor_count} strings. "
        "2-4 facts. A fact label should be a concise noun phrase that fits after 'what was'. "
        "The value must occur verbatim in its exact support_span; support_span must be copied "
        "verbatim from passage. Each distractor must be a distinct plausible alternative whose "
        "exact string does not occur anywhere in the passage. Make the factual claims simple and "
        "unambiguous. Do not supply questions or options."
    )
    response = provider.complete_json(system=PASSAGE_SYSTEM, prompt=prompt, max_tokens=6000)
    passages = response.payload.get("passages")
    if not isinstance(passages, list) or len(passages) != count:
        raise ValueError("provider returned an unexpected passage count; no content was written")
    output: list[dict[str, Any]] = []
    next_index = start_index
    for bundle in passages:
        output.extend(passage_items(bundle, exam=exam, provider=getattr(provider, "name", "unknown"),
                                    model=model, start_index=next_index))
        next_index += len(bundle.get("facts", []))
    return output


def validate_reading_item(item: dict[str, Any]) -> None:
    """Validate evidence for objective reading response types, not only MC passages.

    Exact-span contracts are intentionally lexical. They establish that the stored key is
    grounded in the visible source and that keyed matching options are present while unused
    options are absent from each relevant span; they do not prove unrestricted semantic entailment.
    """
    contract = (item.get("evidence") or {}).get("contract")
    if contract == "entailment_v2":
        from prepzy_check.english_reading import validate_entailment_item
        validate_entailment_item(item)
        return
    if contract == "blanks_v2":
        from prepzy_check.english_reading import validate_blank_item
        validate_blank_item(item)
        return
    fmt = item.get("answer_format")
    stimulus = item.get("stimulus") or {}
    passage = str(stimulus.get("passage") or stimulus.get("text") or "")
    if not passage and stimulus.get("segments"):
        passage = "\n".join(str(x.get("text", "")) for x in stimulus.get("segments", []))
    if not passage:
        raise ValueError("reading item needs visible source text")
    evidence = item.get("evidence") or {}
    key_check = item.get("key_check") or {}
    if fmt == "multiple_choice_one" and stimulus.get("type") == "passage":
        validate_passage_item(item)
        return
    if fmt == "multiple_choice_one" and key_check.get("type") == "reading_classification":
        choices = {str(k).upper(): str(v).strip().upper() for k, v in (item.get("choices") or {}).items()}
        answer = str((item.get("answer") or {}).get("choice", "")).upper()
        classification = str(key_check.get("classification", "")).upper()
        statement = str(key_check.get("statement", "")).strip()
        support = str(key_check.get("support_span", "")).strip()
        if not statement or classification not in {"TRUE", "FALSE", "NOT GIVEN", "YES", "NO"}:
            raise ValueError("reading classification needs a statement and supported label")
        if answer not in choices or choices[answer] != classification:
            raise ValueError("reading classification choice does not match its keyed label")
        if classification in {"TRUE", "YES"}:
            trim = lambda value: re.sub(r"[\W_]+$", "", _norm(value))
            if not support or support not in passage or trim(statement) not in trim(support):
                raise ValueError("TRUE/YES statement must be directly present in its exact supporting span")
        elif classification in {"FALSE", "NO"}:
            contradiction = str(key_check.get("contradiction_span", ""))
            stated_value = str(key_check.get("stated_value", ""))
            claimed_value = str(key_check.get("claimed_value", ""))
            if (not contradiction or contradiction not in passage or not stated_value or
                    not claimed_value or _norm(stated_value) not in _norm(contradiction) or
                    _norm(claimed_value) in _norm(contradiction)):
                raise ValueError("FALSE/NO statement needs an exact contradictory fact and distinct claimed value")
        else:
            terms = key_check.get("statement_terms") or [x for x in re.findall(r"[a-zA-Z]{5,}", statement)]
            if any(_norm(term) in _norm(passage) for term in terms):
                raise ValueError("NOT GIVEN statement contains terms explicitly present in the passage")
        return
    if fmt == "multiple_choice_multi" and key_check.get("type") == "choice_set":
        choices = {str(k).upper(): str(v) for k, v in (item.get("choices") or {}).items()}
        correct_texts = [str(x) for x in key_check.get("correct_texts", [])]
        answer_ids = {str(x).upper() for x in (item.get("answer") or {}).get("choices", [])}
        if not correct_texts or len(correct_texts) != len(answer_ids):
            raise ValueError("multi-select reading key needs the same number of keyed choice texts and ids")
        if {_norm(x) for x in correct_texts} != {_norm(choices.get(k, "")) for k in answer_ids}:
            raise ValueError("multi-select choice texts do not match answer ids")
        if any(_norm(value) not in _norm(passage) for value in correct_texts):
            raise ValueError("every correct multi-select choice must occur as an exact passage phrase")
        distractors = [v for k, v in choices.items() if k not in answer_ids]
        if any(_norm(value) in _norm(passage) for value in distractors):
            raise ValueError("multi-select distractor appears verbatim in the passage; cannot rule it out")
        return
    if fmt == "text_entry":
        support = evidence.get("support_span")
        answer = item.get("answer") or {}
        accepted = key_check.get("accepted", [])
        if not support or support not in passage:
            raise ValueError("text-entry answer needs an exact supporting span")
        expected = str(answer.get("text") or "")
        if not expected or _norm(expected) not in _norm(support):
            raise ValueError("text-entry key is not found in its supporting span")
        if not accepted or _norm(expected) not in {_norm(x) for x in accepted}:
            raise ValueError("text-entry accepted list must include the keyed answer")
    elif fmt == "text_completion":
        parts = (item.get("answer") or {}).get("parts", [])
        spans = evidence.get("support_spans", [])
        accepted = key_check.get("accepted", [])
        if not parts or len(spans) != len(parts) or len(accepted) != len(parts):
            raise ValueError("text-completion needs one exact support span and accepted set per gap")
        for i, (part, span, allowed) in enumerate(zip(parts, spans, accepted, strict=True), 1):
            if span not in passage or _norm(part) not in _norm(span):
                raise ValueError(f"text-completion gap {i} key lacks an exact supporting span")
            if _norm(part) not in {_norm(x) for x in allowed}:
                raise ValueError(f"text-completion gap {i} accepted set omits its key")
    elif fmt == "matching":
        pairs = (item.get("answer") or {}).get("pairs", {})
        spans = key_check.get("support_spans", {})
        choices = {str(k).upper(): str(v) for k, v in (item.get("choices") or {}).items()}
        prompts = (stimulus.get("prompts") or {})
        if set(pairs) != set(prompts) or set(spans) != set(pairs):
            raise ValueError("matching task needs one support span per prompt")
        for prompt_id, correct_id in pairs.items():
            span = spans[prompt_id]
            if span not in passage:
                raise ValueError(f"matching prompt {prompt_id} has no exact support span")
            if _norm(choices[str(correct_id).upper()]) not in _norm(span):
                raise ValueError(f"matching prompt {prompt_id} key is not present in its support span")
            for option_id, label in choices.items():
                if option_id != str(correct_id).upper() and _norm(label) in _norm(span):
                    raise ValueError(f"matching prompt {prompt_id} distractor {option_id} appears in its support span")
    elif fmt == "multi_blank_choice":
        blanks = (item.get("answer") or {}).get("blanks", {})
        spans = key_check.get("support_spans", {})
        options = stimulus.get("options", {})
        if set(blanks) != set(options) or set(spans) != set(blanks):
            raise ValueError("multi-blank task needs one support span per blank")
        for blank, correct_id in blanks.items():
            span = spans[blank]
            if span not in passage:
                raise ValueError(f"blank {blank} has no exact support span")
            choices = options[blank]
            if _norm(choices[str(correct_id).upper()]) not in _norm(span):
                raise ValueError(f"blank {blank} key is not supported by its span")
            if any(_norm(v) in _norm(span) for k, v in choices.items() if str(k).upper() != str(correct_id).upper()):
                raise ValueError(f"blank {blank} has a distractor in its support span")
    elif fmt == "passage_select":
        segments = stimulus.get("segments", [])
        span_id = (item.get("answer") or {}).get("span_id")
        target = next((x for x in segments if x.get("id") == span_id), None)
        required = key_check.get("required_phrase")
        if not target or not required or _norm(required) not in _norm(target.get("text", "")):
            raise ValueError("passage-selection key must contain its exact required phrase")
    else:
        raise ValueError(f"unsupported reading response format for evidence validation: {fmt}")


# ---------- original seed banks -------------------------------------------------------------

_SENTENCE_TILES = [
    ("Because the river level rose overnight,", "the field team", "moved its equipment", "to higher ground."),
    ("Although the first sample was incomplete,", "the researchers", "kept it separate", "from the final data set."),
    ("After the instruments were calibrated,", "the technicians", "began collecting readings", "at regular intervals."),
    ("When the archive reopened,", "the historians", "compared the letters", "with the dated maps."),
    ("Since the soil retained more water,", "the seedlings", "grew more slowly", "during the second trial."),
    ("Before the survey was distributed,", "the team", "tested each question", "with a small pilot group."),
    ("While the coastal winds were weakening,", "the station", "continued to record pressure", "every ten minutes."),
    ("Because the older records used different units,", "the analyst", "converted each measurement", "before comparing the results."),
    ("Although the two routes were similar in length,", "the northern path", "required less energy", "to travel."),
    ("Once the new filter was installed,", "the laboratory", "repeated the analysis", "to check for contamination."),
    ("If the temperature changes rapidly,", "the sensor", "stores additional readings", "for later review."),
    ("As the river carried more sediment,", "the researchers", "adjusted the sampling schedule", "to maintain consistent coverage."),
    ("Because the first estimate was uncertain,", "the committee", "requested another calculation", "before making a decision."),
    ("Even though the material looked uniform,", "the engineer", "tested several sections", "for differences in strength."),
    ("After the seedlings reached a stable size,", "the botanists", "moved half of them", "to a shaded plot."),
    ("When the measurements disagreed,", "the analyst", "checked the calibration records", "before repeating the test."),
    ("Since the library catalog had changed,", "the students", "searched by publication date", "as well as by title."),
    ("Although the first explanation seemed convincing,", "the evidence", "supported a different conclusion", "after closer examination."),
    ("As soon as the signal became stable,", "the operator", "saved the complete recording", "for later analysis."),
    ("Because the observations covered several seasons,", "the report", "compared monthly averages", "rather than isolated days."),
    ("Before drawing a conclusion,", "the research group", "checked whether the pattern", "appeared in every location."),
    ("While the machine was running,", "the technician", "recorded its energy use", "at five-minute intervals."),
    ("After the labels were reviewed,", "the volunteers", "sorted the samples", "into clearly marked containers."),
    ("Because the original map lacked a scale,", "the surveyors", "measured the landmarks", "before estimating each distance."),
    ("When the rain finally stopped,", "the field workers", "returned to the site", "to inspect the drainage channels."),
    ("Although the first model was simple,", "it", "helped the team identify", "the variables that mattered most."),
    ("Since the room had limited space,", "the designer", "placed the equipment", "along the eastern wall."),
    ("After the interviews were transcribed,", "the researchers", "grouped similar responses", "without removing unusual examples."),
    ("If a reading falls outside the range,", "the instrument", "stores a warning", "beside the measurement."),
    ("Because the route crossed uneven ground,", "the expedition", "carried additional supplies", "for the return journey."),
    ("Because the sensor drifted slowly,", "the engineer", "recalibrated the unit", "at the start of each week."),
    ("After the budget was approved,", "the library", "purchased additional scanners", "for the map collection."),
]

_TOEFL_PARAGRAPHS = [
    "The research station at {place} began monitoring {subject} after nearby residents reported unusual seasonal changes. The team first recorded conditions at the same hour each day, which reduced variation caused by changing routines. Researchers then compared the measurements with archived observations and checked whether the pattern appeared across several locations. They also documented equipment failures so that missing readings would not be mistaken for real changes. At the end of the project, the team published its methods and explained which conclusions remained uncertain.",
    "A group of students at {place} investigated how {subject} affected the growth of young plants. They divided the seedlings into equal groups and changed only one condition at a time. Throughout the experiment, the students measured height, counted new leaves, and recorded the amount of water supplied to each group. Their supervisor asked them to repeat unusual measurements rather than discard them. The final report compared the results, described possible sources of error, and suggested a longer study with more samples.",
    "The museum at {place} introduced a new system for preserving fragile documents. Before treatment began, conservators photographed each page and noted its condition. They then adjusted light, humidity, and storage materials according to the needs of each collection. The team avoided applying the same method to every object because paper, ink, and binding materials respond differently to environmental conditions. Regular inspections helped staff detect small changes early and revise the preservation plan when necessary.",
    "Engineers working near {place} tested a design intended to reduce energy use in public buildings. They began by reviewing electricity records from several seasons and identifying periods of unusually high demand. Next, they installed sensors that measured temperature and occupancy without recording personal identities. The engineers compared the new readings with the earlier records and calculated how much energy the design saved. Their report also described maintenance costs and conditions under which the system might be less effective.",
    "A coastal survey near {place} examined how {subject} changed after periods of heavy rainfall. Field workers collected water samples at fixed points and labelled each container before returning to the laboratory. Analysts measured several properties, repeated tests when results were inconsistent, and compared the data with observations from earlier years. They found that local conditions varied substantially, so a single measurement could not represent the entire coastline. The survey recommended continued monitoring and clearer records of sampling conditions.",
    "The observatory at {place} developed a schedule for recording changes in the night sky. Staff selected several reference objects and noted their positions at consistent intervals. They checked the instruments before each session and recorded cloud cover, because poor visibility could affect the quality of a measurement. When observations differed from the expected pattern, the team reviewed the original notes before changing its explanation. The resulting archive allowed later researchers to compare observations made under similar conditions.",
    "A public library in {place} redesigned its local history collection to make research easier. Staff reviewed the catalog, added descriptions to poorly documented items, and linked related records. They consulted several sources before assigning dates because older documents sometimes contained incomplete information. Visitors could now search by place, subject, or period, while the library retained the original labels for archival reference. The project improved access without changing the physical documents or removing uncertain records.",
    "Scientists at {place} studied whether a low-cost material could improve the efficiency of water filters. They prepared samples of equal size and passed the same volume of water through each one. The researchers measured clarity before and after filtration, repeated the procedure, and recorded any difference between trials. They also examined how the material performed after repeated use. Although the first results were encouraging, the team concluded that tests under different conditions were necessary before recommending wider adoption.",
]

_PLACES = ["North Valley", "Lake Arden", "the West Research Centre", "Pine Ridge", "Harbor Point", "Cedar Field"]
_SUBJECTS = ["wetland plants", "seasonal water levels", "local bird populations", "soil temperature", "coastal vegetation", "stream flow"]


def _make_toefl_complete(seed: int, idx: int) -> dict[str, Any]:
    rng = random.Random(seed + idx * 101)
    template = _TOEFL_PARAGRAPHS[idx % len(_TOEFL_PARAGRAPHS)]
    text = template.format(place=rng.choice(_PLACES), subject=rng.choice(_SUBJECTS))
    first_end = text.find(".") + 1
    tokens = list(re.finditer(r"[A-Za-z]{7,}", text))
    eligible = [m for m in tokens if m.start() > first_end]
    # Alternate eligible words after the intact opening sentence, for ten numbered gaps.
    # the second use of each paragraph template masks the alternate words, so the gaps differ
    selected = (eligible[1::2] if idx >= len(_TOEFL_PARAGRAPHS) else eligible[::2])[:10]
    if len(selected) != 10:
        raise ValueError("seed paragraph does not contain ten eligible completion gaps")
    answer_parts: list[str] = []
    key_check: list[dict[str, str]] = []
    masked = text
    for gap, match in reversed(list(enumerate(selected, 1))):
        word = match.group(0)
        split = max(3, len(word) // 2)
        prefix, suffix = word[:split], word[split:]
        answer_parts.insert(0, suffix)
        key_check.insert(0, {"prefix": prefix, "suffix": suffix, "word": word})
        masked = masked[:match.start()] + f"[{gap}] {prefix}____" + masked[match.end():]
    completion_verbs = ["Complete", "Fill", "Supply", "Restore", "Finish", "Enter", "Provide", "Insert"]
    completion_objects = ["the missing letter groups in the paragraph, in numbered order",
                          "each numbered word by entering its missing final letters"]
    instruction = f"{completion_verbs[idx % len(completion_verbs)]} {completion_objects[(idx // len(completion_verbs)) % 2]}."
    return {
        "id": f"toefl-cw-{idx + 1:03d}", "exam": "TOEFL", "content_area": "Reading",
        "skill": "toefl.reading.complete_the_words", "answer_format": "word_completion",
        "question": instruction,
        "answer": {"parts": answer_parts}, "key_check": key_check,
        "stimulus": {"type": "cloze_passage", "passage": masked},
        "solution": [f"{i + 1}. {v['word']} (missing letters: {v['suffix']})" for i, v in enumerate(key_check)],
        "difficulty": "medium", "provenance": {"source": "original_template", "template": "toefl.complete_words.v1"},
    }


def _make_toefl_sentence(seed: int, idx: int) -> dict[str, Any]:
    tiles = list(_SENTENCE_TILES[idx % len(_SENTENCE_TILES)])
    rng = random.Random(seed + idx * 71)
    # Tile ids are handed out in *display* order (the public API lists tiles sorted by id), so the
    # correct sequence is a permutation of the ids, never T1..Tn; reshuffle if it came out in order.
    shuffled = list(tiles)
    while shuffled == tiles:
        rng.shuffle(shuffled)
    choices = {f"T{i + 1}": t for i, t in enumerate(shuffled)}
    id_of = {t: k for k, t in choices.items()}
    order = [id_of[t] for t in tiles]
    order_verbs = ["Arrange", "Reorder", "Place", "Organize", "Sequence", "Put", "Order", "Position"]
    order_objects = ["the word groups", "the four groups", "the sentence fragments", "the four text segments"]
    instruction = f"{order_verbs[idx % len(order_verbs)]} {order_objects[(idx // len(order_verbs)) % 4]} to form one complete, grammatical sentence."
    return {
        "id": f"toefl-bs-{idx + 1:03d}", "exam": "TOEFL", "content_area": "Writing",
        "skill": "toefl.writing.build_sentence", "answer_format": "word_order",
        "question": instruction,
        "choices": choices, "answer": {"order": order},
        "key_check": {"expected_text": " ".join(tiles)},
        "stimulus": {"type": "word_tiles", "instruction": "Use every tile exactly once."},
        "solution": [" ".join(tiles)], "difficulty": ("easy", "medium", "hard")[idx % 3],
        "provenance": {"source": "original_template", "template": "toefl.build_sentence.v1"},
    }


_SAT_PASSAGES = [
    ("A city archive began a project to digitize maps that were too fragile for frequent handling. Staff photographed each map under controlled lighting and created a separate record for its scale and date. The archive completed the first group of maps in eight weeks. A small review team then compared the digital copies with the originals and found that adding a scale bar made the copies easier to interpret. The project retained uncertain dates rather than guessing at them.", [
        ("the time needed to complete the first group", "eight weeks", ["four weeks", "ten weeks", "six months"], "The archive completed the first group of maps in eight weeks."),
        ("the feature that improved interpretation", "a scale bar", ["a color border", "a larger title", "a new paper cover"], "A small review team then compared the digital copies with the originals and found that adding a scale bar made the copies easier to interpret."),
        ("the lighting used for photography", "controlled lighting", ["natural sunlight", "colored lighting", "moving lights"], "Staff photographed each map under controlled lighting and created a separate record for its scale and date."),
    ]),
    ("A university garden tested whether native plants could reduce the need for irrigation. Researchers divided the plots into equal areas and recorded rainfall after each storm. The native-plant plots received water only during the first two weeks, while the comparison plots followed the usual schedule. By the end of the summer, the native plants had survived with less added water. The team cautioned that the result might differ in soils with poor drainage.", [
        ("the period when native-plant plots received water", "the first two weeks", ["the first two months", "the final week", "the entire summer"], "The native-plant plots received water only during the first two weeks, while the comparison plots followed the usual schedule."),
        ("the outcome measured at summer's end", "less added water", ["faster flowering", "greater plant height", "more frequent watering"], "By the end of the summer, the native plants had survived with less added water."),
        ("the soil condition that could change the result", "poor drainage", ["high elevation", "low sunlight", "rocky borders"], "The team cautioned that the result might differ in soils with poor drainage."),
    ]),
    ("A transport laboratory evaluated a timetable designed to reduce delays at a busy station. Analysts compared arrival records from three months before the timetable changed with records from three months after the change. The average delay fell by six minutes. However, the report noted that a temporary road closure had also reduced traffic near the station. The analysts recommended collecting another season of data before attributing the improvement to the timetable alone.", [
        ("the duration of each comparison period", "three months", ["six months", "one year", "three weeks"], "Analysts compared arrival records from three months before the timetable changed with records from three months after the change."),
        ("the change in average delay", "six minutes", ["three minutes", "nine minutes", "twelve minutes"], "The average delay fell by six minutes."),
        ("the factor that complicated the interpretation", "a temporary road closure", ["a new ticket system", "a station renovation", "a change in train design"], "However, the report noted that a temporary road closure had also reduced traffic near the station."),
    ]),
    ("A marine research group compared two methods for counting small fish near a reef. Divers recorded observations during daylight, while cameras collected images after sunset. The camera method identified more fish in deeper water, but it missed several species that blended with the background. The researchers therefore used both methods in the final survey. They reported that combining the records provided a more complete estimate than either method alone.", [
        ("when divers recorded observations", "during daylight", ["near noon", "before dawn", "during winter"], "Divers recorded observations during daylight, while cameras collected images after sunset."),
        ("the location where cameras identified more fish", "deeper water", ["shallow water", "open beaches", "river mouths"], "The camera method identified more fish in deeper water, but it missed several species that blended with the background."),
        ("the approach used in the final survey", "both methods", ["the camera method only", "the diver method only", "a written estimate"], "The researchers therefore used both methods in the final survey."),
    ]),
    ("A public library introduced a repair workshop to extend the life of household objects. Visitors brought lamps, small appliances, and bicycles, and volunteers helped them identify common faults. During the first six sessions, the workshop repaired  forty objects. Organizers recorded which tools were used most often and added those tools to a shared lending shelf. They did not collect visitors' home addresses or keep records of individual purchases.", [
        ("the number of sessions in the initial report", "six sessions", ["four sessions", "eight sessions", "ten sessions"], "During the first six sessions, the workshop repaired  forty objects."),
        ("the number of objects repaired", "forty objects", ["twenty objects", "sixty objects", "eighty objects"], "During the first six sessions, the workshop repaired  forty objects."),
        ("what organizers added to a shared shelf", "tools", ["visitor addresses", "purchase receipts", "replacement appliances"], "Organizers recorded which tools were used most often and added those tools to a shared lending shelf."),
    ]),
    ("An engineering team studied the effect of roof color on indoor temperature. They used two identical test rooms and placed the same type of insulation in each room. One roof was painted white and the other remained dark. Over ten sunny days, the white-roof room averaged two degrees cooler. The team noted that the experiment did not measure heating costs during winter, so the result applied only to the conditions tested.", [
        ("the number of sunny days in the experiment", "ten sunny days", ["five sunny days", "fifteen sunny days", "twenty sunny days"], "Over ten sunny days, the white-roof room averaged two degrees cooler."),
        ("the temperature difference between the rooms", "two degrees", ["one degree", "three degrees", "five degrees"], "Over ten sunny days, the white-roof room averaged two degrees cooler."),
        ("the season whose heating costs were not measured", "winter", ["spring", "summer", "autumn"], "The team noted that the experiment did not measure heating costs during winter, so the result applied only to the conditions tested."),
    ]),
    ("A museum conservation unit tested a storage material for photographs. Staff placed duplicate prints in separate boxes and kept the boxes at the same temperature. After twelve weeks, the prints stored with the new material showed less discoloration. The unit also inspected the paper for changes in texture and found no visible damage. The museum planned a longer trial before using the material for its entire collection.", [
        ("the duration of the storage test", "twelve weeks", ["six weeks", "eight weeks", "sixteen weeks"], "After twelve weeks, the prints stored with the new material showed less discoloration."),
        ("the change observed in the protected prints", "less discoloration", ["greater discoloration", "paper tears", "faded labels"], "After twelve weeks, the prints stored with the new material showed less discoloration."),
        ("the next step planned by the museum", "a longer trial", ["immediate disposal", "a change of temperature", "a public exhibition"], "The museum planned a longer trial before using the material for its entire collection."),
    ]),
    ("A regional planning office studied walking routes between a railway station and nearby schools. Volunteers measured each route twice, once during the morning and once in the afternoon. The shortest route was not always the fastest because crossings near the market became crowded at midday. The office proposed clearer signs at two intersections and planned to repeat the measurements after the signs were installed. No route was closed during the study.", [
        ("how many times volunteers measured each route", "twice", ["four times", "five times", "six times"], "Volunteers measured each route twice, once during the morning and once in the afternoon."),
        ("when the market crossings became crowded", "at midday", ["at dawn", "late at night", "during the weekend"], "The shortest route was not always the fastest because crossings near the market became crowded at midday."),
        ("the number of intersections for the proposed signs", "two intersections", ["one intersection", "three intersections", "five intersections"], "The office proposed clearer signs at two intersections and planned to repeat the measurements after the signs were installed."),
    ]),
    ("A science center evaluated a hands-on exhibit about sound. Visitors used identical objects to produce tones and then described what they noticed. The exhibit remained open for four months, and staff collected anonymous comments at the exit. Most visitors said that comparing the objects helped them understand how material affected pitch. The center revised the instructions after several visitors asked how to repeat the same test.", [
        ("how long the exhibit remained open", "four months", ["two months", "six months", "one year"], "The exhibit remained open for four months, and staff collected anonymous comments at the exit."),
        ("where comments were collected", "at the exit", ["at the entrance", "in the classroom", "by email"], "The exhibit remained open for four months, and staff collected anonymous comments at the exit."),
        ("what the center revised", "the instructions", ["printed labels", "staff rota", "safety notices"], "The center revised the instructions after several visitors asked how to repeat the same test."),
    ]),
    ("A farming cooperative compared two ways of storing harvested grain. Both methods used sealed containers, but one included a moisture indicator. Workers checked the containers every seven days and recorded any visible changes. After eight weeks, the containers with indicators had fewer cases of unnoticed moisture buildup. The cooperative concluded that the indicator improved monitoring, although it did not prevent every storage problem.", [
        ("how often workers checked the containers", "every seven days", ["every two days", "every fourteen days", "once a month"], "Workers checked the containers every seven days and recorded any visible changes."),
        ("the duration of the storage comparison", "eight weeks", ["four weeks", "six weeks", "twelve weeks"], "After eight weeks, the containers with indicators had fewer cases of unnoticed moisture buildup."),
        ("what the indicator improved", "monitoring", ["harvest size", "grain color", "container capacity"], "The cooperative concluded that the indicator improved monitoring, although it did not prevent every storage problem."),
    ]),
]


# GRE single-select Reading Comprehension has five choices; the shared four-option builder gets one
# more distinct, passage-absent distractor (checked against the passage and the other choices).
_GRE_FIFTH = {
    1: "twelve weeks", 2: "a bronze label", 3: "the first ten days", 4: "earlier flowering",
    5: "five months", 6: "fifteen minutes", 7: "at midnight", 8: "coastal lagoons",
    9: "nine sessions", 10: "fifty objects", 11: "twenty-five sunny days", 12: "four degrees",
}


def _evidence_item(exam: str, idx: int, passage: str, fact: tuple[str, str, list[str], str]) -> dict[str, Any]:
    label, value, distractors, support = fact
    letters = "ABCD"
    vals = [value, *distractors]
    rng = random.Random(idx * 983 + (0 if exam == "sat_rw" else 913))
    rng.shuffle(vals)
    choices = {letters[i]: v for i, v in enumerate(vals)}
    correct = next(k for k, v in choices.items() if _norm(v) == _norm(value))
    area = "Information and Ideas" if exam == "sat_rw" else "Reading Comprehension"
    skill = "sat.rw.info_ideas" if exam == "sat_rw" else "gre.verbal.reading_comprehension"
    item = {
        "id": f"{exam}-reading-{idx:03d}", "exam": "SAT" if exam == "sat_rw" else "GRE",
        "content_area": area, "skill": skill, "answer_format": "multiple_choice_one",
        "question": f"According to the passage, what was {label}?", "choices": choices,
        "answer": {"choice": correct}, "solution": [f"The passage states: {support}"],
        "stimulus": {"type": "passage", "title": f"Original passage {idx}", "passage": passage},
        "evidence": {"fact_value": value, "support_span": support, "claims": dict(choices),
                     "contradiction_spans": {k: support for k in choices if k != correct}},
        "traps": [{"answer": k, "error_type": "misread",
                   "why": f"On {label}, the {'GRE ' if exam == 'gre_verbal' else ''}passage states {value!r}, not {v!r}.",
                   "corrected_step": f"Use the exact supporting sentence: {support}",
                   "misconception": "eng.reading.detail_substitution"}
                  for k, v in choices.items() if k != correct],
        "difficulty": ("easy", "medium", "hard")[(idx - 1) % 3] if exam == "sat_rw" else "medium",
        "provenance": {"source": "original_template", "template": "original_reading_fact.v1"},
    }
    if exam == "gre_verbal":
        extra = _GRE_FIFTH[idx]
        if _norm(extra) in _norm(passage) or _norm(extra) in {_norm(v) for v in choices.values()}:
            raise ValueError(f"GRE distractor occurs in source passage or duplicates a choice: {item['id']}")
        item["choices"]["E"] = extra
        item["evidence"]["claims"]["E"] = extra
        item["evidence"]["contradiction_spans"]["E"] = support
        item["traps"].append({"answer": "E", "error_type": "misread",
                              "why": f"On {label}, the GRE passage states {value!r}, not {extra!r}.",
                              "corrected_step": f"Use the exact supporting sentence: {support}",
                              "misconception": "eng.reading.detail_substitution"})
    validate_passage_item(item)
    return item


def build_seed_banks(seed: int = 2026) -> dict[str, list[dict[str, Any]]]:
    """Build all committed English seed items deterministically, without external sources."""
    from prepzy_check.english_conv import sat_conventions
    from prepzy_check.english_formats import add_format_traps
    from prepzy_check.english_vocab import gre_sentence_equivalence, gre_text_completion

    toefl = [_make_toefl_complete(seed, i) for i in range(16)]
    toefl += [_make_toefl_sentence(seed, i) for i in range(32)]
    add_format_traps(toefl)
    sat = sat_conventions()
    from prepzy_check.english_grow_sat import sat_more_conventions
    sat += sat_more_conventions(len(sat) + 1)
    gre: list[dict[str, Any]] = []
    gre += gre_text_completion()
    gre += gre_sentence_equivalence()
    from prepzy_check.english_grow_gre import gre_more_vocab
    gre += gre_more_vocab()
    banks = {"toefl_english": toefl, "sat_rw": sat, "gre_verbal": gre}
    for rows in banks.values():
        for row in rows:
            if not row.get("task_type"):
                row["task_type"] = str(row.get("skill", "unknown")).rsplit(".", 1)[-1]
    return banks
