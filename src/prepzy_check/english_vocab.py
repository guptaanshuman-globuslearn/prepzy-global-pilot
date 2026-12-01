"""GRE Verbal vocabulary-in-context items: Text Completion and Sentence Equivalence.

Each stem carries a context clue strong enough that exactly one word (or one synonym pair) fits;
every wrong option names why it fails (opposite to the clue, wrong strength, or unrelated).
"""
from __future__ import annotations

from typing import Any

from prepzy_check.english_items import choice_item, multi_item

_TC = "eng.gre.tc."
_SE = "eng.gre.se."
_OPP, _TONE, _CTX = _TC + "opposite_meaning", _TC + "tone_mismatch", _TC + "ignores_context"
_DIFF = ("easy", "medium", "hard")

# (stem, key, [(wrong, misconception, why)], corrected step)
_TEXT_COMPLETION = [
    ("Because the field notes were incomplete, the historian treated the proposed explanation as ___ rather than established fact.",
     "tentative",
     [("conclusive", _OPP, "'conclusive' means settled, the reverse of what 'incomplete' notes and 'rather than established fact' signal."),
      ("routine", _CTX, "'routine' says nothing about how certain the explanation is, which is what the clause contrasts with 'established fact'."),
      ("ornamental", _CTX, "'ornamental' concerns decoration; the sentence is about how well supported the explanation is."),
      ("irrelevant", _TONE, "'irrelevant' dismisses the explanation outright, while the clue only says it is not yet established.")],
     "Incomplete notes mean the explanation is unproven, so the historian held it 'tentatively'."),
    ("The engineer's report was praised for its ___: every measurement was documented and each calculation could be reproduced.",
     "precision",
     [("brevity", _CTX, "'brevity' means shortness; documenting every measurement points to detail, not a short report."),
      ("ambiguity", _OPP, "'ambiguity' is the opposite of a report whose calculations can be reproduced exactly."),
      ("novelty", _CTX, "'novelty' concerns newness; the colon explains exactness and reproducibility."),
      ("humor", _CTX, "'humor' has no link to documented measurements and reproducible calculations.")],
     "The colon clause describes exact, repeatable work, which is 'precision'."),
    ("Although the initial results appeared dramatic, the researchers adopted a ___ tone and avoided making claims beyond the data.",
     "measured",
     [("triumphant", _OPP, "'Although' sets up a contrast with 'dramatic', but 'triumphant' matches the dramatic results instead of contrasting."),
      ("dismissive", _TONE, "'dismissive' is far stronger than the clue: the researchers were restrained, not scornful of their results."),
      ("impatient", _CTX, "Nothing in the sentence suggests impatience; the clue is about restraint."),
      ("speculative", _OPP, "'speculative' means going beyond the evidence, which 'avoided making claims beyond the data' rules out.")],
     "The contrast with 'dramatic' and the restraint clause point to a 'measured' tone."),
    ("The policy was not abandoned; instead, it was ___ to address the problems identified during the trial.",
     "revised",
     [("repeated", _CTX, "'repeated' keeps the policy alive but would not address the problems the trial found."),
      ("concealed", _CTX, "'concealed' hides the policy, which has no link to addressing problems."),
      ("ignored", _OPP, "'ignored' contradicts 'to address the problems' and also suggests abandonment."),
      ("celebrated", _CTX, "'celebrated' praises the policy and does nothing to fix the problems the trial identified.")],
     "Keeping a policy while fixing its problems means it was 'revised'."),
    ("The curator rejected the proposed date because the label was ___ with the handwriting style found in later documents.",
     "inconsistent",
     [("identical", _OPP, "'identical' would support, not defeat, a link to later documents, so it cannot be a reason to reject the date."),
      ("compatible", _OPP, "'compatible' signals agreement; the curator rejected the date because the evidence disagreed."),
      ("familiar", _CTX, "'familiar with' does not describe a relation between a label and a handwriting style."),
      ("parallel", _CTX, "'parallel' suggests similarity, which would not give the curator a reason to reject the date.")],
     "Rejecting a date because of a handwriting mismatch means the label was 'inconsistent' with it."),
    ("The speaker's argument depended on a ___ distinction between correlation and causation, one that most listeners failed to notice.",
     "subtle",
     [("obvious", _OPP, "'obvious' contradicts 'most listeners failed to notice'."),
      ("irrelevant", _OPP, "'irrelevant' contradicts 'depended on': the argument could not rest on an irrelevant distinction."),
      ("reckless", _CTX, "'reckless' describes careless behaviour, not how noticeable a distinction is."),
      ("temporary", _CTX, "'temporary' concerns duration; the clue is about how easily the distinction is missed.")],
     "A distinction that most listeners missed is 'subtle'."),
    ("The committee requested a ___ account that acknowledged both the benefits and the limitations of the plan.",
     "balanced",
     [("partisan", _OPP, "'partisan' means one-sided, the reverse of an account covering both benefits and limitations."),
      ("fragmentary", _CTX, "'fragmentary' means incomplete; the clause asks for coverage of both sides, not for gaps."),
      ("evasive", _OPP, "'evasive' means avoiding issues, but the account was to acknowledge limitations openly."),
      ("lavish", _CTX, "'lavish' concerns richness or extravagance, not whether both sides are presented.")],
     "An account covering benefits and limitations is 'balanced'."),
    ("Far from being ___, the new procedure required careful preparation and repeated checks.",
     "straightforward",
     [("laborious", _OPP, "'Far from being laborious' would deny effort, but careful preparation and repeated checks show effort."),
      ("demanding", _OPP, "'Far from being demanding' contradicts the demanding preparation the sentence describes."),
      ("meticulous", _OPP, "'Far from being meticulous' contradicts 'careful preparation and repeated checks'."),
      ("complicated", _TONE, "'Far from being complicated' would deny complexity, but the sentence goes on to describe a procedure needing great care.")],
     "'Far from' introduces the opposite of 'required careful preparation': the procedure was not 'straightforward'."),
    ("The biologist's conclusion remained ___ because only one season of observations was available.",
     "provisional",
     [("permanent", _OPP, "'permanent' means fixed, but one season of data is too little to fix a conclusion."),
      ("universal", _TONE, "'universal' overstates: one season cannot support a conclusion that holds everywhere."),
      ("unrelated", _CTX, "'unrelated' says the conclusion had no connection to the observations, which is not what the clue says."),
      ("inevitable", _TONE, "'inevitable' claims the conclusion was bound to hold, far stronger than a single season can show.")],
     "Limited data leave a conclusion open to revision: 'provisional'."),
    ("The map's faded markings made the boundary difficult to ___ without consulting the original survey.",
     "interpret",
     [("decorate", _CTX, "'decorate' concerns ornament; faded markings make the boundary hard to read, not hard to beautify."),
      ("discard", _CTX, "'discard' would be a choice about throwing the map away, not a difficulty caused by fading."),
      ("accelerate", _CTX, "'accelerate' means to speed up and has no link to reading faded markings."),
      ("memorize", _CTX, "'memorize' does not follow from faded markings; the original survey is needed to read them.")],
     "Faded markings make a boundary hard to read, that is, to 'interpret'."),
    ("The author uses the final paragraph to ___ the limits of the study, noting what the data cannot show, rather than to introduce a new result.",
     "acknowledge",
     [("dismiss", _OPP, "'dismiss' contradicts 'noting what the data cannot show', which takes the limits seriously."),
      ("conceal", _OPP, "'conceal' is the reverse of noting openly what the data cannot show."),
      ("invent", _CTX, "'invent' would create a new result, which the sentence says the paragraph does not do."),
      ("contradict", _CTX, "'contradict' implies the paragraph argues against the limits, but it notes them.")],
     "Openly noting what the data cannot show is to 'acknowledge' the limits."),
    ("The proposal gained support because its expected benefits were ___ with the available budget.",
     "compatible",
     [("incompatible", _OPP, "'incompatible' would be a reason to withhold support, not to gain it."),
      ("unrelated", _OPP, "'unrelated' means no connection, which would not explain growing support."),
      ("uncertain", _CTX, "'uncertain' would not give a reason for support to grow."),
      ("unprecedented", _CTX, "'unprecedented' concerns novelty; the clause is about fit with the budget.")],
     "Benefits that fit the budget are 'compatible' with it, which explains the support."),
]

# (stem, pair, [(wrong, misconception, why)], corrected step)
_SENTENCE_EQUIVALENCE = [
    ("Having been misled by earlier forecasts, the curator was ___ about announcing the discovery before the tests were complete.",
     ("wary", "cautious"),
     [("certain", _SE + "antonym_of_clue", "'certain' contradicts a curator who had been misled before and wanted the tests finished."),
      ("reckless", _SE + "antonym_of_clue", "'reckless' means acting without care, the reverse of waiting for the tests."),
      ("careless", _SE + "antonym_of_clue", "'careless' pairs naturally with 'reckless' but runs against holding back until the tests are complete."),
      ("formal", _SE + "no_partner", "'formal' is about manner, not about hesitation, and has no synonym among the options.")],
     "'wary' and 'cautious' both mean careful about acting, which suits a curator burned by earlier forecasts."),
    ("After a season of steady rain, water for the crops was ___, and the farmers no longer rationed it.",
     ("plentiful", "abundant"),
     [("scarce", _SE + "antonym_of_clue", "'scarce' contradicts 'no longer rationed': rationing responds to shortage."),
      ("limited", _SE + "antonym_of_clue", "'limited' pairs with 'scarce' but also contradicts the end of rationing."),
      ("fragile", _SE + "no_partner", "'fragile' describes things that break easily, not a quantity of water."),
      ("recent", _SE + "no_partner", "'recent' concerns timing, and nothing in the clue is about when the water arrived.")],
     "'plentiful' and 'abundant' both mean there was more than enough, which explains the end of rationing."),
    ("Because the instructions used undefined terms and skipped key steps, most readers found them ___.",
     ("unclear", "obscure"),
     [("accurate", _SE + "antonym_of_clue", "'accurate' says nothing about readability, and undefined terms count against it."),
      ("famous", _SE + "no_partner", "'famous' is about reputation and has no synonym among the options."),
      ("ordinary", _SE + "no_partner", "'ordinary' means typical and does not follow from undefined terms and skipped steps."),
      ("obvious", _SE + "antonym_of_clue", "'obvious' means easy to see, the opposite of instructions readers could not follow.")],
     "Undefined terms and missing steps make instructions 'unclear' or 'obscure'."),
    ("The editor asked for a ___ summary: no more than two sentences, with nothing repeated.",
     ("concise", "brief"),
     [("lengthy", _SE + "antonym_of_clue", "'lengthy' contradicts the limit of two sentences."),
      ("rigid", _SE + "no_partner", "'rigid' means inflexible and has no synonym among the options."),
      ("confusing", _SE + "no_partner", "'confusing' is not what a two-sentence limit with no repetition describes."),
      ("decorative", _SE + "no_partner", "'decorative' concerns ornament; the colon clause is about length and economy.")],
     "A two-sentence limit with nothing repeated describes a 'concise' or 'brief' summary."),
    ("Unsure that the plan would work, the board was ___ to approve the full budget and asked for a smaller trial first.",
     ("reluctant", "hesitant"),
     [("eager", _SE + "antonym_of_clue", "'eager' contradicts a board that asked for a smaller trial first."),
      ("hostile", _SE + "no_partner", "'hostile' is far stronger than the board's mild request for a trial."),
      ("skillful", _SE + "no_partner", "'skillful' concerns ability and does not explain the board's attitude toward the budget."),
      ("certain", _SE + "antonym_of_clue", "'certain' contradicts 'Unsure that the plan would work'.")],
     "Being unsure and asking for a trial shows the board was 'reluctant' or 'hesitant'."),
    ("The new casing proved ___: it survived repeated drops without a single crack.",
     ("resilient", "durable"),
     [("fragile", _SE + "antonym_of_clue", "'fragile' means easily broken, which the casing's survival rules out."),
      ("temporary", _SE + "antonym_of_clue", "'temporary' suggests a short life, but survival of repeated drops suggests lasting strength."),
      ("distant", _SE + "no_partner", "'distant' concerns space and has no link to surviving drops."),
      ("narrow", _SE + "no_partner", "'narrow' describes width, not toughness.")],
     "Surviving repeated drops without a crack shows the casing was 'resilient' and 'durable'."),
    ("Because the judge had no connection to either team, her ruling was widely seen as ___.",
     ("impartial", "unbiased"),
     [("prejudiced", _SE + "antonym_of_clue", "'prejudiced' means biased, the opposite of a judge with no connection to either team."),
      ("uncertain", _SE + "no_partner", "'uncertain' concerns confidence, not fairness."),
      ("polite", _SE + "no_partner", "'polite' concerns manners and does not follow from having no connection to the teams."),
      ("inactive", _SE + "no_partner", "'inactive' describes lack of action, but the judge did rule.")],
     "No connection to either team makes a ruling 'impartial' and 'unbiased'."),
    ("Although not yet proven, the explanation was ___, since it fit every observation recorded so far.",
     ("credible", "plausible"),
     [("impossible", _SE + "antonym_of_clue", "'impossible' contradicts an explanation that fits every observation."),
      ("unlikely", _SE + "antonym_of_clue", "'unlikely' pairs with 'impossible' but also contradicts the clause about fitting every observation."),
      ("irrelevant", _SE + "no_partner", "'irrelevant' says the explanation does not matter, which is not what fitting the observations shows."),
      ("unusual", _SE + "no_partner", "'unusual' concerns rarity, not whether the explanation is believable.")],
     "Fitting every observation makes an unproven explanation 'credible' or 'plausible'."),
    ("The witness could not give a time, a place or a description, so her account remained ___.",
     ("imprecise", "vague"),
     [("accurate", _SE + "antonym_of_clue", "'accurate' contradicts an account that lacked a time, a place and a description."),
      ("specific", _SE + "antonym_of_clue", "'specific' is the reverse of an account with no time, place or description."),
      ("direct", _SE + "no_partner", "'direct' is about frankness, not about missing details."),
      ("complete", _SE + "antonym_of_clue", "'complete' contradicts an account that was missing three basic details.")],
     "An account with no time, place or description is 'imprecise' or 'vague'."),
    ("Unlike the routine designs that came before it, the architect's proposal was strikingly ___.",
     ("innovative", "original"),
     [("common", _SE + "antonym_of_clue", "'common' contradicts 'Unlike the routine designs'."),
      ("outdated", _SE + "no_partner", "'outdated' means old-fashioned, which the contrast with earlier designs does not support."),
      ("routine", _SE + "antonym_of_clue", "'routine' repeats the word the sentence uses for the earlier designs; 'Unlike' says this one was not routine."),
      ("conventional", _SE + "antonym_of_clue", "'conventional' means ordinary, the opposite of 'strikingly' different from routine designs.")],
     "'Unlike the routine designs' signals that the proposal was 'innovative' and 'original'."),
]


def gre_text_completion() -> list[dict[str, Any]]:
    out = []
    for i, (stem, key, wrongs, fix) in enumerate(_TEXT_COMPLETION, 1):
        out.append(choice_item(
            f"gre-tc-{i:03d}", "GRE", "Text Completion", "gre.verbal.text_completion", "text_completion",
            stem, key, wrongs, [fix, "Predict the missing word from the clue before reading the options."],
            difficulty=_DIFF[i % 3], template="gre.text_completion.original.v2", letters="ABCDE"))
    return out


def gre_sentence_equivalence() -> list[dict[str, Any]]:
    out = []
    prefix = "Select the TWO choices that best complete the sentence with equivalent meanings: "
    for i, (stem, pair, wrongs, fix) in enumerate(_SENTENCE_EQUIVALENCE, 1):
        out.append(multi_item(
            f"gre-se-{i:03d}", "GRE", "Sentence Equivalence", "gre.verbal.sentence_equivalence",
            "sentence_equivalence", prefix + stem, pair, wrongs,
            [fix, "Both selected words must fit the sentence and give it the same meaning."],
            key_check={"type": "synonym_pair", "pair": list(pair)}, difficulty=_DIFF[i % 3],
            template="gre.sentence_equivalence.original.v2"))
    return out
