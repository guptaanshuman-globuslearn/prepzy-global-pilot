"""More ACT English and Reading items (original). Keys are derived in code; wrong options name a
misconception and explain themselves."""
from __future__ import annotations

from typing import Any

from prepzy_check.english_items import choice_item
from prepzy_check.english_read_sat import _sentences
from prepzy_check.english_reading import reading_item, uniquify_questions

_DIFF = ("easy", "medium", "hard")
_TOP = "eng.act.topic.off_focus"
_ORG = "eng.act.org.misplaced_transition"
_WORDY = "eng.act.precision.wordy"
_VAGUE = "eng.act.precision.vague_word"
_REG = "eng.act.style.register_shift"
_JARGON = "eng.act.style.jargon"
_WORD = "eng.act.usage.word_confusion"
_PAR = "eng.act.sentence.faulty_parallelism"
_SPL, _FUS, _FRAG = ("eng.sat.boundary.comma_splice", "eng.sat.boundary.fused_sentence",
                     "eng.sat.boundary.fragment_as_sentence")
_DBL = "eng.sat.boundary.double_conjunction"
_PU = "eng.sat.punct."
_AG = "eng.sat.agreement."
_PN = "eng.sat.pronoun."
_AREAS = ["Production of Writing", "Knowledge of Language", "Conventions of Standard English"]

_START = {"topic_development": 3, "organization_cohesion": 3, "precision_concision": 3, "style_tone": 3,
          "sentence_formation": 3, "punctuation": 3, "usage": 3}

_ENGLISH: list[tuple[str, int, str, str, str, list[tuple[str, str, str]], str]] = [
    ("topic_development", 0, "topic_development",
     "A paragraph explains how a rain gauge measures rainfall. The writer wants one sentence that develops that explanation. Which choice best accomplishes this?",
     "Rain collects in a funnel and drains into a marked tube, where its depth is read.",
     [("The gauge was donated by a local hardware store that sells garden supplies.", _TOP, "Who donated the gauge is background about its origin, not about how it measures rainfall."),
      ("Rainfall varies widely from one region to another, even within a single country.", _TOP, "Regional variation in rainfall is a general fact and does not explain how the gauge works."),
      ("Many gardeners keep a gauge near their vegetable beds to plan their watering.", _TOP, "Where gardeners keep a gauge concerns its use, not how it measures rain.")],
     "Only the funnel-and-tube sentence explains how the gauge measures rainfall."),
    ("topic_development", 0, "topic_development",
     "A paragraph argues that a school's bike-to-school day encourages students to try active travel. Which detail best supports that claim?",
     "After the event, the number of students cycling to school each week doubled.",
     [("The event was held on the first Friday of the month, in dry weather.", _TOP, "The date of the event does not show that students tried active travel afterwards."),
      ("Helmets were provided free of charge by a local shop that sells bicycles.", _TOP, "Who provided helmets is a detail about the event's supplies, not its effect on travel habits."),
      ("The school was founded in 1952 and has about nine hundred students.", _TOP, "The founding year of the school has no connection to the event's effect.")],
     "A doubled number of weekly cyclists is the only detail that shows students tried active travel."),
    ("topic_development", 0, "topic_development",
     "A writer is describing how a lighthouse lens works and wants a sentence that develops the description. Which choice best accomplishes this?",
     "The lens bends the lamp's light into one narrow beam visible from many kilometres away.",
     [("The lighthouse stands on a rocky headland above the harbor, facing the open sea.", _TOP, "The headland describes the lighthouse's setting, not how its lens works."),
      ("A keeper once climbed its 120 steps every night to tend the lamp.", _TOP, "The keeper's climb is a story about a person, not about the lens."),
      ("The lighthouse appears on the town's postage stamp and on its coins.", _TOP, "The postage stamp is a fact about the town's pride and has nothing to do with the lens.")],
     "Only the beam sentence explains how the lens works."),
    ("topic_development", 0, "topic_development",
     "A student's paragraph claims that reading aloud helps young children learn new words. Which sentence best supports the claim?",
     "In one classroom study, children read to daily learned more new words than the others.",
     [("Many parents read to their children at bedtime, after dinner and a bath.", _TOP, "Bedtime reading says when parents read, not whether children learn words from it."),
      ("Picture books are often printed in bright colors on thick glossy pages.", _TOP, "Bright printing is about the books' appearance and not about word learning."),
      ("Libraries lend books free of charge to children and their parents.", _TOP, "Free lending concerns access to books, not what children learn from hearing them.")],
     "A study comparing word learning is the only detail that supports the claim."),
    ("organization", 0, "organization_cohesion",
     "Which sentence would best introduce a paragraph that describes, in order, draining, sealing and refilling a cracked pool?",
     "Repairing the cracked pool took the crew three steps.",
     [("Pools have been built in many shapes for centuries.", _TOP, "The history of pool shapes is too far from the paragraph's focus on one repair."),
      ("The crew's trucks were parked outside the gate.", _TOP, "Where the trucks were parked says nothing about the three steps of the repair."),
      ("Refilling the pool took about two days.", _ORG, "Refilling is only the last step, so this sentence cannot introduce all three steps.")],
     "The key previews the three-step repair that the paragraph then describes."),
    ("organization", 0, "organization_cohesion",
     "Which choice most logically begins the second sentence? 'The first trial used a small sample. ___ the second trial included three times as many participants.'",
     "By contrast,",
     [("For example,", _ORG, "'For example' would make the larger trial an illustration of the small one, which it is not."),
      ("As a result,", _ORG, "'As a result' would make the larger trial a consequence of the small sample, which the sentences do not say."),
      ("Meanwhile,", _ORG, "'Meanwhile' marks events at the same moment, but the trials are described one after another.")],
     "A small sample set against one three times as large calls for 'By contrast'."),
    ("organization", 0, "organization_cohesion",
     "A writer is arranging three sentences. A: The committee voted on the proposal. B: A staff member drafted the proposal. C: The proposal was sent to the committee. Which order is the most logical?",
     "B, C, A",
     [("A, B, C", _ORG, "'A, B, C' puts the vote first, so the committee votes before the proposal exists."),
      ("C, B, A", _ORG, "'C, B, A' sends the proposal before it is drafted, reversing the first two steps."),
      ("B, A, C", _ORG, "'B, A, C' has the committee vote before the proposal is sent to it, reversing the last two steps.")],
     "The proposal is drafted, then sent, then voted on."),
    ("organization", 0, "organization_cohesion",
     "Which sentence best concludes a paragraph about how a library shortened waits for popular books by adding a reservation system?",
     "Together, these changes show that a reservation system can shorten waits for popular books.",
     [("Libraries also offer quiet places to study, as well as computers and printers.", _TOP, "Quiet study places are a different feature and do not conclude the point about waiting times."),
      ("Some patrons still prefer to browse the shelves rather than reserve books.", _TOP, "Browsing preferences shift to a new topic rather than closing the point about waits."),
      ("The library was founded in 1912 and moved to its current building in 1968.", _TOP, "The founding year is background and does not conclude the paragraph's argument.")],
     "The key restates the paragraph's point about the reservation system and waits."),
    ("precision_concision", 1, "precision_concision",
     "Which choice is the most concise without changing the meaning? 'The committee came to the conclusion that the plan was unworkable.'",
     "The committee concluded that the plan was unworkable.",
     [("The committee came to the conclusion that the plan was one that could not work.", _WORDY, "'one that could not work' repeats 'unworkable' in more words."),
      ("It was the conclusion of the committee that the plan was unworkable.", _WORDY, "'It was the conclusion of' adds words without adding meaning."),
      ("The committee, after thinking, came to conclude the plan unworkable.", _WORDY, "'after thinking, came to conclude' is a roundabout way of saying 'concluded'.")],
     "'Concluded' replaces 'came to the conclusion' with one word."),
    ("precision_concision", 1, "precision_concision",
     "Which word most precisely completes the sentence? 'The storm ___ the village for three days, cutting every road.'",
     "isolated",
     [("affected", _VAGUE, "'affected' is vague and does not say that the roads were cut and the village was cut off."),
      ("touched", _VAGUE, "'touched' is too mild and unclear to describe cutting every road."),
      ("visited", _VAGUE, "'visited' suggests a brief call and gives no sense of being cut off.")],
     "Cutting every road for three days means the storm 'isolated' the village."),
    ("precision_concision", 1, "precision_concision",
     "Which choice avoids unnecessary repetition? 'The reason the experiment failed was because the sensors were faulty.'",
     "The experiment failed because the sensors were faulty.",
     [("The reason the experiment failed is due to the sensors being faulty.", _WORDY, "'The reason ... is due to' repeats the idea of cause and adds extra words."),
      ("The experiment's failure was a result of the reason that the sensors were faulty.", _WORDY, "'a result of the reason that' stacks two causal phrases."),
      ("The reason for the failure of the experiment was because of faulty sensors.", _WORDY, "'The reason for ... was because of' says 'cause' twice.")],
     "'Because' alone states the cause once."),
    ("precision_concision", 1, "precision_concision",
     "Which word most precisely completes the sentence? 'The architect was praised for her ___ use of natural light, which lit every room without glare.'",
     "skillful",
     [("nice", _VAGUE, "'nice' is vague and does not tell how the light was used well."),
      ("good", _VAGUE, "'good' is too general to describe lighting every room without glare."),
      ("interesting", _VAGUE, "'interesting' says nothing about success at avoiding glare.")],
     "'Skillful' names the competence that lit every room without glare."),
    ("style_tone", 1, "style_tone",
     "A formal letter to a city council should avoid slang. Which sentence best maintains a formal tone?",
     "We respectfully request that the council reconsider the proposed fee.",
     [("You guys really need to rethink this fee.", _REG, "'You guys' and 'really need to' are casual and clash with a formal letter."),
      ("This fee is kind of a rip-off, honestly.", _REG, "'kind of a rip-off, honestly' is slang that does not belong in a formal letter."),
      ("We totally think the council should chill about the fee.", _REG, "'totally' and 'chill' are slang that clash with a formal letter.")],
     "'We respectfully request' keeps the register formal."),
    ("style_tone", 1, "style_tone",
     "A laboratory report uses an objective tone. Which sentence best maintains that tone?",
     "The solution turned blue after the second reagent was added.",
     [("Amazingly, the solution turned a gorgeous blue after we added the second reagent!", _REG, "'Amazingly', 'gorgeous' and the exclamation mark add emotion to an objective report."),
      ("The solution turned blue, which was just awesome.", _REG, "'just awesome' is a casual opinion that does not belong in an objective report."),
      ("The solution underwent a chromatic transition to a blue wavelength following reagent introduction.", _JARGON, "'chromatic transition' and 'reagent introduction' are needlessly technical for a plain observation.")],
     "The key states the observation plainly without emotion or jargon."),
    ("style_tone", 1, "style_tone",
     "A paragraph for a general audience explains how vaccines work. Which sentence is clearest for those readers?",
     "A vaccine shows the body a harmless piece of a germ so that it can learn to fight the real thing.",
     [("A vaccine induces an adaptive immunological response via antigenic presentation.", _JARGON, "'adaptive immunological response via antigenic presentation' is technical language a general reader may not know."),
      ("Vaccines are, like, a big deal for your immune stuff.", _REG, "'like' and 'immune stuff' are casual and vague for an explanation."),
      ("Immunization effects humoral memory consolidation in the host.", _JARGON, "'humoral memory consolidation' is specialist wording that a general audience would not follow.")],
     "The key explains the idea in plain words."),
    ("style_tone", 1, "style_tone",
     "In a polite email that begins 'Thank you for your help last week,' which sentence best maintains the tone?",
     "I would be grateful for a few minutes of your time to discuss the next steps.",
     [("Hit me up so we can figure out the next steps, okay, whenever you're free?", _REG, "'Hit me up' and 'okay?' are casual and clash with the polite opening."),
      ("Let's meet or whatever, since the steps are pretty obvious to everyone.", _REG, "'or whatever' and 'pretty obvious' are dismissive and clash with the polite tone."),
      ("You will meet me about the next steps at once, without any further delay.", _REG, "'You will meet me ... at once' is a command that clashes with a polite request.")],
     "The key is courteous and consistent with the opening."),
    ("sentence_formation", 2, "sentence_formation",
     "Which choice is a complete, correctly formed sentence about the buses and the closed bridge?",
     "Because the bridge was closed, the buses used the northern road.",
     [("Because the bridge was closed and the buses.", _FRAG, "'Because the bridge was closed and the buses.' is a dependent clause with no main clause."),
      ("The buses, using the northern road because of the closed bridge.", _FRAG, "'The buses, using ...' has no main verb, so it is a fragment."),
      ("Using the northern road because the bridge was closed.", _FRAG, "'Using the northern road ...' is a participial phrase with no subject or main verb.")],
     "Only the key pairs a dependent clause with a main clause."),
    ("sentence_formation", 2, "sentence_formation",
     "Which choice avoids a run-on sentence about the tide and the boat?",
     "The tide rose quickly; the boat drifted toward the rocks.",
     [("The tide rose quickly the boat drifted toward the rocks.", _FUS, "'quickly the boat' fuses two sentences with no punctuation."),
      ("The tide rose quickly, the boat drifted toward the rocks.", _SPL, "A comma alone splices 'The tide rose quickly' to 'the boat drifted toward the rocks'."),
      ("The tide rose quickly; and, the boat drifted toward the rocks.", _DBL, "'; and, the boat' joins the clauses with both a semicolon and 'and'.")],
     "A semicolon alone correctly joins two related sentences."),
    ("sentence_formation", 2, "sentence_formation",
     "Which choice completes the sentence in parallel form? 'The volunteers cleaned the beach, sorted the litter, and ___'",
     "recorded the totals.",
     [("the totals were recorded.", _PAR, "'the totals were recorded' is a passive clause and breaks the pattern of verb phrases 'cleaned', 'sorted'."),
      ("then there was a record of the totals.", _PAR, "'there was a record' is a different structure from the verbs in the series."),
      ("a record of the totals being kept.", _PAR, "'a record of the totals being kept' is a noun phrase, not a verb phrase like the others.")],
     "The list is of past-tense verb phrases, so 'recorded the totals' matches."),
    ("sentence_formation", 2, "sentence_formation",
     "Which choice correctly completes the sentence? 'The list of required supplies ___ posted outside the laboratory.'",
     "is",
     [("are", _AG + "nearest_noun", "'are' agrees with 'supplies', but the subject is the singular 'list'."),
      ("were", _AG + "number_shift", "'were' is plural, but 'list' is a single thing."),
      ("have been", _AG + "tense_shift", "'have been' is plural and describes a finished span, while 'list' needs a singular verb.")],
     "The subject is 'list', which is singular, so the verb is 'is'."),
    ("punctuation", 2, "punctuation",
     "Which choice correctly punctuates the sentence about the speaker's cousin?",
     "My cousin, a pilot, lives in Denver.",
     [("My cousin a pilot, lives in Denver.", _PU + "missing_nonrestrictive", "'a pilot' is extra information that needs a comma before it as well as after it."),
      ("My cousin, a pilot lives, in Denver.", _PU + "unneeded_comma", "The comma after 'lives' splits the verb from 'in Denver'."),
      ("My cousin; a pilot, lives in Denver.", _PU + "semicolon_dependent", "'a pilot' is not a complete sentence, so a semicolon cannot precede it.")],
     "The phrase 'a pilot' is extra information and takes commas on both sides."),
    ("punctuation", 2, "punctuation",
     "Which choice uses the apostrophe correctly in the sentence about the thirty essays?",
     "The teacher collected all thirty students' essays.",
     [("The teacher collected all thirty student's essays.", _PU + "apostrophe_possessive", "'student's' is singular possessive, but thirty students own the essays."),
      ("The teacher collected all thirty students essays'.", _PU + "apostrophe_possessive", "'essays'' puts the apostrophe on the things owned instead of the owners."),
      ("The teacher collected all thirty students's essays.", _PU + "apostrophe_possessive", "'students's' adds an extra s to a plural that already ends in s.")],
     "Thirty students own the essays, so the apostrophe follows 'students'."),
    ("punctuation", 2, "punctuation",
     "Which sentence uses a colon correctly in the sentence about packing?",
     "She packed only the essentials: water, bread, and a map.",
     [("She packed: only the essentials water, bread, and a map.", _PU + "colon_after_incomplete", "'She packed' is incomplete, so a colon cannot come before 'only the essentials'."),
      ("She packed only: the essentials water, bread and a map.", _PU + "colon_after_incomplete", "'She packed only' is incomplete and cannot take a colon."),
      ("She packed only the essentials; water, bread, and a map.", _PU + "semicolon_dependent", "'water, bread, and a map' is a list, not a sentence, so a semicolon cannot precede it.")],
     "A colon follows the complete clause 'She packed only the essentials' and introduces the list."),
    ("punctuation", 2, "punctuation",
     "Which sentence about the scientists and the lake is correctly punctuated?",
     "The scientists who measured the lake in July recorded the lowest levels.",
     [("The scientists, who measured the lake in July recorded the lowest levels.", _PU + "missing_nonrestrictive", "The comma before 'who' needs a matching comma after 'July', and the clause is essential anyway."),
      ("The scientists who measured the lake in July, recorded the lowest levels.", _PU + "unneeded_comma", "The comma after 'July' separates the subject from its verb 'recorded'."),
      ("The scientists who measured the lake, in July recorded the lowest levels.", _PU + "unneeded_comma", "The comma after 'lake' splits the phrase 'in July' from the clause it completes.")],
     "'Who measured the lake in July' tells which scientists, so it takes no commas."),
    ("usage", 2, "usage",
     "Which choice correctly completes the sentence? 'The effects of the new policy ___ still being studied.'",
     "are",
     [("is", _AG + "nearest_noun", "'is' agrees with 'policy', but the subject is the plural 'effects'."),
      ("was", _AG + "number_shift", "'was' is singular, but 'effects' is plural."),
      ("has been", _AG + "tense_shift", "'has been' is singular and changes the tense, while 'effects' needs a plural verb.")],
     "The subject is 'effects', which is plural, so the verb is 'are'."),
    ("usage", 2, "usage",
     "Which sentence uses the correct word?",
     "The new rule will affect every student.",
     [("The new rule will effect every student.", _WORD, "'effect' as a verb means 'bring about', so it does not mean 'influence' here."),
      ("The new rule will affects every student.", _AG + "number_shift", "'affects' is singular and does not follow 'will'."),
      ("The new rule will effects every student.", _WORD, "'effects' is a noun here and cannot follow 'will' as a verb.")],
     "'Affect' is the verb meaning 'influence'."),
    ("usage", 2, "usage",
     "Which choice correctly completes the sentence? 'Neither of the two reports ___ complete.'",
     "is",
     [("are", _AG + "nearest_noun", "'are' agrees with 'reports', but 'neither' is the subject and is singular."),
      ("were", _AG + "number_shift", "'were' is plural, but 'neither' takes a singular verb."),
      ("have been", _AG + "tense_shift", "'have been' is plural and shifts to the perfect tense, while 'neither' needs a singular verb.")],
     "'Neither' is singular, so the verb is 'is'."),
    ("usage", 2, "usage",
     "Which choice correctly completes the sentence? 'The twins finished ___ homework before dinner.'",
     "their",
     [("its", _PN + "number_mismatch", "'its' is singular, but 'twins' is plural."),
      ("there", _WORD, "'there' is an adverb of place, not a possessive pronoun."),
      ("they're", _WORD, "'they're' means 'they are', so 'they're homework' makes no sense.")],
     "A plural possessive is needed before 'homework', so 'their'."),
]

_ACT_PASSAGES = {
    "beekeeper": (
        "Tomas had kept bees for thirty years, and he still approached each hive as though it were a "
        "stranger's front door. He moved slowly, spoke softly, and never wore gloves, a habit his neighbors "
        "thought reckless. To him it was simple courtesy: gloves made his hands clumsy, and clumsy hands "
        "frightened the colony. On the morning the late frost killed the blossoms, he walked the rows "
        "without speaking, and for the first time in years the bees seemed to be keeping a respectful "
        "silence of their own."),
    "glacier": (
        "Glaciers grow where more snow falls in winter than melts in summer. Over many years, the "
        "accumulated snow is compressed into dense ice, and the weight of that ice makes it flow slowly "
        "downhill. A glacier is therefore never truly still, even though its motion may be too slow to "
        "see. Where the ice reaches warmer air or the sea, it melts or breaks away, and the balance "
        "between what is added at the top and lost at the bottom determines whether the glacier "
        "advances or retreats."),
}

_ACT_ROWS = [
    ("beekeeper", "act.reading.key_ideas", "Reading: Key Ideas and Details", "key_ideas_details", "inference",
     "The passage suggests that Tomas avoids wearing gloves mainly because he",
     "believes that gloves would make him clumsy and so disturb the bees.",
     ["gloves made his hands clumsy, and clumsy hands frightened the colony"],
     "The passage gives his reason: gloves make his hands clumsy, and clumsy hands frighten the colony.",
     [("wants to impress his neighbors with his courage around the hives.", "contradicted", "a habit his neighbors thought reckless", "His neighbors thought the habit reckless, and he acts from courtesy to the bees, not to impress anyone."),
      ("has never been stung in thirty years, so gloves seem pointless.", "unsupported", None, "The passage never says whether Tomas has been stung."),
      ("cannot afford protective equipment, so he works without gloves.", "unsupported", None, "Being unable to afford protective equipment is never mentioned; the passage gives courtesy as the reason.")]),
    ("beekeeper", "act.reading.craft_structure", "Reading: Craft and Structure", "craft_structure", "purpose_structure",
     "The comparison of each hive to \"a stranger's front door\" mainly conveys that Tomas",
     "treats the bees with politeness and respect.",
     ["he still approached each hive as though it were a stranger's front door", "To him it was simple courtesy"],
     "Approaching a hive like a stranger's door shows courtesy, which the passage names as his motive.",
     [("is afraid of the bees after thirty years.", "contradicted", "To him it was simple courtesy", "Being afraid of the bees conflicts with the passage, which calls his approach courtesy, not fear."),
      ("expects the bees to attack him.", "unsupported", None, "No expectation of attack is stated."),
      ("is trying to sell honey to his neighbors.", "wrong_scope", "his neighbors thought reckless", "His neighbors appear only as people who judged his habit.")]),
    ("beekeeper", "act.reading.integration", "Reading: Integration of Knowledge and Ideas", "integration_of_knowledge", "inference",
     "The final sentence of the passage most strongly suggests that",
     "the bees seemed to share Tomas's mood after the frost.",
     ["for the first time in years the bees seemed to be keeping a respectful silence of their own"],
     "The bees seeming to keep their own silence suggests they matched his quiet mood.",
     [("the frost had no effect on the colony or on the blossoms nearby.", "contradicted", "the late frost killed the blossoms", "The frost killed the blossoms, so it affected the bees' food."),
      ("Tomas planned to move the hives that day to a more sheltered field.", "unsupported", None, "Moving the hives is never mentioned."),
      ("the bees were noisier than usual on the morning after the frost.", "contradicted", "a respectful silence", "The passage describes a respectful silence, not extra noise.")]),
    ("glacier", "act.reading.key_ideas", "Reading: Key Ideas and Details", "key_ideas_details", "central_idea",
     "Which choice best summarizes the passage?",
     "A glacier forms from compressed snow, flows slowly, and advances or retreats as gain and loss shift.",
     ["Glaciers grow where more snow falls in winter than melts in summer", "the balance between what is added at the top and lost at the bottom determines whether the glacier advances or retreats"],
     "The passage covers formation, slow flow, and the balance that decides advance or retreat.",
     [("Glaciers stay perfectly still unless warm air reaches them and melts their edges.", "contradicted", "A glacier is therefore never truly still", "The passage says a glacier is never truly still."),
      ("Glaciers form only in places that have no summer, where snow never melts at any height.", "wrong_scope", "more snow falls in winter than melts in summer", "The passage says glaciers form where winter snow exceeds summer melt, so summers can exist."),
      ("The sea is the main cause of glacier growth, because moist sea air supplies the snow.", "unsupported", None, "The sea as the main cause of growth is unsupported; it is mentioned only as a place where ice breaks away.")]),
    ("glacier", "act.reading.craft_structure", "Reading: Craft and Structure", "craft_structure", "purpose_structure",
     "The word \"therefore\" in the third sentence signals that the statement that follows",
     "is a conclusion drawn from the description of ice flowing downhill.",
     ["the weight of that ice makes it flow slowly downhill", "A glacier is therefore never truly still"],
     "'Therefore' marks the claim that a glacier is never still as following from its downhill flow.",
     [("contrasts with the idea that ice flows downhill under its own weight.", "contradicted", "makes it flow slowly downhill", "The statement agrees with the idea of flowing ice."),
      ("introduces an unrelated example from another field of science.", "unsupported", None, "An unrelated example is not introduced; the statement continues the same topic of motion."),
      ("repeats the first sentence in slightly different words.", "wrong_scope", "Glaciers grow where more snow falls", "The first sentence is about growth, whereas the third concerns motion.")]),
    ("glacier", "act.reading.integration", "Reading: Integration of Knowledge and Ideas", "integration_of_knowledge", "inference",
     "According to the passage, a glacier will most likely retreat when",
     "the ice lost at its lower end exceeds the snow added at its top.",
     ["the balance between what is added at the top and lost at the bottom determines whether the glacier advances or retreats"],
     "The passage says the balance between gain and loss decides advance or retreat, so greater loss means retreat.",
     [("more snow falls than melts in a year at the upper end of the ice.", "contradicted", "Glaciers grow where more snow falls in winter than melts in summer", "More snow than melt is the condition for growth, not retreat."),
      ("its ice becomes denser as snow is compressed over many years.", "unsupported", None, "Density is described as part of formation and is not linked to retreat."),
      ("it flows more slowly downhill because its ice has become denser.", "unsupported", None, "The passage does not connect slower flow to retreat.")]),
]


def act_more_english() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    counters = dict(_START)
    for i, (skill, area, task, stem, key, wrongs, fix) in enumerate(_ENGLISH):
        counters[task] += 1
        out.append(choice_item(
            f"act-eng-{task}-{counters[task]:02d}", "ACT", _AREAS[area], f"act.english.{skill}", task,
            stem, key, wrongs, [fix, "Eliminate each option for the specific reason it fails, then confirm the key."],
            difficulty=_DIFF[i % 3], template=f"act.english.{task}.original.v2"))
    return out


def act_more_reading(start: int) -> list[dict[str, Any]]:
    out = []
    for i, (pk, skill, area, task, focus, q, key, spans, why, wrongs) in enumerate(_ACT_ROWS, start):
        out.append(reading_item(
            f"act-read-{i:02d}", "ACT", area, skill, task, focus, f"ACT passage: {pk}", _ACT_PASSAGES[pk], q, key,
            _sentences(_ACT_PASSAGES[pk], spans), why, wrongs, difficulty=_DIFF[i % 3]))
    return out
