"""ACT English items (original): topic development, organization, precision, style, sentence
formation, punctuation and usage. Every wrong option names a misconception and explains itself."""
from __future__ import annotations

from typing import Any

from prepzy_check.english_items import choice_item

_DIFF = ("easy", "medium", "hard")
_TOP = "eng.act.topic.off_focus"
_ORG = "eng.act.org.misplaced_transition"
_WORDY = "eng.act.precision.wordy"
_VAGUE = "eng.act.precision.vague_word"
_REG = "eng.act.style.register_shift"
_JARGON = "eng.act.style.jargon"
_WORD = "eng.act.usage.word_confusion"
_PROX = "eng.act.usage.neither_nor_proximity"
_SPL, _FUS, _FRAG = ("eng.sat.boundary.comma_splice", "eng.sat.boundary.fused_sentence",
                     "eng.sat.boundary.fragment_as_sentence")
_DBL = "eng.sat.boundary.double_conjunction"
_PU = "eng.sat.punct."
_AG = "eng.sat.agreement."
_TN = "eng.sat.tense."

# (skill suffix, area index, task_type, stem, key, [(wrong, misconception, why)], corrected step)
_AREAS = ["Production of Writing", "Knowledge of Language", "Conventions of Standard English"]

_ENGLISH: list[tuple[str, int, str, str, str, list[tuple[str, str, str]], str]] = [
    ("topic_development", 0, "topic_development",
     "A paragraph explains how a new water-monitoring device works. The writer wants to add one sentence that develops that explanation. Which choice best accomplishes this?",
     "The device records the water level at set intervals and stores each reading.",
     [("The research building that houses the monitoring device was opened in 1998.", _TOP, "The opening year of the building is background about the site, not about how the device works."),
      ("Several members of the team have monitored water for more than a decade.", _TOP, "The team's experience tells us about the people, not about the device's operation."),
      ("The device is housed in a gray metal case about the size of a lunchbox.", _TOP, "The case describes the device's appearance, but the paragraph's focus is how it works.")],
     "Only the sentence about recording and storing readings explains how the device works."),
    ("topic_development", 0, "topic_development",
     "A paragraph argues that community gardens improve neighbours' access to fresh produce. Which detail best supports that claim?",
     "Each week the garden gives seasonal vegetables to nearby households.",
     [("The garden's fence was painted green last spring by a group of volunteers.", _TOP, "The fence colour has nothing to do with whether neighbours can get fresh produce."),
      ("The garden sits two blocks from a bus stop on the main road.", _TOP, "Being near a bus stop concerns transport, not whether households receive vegetables."),
      ("Volunteers keep the garden's tools in a shed behind the south fence.", _TOP, "Where the tools are stored says nothing about access to produce.")],
     "Giving vegetables to nearby households is the only detail that shows improved access."),
    ("topic_development", 0, "topic_development",
     "A writer wants to explain why a survey included several age groups. Which sentence best develops that purpose?",
     "Including several age groups let the team compare responses across generations.",
     [("The survey forms were printed on blue paper by a local firm.", _TOP, "The paper colour does not explain why age groups were included."),
      ("The team met in a city library to plan the survey over several weeks.", _TOP, "The meeting place tells where planning happened, not why age groups mattered."),
      ("Responses were collected over a period of six weeks, mostly by mail.", _TOP, "The collection period is a procedural detail unrelated to the purpose of using several age groups.")],
     "Comparing responses across generations is the purpose the writer wants explained."),
    ("organization", 0, "organization_cohesion",
     "Which sentence provides the clearest transition from a description of a problem to a description of its solution?",
     "To address the delay, the library introduced a reservation system for popular books.",
     [("The library was built next to a park in the 1960s and renovated in 1990.", _TOP, "Where the library was 'built next to a park' is background about the site; it neither names the problem nor moves toward a solution."),
      ("Many of the library's books have colourful covers that attract young readers.", _TOP, "Book covers have no connection to the delay being solved."),
      ("Delays are frustrating for patrons who have little time to spare each day.", _ORG, "'Delays are frustrating' only keeps describing the problem; it does not turn to a solution, which is what the transition must do.")],
     "'To address the delay' links the problem to the new reservation system, the solution."),
    ("organization", 0, "organization_cohesion",
     "Which sequence best organizes a paragraph explaining a laboratory procedure?",
     "State the goal, describe the preparation, explain the procedure, then report the result.",
     [("Describe the procedure, then state the goal, then describe the preparation, then report the result.", _ORG, "Stating the goal after the procedure leaves readers without a reason for the steps they have just read."),
      ("Report the result, then describe the preparation, then state the goal, then explain the procedure.", _ORG, "Reporting the result first removes the build-up, and the goal comes too late to frame it."),
      ("Explain the procedure, report the result, then state the goal, then describe the preparation.", _ORG, "Preparation must come before the procedure it makes possible, not after the result.")],
     "The goal frames the paragraph, preparation precedes the procedure, and the result comes last."),
    ("organization", 0, "organization_cohesion",
     "A paragraph describes three stages of a field survey. Which sentence best introduces the last stage?",
     "Finally, the team compared the new readings with archived measurements.",
     [("Meanwhile, another group prepared the equipment for the second day.", _ORG, "'Meanwhile' signals something happening at the same time, not a last stage."),
      ("For example, the team labelled each container before sealing it.", _ORG, "'For example' introduces an illustration, not the next stage of a sequence."),
      ("Earlier, the team had chosen a location for the survey after a site visit.", _ORG, "'Earlier' points back to a previous stage, so it cannot introduce the last one.")],
     "'Finally' signals the last stage of a sequence."),
    ("precision_concision", 1, "precision_concision",
     "Which choice is the most concise without changing the meaning of the original? 'The team made a decision to revise the schedule.'",
     "The team decided to revise the schedule.",
     [("A decision was made by the team to revise the schedule.", _WORDY, "The passive 'A decision was made by the team' takes more words to say what 'decided' says."),
      ("After some discussion, the team made a decision to revise the schedule.", _WORDY, "It adds 'After some discussion', which changes the meaning, and keeps the wordy 'made a decision'."),
      ("The team came to a decision involving the revision of the schedule.", _WORDY, "'came to a decision involving the revision of' turns two simple verbs into a long noun phrase.")],
     "'decided to revise' replaces 'made a decision to revise' with no loss of meaning."),
    ("precision_concision", 1, "precision_concision",
     "Which word most precisely completes the sentence? 'The analyst ___ the difference between the two samples by calculating it as exactly 12 percent.'",
     "quantified",
     [("mentioned", _VAGUE, "'mentioned' says only that the difference was brought up; the sentence says it was measured as 12 percent."),
      ("touched on", _VAGUE, "'touched on' implies a brief reference, which does not fit an exact calculation."),
      ("went into", _VAGUE, "'went into' is vague about what was done with the difference; 'quantified' states that it was measured.")],
     "Calculating a difference as an exact percentage is to 'quantify' it."),
    ("precision_concision", 1, "precision_concision",
     "Which choice avoids unnecessary repetition? 'The final outcome of the trial was unexpected.'",
     "The trial's outcome was unexpected.",
     [("The final end result of the trial was unexpected.", _WORDY, "'final', 'end' and 'result' all repeat the idea of an outcome."),
      ("The trial's outcome at its conclusion was unexpected.", _WORDY, "'at its conclusion' repeats what 'outcome' already means."),
      ("The outcome in the end of the trial was unexpected.", _WORDY, "'in the end' says again that the outcome came last.")],
     "'Outcome' already implies the end, so 'The trial's outcome' is enough."),
    ("style_tone", 1, "style_tone",
     "A scientific report uses a formal, neutral tone. Which sentence best maintains that tone?",
     "The measurements indicate a modest increase under the tested conditions.",
     [("The numbers went up a little, which was kind of cool to see on the screen.", _REG, "'kind of cool' and 'went up a little' are casual and evaluative, breaking a formal report's tone."),
      ("The readings were totally amazing, and everyone in the lab loved them.", _REG, "'totally amazing' is emotional slang, not neutral reporting."),
      ("The results prove the device is awesome and better than anything else.", _REG, "'awesome' is slang, and 'prove' overclaims for a neutral report.")],
     "Only the first sentence reports the finding in measured, formal wording."),
    ("style_tone", 1, "style_tone",
     "Which sentence keeps the tone consistent in a formal notice?",
     "Applicants should submit the completed form before the stated deadline.",
     [("Don't forget to get that paperwork done by next week, okay?", _REG, "'Don't forget' and 'okay?' are chatty, which clashes with a formal notice."),
      ("Just toss the form in whenever you can, no big deal if it's late.", _REG, "'Just toss the form in' is casual and ignores the deadline a notice should state."),
      ("People had better send the form soon, or they will miss out on it.", _REG, "'People had better' and 'soon' are informal and vague for a formal notice.")],
     "A formal notice addresses 'Applicants' and states the deadline plainly."),
    ("style_tone", 1, "style_tone",
     "A paragraph is written for a general audience. Which sentence is clearest for those readers?",
     "The device stores each measurement for later review.",
     [("The mechanism operationalizes recorded metrics for future appraisal.", _JARGON, "'operationalizes recorded metrics' and 'appraisal' are heavy jargon for a general reader."),
      ("The apparatus effectuates data retention for subsequent inspection.", _JARGON, "'effectuates data retention' is needlessly technical for a general audience."),
      ("The instrument's functionality is oriented toward data persistence.", _JARGON, "'functionality is oriented toward data persistence' is abstract and wordy for readers outside the field.")],
     "Plain verbs such as 'stores' and 'review' suit a general audience."),
    ("sentence_formation", 2, "sentence_formation",
     "Which choice is a complete, correctly formed sentence?",
     "Although the road was closed, the survey continued on the eastern route.",
     [("Although the road was closed, the survey on the eastern route.", _FRAG, "Without a verb for 'the survey', this is still a dependent clause plus a noun phrase."),
      ("The road was closed, the survey continued on the eastern route.", _SPL, "'The road was closed' and 'the survey continued' are two complete sentences joined only by a comma."),
      ("Although the road was closed. The survey continued on the eastern route.", _FRAG, "The period leaves 'Although the road was closed' as a fragment.")],
     "A dependent clause with 'Although' needs a main clause with its own verb: 'the survey continued'."),
    ("sentence_formation", 2, "sentence_formation",
     "Which choice avoids a comma splice?",
     "The archive closed early, so the researchers returned the next morning.",
     [("The archive closed early, the researchers returned the next morning.", _SPL, "'The archive closed early' and 'the researchers returned' are complete sentences, and a comma alone cannot join them."),
      ("The archive closed early the researchers returned the next morning.", _FUS, "Nothing separates 'early' from 'the researchers', so the sentences are fused."),
      ("The archive closed early, and because researchers returned the next morning.", _DBL, "'and because' stacks two connectors and leaves 'because researchers returned' without a clear main clause.")],
     "A comma plus the coordinating conjunction 'so' correctly joins the two clauses."),
    ("sentence_formation", 2, "sentence_formation",
     "Which choice correctly completes the sentence? 'The report, together with its appendices, ___ available online.'",
     "is",
     [("are", _AG + "nearest_noun", "'are' matches 'appendices', but 'together with its appendices' is an add-on and the subject is 'report'."),
      ("have been", _AG + "number_shift", "'have been' is plural; the subject 'report' is singular."),
      ("were", _AG + "tense_shift", "'were' is plural and past, but the subject 'report' is singular and the sentence is about availability now.")],
     "The subject is 'report' (singular), so the verb is 'is'."),
    ("punctuation", 2, "punctuation",
     "Which sentence punctuates the introductory phrase correctly?",
     "After the final review, the committee released its findings.",
     [("After the final review; the committee released its findings.", _PU + "semicolon_dependent", "'After the final review' cannot stand alone, so a semicolon cannot follow it."),
      ("After, the final review the committee released its findings.", _PU + "unneeded_comma", "The comma after 'After' splits the preposition from its object 'the final review'."),
      ("After the final review the committee, released its findings.", _PU + "unneeded_comma", "The comma after 'the committee' separates the subject from its verb 'released'.")],
     "An introductory phrase is followed by one comma before the main clause."),
    ("punctuation", 2, "punctuation",
     "Which choice correctly punctuates the nonessential phrase?",
     "The Harbor Bridge, which opened in 1932, still carries daily traffic.",
     [("The Harbor Bridge which opened in 1932 still carries daily traffic.", _PU + "missing_nonrestrictive", "'which opened in 1932' is extra information and needs commas on both sides."),
      ("The Harbor Bridge, which opened in 1932 still carries daily traffic.", _PU + "missing_nonrestrictive", "The comma before 'which opened in 1932' has no matching closing comma after '1932'."),
      ("The Harbor Bridge: which opened in 1932, still carries daily traffic.", _PU + "colon_after_incomplete", "'The Harbor Bridge' is not a complete clause, so a colon cannot follow it.")],
     "A nonessential 'which' clause is set off by a pair of commas."),
    ("punctuation", 2, "punctuation",
     "Which sentence uses a colon correctly?",
     "The team needed three supplies: labels, gloves, and sample jars.",
     [("The team needed three: supplies labels, gloves, and sample jars.", _PU + "colon_after_incomplete", "'The team needed three' is incomplete, so the colon interrupts the object 'supplies'."),
      ("The team needed: three supplies, labels, gloves, and sample jars.", _PU + "colon_after_incomplete", "A colon after the verb 'needed' separates it from its object."),
      ("The team: needed three supplies, labels, gloves, and sample jars.", _PU + "colon_after_incomplete", "A colon after the subject 'The team' splits it from its verb.")],
     "'The team needed three supplies' is a complete clause, so a colon may introduce the list."),
    ("usage", 2, "usage",
     "Which choice correctly completes the sentence? 'Neither the analyst nor the assistants ___ available.'",
     "are",
     [("is", _PROX, "'is' agrees with 'analyst', the first subject; with 'neither ... nor' the verb matches the closer subject, 'assistants'."),
      ("was", _PROX, "'was' agrees with the first subject 'analyst', but the closer subject 'assistants' is plural."),
      ("has been", _AG + "number_shift", "'has been' is singular, so it clashes with the nearer, plural subject 'assistants'.")],
     "With 'neither ... nor' the verb agrees with the nearer subject, 'assistants', so: 'are'."),
    ("usage", 2, "usage",
     "Which sentence uses the correct words and agreement?",
     "The principal reason for the delay was a missing permit.",
     [("The principle reason for the delay was a missing permit.", _WORD, "'principle' means a rule; the adjective meaning 'main' is 'principal'."),
      ("The principal reason for the delay were a missing permit.", _AG + "number_shift", "'were' is plural, but the subject 'reason' is singular."),
      ("The principle reasons for the delay was a missing permit.", _WORD, "'principle' is the wrong word for 'main', and plural 'reasons' does not agree with singular 'was'.")],
     "'Principal' means main, and the singular subject 'reason' takes 'was'."),
    ("usage", 2, "usage",
     "Which choice correctly completes the sentence? 'The revised guidelines ___ effect next month.'",
     "take",
     [("taking", _TN + "form_error", "'taking' is a participle and cannot be the main verb without a helping verb."),
      ("takes", _AG + "number_shift", "'takes' is singular, but the subject 'guidelines' is plural."),
      ("has took", _TN + "form_error", "'has took' mixes a helping verb with a past-tense form; the participle would be 'taken', and 'has' is singular besides.")],
     "Plural 'guidelines' takes the plural present verb 'take'."),
]


def act_english() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    counters: dict[str, int] = {}
    for i, (skill, area, task, stem, key, wrongs, fix) in enumerate(_ENGLISH):
        counters[task] = counters.get(task, 0) + 1
        out.append(choice_item(
            f"act-eng-{task}-{counters[task]:02d}", "ACT", _AREAS[area], f"act.english.{skill}", task,
            stem, key, wrongs, [fix, "Eliminate each option for the specific reason it fails, then confirm the key."],
            difficulty=_DIFF[i % 3], template=f"act.english.{task}.original.v2"))
    return out
