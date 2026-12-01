"""Named, item-specific traps for non-choice and legacy-format English items.

For choice items the trap ``answer`` is an option letter. For typed formats it is the canonical
wrong response string that ``practice.grade`` recognises: word completions joined by ``|``, word
orders as tile ids joined by ``,``, matching/multi-blank as ``k:V`` pairs joined by ``,`` (sorted
by key), single text answers as the lower-cased text, passage selections as the segment id.
"""
from __future__ import annotations

from typing import Any, Sequence

from prepzy_check import misconceptions


def _trap(answer: str, misc: str, why: str, step: str) -> dict[str, Any]:
    m = misconceptions.get(misc)
    if m is None:
        raise ValueError(f"unknown misconception {misc!r}")
    return {"answer": answer, "error_type": m.error_type, "why": why, "corrected_step": step,
            "misconception": misc}


def pairs_response(pairs: dict[str, str]) -> str:
    return ",".join(f"{k}:{str(v).upper()}" for k, v in sorted(pairs.items()))


# ------------------------------------------------------------------ TOEFL generated items
def toefl_complete_traps(item: dict[str, Any]) -> list[dict[str, Any]]:
    parts = item["answer"]["parts"]
    checks = item["key_check"]
    first = checks[0]
    last = checks[-1]
    retyped = "|".join(c["word"] for c in checks)
    rotated = "|".join(parts[1:] + parts[:1])
    step = f"Type only the missing letters of each word, in gap order; gap 1 is '{first['prefix']}' + '{first['suffix']}'."
    out = [_trap(retyped.casefold(), "eng.toefl.cloze.retyped_prefix",
                 f"Entering the whole word ('{first['word']}') instead of its missing letters ('{first['suffix']}') "
                 f"repeats the prefix '{first['prefix']}' already printed in gap 1, and the same slip repeats up to '{last['word']}'.", step)]
    if rotated != "|".join(parts):
        out.append(_trap(rotated.casefold(), "eng.toefl.cloze.gap_order_shift",
                         f"Answers are scored in gap order; shifting every answer one gap to the left puts '{parts[1]}' in gap 1, "
                         f"where '{first['word']}' needs '{parts[0]}', and the last gap ('{last['word']}') then receives '{parts[0]}'.", step))
    return out


def toefl_sentence_traps(item: dict[str, Any]) -> list[dict[str, Any]]:
    order = item["answer"]["order"]
    tiles = {k: v for k, v in item["choices"].items()}
    t1, t2, t3, t4 = (tiles[k] for k in order)
    step = f"Build the sentence in this order: {t1} {t2} {t3} {t4}"
    clause_last = list(order[1:]) + [order[0]]
    verb_first = [order[0], order[2], order[1], order[3]]
    return [
        _trap(",".join(clause_last), "eng.toefl.order.clause_misplaced",
              f"Moving the opening clause '{t1.rstrip(',')}' to the end leaves '{t2} {t3} {t4}' as the main clause and "
              f"turns the subordinate clause into an afterthought without its comma.", step),
        _trap(",".join(verb_first), "eng.toefl.order.verb_before_subject",
              f"Putting '{t3}' before '{t2}' places the verb phrase ahead of its subject, so '{t1} {t3} {t2} {t4}' "
              f"is not a grammatical statement.", step),
    ]


# ------------------------------------------------------------------ IELTS / GRE legacy items
_RD = "eng.reading.detail_substitution"
_CON = "eng.reading.contradicted"
_UNS = "eng.reading.unsupported"
_MATCH = "eng.ielts.matching.keyword_match"
_NG = "eng.ielts.tfng.not_given_confusion"

# id -> list of (response string or choice text, misconception, why). Choice-format items use the
# option TEXT here; ``attach_overlay_traps`` converts it to the keyed letter.
_OVERLAY: dict[str, list[tuple[str, str, str]]] = {
    "ielts-read-tfng-01": [
        ("FALSE", _NG, "The passage says the archive 'retained uncertain dates in a separate field', which agrees with the statement, so FALSE would need the passage to say the opposite."),
        ("NOT GIVEN", _NG, "The passage addresses uncertain dates directly in its third sentence, so the information is given and NOT GIVEN is wrong.")],
    "ielts-read-ynng-01": [
        ("YES", _NG, "A YES answer needs support in the passage, but it never mentions funding; its recommendation of periodic review concerns how new records may change the grouping, so nothing supports a prediction about money."),
        ("NO", _NG, "A NO answer needs the passage to say the opposite of the statement, but funding is not discussed at all, so the passage neither supports nor contradicts it.")],
    "gre-rc-multi-01": [
        ("The archive desk is staffed by two volunteers.", _CON, "The passage says the desk is staffed by 'two specialist librarians', so 'volunteers' contradicts it.")],
    "ielts-read-multi-01": [
        ("leaving the catalogue unreviewed once it was built", _CON, "The passage says 'A review found that users located requested maps more quickly', so the catalogue was reviewed after it was built."),
        ("removing every record that had an incomplete date", _CON, "The passage says the archive 'retained uncertain dates in a separate field', so incomplete information was kept, not eliminated.")],
}

# typed-format overlays: id -> list of (canonical wrong response, misconception, why)
_TYPED: dict[str, list[tuple[str, str, str]]] = {
    "ielts-read-match-info-01": [
        ("1:B,2:A,3:C", _MATCH, "Checking dates and place names is credited to the archive volunteers; the review team examined whether descriptions helped users, so prompts 1 and 2 are swapped."),
        ("1:A,2:C,3:B", _MATCH, "'Review' appears in both 'review team' and 'periodic review', but the project team made the recommendation and the review team judged the descriptions.")],
    "ielts-read-headings-01": [
        ("1:D,2:B,3:C", _UNS, "'a history of printing' is never mentioned; paragraph A is about listing the sources and checking their dates, which matches 'checked their dates'."),
        ("1:C,2:B,3:A", _MATCH, "Matching paragraph A to 'repeating the check when new records arrive' relies on the word 'check' only; paragraph A describes the first date check, and repeating it is paragraph C.")],
    "ielts-read-features-01": [
        ("1:B,2:A,3:C", _MATCH, "Mira noted that the oldest maps had the least complete labels, while Omar found that adding dates improved searches; the two names are swapped."),
        ("1:A,2:B,3:A", _MATCH, "Assigning the yearly review to Mira overlooks that the archive manager proposed it.")],
    "ielts-read-endings-01": [
        ("1:D,2:A,3:C", _UNS, "'to remove the oldest records' is not in the text; uncertain dates were kept so users would not mistake estimates for facts."),
        ("1:B,2:A,3:A", _MATCH, "Pairing the yearly review with 'to make local searches easier' matches on 'review' and 'searches' but the text gives 'because new material continued to arrive'.")],
    "ielts-read-sentence-01": [
        ("historical period", _RD, "'historical period' belongs to the finding about helpful descriptions; the grouping of related records was by 'district'.")],
    "ielts-read-summary-01": [
        ("historical|periodic", _RD, "The first gap is how records were grouped, which the passage gives as 'district', not 'historical'."),
        ("district|historical", _RD, "The second gap needs the kind of review the team recommends, 'periodic'; 'historical' belongs to the description of maps.")],
    "ielts-read-diagram-01": [
        ("place", _RD, "'place' is part of the date-and-place check; the workflow groups records by 'district'.")],
    "ielts-read-short-01": [
        ("place and historical period", _RD, "'historical period' belongs to the later finding about descriptions; volunteers checked each map's date and place name."),
        ("date and scale", _UNS, "'scale' is never mentioned; the passage says volunteers checked the date and place name.")],
    "gre-tc-multi-01": [
        ("1:B,2:A", "eng.gre.tc.opposite_meaning", "'permanent' contradicts 'cautious' and a small sample; blank 1 needs 'provisional'."),
        ("1:A,2:B", "eng.gre.tc.opposite_meaning", "'tentative' repeats the hedged mood of blank 1, but a larger study is needed before the finding is 'conclusive'.")],
    "gre-tc-multi-02": [
        ("1:B,2:A", "eng.gre.tc.opposite_meaning", "'definitive' contradicts a curator who was 'reluctant' and a faint watermark; blank 1 needs 'uncertain'."),
        ("1:A,2:B", "eng.gre.tc.opposite_meaning", "'implausible' contradicts new evidence that supported the date; blank 2 needs 'credible'.")],
    "gre-tc-three-blank-01": [
        ("1:B,2:B,3:A", "eng.gre.tc.opposite_meaning", "'certain' contradicts the small initial sample; blank 1 needs 'tentative'."),
        ("1:A,2:A,3:A", "eng.gre.tc.opposite_meaning", "'fragile' contradicts a replication that produced similar results; blank 2 needs 'robust'.")],
    "gre-rc-select-01": [
        ("S1", "eng.reading.wrong_scope", "S1 only introduces a debate; it does not report any replication."),
        ("S3", "eng.reading.wrong_scope", "S3 lists unresolved questions, which is the opposite of direct evidence that the result was replicated."),
        ("S4", "eng.reading.contradicted", "S4 describes a repetition with the same instrument that found a different pattern, so it is neither independent nor a replication of the result."),
        ("S5", "eng.reading.wrong_scope", "S5 raises doubt about the instrument; it reports no second measurement that agrees with the first.")],
}


def attach_overlay_traps(item: dict[str, Any]) -> None:
    """Attach legacy overlay traps (choice-text keyed or typed) when the item has none."""
    if item.get("traps"):
        return
    qid = item["id"]
    if qid in _OVERLAY:
        texts = {v: k for k, v in item["choices"].items()}
        step = item["solution"][0]
        item["traps"] = [_trap(texts[t], m, why, step) for t, m, why in _OVERLAY[qid]]
    elif qid in _TYPED:
        step = item["solution"][0]
        item["traps"] = [_trap(a.casefold() if item["answer_format"] in {"text_entry", "text_completion", "word_completion"} else a,
                               m, why, step) for a, m, why in _TYPED[qid]]


def add_format_traps(items: Sequence[dict[str, Any]]) -> None:
    for item in items:
        if item.get("traps"):
            continue
        fmt = item.get("answer_format")
        if fmt == "word_completion":
            item["traps"] = toefl_complete_traps(item)
        elif fmt == "word_order":
            item["traps"] = toefl_sentence_traps(item)
        else:
            attach_overlay_traps(item)
