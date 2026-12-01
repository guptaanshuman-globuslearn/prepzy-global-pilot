"""The mistake library: every known misconception, per skill, as data plus code.

This is the asset competitors cannot copy by calling the same LLM. Each misconception has:

  * an id that every flagged mistake is logged against (the skill profile and error notebook
    count by misconception, not just by skill),
  * templates (templates.py) compute where each wrong path leads for a question's parameters,
    so traps, distractors and benchmark cases are generated, never hand-typed,
  * a student-language explanation and a short remediation drill for the doubt solver.

Templates (templates.py) name the misconceptions that apply to them. Adding a misconception
here upgrades every templated question for that skill at once, and every benchmark case that
exercises it. Over time, misconceptions observed in real student work ("look again" cases
reviewed by a human) are added here, which turns more "look again" results into located traps.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Misconception:
    id: str
    skill: str
    error_type: str                 # concept | slip | misread | strategy
    name: str
    why: str                        # student language; may use {placeholders} from params
    corrected_step: str             # may use {placeholders}
    drill: tuple[str, ...] = field(default_factory=tuple)   # remediation prompts, in order

    @property
    def stage(self) -> str:
        """Where in the solving trajectory the mistake happens (read -> model -> formulate ->
        compute -> answer), after the cognitive-trajectory framing in ESTBOOK (arXiv
        2505.17056). The profile reports mistakes per stage: "sets up well, slips in
        arithmetic" needs different practice from "misreads what is asked"."""
        return STAGE.get(self.id, {"misread": "read", "concept": "model",
                                   "slip": "compute", "strategy": "answer"}[self.error_type])

    def render(self, params: dict) -> tuple[str, str]:
        return self.why.format(**params), self.corrected_step.format(**params)


_ALL = [
    # ---------------------------------------------------------------- Algebra
    Misconception(
        "lin.move_term_keeps_sign", "linear_equations_one_variable", "slip",
        "Moved a term across = without changing its sign",
        "{b} was added to {c} instead of subtracted when it moved across the = sign.",
        "{a}x = {c} - {b} = {c_minus_b}",
        ("What happens to +{b} when it moves to the other side of =?",
         "Solve {a}x + {b} = {c}: first write {a}x = ?")),
    Misconception(
        "lin.stopped_early", "linear_equations_one_variable", "strategy",
        "Stopped before isolating the variable",
        "The working stopped at {a}x = {c_minus_b}; the question asks for x, so divide by {a}.",
        "x = {c_minus_b}/{a} = {x}",
        ("The question asks for x. What is left to do after {a}x = {c_minus_b}?",)),
    Misconception(
        "sys.solved_other_variable", "linear_systems", "misread",
        "Answered with the other unknown",
        "That is the value of y; the question asks for x.",
        "x = {s} - {y} = {x}",
        ("Underline what the question asks for before you start.",
         "If x + y = {s} and y = {y}, what is x?")),
    Misconception(
        "exp.added_offset", "exponential_equations", "slip",
        "Added the offset instead of subtracting it",
        "From x + {k} = {n}, {k} was added instead of subtracted.",
        "x = {n} - {k} = {x}",
        ("Write {base}^(x + {k}) = {base}^{n}. What equation do the exponents give?",)),
    # ---------------------------------------------------------------- Advanced Math
    Misconception(
        "quad.factor_sign_flip", "quadratics", "concept",
        "Factor signs flipped, so the roots came out with the wrong signs",
        "The factors were written with the wrong signs: (x + {p})(x - {q}) gives roots -{p} and "
        "{q}, so the positive root was taken as {q} instead of {p}.",
        "(x - {p})(x + {q}) = 0, so x = {p} or x = -{q}",
        ("Expand (x - {p})(x + {q}). Does it match the equation?",
         "Which two numbers multiply to -{pq} and add to -{b}?")),
    # ---------------------------------------------------------------- PSDA / Arithmetic
    Misconception(
        "pct.wrong_base", "percentages", "concept",
        "Took the percent of the final amount instead of the original",
        "The {p}% was taken of the sale price (${s}) instead of the original price.",
        "{m}P = {s}",
        ("The price after {p}% off is what fraction of the original price P?",
         "Solve {m}P = {s}.")),
    Misconception(
        "pct.subtracted_again", "percentages", "concept",
        "Applied the discount to the sale price a second time",
        "The discount was taken off the sale price again; the sale price is already after the "
        "discount.",
        "{m}P = {s}",
        ("Is ${s} the price before or after the discount?",)),
    Misconception(
        "pctchg.new_as_base", "percent_change", "concept",
        "Divided the change by the new value instead of the original",
        "Percent change is measured against the original value ({a}), not the new one ({b}).",
        "({b} - {a}) / {a} × 100 = {answer}%",
        ("Percent change = change ÷ original. Which number is the original here?",)),
    Misconception(
        "mean.total_from_wrong_count", "center_spread", "concept",
        "Used the wrong count to rebuild the total from the mean",
        "The total of all {n} numbers is {n} × {m}; the working used {n_minus_1} × {m}.",
        "total = {n} × {m} = {total}",
        ("Mean × how many numbers = total. How many numbers are there in total?",)),
    # ---------------------------------------------------------------- Geometry
    Misconception(
        "pyth.added_legs", "right_triangles", "concept",
        "Added the legs instead of using the Pythagorean theorem",
        "The sides of a right triangle do not add: the diagonal is √({a}² + {b}²), not "
        "{a} + {b}.",
        "d² = {a}² + {b}² = {sum_sq}",
        ("Which theorem links the three sides of a right triangle?",
         "Compute {a}² + {b}².")),
    Misconception(
        "pyth.forgot_root", "right_triangles", "slip",
        "Forgot the square root at the end",
        "{sum_sq} is d², not d: take the square root.",
        "d = √{sum_sq} = {c}",
        ("d² = {sum_sq}. What is d?",)),
]

_ALL += [
    # ---------------------------------------------------------------- GMAT Data Sufficiency
    Misconception(
        "ds.combined_too_early", "data_sufficiency", "strategy",
        "Combined the statements before testing each alone",
        "Test each statement on its own first: one of them is already sufficient.",
        "{s1_alone}",
        ("Cover statement (2). Does statement (1) alone fix the value?",)),
    Misconception(
        "ds.missed_together", "data_sufficiency", "strategy",
        "Did not try the statements together",
        "Neither statement alone is enough, but together they fix the value.",
        "{together}",
        ("Write both statements as equations. How many unknowns, how many equations?",)),
    Misconception(
        "ds.overcounted_sufficiency", "data_sufficiency", "concept",
        "Treated an under-determined statement as sufficient",
        "One statement leaves the value open: it has more unknowns than equations.",
        "{s2_alone}",
        ("Can you find two different values that both satisfy that statement?",)),
]

_ALL += [
    # ---------------------------------------------------------------- English / verbal
    Misconception("eng.sat.agreement.nearest_noun", "sat.rw.subject_verb_agreement", "concept",
                  "Matched the verb to a nearby noun", "A noun inside an 'of' phrase does not replace the grammatical subject.",
                  "Find the subject first, then make the verb agree with it.",
                  ("Underline the subject, cross out the prepositional phrase, and choose the matching verb.",)),
    Misconception("eng.sat.agreement.number_shift", "sat.rw.subject_verb_agreement", "concept",
                  "Changed singular/plural agreement", "The verb's number must match the full subject.",
                  "Check whether the head noun is singular or plural.",
                  ("Circle the head noun and test the verb with that noun alone.",)),
    Misconception("eng.sat.agreement.tense_shift", "sat.rw.subject_verb_agreement", "slip",
                  "Changed tense while checking agreement", "Agreement and tense are separate: choose a form that satisfies both.",
                  "Keep the sentence's time frame and match the subject.",
                  ("Identify the time marker before selecting the verb.",)),
    Misconception("eng.sat.boundary.comma_splice", "sat.rw.sentence_boundaries", "concept",
                  "Joined independent clauses with a comma alone", "A comma by itself cannot join two independent clauses.",
                  "Use a semicolon, a period, or a comma plus a coordinating conjunction.",
                  ("Mark the subject and verb on both sides; if both sides stand alone, repair the boundary.",)),
    Misconception("eng.sat.boundary.fused_sentence", "sat.rw.sentence_boundaries", "concept",
                  "Left two independent clauses without a boundary", "Each independent clause needs a clear grammatical boundary.",
                  "Insert a period, semicolon, or suitable conjunction.",
                  ("Read each side aloud as a complete sentence, then add a valid boundary.",)),
    Misconception("eng.sat.boundary.double_conjunction", "sat.rw.sentence_boundaries", "concept",
                  "Used a semicolon with an extra conjunction", "A semicolon already connects independent clauses; do not add 'and' or 'but' after it.",
                  "Use either ';' or ', and'—not '; and'.",
                  ("Rewrite the sentence once with a semicolon and once with a conjunction.",)),
    Misconception("eng.sat.tense.sequence_shift", "sat.rw.verb_tense", "concept",
                  "Ignored the order of past events", "An event completed before another past event often needs the past perfect.",
                  "Use 'had' plus the past participle for the earlier event when the time sequence requires it.",
                  ("Place both events on a timeline and identify which happened first.",)),
    Misconception("eng.sat.tense.future_past_confusion", "sat.rw.verb_tense", "misread",
                  "Selected a future form for a completed past event", "The time marker places the action before a past reference point.",
                  "Choose a past form consistent with the time marker.",
                  ("Highlight words such as 'yesterday', 'before', and 'by the time'.",)),
    Misconception("eng.sat.tense.form_error", "sat.rw.verb_tense", "slip",
                  "Used an incomplete verb form", "The verb form must be complete and fit the auxiliary or tense pattern.",
                  "Check the auxiliary and the required participle or base form.",
                  ("Read the verb phrase with its auxiliary; check the form that follows it.",)),
    Misconception("eng.sat.pronoun.number_mismatch", "sat.rw.pronoun_agreement", "concept",
                  "Used a pronoun with the wrong number", "The pronoun must agree with the noun it refers to.",
                  "Identify the antecedent and choose a matching pronoun.",
                  ("Draw an arrow from each pronoun to its antecedent and check number.",)),
    Misconception("eng.sat.pronoun.case_error", "sat.rw.pronoun_agreement", "concept",
                  "Used the wrong pronoun case", "Pronoun form depends on whether it acts as a subject, object, or possessive.",
                  "Identify the pronoun's grammatical role before choosing its form.",
                  ("Replace the pronoun with a noun and test whether it is the subject or object.",)),
    Misconception("eng.sat.pronoun.contraction_confusion", "sat.rw.pronoun_agreement", "slip",
                  "Confused a pronoun with a contraction", "A contraction such as 'it's' is not the possessive determiner 'its'.",
                  "Expand the contraction; if it does not fit, use the possessive form.",
                  ("Try expanding 'it's' to 'it is' or 'it has'.",)),
    Misconception("eng.sat.modifier.dangling", "sat.rw.modifier_placement", "concept",
                  "Left an introductory modifier dangling", "The noun immediately after the introductory phrase should perform that action.",
                  "Place the person or thing performing the action directly after the modifier.",
                  ("Ask who is doing the action in the opening phrase.",)),
    Misconception("eng.sat.modifier.misplaced", "sat.rw.modifier_placement", "concept",
                  "Placed a modifier next to the wrong word", "A modifier should sit close to the word it describes.",
                  "Move the modifier next to its intended target.",
                  ("Draw an arrow from the modifier to the word it should describe.",)),
    Misconception("eng.sat.modifier.wrong_agent", "sat.rw.modifier_placement", "misread",
                  "Assigned an action to the wrong subject", "The sentence should make clear who performed the action.",
                  "Rewrite the clause so its grammatical subject is the intended agent.",
                  ("Identify the actor and make that noun the subject of the clause.",)),
    Misconception("eng.reading.detail_substitution", "reading_comprehension", "misread",
                  "Substituted a plausible but unsupported detail", "The selected detail is not stated in the cited passage sentence.",
                  "Match the question to an exact supporting span before choosing.",
                  ("Underline the sentence that directly states the requested fact; reject values absent from it.",)),
    Misconception("eng.gre.tc.ignores_context", "gre.verbal.text_completion", "misread",
                  "Selected a word without using the full sentence context", "A word must fit the logical relationship and tone of the entire sentence.",
                  "Use contrast, cause, and qualification clues before selecting a completion.",
                  ("Predict the blank in your own words before reading the options.",)),
]

# English / verbal misconceptions added with the v0.13 trap mapping (docs/28). Their `why` is the
# generic student-language statement; each English item overrides it with an item-specific
# explanation in its own trap, which is what the student sees.
def _en(mid, skill, error_type, name, why, step, drill):
    return Misconception(mid, skill, error_type, name, why, step, (drill,))


_ALL += [
    _en("eng.sat.agreement.compound_subject", "sat.rw.subject_verb_agreement", "concept",
        "Treated a subject joined by 'and' as singular", "Two subjects joined by 'and' make a plural subject.",
        "Count the subjects joined by 'and' and use a plural verb.",
        "Underline each noun joined by 'and'. How many are there, and what verb form fits?"),
    _en("eng.sat.agreement.inverted_subject", "sat.rw.subject_verb_agreement", "concept",
        "Matched the verb to 'there' instead of the real subject", "In 'There is/are ...' the subject comes after the verb.",
        "Flip the sentence around to find the real subject, then match the verb.",
        "Rewrite the sentence with the subject first. Which verb fits now?"),
    _en("eng.sat.boundary.fragment_as_sentence", "sat.rw.sentence_boundaries", "concept",
        "Ended a dependent clause with a period", "A clause that starts with a subordinator cannot stand alone as a sentence.",
        "Attach the dependent clause to a main clause.",
        "Does the clause make sense by itself? If not, what must it be attached to?"),
    _en("eng.sat.pronoun.reflexive_misuse", "sat.rw.pronoun_agreement", "concept",
        "Used a reflexive pronoun where an object pronoun belongs", "'-self' pronouns need a matching subject in the same clause.",
        "Use 'me', 'him' or 'them' after a preposition or as an object.",
        "Remove the other person from the phrase. Which pronoun is left?"),
    _en("eng.sat.pronoun.wrong_type", "sat.rw.pronoun_agreement", "concept",
        "Chose a pronoun that does not fit its antecedent", "Use who for people and which/that for things.",
        "Check whether the antecedent is a person or a thing.",
        "Is the noun before the pronoun a person or a thing?"),
    _en("eng.sat.punct.unneeded_comma", "sat.rw.punctuation", "slip",
        "Put a comma between a subject and its verb", "A comma should not separate a subject from its verb.",
        "Read the sentence without the comma; keep a comma only where it marks a pause in structure.",
        "Find the subject and verb. Is there a comma between them?"),
    _en("eng.sat.punct.colon_after_incomplete", "sat.rw.punctuation", "concept",
        "Used a colon after an incomplete clause", "A colon must follow a complete sentence.",
        "Check that what comes before the colon could stand alone.",
        "Cover everything after the colon. Is what remains a complete sentence?"),
    _en("eng.sat.punct.apostrophe_possessive", "sat.rw.punctuation", "slip",
        "Misplaced the apostrophe in a possessive", "Singular possessives add 's; plural nouns ending in s add only an apostrophe.",
        "Decide whether the owner is one or many, then place the apostrophe.",
        "Who owns the thing: one or more than one?"),
    _en("eng.sat.punct.missing_nonrestrictive", "sat.rw.punctuation", "concept",
        "Left out (or unbalanced) the commas around extra information", "Nonessential phrases are set off by a pair of commas.",
        "Ask whether the phrase is needed to identify the noun; if not, use a comma on each side.",
        "Remove the phrase. Does the sentence still identify the same thing?"),
    _en("eng.sat.punct.semicolon_dependent", "sat.rw.punctuation", "concept",
        "Used a semicolon with something that is not a full sentence", "A semicolon joins two complete sentences.",
        "Test both sides of the semicolon: each must stand alone.",
        "Read each side of the semicolon alone. Is each a complete sentence?"),
    _en("eng.sat.transition.wrong_relation", "sat.rw.transitions", "concept",
        "Chose a transition that signals a different logical relationship", "A transition must match how the two ideas relate (cause, contrast, addition, example).",
        "Name the relationship first, then choose the word that signals it.",
        "Is the second sentence a result, a contrast, an addition or an example of the first?"),
    _en("eng.sat.synthesis.partial_goal", "sat.rw.rhetorical_synthesis", "strategy",
        "Chose a note that covers only part of the stated goal", "The best choice covers everything the goal asks for.",
        "List what the goal asks for and check the choice covers each part.",
        "How many things does the goal ask for? Does this choice give all of them?"),
    _en("eng.sat.synthesis.off_goal", "sat.rw.rhetorical_synthesis", "misread",
        "Chose an accurate note that does not serve the stated goal", "A true statement is not enough; it must serve the writer's goal.",
        "Restate the goal in a few words and test each choice against it.",
        "What is the writer trying to do? Does this note help do that?"),
    _en("eng.act.topic.off_focus", "act.english.topic_development", "misread",
        "Chose a detail that does not serve the paragraph's focus", "Added sentences must develop the paragraph's main point.",
        "State the paragraph's focus and keep only the detail that develops it.",
        "What is this paragraph about? Does the detail help explain it?"),
    _en("eng.act.org.misplaced_transition", "act.english.organization", "concept",
        "Chose a sequence or transition that breaks the logical order", "Order and transitions must follow how the ideas build.",
        "Map the sequence (problem, solution; goal, steps, result) and match the choice to it.",
        "What should come first, next and last in this paragraph?"),
    _en("eng.act.precision.wordy", "act.english.precision_concision", "strategy",
        "Chose a wordy or repetitive version", "When two versions mean the same, the shorter, non-repetitive one is better.",
        "Cross out words that repeat an idea already expressed.",
        "Which words repeat the meaning of another word in the phrase?"),
    _en("eng.act.precision.vague_word", "act.english.precision_concision", "concept",
        "Chose a vague word where a precise one was needed", "Precise verbs say exactly what was done.",
        "Replace general verbs with the verb that states the action exactly.",
        "What exactly did the writer do with the difference?"),
    _en("eng.act.style.register_shift", "act.english.style_tone", "concept",
        "Chose wording that breaks the required tone", "Keep the same level of formality throughout.",
        "Mark casual or slang words and replace them with formal equivalents.",
        "Which words would not appear in a formal report?"),
    _en("eng.act.style.jargon", "act.english.style_tone", "concept",
        "Chose needlessly technical wording for a general audience", "Plain words are clearer for a general reader.",
        "Prefer the plainer word when it means the same thing.",
        "Would a reader outside the field know this word?"),
    _en("eng.act.sentence.faulty_parallelism", "act.english.sentence_formation", "concept",
        "Broke the pattern of a list or comparison", "Items in a series should share one grammatical form.",
        "Match the new item to the form of the items already listed.",
        "Is each item in the list a verb phrase, a noun, or a clause, and does the last one match?"),
    _en("eng.act.usage.word_confusion", "act.english.usage", "slip",
        "Confused two look-alike words", "Look-alike words (principal/principle) have different meanings.",
        "Substitute each word's meaning into the sentence to see which fits.",
        "What does each of the two words mean?"),
    _en("eng.act.usage.neither_nor_proximity", "act.english.usage", "concept",
        "Matched the verb to the first subject of a neither/nor pair", "With 'neither ... nor', the verb agrees with the nearer subject.",
        "Look at the subject closest to the verb and match it.",
        "Which subject sits right before the verb?"),
    _en("eng.gre.tc.opposite_meaning", "gre.verbal.text_completion", "misread",
        "Chose a word that runs against the clue", "The blank must continue, not reverse, the meaning the clue sets up.",
        "Underline the clue and check whether your word agrees with it.",
        "Does the clue point the same way as this word, or the opposite way?"),
    _en("eng.gre.tc.tone_mismatch", "gre.verbal.text_completion", "misread",
        "Chose a word in the right direction but the wrong strength", "A word may point the right way yet be much stronger or weaker than the clue.",
        "Match the strength of the clue as well as its direction.",
        "Is this word as strong as the clue, or stronger?"),
    _en("eng.gre.se.antonym_of_clue", "gre.verbal.sentence_equivalence", "misread",
        "Chose a word that contradicts the context clue", "Both selected words must agree with the clue in the sentence.",
        "Predict the meaning from the clue and reject words that oppose it.",
        "Does the clue support or contradict this word?"),
    _en("eng.gre.se.no_partner", "gre.verbal.sentence_equivalence", "strategy",
        "Chose a word that fits loosely but has no synonym among the options", "Sentence Equivalence needs two words with the same meaning that both fit.",
        "Look for the pair of synonyms first, then test them in the sentence.",
        "Which two options mean nearly the same thing?"),
    _en("eng.cr.irrelevant_detail", "gmat.verbal.cr", "misread",
        "Chose a fact that does not bear on the argument", "The answer must connect the evidence to the conclusion.",
        "Identify the conclusion and the evidence, then ask which option affects the link between them.",
        "What is the conclusion? Does this fact change how well the evidence supports it?"),
    _en("eng.cr.reverses_direction", "gmat.verbal.cr", "misread",
        "Chose an option that does the opposite of what the question asks", "Check whether the option helps or hurts the argument before choosing.",
        "Decide first whether the question wants a strengthener, weakener or assumption.",
        "Does this option support or undermine the conclusion?"),
    _en("eng.cr.scope_shift", "gmat.verbal.cr", "concept",
        "Chose an option about a different group, place or measure", "The option must address the same thing the argument is about.",
        "Name the group and the measure the argument uses, and check the option uses the same ones.",
        "Does the option talk about the same people and the same measure?"),
    _en("eng.cr.overstates", "gmat.verbal.cr", "concept",
        "Chose an option stronger than the argument needs", "An assumption need only be what the argument requires, not more.",
        "Apply the negation test and prefer the minimal claim that survives it.",
        "If this option were false, would the argument actually fail?"),
    _en("eng.reading.too_broad", "reading_comprehension", "concept",
        "Chose a claim wider than the passage supports", "The passage supports a narrower claim than this one.",
        "Check that the claim does not extend beyond the passage's subject or evidence.",
        "Does the passage say this about everything, or only about the case it describes?"),
    _en("eng.reading.too_narrow", "reading_comprehension", "concept",
        "Chose a true detail that covers only part of the passage", "A detail is not the main point.",
        "Ask whether the claim accounts for the whole passage, not just one sentence.",
        "Is this the passage's overall point or a single detail?"),
    _en("eng.reading.contradicted", "reading_comprehension", "misread",
        "Chose a claim the passage contradicts", "The passage states the opposite of this option.",
        "Find the sentence that bears on the claim and check whether it agrees.",
        "Which sentence addresses this claim, and does it agree or disagree?"),
    _en("eng.reading.unsupported", "reading_comprehension", "concept",
        "Chose a plausible claim the passage never supports", "A reasonable-sounding claim must still be supported by the text.",
        "Point to the words that justify the claim; if none exist, reject it.",
        "Which exact words in the passage support this claim?"),
    _en("eng.reading.wrong_scope", "reading_comprehension", "misread",
        "Chose a claim about the wrong subject, time or group", "The claim shifts to a different subject, time or group than the passage.",
        "Check who or what the passage is about and when.",
        "Is the claim about the same subject, period and group as the passage?"),
    _en("eng.reading.wic.familiar_meaning", "reading_comprehension", "misread",
        "Chose the word's most familiar meaning instead of the one the sentence needs",
        "A common word often has a second meaning, and the sentence decides which one applies.",
        "Replace the word with each choice and keep only the one that fits the clues around it.",
        "Does this everyday meaning make sense in this sentence, or is another sense meant?"),
    _en("eng.ielts.matching.keyword_match", "ielts.reading.matching", "strategy",
        "Matched on a shared keyword rather than on meaning", "A repeated word does not mean two statements match.",
        "Match on what the text says, not on a word that appears in both places.",
        "Does the text say the same thing, or only use the same word?"),
    _en("eng.ielts.tfng.not_given_confusion", "ielts.reading.true_false_not_given", "concept",
        "Confused TRUE/FALSE with NOT GIVEN", "TRUE agrees with the text, FALSE contradicts it, NOT GIVEN is not addressed.",
        "Find the sentence that deals with the statement before choosing a label.",
        "Does the text agree, disagree, or say nothing about the statement?"),
    _en("eng.ielts.listening.distractor_mentioned", "ielts.listening.completion", "strategy",
        "Wrote down a detail the speaker mentioned and then corrected", "Speakers often give one detail and then change it; the final version is the answer.",
        "Wait for the speaker to finish the point, then write the detail that stands after any correction.",
        "Did the speaker keep this detail, or change it a moment later?"),
    _en("eng.ielts.listening.paraphrase_missed", "ielts.listening.multiple_choice", "concept",
        "Chose the option that repeats the speaker's words instead of the one that means the same", "The right option usually paraphrases the recording.",
        "Match meaning, not sounds: which option says the same thing in other words?",
        "Which option restates the idea, even though the words differ?"),
    _en("eng.ielts.completion.word_limit", "ielts.completion", "slip",
        "Wrote more words than the instruction allows", "An answer over the stated word limit is marked wrong.",
        "Cut the answer back to the words that fill the gap and respect the limit.",
        "How many words does the instruction allow, and how many did you write?"),
    _en("eng.ielts.completion.wrong_detail", "ielts.completion", "misread",
        "Filled the gap with a nearby detail of the wrong kind", "The gap needs one specific kind of information (a place, a price, a day).",
        "Decide what type of word the gap needs before you listen or scan for it.",
        "What kind of information does the gap ask for?"),
    _en("eng.ielts.completion.spelling", "ielts.completion", "slip",
        "Misspelled the answer", "A misspelled answer is marked wrong even when it sounds right.",
        "Copy the spelling exactly as the speaker spells it or the text prints it.",
        "Does your spelling match the one given in the recording or passage?"),
    _en("eng.ielts.map.direction_confusion", "ielts.listening.map_labelling", "misread",
        "Mixed up left and right or the order of landmarks on the plan", "Directions on a plan depend on which way the speaker is facing and on landmark order.",
        "Trace the route with a finger from the starting point, turn by turn.",
        "Where does the route start, and which way is the speaker facing?"),
    _en("eng.ielts.headings.detail_not_main", "ielts.reading.matching_headings", "concept",
        "Chose a heading that fits one detail rather than the paragraph's main idea", "A heading must cover the whole paragraph, not one example in it.",
        "Ask what the whole paragraph is for, then pick the heading that covers it.",
        "Does this heading describe the whole paragraph or only one sentence?"),
    _en("eng.ielts.ynng.view_vs_fact", "ielts.reading.yes_no_not_given", "concept",
        "Treated the writer's opinion question like a question about facts", "YES/NO/NOT GIVEN asks about the writer's claims or views, not about what is true.",
        "Find where the writer states a view, then compare it with the statement.",
        "Is the writer agreeing, disagreeing, or silent on this claim?"),
    _en("eng.ielts.mc.partial_match", "ielts.multiple_choice", "strategy",
        "Chose an option that is only partly supported", "Every part of the right option must be supported by the text.",
        "Check each clause of the option against the text, not just the first one.",
        "Is every part of this option supported?"),
    _en("eng.ielts.features.attribution_swap", "ielts.reading.matching_features", "misread",
        "Attributed a view or finding to the wrong person or group", "Each view belongs to the person or group the text names.",
        "Find the name in the text and read what is said about that name.",
        "Who exactly does the text say holds this view?"),
    _en("eng.toefl.cloze.retyped_prefix", "toefl.reading.complete_the_words", "slip",
        "Typed the whole word instead of the missing letters", "Only the missing letters are entered; the prefix is already shown.",
        "Look at the printed letters and type what comes after them.",
        "Which letters are already printed, and which are missing?"),
    _en("eng.toefl.cloze.gap_order_shift", "toefl.reading.complete_the_words", "slip",
        "Entered answers in the wrong gap order", "Answers are scored by gap number.",
        "Check each answer against the numbered gap it belongs to.",
        "Which numbered gap does this answer complete?"),
    _en("eng.toefl.order.clause_misplaced", "toefl.writing.build_sentence", "concept",
        "Put the opening clause in the wrong place", "An opening subordinate clause is followed by the main clause.",
        "Find the clause that starts with a subordinator and put it first, with its comma.",
        "Which group of words cannot stand alone as a sentence?"),
    _en("eng.toefl.order.verb_before_subject", "toefl.writing.build_sentence", "concept",
        "Put the verb phrase before its subject", "In a statement the subject comes before its verb.",
        "Identify who performs the action and place that group before the verb phrase.",
        "Who or what does the action, and where does that group go?"),
]

# ---------------------------------------------------------------- v0.15: data insights and science
_ALL += [
    _en("di.msr.order_of_operations", "di_msr", "slip", "Applied the rules in the wrong order",
        "A flat discount taken before a percentage surcharge gives a different total than the rule's order.",
        "Apply the rules in the order the source states them.", "Which rule does the policy apply first, and which last?"),
    _en("di.msr.missed_condition", "di_msr", "concept", "Missed a condition stated in one source",
        "One source sets a condition (an allowance, a threshold) that changes the calculation.",
        "List every condition from every tab before calculating.", "Which tab states a condition you have not used yet?"),
    _en("di.msr.missed_source", "di_msr", "misread", "Used one source and ignored another",
        "The answer depends on a fact in a different tab.", "Check each tab for facts about the case asked about.",
        "Which tab mentions this case, and what does it add?"),
    _en("di.msr.complement", "di_msr", "misread", "Counted the cases that fail instead of those that pass",
        "The count asked for is of the cases meeting the condition, not those that miss it.",
        "Reread which side of the threshold the question asks about.", "Does the question ask for more than, or at most?"),
    _en("di.msr.wrong_quantity", "di_msr", "misread", "Answered a total when the question asked for a change",
        "The question asks how many more, which is a difference between two counts.",
        "Compute both counts and subtract.", "Is the question asking for a total or a difference?"),
    _en("di.msr.miscount", "di_msr", "slip", "Miscounted the cases failing each condition",
        "Count the rows failing each condition separately before comparing.",
        "Tally each condition in its own column.", "How many rows fail the first condition alone?"),
    _en("di.read.units", "data_interpretation", "misread", "Ignored the unit on the axis",
        "The axis is in hundreds (or thousands); the value must be scaled.", "Multiply by the axis unit before answering.",
        "What unit is written on the vertical axis?"),
    _en("pct.difference_as_percent", "data_interpretation", "concept", "Reported a difference as a percent",
        "A difference in counts is not a percent change; divide by the starting value.",
        "Percent change = (new - old) / old × 100.", "What do you divide the difference by?"),
    _en("pct.ratio_as_change", "data_interpretation", "concept", "Reported the ratio new/old as the percent change",
        "new/old × 100 is the new value as a percent of the old; subtract 100 for the change.",
        "Percent change = new/old × 100 - 100.", "If nothing changed, what would new/old × 100 be?"),
    _en("pct.sign", "data_interpretation", "slip", "Reversed the direction of a change",
        "A rise is a positive change and a fall a negative one.", "Subtract the earlier value from the later one.",
        "Which value comes first in time?"),
    _en("sci.read.wrong_series", "act.science.data_representation", "misread", "Read the wrong data series",
        "The question names one trial, line or column; the value came from another.",
        "Find the series named in the question in the legend or header first.", "Which key or legend entry does the question name?"),
    _en("sci.read.wrong_axis", "act.science.data_representation", "misread", "Read the value off the wrong axis or column",
        "The value asked for is on the other axis (or in another column).", "Trace from the given value to the line, then across to the other axis.",
        "Which variable is given and which is asked for?"),
    _en("sci.trend.reversed", "act.science.data_representation", "concept", "Described the trend backwards",
        "As the first variable increases, the second does the opposite of what was chosen.",
        "Compare the first and last values in the series.", "Is the value at the end larger or smaller than at the start?"),
    _en("sci.interp.extrapolated_wrongly", "act.science.data_representation", "concept",
        "Did not continue the pattern when predicting a value",
        "A value between or beyond the tested ones follows the pattern of the nearby values.",
        "Use the change between neighbouring rows to estimate.", "By how much does the value change per step?"),
    _en("sci.design.wrong_variable", "act.science.research_summaries", "concept",
        "Confused the variable that was changed with one held constant",
        "The independent variable is the one the researchers changed on purpose; controls stay the same.",
        "Compare the trials: which factor differs between them?", "Which factor takes different values across trials?"),
    _en("sci.claim.unsupported", "act.science.research_summaries", "concept",
        "Chose a conclusion the data do not test",
        "The experiment measured only the variables in its table; a claim about anything else is unsupported.",
        "Check that every term in the claim was measured.", "Which column of the results would show this claim?"),
    _en("sci.viewpoint.swapped", "act.science.conflicting_viewpoints", "misread",
        "Attributed one scientist's claim to the other", "Each scientist's paragraph states a different explanation.",
        "Reread each viewpoint and note its central claim.", "Which scientist named this cause?"),
]


STAGE = {
    "pct.wrong_base": "model", "pct.subtracted_again": "model",
    "pctchg.new_as_base": "formulate", "mean.total_from_wrong_count": "formulate",
    "pyth.added_legs": "formulate", "quad.factor_sign_flip": "compute",
    "ds.combined_too_early": "answer", "ds.missed_together": "model",
    "ds.overcounted_sufficiency": "model",
    "eng.sat.agreement.nearest_noun": "formulate", "eng.sat.agreement.number_shift": "formulate",
    "eng.sat.agreement.tense_shift": "compute", "eng.sat.boundary.comma_splice": "formulate",
    "eng.sat.boundary.fused_sentence": "formulate", "eng.sat.boundary.double_conjunction": "formulate",
    "eng.sat.tense.sequence_shift": "formulate", "eng.sat.tense.future_past_confusion": "read",
    "eng.sat.tense.form_error": "compute", "eng.sat.pronoun.number_mismatch": "formulate",
    "eng.sat.pronoun.case_error": "formulate", "eng.sat.pronoun.contraction_confusion": "compute",
    "eng.sat.modifier.dangling": "formulate", "eng.sat.modifier.misplaced": "formulate",
    "eng.sat.modifier.wrong_agent": "read", "eng.reading.detail_substitution": "read",
    "eng.gre.tc.ignores_context": "read",
}

GENERATED_PATH = __import__("pathlib").Path(__file__).with_name("families") / "library" / "misconceptions.json"
GENERATED_ID = __import__("re").compile(r"^gen\.[a-z0-9_]{2,30}\.[a-z0-9_]{2,40}$")
ERROR_TYPES = ("concept", "slip", "misread", "strategy")


def generated_entry_sha(entry: dict) -> str:
    import hashlib
    import json
    body = {k: v for k, v in entry.items() if k != "provenance"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def validate_generated(entry: dict) -> Misconception:
    """A model-proposed misconception becomes library data only in this exact shape: plain text (no placeholders,
    because nothing fills them), an id in the gen.* namespace, a known error type and 1-3 drill prompts."""
    if not isinstance(entry, dict):
        raise ValueError("entry must be an object")
    mid = str(entry.get("id", ""))
    if not GENERATED_ID.match(mid):
        raise ValueError(f"misconception id {mid!r} must look like gen.<skill_or_topic>.<slug>")
    fields = {k: str(entry.get(k, "")).strip() for k in ("skill", "error_type", "name", "why", "corrected_step")}
    if fields["error_type"] not in ERROR_TYPES:
        raise ValueError(f"error_type must be one of {ERROR_TYPES}")
    drill = entry.get("drill") or []
    if not isinstance(drill, list) or not 1 <= len(drill) <= 3:
        raise ValueError("drill: 1 to 3 prompts")
    texts = [*fields.values(), *map(str, drill)]
    if any(not t or len(t) > 300 or "{" in t or "}" in t for t in texts):
        raise ValueError("every field is plain text of 1-300 characters with no {placeholders}")
    return Misconception(mid, fields["skill"], fields["error_type"], fields["name"], fields["why"],
                         fields["corrected_step"], tuple(str(d) for d in drill))


def _load_generated() -> list[Misconception]:
    """Misconceptions proposed by a model and confirmed by a different model (bank_gen). Loaded only when unchanged
    since confirmation (hash) and independently confirmed; a hand-written id is never overridden."""
    import json
    import logging
    out: list[Misconception] = []
    if not GENERATED_PATH.exists():
        return out
    try:
        rows = json.loads(GENERATED_PATH.read_text(encoding="utf-8")).get("misconceptions", [])
    except (OSError, ValueError):
        logging.getLogger("prepzy.misconceptions").exception("could not read %s", GENERATED_PATH)
        return out
    for row in rows:
        prov = row.get("provenance") or {}
        try:
            m = validate_generated(row)
        except ValueError:
            logging.getLogger("prepzy.misconceptions").error("invalid generated misconception %s", row.get("id"))
            continue
        if prov.get("confirmation_independent") is not True or prov.get("proposer") == prov.get("confirmer") \
                or prov.get("entry_sha256") != generated_entry_sha(row):
            logging.getLogger("prepzy.misconceptions").error("%s lacks independent confirmation or changed", m.id)
            continue
        out.append(m)
    return out


_ALL = _ALL + [m for m in _load_generated() if m.id not in {x.id for x in _ALL}]
LIBRARY: dict[str, Misconception] = {m.id: m for m in _ALL}


def for_skill(skill: str) -> list[Misconception]:
    return [m for m in _ALL if m.skill == skill]


def get(misconception_id: str | None) -> Misconception | None:
    return LIBRARY.get(misconception_id) if misconception_id else None
