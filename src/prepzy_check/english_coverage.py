"""Pure builder for the cross-exam English coverage banks, manifests, catalog and prompt pools.

Everything the old ``scripts/build_english_coverage_seed.py`` wrote is produced here as text in a
dict ``{repo-relative path: file text}`` with no file reads or writes, so a test can prove that the
committed English content is exactly what the code generates (E4). All material is original.
"""
from __future__ import annotations

import copy
import json
import random
from pathlib import Path
from typing import Any

from prepzy_check import english_act, english_conv, english_formats, english_gmat

ROOT = Path(".")          # paths are repo-relative keys of the returned dict
_BASE_PATH = Path(__file__).resolve().parents[2] / "content" / "english_src" / "base_manifests.json"


def _json(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def _jsonl(rows: list[dict]) -> str:
    return "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in rows)


def _base_manifests() -> dict[str, dict]:
    return json.loads(_BASE_PATH.read_text(encoding="utf-8"))


def manifest(cid, name, exam, areas, skills, formats, note):
    return {"id": cid, "name": name, "exam": exam, "version": "2026.11-coverage1",
            "source_note": note, "content_areas": areas, "skills": skills,
            "answer_formats": formats}


def mc(qid, exam, area, skill, task_type, prompt, correct, distractors, solution,
       *, stimulus=None, difficulty="medium"):
    vals = [correct, *distractors]
    rng = random.Random(qid)
    rng.shuffle(vals)
    letters = "ABCDE"
    if len(vals) > len(letters):
        raise ValueError(f"{qid}: a single-select item may have at most five choices")
    choices = {letters[i]: x for i, x in enumerate(vals)}
    key = next(k for k, v in choices.items() if v == correct)
    item = {"id": qid, "exam": exam, "content_area": area, "skill": skill,
            "task_type": task_type, "answer_format": "multiple_choice_one",
            "question": prompt, "choices": choices, "answer": {"choice": key},
            "solution": solution if isinstance(solution, list) else [solution],
            "difficulty": difficulty,
            "key_check": {"type": "template_answer", "correct_text": correct,
                          "template": f"{exam.lower()}.{task_type}.original.v1"},
            "provenance": {"source": "original_template", "template": f"{exam.lower()}.{task_type}.original.v1"}}
    if stimulus:
        item["stimulus"] = stimulus
    return item


def evidence_mc(qid, exam, area, skill, task_type, question, passage, value, support,
                distractors, *, title="Original practice passage"):
    item = mc(qid, exam, area, skill, task_type, question, value, distractors,
              [f"The exact supporting span is: {support}"],
              stimulus={"type": "passage", "title": title, "passage": passage})
    key = item["answer"]["choice"]
    item["evidence"] = {"fact_value": value, "support_span": support,
                        "claims": dict(item["choices"]),
                        "contradiction_spans": {k: support for k in item["choices"] if k != key}}
    # item-specific traps: each wrong value is named in its own explanation
    item["traps"] = [{"answer": k, "error_type": "misread",
                      "why": f"The supporting sentence gives {value!r}; {v!r} is not what it says.",
                      "corrected_step": f"Return to this sentence: {support}",
                      "misconception": "eng.reading.detail_substitution"}
                     for k, v in item["choices"].items() if k != key]
    return item


def text_entry(qid, exam, area, skill, task_type, question, passage, value, support,
               aliases=(), *, stimulus_type="reading_text"):
    return {"id": qid, "exam": exam, "content_area": area, "skill": skill,
            "task_type": task_type, "answer_format": "text_entry", "question": question,
            "answer": {"text": value, "aliases": list(aliases)},
            "key_check": {"type": "text_entry", "accepted": [value, *aliases]},
            "evidence": {"support_span": support},
            "stimulus": {"type": stimulus_type, "title": "Original reading text", "passage": passage},
            "solution": [f"The answer is stated in this sentence: {support}"],
            "difficulty": "medium", "provenance": {"source": "original_template", "template": f"{exam.lower()}.{task_type}.v1"}}


def text_completion(qid, exam, area, skill, task_type, question, passage, parts, spans, aliases=None):
    aliases = aliases or [[] for _ in parts]
    return {"id": qid, "exam": exam, "content_area": area, "skill": skill,
            "task_type": task_type, "answer_format": "text_completion", "question": question,
            "answer": {"parts": parts, "aliases": aliases},
            "key_check": {"type": "text_completion", "accepted": [[p, *a] for p, a in zip(parts, aliases, strict=True)]},
            "evidence": {"support_spans": spans},
            "stimulus": {"type": "reading_text", "title": "Original reading text", "passage": passage},
            "solution": [f"Gap {i}: {part} is supported by: {spans[i-1]}" for i, part in enumerate(parts, 1)],
            "difficulty": "medium", "provenance": {"source": "original_template", "template": f"{exam.lower()}.{task_type}.v1"}}


def matching(qid, exam, area, skill, task_type, question, passage, prompts, options, pairs, spans):
    return {"id": qid, "exam": exam, "content_area": area, "skill": skill,
            "task_type": task_type, "answer_format": "matching", "question": question,
            "choices": options, "answer": {"pairs": pairs},
            "key_check": {"type": "matching_evidence", "support_spans": spans},
            "evidence": {"support_spans": spans},
            "stimulus": {"type": "reading_text", "title": "Original reading text", "passage": passage,
                         "prompts": prompts},
            "solution": [f"{k} matches {v}: {spans[k]}" for k, v in pairs.items()],
            "difficulty": "medium", "provenance": {"source": "original_template", "template": f"{exam.lower()}.{task_type}.v1"}}


def multiblank(qid, exam, area, skill, task_type, question, passage, options, answers, spans):
    return {"id": qid, "exam": exam, "content_area": area, "skill": skill,
            "task_type": task_type, "answer_format": "multi_blank_choice", "question": question,
            "answer": {"blanks": answers}, "key_check": {"type": "multi_blank_key", "support_spans": spans},
            "evidence": {"support_spans": spans},
            "stimulus": {"type": "reading_text", "title": "Original reading text", "passage": passage,
                         "options": options},
            "solution": [f"Blank {k}: {options[k][v]} is supported by: {spans[k]}" for k, v in answers.items()],
            "difficulty": "medium", "provenance": {"source": "original_template", "template": f"{exam.lower()}.{task_type}.v1"}}


def passage_select(qid, exam, area, skill, task_type, question, segments, answer_id, phrase):
    return {"id": qid, "exam": exam, "content_area": area, "skill": skill,
            "task_type": task_type, "answer_format": "passage_select", "question": question,
            "answer": {"span_id": answer_id}, "key_check": {"type": "passage_selection", "required_phrase": phrase},
            "stimulus": {"type": "segmented_passage", "title": "Original passage", "segments": segments},
            "solution": [f"Segment {answer_id} contains the relevant phrase: {phrase}"],
            "difficulty": "medium", "provenance": {"source": "original_template", "template": f"{exam.lower()}.{task_type}.v1"}}

def build_coverage(files: dict[str, str]) -> None:
    """Add every coverage-bank, manifest, prompt and catalog file to ``files`` (in place)."""
    BASE_MANIFESTS = _base_manifests()

    def write_json(path: Path, obj: dict) -> None:
        files[str(path)] = _json(obj)

    def append_bank(cid: str, items: list[dict]) -> None:
        items = [dict(x) for x in items]
        english_formats.add_format_traps(items)
        for row in items:
            if not row.get("task_type"):
                row["task_type"] = str(row.get("skill", "unknown")).rsplit(".", 1)[-1]
        files[f"cartridges/{cid}/generated/coverage2026.jsonl"] = _jsonl(items)


    # SAT Reading and Writing: all four published domains receive at least a starter set.
    sat_manifest_path = ROOT / "cartridges/sat_rw/cartridge.json"
    sat_manifest = copy.deepcopy(BASE_MANIFESTS["sat_rw"])
    sat_areas = ["Information and Ideas", "Craft and Structure", "Expression of Ideas", "Standard English Conventions"]
    sat_manifest["content_areas"] = sat_areas
    sat_skills = {
        "sat.rw.punctuation": ("Punctuation", "Standard English Conventions"),
        "sat.rw.central_ideas": ("Central ideas and details", "Information and Ideas"),
        "sat.rw.command_evidence_text": ("Command of textual evidence", "Information and Ideas"),
        "sat.rw.command_evidence_quant": ("Command of quantitative evidence", "Information and Ideas"),
        "sat.rw.inferences": ("Inferences", "Information and Ideas"),
        "sat.rw.words_context": ("Words in context", "Craft and Structure"),
        "sat.rw.text_structure": ("Text structure and purpose", "Craft and Structure"),
        "sat.rw.cross_text": ("Cross-text connections", "Craft and Structure"),
        "sat.rw.rhetorical_synthesis": ("Rhetorical synthesis", "Expression of Ideas"),
        "sat.rw.transitions": ("Transitions", "Expression of Ideas"),
    }
    for sid, (name, area) in sat_skills.items():
        sat_manifest["skills"][sid] = {"name": name, "content_area": area}
    sat_manifest["answer_formats"] = sorted(set(sat_manifest["answer_formats"] + ["multiple_choice_one"]))
    write_json(sat_manifest_path, sat_manifest)
    from prepzy_check.english_read_sat import sat_reading
    from prepzy_check.english_grow_read_sat import sat_more_reading
    from prepzy_check.english_reading import uniquify_questions
    from prepzy_check.english_long_sat import sat_long_reading
    sat_items = uniquify_questions(sat_reading() + sat_more_reading() + sat_long_reading())
    sat_items += english_conv.sat_expression()
    from prepzy_check.english_grow_sat import sat_more_expression
    sat_items += sat_more_expression()
    append_bank("sat_rw", sat_items)

    # ACT English and Reading: covers all published English/Reading reporting categories with original tasks.
    act_areas = ["Production of Writing", "Knowledge of Language", "Conventions of Standard English",
                 "Reading: Key Ideas and Details", "Reading: Craft and Structure", "Reading: Integration of Knowledge and Ideas"]
    act_skills = {
        "act.english.topic_development": {"name": "Topic development and purpose", "content_area": act_areas[0]},
        "act.english.organization": {"name": "Organization, unity and cohesion", "content_area": act_areas[0]},
        "act.english.precision_concision": {"name": "Precision and concision", "content_area": act_areas[1]},
        "act.english.style_tone": {"name": "Style and tone consistency", "content_area": act_areas[1]},
        "act.english.sentence_formation": {"name": "Sentence structure and formation", "content_area": act_areas[2]},
        "act.english.punctuation": {"name": "Punctuation", "content_area": act_areas[2]},
        "act.english.usage": {"name": "Usage and agreement", "content_area": act_areas[2]},
        "act.reading.key_ideas": {"name": "Key ideas and details", "content_area": act_areas[3]},
        "act.reading.craft_structure": {"name": "Craft and structure", "content_area": act_areas[4]},
        "act.reading.integration": {"name": "Integration of knowledge and ideas", "content_area": act_areas[5]},
    }
    act_manifest = manifest("act_english", "ACT English and Reading", "ACT", act_areas, act_skills,
                            ["multiple_choice_one"], "Original ACT English and Reading starter bank. ACT Writing prompts are stored separately and are not scored until calibrated.")
    write_json(ROOT / "cartridges/act_english/cartridge.json", act_manifest)
    act_items = english_act.act_english()
    from prepzy_check.english_read_other import act_reading, gmat_reading
    act_items += act_reading()
    from prepzy_check.english_grow_act import act_more_english, act_more_reading
    act_items += act_more_english()
    act_items += act_more_reading(len([x for x in act_items if x['id'].startswith('act-read-')]) + 1)
    # v0.15: 36 more ACT English items and three full nine-question ACT Reading passages
    from prepzy_check.act_english_v15 import act_english_v15
    from prepzy_check.act_reading_v15 import act_reading_v15
    act_items += act_english_v15() + act_reading_v15()
    from prepzy_check.act_reading_v17 import act_reading_v17
    act_items += act_reading_v17()   # v0.17: three paired-passage (Passage A / B) sets
    from prepzy_check.english_reading import uniquify_questions as _uq3
    _uq3(act_items)
    append_bank("act_english", act_items)

    # GMAT Verbal: only Reading Comprehension and Critical Reasoning in the current GMAT exam.
    gmat_areas = ["Reading Comprehension", "Critical Reasoning"]
    gmat_skills = {
        "gmat.verbal.rc.main_idea": {"name": "RC: Main idea", "content_area": gmat_areas[0]},
        "gmat.verbal.rc.detail": {"name": "RC: Specific detail", "content_area": gmat_areas[0]},
        "gmat.verbal.rc.inference": {"name": "RC: Inference", "content_area": gmat_areas[0]},
        "gmat.verbal.rc.structure": {"name": "RC: Logical structure", "content_area": gmat_areas[0]},
        "gmat.verbal.rc.application": {"name": "RC: Application", "content_area": gmat_areas[0]},
        "gmat.verbal.cr.assumption": {"name": "CR: Assumption", "content_area": gmat_areas[1]},
        "gmat.verbal.cr.strengthen": {"name": "CR: Strengthen", "content_area": gmat_areas[1]},
        "gmat.verbal.cr.weaken": {"name": "CR: Weaken", "content_area": gmat_areas[1]},
        "gmat.verbal.cr.evaluate": {"name": "CR: Evaluate", "content_area": gmat_areas[1]},
        "gmat.verbal.cr.flaw": {"name": "CR: Identify the flaw", "content_area": gmat_areas[1]},
        "gmat.verbal.cr.method": {"name": "CR: Argument method", "content_area": gmat_areas[1]},
        "gmat.verbal.cr.paradox": {"name": "CR: Resolve a paradox", "content_area": gmat_areas[1]},
    }
    write_json(ROOT / "cartridges/gmat_verbal/cartridge.json",
               manifest("gmat_verbal", "GMAT Verbal Reasoning", "GMAT", gmat_areas, gmat_skills,
                        ["multiple_choice_one"], "Original GMAT Verbal starter bank covering current Reading Comprehension and Critical Reasoning task families; no Sentence Correction legacy items."))
    gmat_items = []
    gmat_items += gmat_reading()
    gmat_items += english_gmat.gmat_critical_reasoning()
    from prepzy_check.english_grow_gmat import gmat_more_critical_reasoning
    gmat_items += gmat_more_critical_reasoning(len([x for x in gmat_items if x['id'].startswith('gmat-v-cr-')]) + 1)
    from prepzy_check.english_long_gmat import gmat_long_critical_reasoning
    gmat_items += gmat_long_critical_reasoning()
    from prepzy_check.english_grow_gmat import gmat_more_reading
    gmat_items += gmat_more_reading(len([x for x in gmat_items if x['id'].startswith('gmat-v-rc-')]) + 1)
    from prepzy_check.english_reading import uniquify_questions as _uq2
    _uq2(gmat_items)
    # v0.16: eight four-question RC sets and 13 more Critical Reasoning items
    from prepzy_check.verbal_v16 import gmat_verbal_v16
    gmat_items += gmat_verbal_v16()
    append_bank("gmat_verbal", gmat_items)

    # IELTS objective Reading starter bank: all principal paper task families have live examples.
    ielts_area = "Reading"
    ielts_skills = {
        "ielts.reading.multiple_choice": {"name": "Multiple choice", "content_area": ielts_area},
        "ielts.reading.true_false_not_given": {"name": "True / False / Not Given", "content_area": ielts_area},
        "ielts.reading.yes_no_not_given": {"name": "Yes / No / Not Given", "content_area": ielts_area},
        "ielts.reading.matching_information": {"name": "Matching information", "content_area": ielts_area},
        "ielts.reading.matching_headings": {"name": "Matching headings", "content_area": ielts_area},
        "ielts.reading.matching_features": {"name": "Matching features", "content_area": ielts_area},
        "ielts.reading.matching_endings": {"name": "Matching sentence endings", "content_area": ielts_area},
        "ielts.reading.sentence_completion": {"name": "Sentence completion", "content_area": ielts_area},
        "ielts.reading.summary_completion": {"name": "Summary / note / table completion", "content_area": ielts_area},
        "ielts.reading.diagram_labels": {"name": "Diagram label completion", "content_area": ielts_area},
        "ielts.reading.short_answer": {"name": "Short-answer questions", "content_area": ielts_area},
    }
    from prepzy_check import ielts_tests
    ielts_skills = {**ielts_skills, **{k: {"name": v, "content_area": ielts_tests.LISTENING_AREA}
                                       for k, v in ielts_tests.LISTENING_SKILLS.items()}}
    write_json(ROOT / "cartridges/ielts_english/cartridge.json",
               manifest("ielts_english", "IELTS Academic and General Training: Listening and Reading", "IELTS",
                        [ielts_area, ielts_tests.LISTENING_AREA], ielts_skills,
                        ["multiple_choice_one", "multiple_choice_multi", "matching", "text_entry", "text_completion"],
                        "Original IELTS Reading practice examples across Academic/General item families, plus two "
                        "full-length Listening tests, two full-length Academic Reading tests and one full-length General "
                        "Training Reading test (docs/40_IELTS_V016.md, docs/41_IELTS_GT_SPEAKING_V017.md). "
                        "Writing and Speaking prompts are separate; scores remain raw or calibration-locked."))
    ielts_items = []
    ielts_p = ("A community archive developed a digital catalogue to help residents locate historic maps. "
               "Volunteers first checked each map's date and place name. The archive retained uncertain dates in a separate field "
               "while grouping related records by district. A review found that users located "
               "requested maps more quickly when descriptions included both a place and a historical period. "
               "The project team recommends periodic review because new records may change how collections are grouped.")
    ielts_items.append(evidence_mc("ielts-read-mc-01", "IELTS", ielts_area, "ielts.reading.multiple_choice", "ielts_reading_multiple_choice", "According to the passage, what helped users locate requested maps more quickly?", ielts_p, "a place and a historical period", "users located requested maps more quickly when descriptions included both a place and a historical period", ["a larger display screen", "removing uncertain dates", "printing every map in color"], title="Original archive passage"))
    # A true/false/not-given and yes/no/not-given item uses a narrow explicit classification contract.
    ielts_items.append({"id": "ielts-read-tfng-01", "exam": "IELTS", "content_area": ielts_area,
        "skill": "ielts.reading.true_false_not_given", "task_type": "ielts_true_false_not_given",
        "answer_format": "multiple_choice_one", "question": "Statement: The archive retained uncertain dates in a separate field. Choose TRUE, FALSE or NOT GIVEN.",
        "choices": {"A": "TRUE", "B": "FALSE", "C": "NOT GIVEN"}, "answer": {"choice": "A"},
        "key_check": {"type": "reading_classification", "classification": "TRUE", "statement": "The archive retained uncertain dates in a separate field.",
                      "support_span": "The archive retained uncertain dates in a separate field while grouping related records by district."},
        "stimulus": {"type": "reading_text", "title": "Original archive passage", "passage": ielts_p},
        "solution": ["The passage explicitly states that uncertain dates were retained in a separate field."], "difficulty": "easy",
        "provenance": {"source": "original_template", "template": "ielts.reading.tfng.v1"}})
    ielts_items.append({"id": "ielts-read-ynng-01", "exam": "IELTS", "content_area": ielts_area,
        "skill": "ielts.reading.yes_no_not_given", "task_type": "ielts_yes_no_not_given",
        "answer_format": "multiple_choice_one", "question": "Statement about the writer's view: The writer predicts that funding for such projects will soon dwindle. Choose YES, NO or NOT GIVEN.",
        "choices": {"A": "YES", "B": "NO", "C": "NOT GIVEN"}, "answer": {"choice": "C"},
        "key_check": {"type": "reading_classification", "classification": "NOT GIVEN", "statement": "The writer predicts that funding for such projects will soon dwindle.",
                      "statement_terms": ["predicts", "funding", "dwindle"]},
        "stimulus": {"type": "reading_text", "title": "Original archive passage", "passage": ielts_p},
        "solution": ["The passage describes the catalogue, its review and a recommendation, but never mentions funding or any prediction about it, so the writer's view is NOT GIVEN."], "difficulty": "medium",
        "provenance": {"source": "original_template", "template": "ielts.reading.ynng.v1"}})
    ielts_items.append(matching("ielts-read-match-info-01", "IELTS", ielts_area, "ielts.reading.matching_information", "ielts_matching_information",
        "Match each detail to the group responsible for it.",
        "The archive volunteers checked each map's date and place name. The review team examined whether descriptions helped users find records. The project team recommended periodic review of the catalogue.",
        {"1": "verified the basic details of each map", "2": "assessed whether the descriptions were useful to searchers", "3": "advised that the catalogue be revisited from time to time"},
        {"A": "archive volunteers", "B": "review team", "C": "project team", "D": "visiting residents"}, {"1": "A", "2": "B", "3": "C"},
        {"1": "The archive volunteers checked each map's date and place name.", "2": "The review team examined whether descriptions helped users find records.", "3": "The project team recommended periodic review of the catalogue."}))
    ielts_items.append(matching("ielts-read-headings-01", "IELTS", ielts_area, "ielts.reading.matching_headings", "ielts_matching_headings",
        "Match each paragraph summary to its heading.",
        "Paragraph A: The team first listed the sources and checked their dates. Paragraph B: The final report compares the strengths and limits of the two methods. Paragraph C: Staff recommend repeating the check when new records arrive.",
        {"1": "Paragraph A", "2": "Paragraph B", "3": "Paragraph C"},
        {"A": "checked their dates", "B": "compares the strengths and limits of the two methods", "C": "repeating the check when new records arrive", "D": "a history of printing"},
        {"1": "A", "2": "B", "3": "C"},
        {"1": "The team first listed the sources and checked their dates.", "2": "The final report compares the strengths and limits of the two methods.", "3": "Staff recommend repeating the check when new records arrive."}))
    ielts_items.append(matching("ielts-read-features-01", "IELTS", ielts_area, "ielts.reading.matching_features", "ielts_matching_features",
        "Match each observation with the person or group that made it.",
        "Mira noted that the oldest maps had the least complete labels. Omar found that adding dates improved searches. The archive manager proposed a yearly review.",
        {"1": "The oldest maps had the least complete labels", "2": "Adding dates improved searches", "3": "A review should be held every year"},
        {"A": "Mira", "B": "Omar", "C": "archive manager", "D": "a visiting researcher"}, {"1": "A", "2": "B", "3": "C"},
        {"1": "Mira noted that the oldest maps had the least complete labels.", "2": "Omar found that adding dates improved searches.", "3": "The archive manager proposed a yearly review."}))
    ielts_items.append(matching("ielts-read-endings-01", "IELTS", ielts_area, "ielts.reading.matching_endings", "ielts_matching_sentence_endings",
        "Match each sentence beginning with the most suitable ending.",
        "Uncertain dates were kept visible so that users would not read estimates as confirmed facts. Records were sorted by district to make local searches easier. Staff scheduled a yearly review because new material continued to arrive.",
        {"1": "Uncertain dates were kept in the catalogue", "2": "Records were sorted by district", "3": "A review was scheduled each year"},
        {"A": "to make local searches easier", "B": "so that users would not read estimates as confirmed facts", "C": "because new material continued to arrive", "D": "to remove the oldest records"},
        {"1": "B", "2": "A", "3": "C"},
        {"1": "Uncertain dates were kept visible so that users would not read estimates as confirmed facts.", "2": "Records were sorted by district to make local searches easier.", "3": "Staff scheduled a yearly review because new material continued to arrive."}))
    ielts_items.append(text_entry("ielts-read-sentence-01", "IELTS", ielts_area, "ielts.reading.sentence_completion", "ielts_sentence_completion",
        "Complete the sentence: The archive grouped related records by ___.", ielts_p, "district", "The archive retained uncertain dates in a separate field while grouping related records by district."))
    ielts_items.append(text_completion("ielts-read-summary-01", "IELTS", ielts_area, "ielts.reading.summary_completion", "ielts_summary_completion",
        "Complete the summary with words from the passage: The archive grouped related records by (1) ____, and the project team recommends (2) ____ review of the catalogue.", ielts_p, ["district", "periodic"],
        ["The archive retained uncertain dates in a separate field while grouping related records by district.", "The project team recommends periodic review"], [["district"], ["periodic"]]))
    ielts_items.append(text_entry("ielts-read-diagram-01", "IELTS", ielts_area, "ielts.reading.diagram_labels", "ielts_diagram_label_completion",
        "A text-based process diagram shows the catalogue workflow. Complete the label: Group records by ___.", ielts_p, "district", "The archive retained uncertain dates in a separate field while grouping related records by district."))
    ielts_items.append(text_entry("ielts-read-short-01", "IELTS", ielts_area, "ielts.reading.short_answer", "ielts_short_answer",
        "What two details did volunteers check on each map? Answer using a short phrase.",
        "Volunteers first checked each map's date and place name. They then grouped related records by district.",
        "date and place name", "Volunteers first checked each map's date and place name.", aliases=["the date and place name"]))
    ielts_items.append(mc("ielts-read-multi-01", "IELTS", ielts_area, "ielts.reading.multiple_choice", "ielts_multiple_choice_multiple_answer",
        "Select TWO details that the passage reports about the archive's catalogue.", "uncertain dates in a separate field", ["removing every record that had an incomplete date", "grouping related records by district", "leaving the catalogue unreviewed once it was built"],
        ["The passage says the archive grouped records by district.", "The passage states that uncertain dates were retained."], stimulus={"type": "reading_text", "title": "Original archive passage", "passage": ielts_p}))
    # Replace multi-select's answer/key with two choices (the generic MC helper creates one; set explicit).
    multi = ielts_items[-1]
    multi["answer_format"] = "multiple_choice_multi"
    multi["answer"] = {"choices": [k for k, v in multi["choices"].items() if v in {"uncertain dates in a separate field", "grouping related records by district"}]}
    multi["key_check"] = {"type": "choice_set", "correct_texts": [multi["choices"][k] for k in multi["answer"]["choices"]]}
    append_bank("ielts_english", ielts_items)

    # TOEFL: add both remaining Reading task types. Listening/Writing/Speaking tasks are prompt/script banks.
    toefl_items = []
    daily = [
        ("toefl-daily-01", "A campus notice says the east entrance will close for repairs on Monday. Visitors should use the north entrance, which will remain open during normal hours. The repair work is expected to finish by Thursday afternoon.", "the north entrance", "Visitors should use the north entrance, which will remain open during normal hours.", ["the west entrance", "the loading bay", "the staff entrance"], "Which entrance should visitors use on Monday?"),
        ("toefl-daily-02", "A library message explains that study rooms may be reserved for up to two hours. Reservations can be made online or at the front desk. Unclaimed rooms are released fifteen minutes after the reservation begins.", "two hours", "study rooms may be reserved for up to two hours", ["one hour", "three hours", "four hours"], "What is the maximum reservation length?"),
        ("toefl-daily-03", "A laboratory notice asks students to return safety goggles to the marked cabinet after each session. Damaged equipment should be reported to the supervisor rather than placed back in storage.", "the marked cabinet", "return safety goggles to the marked cabinet after each session", ["the front office", "the equipment shop", "the reception desk"], "Where should students return safety goggles?"),
    ]
    for qid, p, val, support, wrong, prompt in daily:
        item = evidence_mc(qid, "TOEFL", "Reading", "toefl.reading.read_in_daily_life", "toefl_read_in_daily_life", prompt, p, val, support, wrong, title="Original daily-life notice")
        item["id"] = qid
        toefl_items.append(item)
    academic_p = "Urban wetlands can reduce the speed of surface runoff by allowing water to spread across shallow vegetated areas. Researchers studying three restored sites found that the wetland with the widest vegetated margin retained the greatest volume of water during the monitored storms. The authors caution that soil composition and storm intensity also influence retention, so width alone cannot predict performance at every site."
    for i, (prompt, val, support, wrong) in enumerate([
        ("Which factor was associated with the greatest water retention in the study?", "the widest vegetated margin", "the wetland with the widest vegetated margin retained the greatest volume of water", ["the deepest open channel", "the shortest monitoring period", "the highest surrounding buildings"]),
        ("Which additional factors do the authors say influence water retention?", "soil composition and storm intensity", "soil composition and storm intensity also influence retention", ["road width and traffic", "air temperature and wind speed", "plant height and leaf color"]),
        ("What limitation do the authors identify?", "width alone cannot predict performance at every site", "so width alone cannot predict performance at every site", ["the researchers did not monitor storms at any site", "all three sites shared identical soil and vegetation", "wetlands cannot retain any meaningful runoff"]),
    ]):
        toefl_items.append(evidence_mc(f"toefl-academic-{i+1:02d}", "TOEFL", "Reading", "toefl.reading.read_academic_passage", "toefl_read_academic_passage", prompt, academic_p, val, support, wrong, title="Original academic passage"))
    # Extend TOEFL manifest to declare every live reading task family.
    tf_manifest_path = ROOT / "cartridges/toefl_english/cartridge.json"
    tf_manifest = copy.deepcopy(BASE_MANIFESTS["toefl_english"])
    tf_manifest["version"] = "2026.11-coverage1"
    tf_manifest["name"] = "TOEFL English — Current-format starter bank"
    tf_manifest["skills"].update({
        "toefl.reading.read_in_daily_life": {"name": "Read in Daily Life", "content_area": "Reading"},
        "toefl.reading.read_academic_passage": {"name": "Read an Academic Passage", "content_area": "Reading"},
    })
    tf_manifest["answer_formats"] = sorted(set(tf_manifest["answer_formats"] + ["multiple_choice_one"]))
    write_json(tf_manifest_path, tf_manifest)
    append_bank("toefl_english", toefl_items)

    # Separate prompt/script pools for constructed-response and audio-dependent tasks.
    # These are prompts, not objective graded items; no band/scale score is returned by this seed bank.
    PROMPT_DIR = ROOT / "content" / "english_prompts"
    prompts = [
        # TOEFL current format
        {"id": "toefl-email-01", "exam": "TOEFL", "task_type": "write_an_email", "mode": "prompt_only", "requires_audio": False,
         "prompt": "A campus service has changed its opening hours, but the new schedule conflicts with a laboratory session you attend. Write an email to the service coordinator explaining the conflict and requesting a practical alternative."},
        {"id": "toefl-discussion-01", "exam": "TOEFL", "task_type": "academic_discussion", "mode": "prompt_only", "requires_audio": False,
         "prompt": "A professor asks whether universities should require all students to complete a community-based project before graduation. State your position, support it with a reason or example, and respond constructively to another student's view."},
        {"id": "toefl-repeat-01", "exam": "TOEFL", "task_type": "listen_and_repeat", "mode": "script_audio_pending", "requires_audio": True,
         "script": "Before the workshop begins, please leave your bags beside the registration desk."},
        {"id": "toefl-interview-01", "exam": "TOEFL", "task_type": "take_an_interview", "mode": "prompt_audio_pending", "requires_audio": True,
         "prompt": "Describe a time when you had to learn a new skill quickly. Explain what you did first and what helped you improve."},
        # IELTS Academic/General Training Writing and Speaking
        {"id": "ielts-academic-task1-01", "exam": "IELTS", "task_type": "academic_writing_task1", "mode": "prompt_only", "requires_audio": False,
         "prompt": "The table below shows the percentage of household waste recycled in three towns in 2015, 2020 and 2025. Summarise the main features and make relevant comparisons. (Original synthetic data will be attached as a structured stimulus.)"},
        {"id": "ielts-academic-task2-01", "exam": "IELTS", "task_type": "academic_writing_task2", "mode": "prompt_only", "requires_audio": False,
         "prompt": "Some people think public libraries should focus on digital resources, while others believe printed collections remain essential. Discuss both views and give your opinion."},
        {"id": "ielts-general-task1-01", "exam": "IELTS", "task_type": "general_writing_task1_letter", "mode": "prompt_only", "requires_audio": False,
         "prompt": "You recently attended a course that was useful, but some course materials were difficult to access. Write a letter to the organiser describing the problem and suggesting how the materials could be improved."},
        {"id": "ielts-general-task2-01", "exam": "IELTS", "task_type": "general_writing_task2", "mode": "prompt_only", "requires_audio": False,
         "prompt": "Many cities are encouraging people to use public transport rather than private cars. What are the advantages and disadvantages of this approach?"},
        {"id": "ielts-speaking-p1-01", "exam": "IELTS", "task_type": "speaking_part1", "mode": "prompt_only", "requires_audio": False,
         "prompt": "Let's talk about learning. What subject did you most enjoy at school? How do you usually learn something new? Do you prefer studying alone or with other people?"},
        {"id": "ielts-speaking-p2-01", "exam": "IELTS", "task_type": "speaking_part2_cue_card", "mode": "prompt_only", "requires_audio": False,
         "prompt": "Describe a place where you go to concentrate. Say where it is, when you go there, what you do there, and explain why it helps you concentrate."},
        {"id": "ielts-speaking-p3-01", "exam": "IELTS", "task_type": "speaking_part3", "mode": "prompt_only", "requires_audio": False,
         "prompt": "Why do some people find it easier to concentrate in public places? How have digital devices changed people's ability to focus? Should schools teach concentration strategies?"},
        # ACT optional Writing
        {"id": "act-writing-01", "exam": "ACT", "task_type": "optional_writing_essay", "mode": "prompt_only", "requires_audio": False,
         "prompt": "A city is considering converting a little-used road lane into protected space for cyclists and pedestrians. Perspective 1: The change would make streets safer and encourage active travel. Perspective 2: The lane is needed for deliveries and emergency access. Perspective 3: The city should test the proposal on one route before expanding it. Develop your own perspective and analyze its relationship to at least one other perspective."},
        # GRE current AWA
        {"id": "gre-awa-issue-01", "exam": "GRE", "task_type": "analyze_an_issue", "mode": "prompt_only", "requires_audio": False,
         "prompt": "A society makes its greatest progress when it invests in public institutions rather than relying primarily on individual initiative. Write a response in which you discuss the extent to which you agree or disagree and explain your reasoning."},
    ]
    files["content/english_prompts/constructed_response_prompts.jsonl"] = _jsonl(prompts)

    # Scripts for listening tasks are deliberately not student-visible until genuine audio is generated.
    listening = [
        {"id": "ielts-listen-conversation-01", "exam": "IELTS", "task_type": "listening_conversation", "mode": "script_audio_pending", "requires_audio": True,
         "script": "Student: I need to change my laboratory booking. Coordinator: Certainly. The Tuesday session is full, but there is space on Thursday afternoon. Student: Thursday works. Should I update the online form? Coordinator: Yes, please update it before noon tomorrow."},
        {"id": "ielts-listen-map-01", "exam": "IELTS", "task_type": "listening_map_labelling", "mode": "script_audio_pending", "requires_audio": True,
         "script": "Enter the main building through the west door. The information desk is directly ahead. Turn right at the desk and continue past the lifts; the seminar room is the second door on your left."},
        {"id": "ielts-listen-note-01", "exam": "IELTS", "task_type": "listening_note_completion", "mode": "script_audio_pending", "requires_audio": True,
         "script": "The field visit will take place on Friday, 14 June. Participants should meet at the north gate at 8:30 a.m. The group will return by 4 p.m. Lunch is provided, but participants should bring a reusable water bottle."},
        {"id": "toefl-listen-response-01", "exam": "TOEFL", "task_type": "listen_and_choose_a_response", "mode": "script_audio_pending", "requires_audio": True,
         "script": "Would you mind sending me the updated schedule before the meeting?"},
        {"id": "toefl-listen-conversation-01", "exam": "TOEFL", "task_type": "listen_to_a_conversation", "mode": "script_audio_pending", "requires_audio": True,
         "script": "Student: I cannot access the journal article. Librarian: Your account may need to be renewed. Student: Can I do that online? Librarian: Yes, use the renewal link in the library portal."},
        {"id": "toefl-listen-announcement-01", "exam": "TOEFL", "task_type": "listen_to_an_announcement", "mode": "script_audio_pending", "requires_audio": True,
         "script": "The chemistry lecture will begin in Room 204 instead of Room 108. The change is due to maintenance in the main lecture hall."},
        {"id": "toefl-listen-talk-01", "exam": "TOEFL", "task_type": "listen_to_an_academic_talk", "mode": "script_audio_pending", "requires_audio": True,
         "script": "In ecology, a keystone species has an effect on its environment that is unusually large relative to its abundance. Removing such a species can alter food webs and change habitat structure."},
    ]
    files["content/english_prompts/listening_scripts_audio_pending.jsonl"] = _jsonl(listening)

    # GRE: rebuilt reading (entailment_v2), blanks_v2 Text Completion and the select-in-passage type.
    from prepzy_check.english_read_gre import _SELECT_SEGMENTS, gre_reading
    from prepzy_check.english_grow_gre import gre_more_reading
    from prepzy_check.english_reading import uniquify_questions as _uq
    gre_items = _uq(gre_reading() + gre_more_reading())
    gre_items.append(passage_select("gre-rc-select-01", "GRE", "Reading Comprehension", "gre.verbal.reading_comprehension", "gre_select_in_passage",
        "Select the sentence that provides direct evidence that the result was independently replicated.", _SELECT_SEGMENTS, "S2", "independent instrument"))
    # v0.16: 90 more GRE Verbal items (multi-blank TC, Sentence Equivalence, eight five-question RC sets)
    from prepzy_check.verbal_v16 import gre_verbal_v16
    gre_items += gre_verbal_v16()
    append_bank("gre_verbal", gre_items)

    # Task catalog: the product distinguishes deterministic practice, prompt-only and audio-pending work.
    catalog = {
        "version": "2026.11-coverage1",
        "policy": "No official questions copied or closely paraphrased. Prompt-only and audio-pending tasks are not scored as exam results.",
        "exams": {
            "SAT": {"cartridges": ["sat_math", "sat_rw"], "english": [
                "central_ideas", "command_of_evidence_text", "command_of_evidence_quantitative", "inferences",
                "words_in_context", "text_structure_and_purpose", "cross_text_connections", "rhetorical_synthesis",
                "transitions", "boundaries", "form_structure_and_sense"], "status": "objective starter bank; expand item volume and improve adaptive module fidelity"},
            "ACT": {"cartridges": ["act_math", "act_english"], "english": [
                "production_of_writing.topic_development", "production_of_writing.organization_unity_cohesion",
                "knowledge_of_language.precision_concision", "knowledge_of_language.style_tone",
                "conventions.sentence_formation", "conventions.punctuation", "conventions.usage",
                "reading.key_ideas_details", "reading.craft_structure", "reading.integration_of_knowledge_ideas",
                "optional_writing_essay"], "status": "English/Reading objective starter bank; writing prompt only"},
            "GRE": {"cartridges": ["gre_quant", "gre_verbal"], "english": [
                "reading_comprehension.single_select", "reading_comprehension.multiple_select", "reading_comprehension.select_in_passage",
                "text_completion.one_blank", "text_completion.two_or_three_blanks", "sentence_equivalence", "analytical_writing.analyze_an_issue"],
                "status": "objective starter bank; GRE AWA prompt only"},
            "GMAT": {"cartridges": ["gmat_quant", "gmat_di", "gmat_verbal"], "english": [
                "reading_comprehension.main_idea", "reading_comprehension.detail", "reading_comprehension.inference",
                "reading_comprehension.logical_structure", "reading_comprehension.application", "critical_reasoning.assumption",
                "critical_reasoning.strengthen", "critical_reasoning.weaken", "critical_reasoning.evaluate",
                "critical_reasoning.flaw", "critical_reasoning.method", "critical_reasoning.paradox"],
                "status": "objective starter bank; current Focus verbal types only (no legacy Sentence Correction)"},
            "IELTS": {"cartridges": ["ielts_english"], "english": [
                "reading.multiple_choice", "reading.true_false_not_given", "reading.yes_no_not_given", "reading.matching_information",
                "reading.matching_headings", "reading.matching_features", "reading.matching_sentence_endings",
                "reading.sentence_completion", "reading.summary_note_table_completion", "reading.diagram_label_completion",
                "reading.short_answer", "listening.multiple_choice", "listening.matching", "listening.map_labelling",
                "listening.form_note_table_flowchart_completion", "listening.short_answer", "writing.academic_task1",
                "writing.academic_task2", "writing.general_task1_letter", "writing.general_task2",
                "speaking.part1", "speaking.part2_cue_card", "speaking.part3"],
                "status": "Reading objective starter bank; listening scripts awaiting audio; writing/speaking prompt bank only"},
            "TOEFL": {"cartridges": ["toefl_english"], "english": [
                "reading.complete_the_words", "reading.read_in_daily_life", "reading.read_an_academic_passage",
                "listening.listen_and_choose_a_response", "listening.conversation", "listening.announcement", "listening.academic_talk",
                "writing.build_a_sentence", "writing.write_an_email", "writing.academic_discussion",
                "speaking.listen_and_repeat", "speaking.take_an_interview"],
                "status": "Complete the Words, Build a Sentence and Reading live; listening scripts awaiting audio; writing/speaking prompts not calibrated"}
        }
    }
