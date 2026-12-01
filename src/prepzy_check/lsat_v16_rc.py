"""LSAT Reading Comprehension, second depth batch (original, v0.16): six more passages.

Together with the six passages of lsat_v15 this makes twelve: nine single passages and three
comparative-reading pairs, enough for three full Reading Comprehension sections that share no
passage (one comparative pair and three single passages each, 27 questions: six for a pair, seven
for a single passage). Topics are spread over law, humanities, natural science and social science.
All passages, people, places and studies are fictional and written for this bank.

Every question follows the entailment_v2 contract (see lsat_v15): the key cites exact spans, every
distractor is labelled too_broad, too_narrow, contradicted, unsupported or wrong_scope with its own
note. A "half right" option (one correct clause, one wrong clause) is labelled `contradicted` and
its note starts "Half right:". New passages are 450-550 words; for a pair the two passages
together are 450-550 words.
"""
from __future__ import annotations

from prepzy_check.lsat_v15 import W

# ----------------------------------------------------------------------------- N1 natural science
_N1 = (
    "On many coral reefs, colonies of the same species release their eggs and sperm within a few hours "
    "of one another, on one or two nights each year. The timing matters: gametes released alone are "
    "quickly diluted in open water, and fertilization succeeds far more often when the cloud of eggs and "
    "sperm is dense. How colonies, which have no nervous system to speak of, coordinate so precisely has "
    "been debated for decades. The question is practical as well as scientific, because reef managers who "
    "want to forecast the night of spawning, whether to schedule monitoring or to protect breeding sites, "
    "need to know which cue to watch.\n\n"
    "Two explanations have dominated the debate. One holds that the main cue is the moon: colonies detect "
    "the faint change in nighttime light around the full moon and begin releasing some nights later. The "
    "other holds that temperature is the main cue, since water that warms past a threshold in spring "
    "signals that conditions will suit the larvae. Each account fits the pattern at a single site, but "
    "they make different predictions elsewhere. If temperature governs timing, spawning should arrive "
    "earlier in years when spring is warm. If moonlight governs it, spawning should stay tied to the "
    "lunar calendar whatever the weather.\n\n"
    "The marine biologist Wen Halloran studied reefs off the fictional Kessel Islands for nine years. "
    "Divers counted, on every night of the season, the colonies that released gametes. "
    "Across those years the month in which spawning peaked moved by as much as three weeks, tracking "
    "spring water temperature closely, yet within any given month the nights chosen were always within a "
    "few days of the full moon. Her team then covered a group of colonies with filters that dimmed "
    "nighttime light by ninety percent in the weeks before the expected spawning. These shaded colonies "
    "spawned, on average, five nights later than uncovered neighbors, and their release was spread over "
    "more nights.\n\n"
    "Halloran argues that neither account alone is adequate. Temperature, she proposes, sets the month, "
    "acting as a coarse seasonal gate, while moonlight fine-tunes the night, so that colonies that are "
    "ready to spawn wait for a lunar signal in order to act together. She is careful about the limits of "
    "her evidence. The shading experiment involved a single species, and the filters may have altered the "
    "quality of the light as well as its brightness. Other researchers suggest that some species rely on "
    "cues such as the tides, which her design did not examine. Even so, she regards the two-stage model as "
    "the most economical account of the data now available, and she notes that it can be tested "
    "directly: if temperature acts as a gate, colonies held in artificially cool water should fail to "
    "spawn even under a full moon."
)

_N1_Q = [
    ("lsat.rc.main_point", "central_idea", "Which one of the following most accurately expresses the main point of the passage?",
     "Synchronized spawning on reefs is probably produced by two cues acting in sequence, though the evidence for this remains limited.",
     ["Temperature, she proposes, sets the month, acting as a coarse seasonal gate, while moonlight fine-tunes the night",
      "She is careful about the limits of her evidence."],
     "The passage moves from two rival single-cue accounts to Halloran's two-stage proposal and its stated limits.",
     [W("Moonlight alone has been shown to decide when every reef species releases its gametes.", "contradicted",
        "Halloran argues that neither account alone is adequate",
        "Halloran argues that no single cue is adequate, so moonlight alone is not shown to decide spawning."),
      W("Colonies that are shaded from nighttime light stop reproducing altogether.", "contradicted",
        "These shaded colonies spawned, on average, five nights later than uncovered neighbors",
        "The shaded colonies still spawned, only later and over more nights, so they did not stop reproducing."),
      W("The month of peak spawning shifted by weeks from year to year, in step with changes in spring water temperature.", "too_narrow",
        "the month in which spawning peaked moved by as much as three weeks",
        "That is one observation reported in the third paragraph, not the point of the whole passage."),
      W("Researchers have identified the single cue that coordinates the spawning of every coral species on every reef.", "too_broad", None,
        "The passage discusses one set of reefs and one species in the experiment and claims no cue for every species.")],
     "medium"),
    ("lsat.rc.detail", "detail", "According to the passage, it matters that colonies of a species spawn at nearly the same time because",
     "eggs and sperm released by a lone colony are likely to be thinned out before they can unite.",
     ["gametes released alone are quickly diluted in open water, and fertilization succeeds far more often when the cloud of eggs and sperm is dense"],
     "The passage says lone gametes are diluted and that dense clouds of eggs and sperm fertilize more often.",
     [W("larvae can survive only if the water has warmed past a threshold before spawning.", "wrong_scope",
        "since water that warms past a threshold in spring signals that conditions will suit the larvae",
        "The warm-water threshold is offered as a cue for timing, not as the reason that synchrony matters."),
      W("colonies lacking a nervous system cannot release gametes unless other colonies do.", "unsupported", None,
        "The passage says colonies have little nervous system but never says a lone colony cannot release gametes."),
      W("predators are unable to eat more than a small share of eggs released on a single night.", "unsupported", None,
        "Predators and eggs eaten are never mentioned in the passage."),
      W("the moon can be detected by the colonies on only a single night of each year.", "contradicted",
        "colonies detect the faint change in nighttime light around the full moon",
        "The moon's light changes around every full moon, so detection is not confined to a single night of the year.")],
     "easy"),
    ("lsat.rc.inference", "inference", "The passage most strongly supports which one of the following statements about the shaded colonies?",
     "Their release was less tightly synchronized than that of the colonies left uncovered.",
     ["These shaded colonies spawned, on average, five nights later than uncovered neighbors, and their release was spread over more nights."],
     "Release spread over more nights means colonies acted together less closely than uncovered ones did.",
     [W("They produced fewer eggs and sperm in total than the uncovered colonies.", "unsupported", None,
        "The passage says nothing about how many gametes the shaded colonies produced."),
      W("They spawned during a different month from the uncovered colonies.", "unsupported", None,
        "An average delay of five nights does not show that the shaded colonies spawned in another month."),
      W("They failed to spawn in the year that the filters were used.", "contradicted",
        "These shaded colonies spawned",
        "The passage reports that the shaded colonies did spawn, so they did not fail to."),
      W("They belonged to a different species from their uncovered neighbors.", "contradicted",
        "The shading experiment involved a single species",
        "The passage says one species was involved, which conflicts with a different species among the neighbors.")],
     "medium"),
    ("lsat.rc.structure", "purpose_structure", "The author mentions that the two explanations \"make different predictions elsewhere\" primarily in order to",
     "show that observations from more than a single site could help decide between the rival accounts.",
     ["Each account fits the pattern at a single site, but they make different predictions elsewhere."],
     "The sentence sets up the contrast between warm-year and any-year predictions, which a wider study could test.",
     [W("argue that temperature has been proved to govern the timing of spawning.", "unsupported", None,
        "The sentence sets out contrasting predictions and does not say that either explanation has been proved."),
      W("introduce the results that Halloran's team obtained at the Kessel Islands over nine years of observation.", "wrong_scope",
        "The marine biologist Wen Halloran studied reefs off the fictional Kessel Islands for nine years.",
        "Halloran's study is introduced in the following paragraph, not by this sentence about predictions."),
      W("criticize earlier researchers for failing to record the weather.", "unsupported", None,
        "Nothing in the passage faults earlier researchers about weather records."),
      W("claim that moonlight has been shown to be a weaker cue than temperature on most of the reefs studied.", "unsupported", None,
        "No comparison of the strength of the two cues across reefs is made at this point in the passage.")],
     "medium"),
    ("lsat.rc.attitude", "tone", "Halloran's attitude toward her two-stage model, as described in the passage, is best captured by which one of the following?",
     "guarded confidence: she judges it the best account available while naming its limits and a direct way to test it.",
     ["she regards the two-stage model as the most economical account of the data now available",
      "She is careful about the limits of her evidence."],
     "She calls the model the most economical account yet lists limits and proposes a test.",
     [W("firm certainty that the model has now been proved for every reef species, so that no further testing is needed.", "contradicted",
        "The shading experiment involved a single species",
        "She admits the experiment used a single species, so she does not claim proof for every species."),
      W("open scorn for the researchers who suggest that tides rather than moonlight may be the cue for some species.", "unsupported", None,
        "Her attitude toward the tide suggestion is described only as a limit of her design, with no scorn."),
      W("indifference about whether her model can be checked by further work, since she regards the matter as closed.", "contradicted",
        "it can be tested directly",
        "She points out that the model can be tested directly, which shows she cares about checking it."),
      W("regret that the model contradicts the measurements she herself published at the start of her career.", "unsupported", None,
        "No earlier measurements of hers are said to conflict with the model.")],
     "medium"),
    ("lsat.rc.application", "application", "Halloran's two-stage model is most analogous to which one of the following situations?",
     "Orchard workers wait until the fruit ripens, which fixes the season, and then all start together when a bell sounds as a signal.",
     ["Temperature, she proposes, sets the month, acting as a coarse seasonal gate, while moonlight fine-tunes the night, so that colonies that are ready to spawn wait for a lunar signal in order to act together"],
     "A readiness threshold sets the season and a shared signal picks the moment, as with temperature and moonlight.",
     [W("A baker starts the ovens at dawn every day of the year, whatever the weather, and sells bread until noon.", "contradicted",
        "Temperature, she proposes, sets the month",
        "Starting at the same time every day involves no seasonal threshold of the kind that temperature supplies."),
      W("A choir that performs only when its conductor raises a hand, with no condition of any kind about the time of year.", "contradicted",
        "acting as a coarse seasonal gate",
        "A single signal with no seasonal condition lacks the first stage, the coarse gate, of her model."),
      W("Two farmers who sow in different weeks of the spring because each of them has chosen a favorite signal.", "wrong_scope",
        "so that colonies that are ready to spawn wait for a lunar signal in order to act together",
        "In her model the colonies share the signal in order to act together, which two separate favorites do not."),
      W("A shop that opens whenever the first customer of the day arrives, on any day and in any season of the year.", "unsupported", None,
        "Opening on a customer's arrival has neither a seasonal gate nor a shared signal for acting together.")],
     "hard"),
    ("lsat.rc.reasoning", "cr_weaken", "Which one of the following, if true, would most seriously weaken Halloran's claim that moonlight fine-tunes the night of spawning?",
     "Colonies of the studied species kept in darkness and warm water, with no lunar signal, released gametes on the same nights as colonies on the reef.",
     ["while moonlight fine-tunes the night", "colonies that are ready to spawn wait for a lunar signal in order to act together"],
     "Colonies synchronizing with reef colonies in darkness would show that some other cue can fix the night.",
     [W("In a second species, the month of spawning also came a few weeks later after an unusually cold spring than it did the year before.", "contradicted",
        "Temperature, she proposes, sets the month",
        "A later month after a cold spring fits the claim that temperature sets the month, so it does not damage her claim about the night."),
      W("The water temperature on the reefs was recorded by automatic instruments every single day of the nine years of the study, without a gap.", "wrong_scope",
        "Divers counted, on every night of the season, the colonies that released gametes. "
    "Across those years the month in which spawning peaked moved by as much as three weeks",
        "Daily records of temperature say nothing about whether moonlight picks the night."),
      W("Filters of the kind used in the experiment were tested and found to dim every color of light by the same fraction.", "contradicted",
        "the filters may have altered the quality of the light as well as its brightness",
        "Equal dimming of every color removes a doubt about the filters, which helps her rather than weakens her claim."),
      W("A few kinds of coral on the same reef release their eggs at times of year other than spring, including midwinter.", "unsupported", None,
        "Off-season spawners in other kinds of coral leave her claim about this species' nights untouched.")],
     "hard"),
]

# ----------------------------------------------------------------------------- N2 humanities
_N2 = (
    "In 1962, restorers working in the chapel of the fictional town of San Verrano discovered that the "
    "fresco above the altar, long attributed to the painter Orsola Bandini, had been altered. Beneath a "
    "layer of dark varnish and later paint lay a brighter, flatter composition in which the central "
    "figure's robe was blue rather than the deep red that visitors had admired for centuries. The red robe "
    "was so familiar that it appeared on the town's postage stamps and in generations of schoolchildren's "
    "drawings. Chemical "
    "analysis showed that the overpaint had been added roughly a hundred years after the original, "
    "probably to repair damage from water.\n\n"
    "The discovery set off a dispute among conservators that has continued ever since. One camp, which "
    "can be called the restorationists, holds that the purpose of conservation is to return a work as "
    "nearly as possible to the state in which its maker left it. On this view the later paint is a "
    "falsification, and removing it recovers the artist's actual intention. The opposing camp, the "
    "preservationists, replies that a work is not a frozen moment but a historical object that has been "
    "seen, valued and sometimes repaired by many generations. To strip away the red robe, they say, is to "
    "destroy the evidence of how earlier viewers understood the painting, and so to replace a record with "
    "a reconstruction.\n\n"
    "Each camp has a standard objection to the other. Preservationists point out that removing overpaint "
    "is irreversible: once a layer has been dissolved, no later generation can ever look at it again. "
    "Restorationists answer that the irreversibility cuts both ways, since leaving the overpaint in place "
    "also forecloses any chance of seeing the original surface, which may itself deteriorate beneath the "
    "later layer. Neither side denies that a mistake would be costly; they disagree about which mistake "
    "is the more likely and the more serious.\n\n"
    "The conservator Lucia Ferrante, who directed the San Verrano project, rejected both positions as too "
    "simple. She argued that the right question is not what the artist intended but what evidence a "
    "particular decision would destroy and what it would reveal. At San Verrano, she noted, the overpaint "
    "was thin and of uneven quality, so it could be lifted in small sections, and each section could be "
    "photographed in detail and its pigment sampled before removal. Her team cleaned only the lower third "
    "of the wall, documented the work fully, and left the upper two thirds untouched. Ferrante does not "
    "claim that this compromise settles the principle at stake. She claims only that it kept both options "
    "alive: the lower portion now shows the original blue, while the upper retains the red robe that "
    "earlier visitors saw, and a future generation with better techniques can decide what to do with the "
    "rest."
)

_N2_Q = [
    ("lsat.rc.main_point", "central_idea", "Which one of the following most accurately states the main point of the passage?",
     "A dispute among conservators over removing later additions to a painting is addressed by one conservator whose limited approach keeps both options open.",
     ["The discovery set off a dispute among conservators that has continued ever since.",
      "She argued that the right question is not what the artist intended but what evidence a particular decision would destroy and what it would reveal.",
      "She claims only that it kept both options alive"],
     "The passage sets out the two camps and then Ferrante's staged approach that keeps both options open.",
     [W("Conservators now agree that overpaint should always be removed from works of art in order to recover the artist's original intention.", "contradicted",
        "The discovery set off a dispute among conservators that has continued ever since.",
        "The passage says the dispute has continued, so conservators do not agree on removing overpaint."),
      W("Ferrante has shown that the preservationists are right about how works of art should be treated by later generations of conservators.", "contradicted",
        "rejected both positions as too simple",
        "Ferrante rejected both camps' positions as too simple, so she did not side with the preservationists."),
      W("The overpaint at San Verrano was added about a century after the fresco was first painted.", "too_narrow",
        "had been added roughly a hundred years after the original",
        "That is a background fact from the first paragraph and not the point the whole passage makes."),
      W("No work of art should ever be cleaned, repaired or altered by later generations.", "too_broad", None,
        "The passage discusses removing overpaint from one fresco and does not say that any alteration is forbidden.")],
     "medium"),
    ("lsat.rc.detail", "detail", "According to the passage, preservationists regard a work of art as",
     "a historical object whose later changes record how earlier generations viewed it.",
     ["a work is not a frozen moment but a historical object that has been seen, valued and sometimes repaired by many generations",
      "destroy the evidence of how earlier viewers understood the painting"],
     "Preservationists treat the work as a historical object whose later paint shows how earlier viewers saw it.",
     [W("a fixed moment whose meaning is set once its maker has finished it.", "contradicted",
        "a work is not a frozen moment",
        "The preservationists say a work is not a frozen moment, so this restates the opposing view."),
      W("a record that is best protected by keeping it hidden from all viewers.", "unsupported", None,
        "The passage never says that works should be hidden from viewers, only that overpaint should stay."),
      W("a chemical object whose condition matters more than its appearance.", "unsupported", None,
        "No ranking of condition above appearance is attributed to the preservationists."),
      W("a document that conservators alone are qualified to interpret.", "unsupported", None,
        "The passage gives no view about who is qualified to interpret works.")],
     "easy"),
    ("lsat.rc.inference", "inference", "The passage most strongly supports the inference that restorationists would agree with which one of the following?",
     "Leaving later paint on a work is also a choice that can have lasting costs for the original.",
     ["Restorationists answer that the irreversibility cuts both ways, since leaving the overpaint in place also forecloses any chance of seeing the original surface"],
     "They argue that keeping overpaint blocks any view of the original and risks its deterioration.",
     [W("Removing overpaint is a decision that carries no risk of loss.", "contradicted",
        "Neither side denies that a mistake would be costly",
        "Neither side denies that mistakes are costly, so restorationists do not call removal risk-free."),
      W("The overpaint at San Verrano had been applied by Bandini herself.", "contradicted",
        "added roughly a hundred years after the original",
        "The overpaint came about a century after the original, so Bandini could not have applied it."),
      W("Preservationists are wrong to place any value on how earlier viewers saw the painting over the years.", "unsupported", None,
        "The restorationists' reply concerns irreversibility and does not say that earlier viewers' views lack value."),
      W("Documentation of a work's layers makes removal unnecessary.", "wrong_scope",
        "each section could be photographed in detail and its pigment sampled before removal",
        "Documentation is Ferrante's practice and has no link to the restorationists' argument about leaving paint in place.")],
     "medium"),
    ("lsat.rc.structure", "purpose_structure", "The author's mention that Ferrante's team cleaned only the lower third of the wall serves primarily to",
     "illustrate a way of proceeding that preserves both options for a future generation to judge.",
     ["Her team cleaned only the lower third of the wall, documented the work fully, and left the upper two thirds untouched.",
      "a future generation with better techniques can decide what to do with the rest"],
     "Cleaning one portion and leaving the rest untouched gives both the original and the later paint a future.",
     [W("demonstrate that the overpaint was too thick to be removed from the whole wall.", "contradicted",
        "the overpaint was thin and of uneven quality",
        "The passage says the overpaint was thin, so thickness is not the reason that cleaning stopped at a third."),
      W("show that Ferrante had abandoned the aim of documenting the work.", "contradicted",
        "documented the work fully",
        "The same sentence says the work was documented fully, which conflicts with abandoning the aim."),
      W("prove that restorationists are correct about the artist's intention.", "wrong_scope",
        "rejected both positions as too simple",
        "Ferrante rejected both positions, so her partial cleaning is not offered as proof for either camp."),
      W("explain why the town of San Verrano chose to close its chapel.", "unsupported", None,
        "The chapel's closing is never mentioned anywhere in the passage.")],
     "medium"),
    ("lsat.rc.attitude", "tone", "The author's presentation of Ferrante's approach is best described as",
     "reportorial, presenting it as a compromise without claiming that it settles the underlying dispute.",
     ["Ferrante does not claim that this compromise settles the principle at stake."],
     "The author describes the compromise and repeats that it does not settle the principle.",
     [W("triumphant, treating the approach as the end of the debate.", "contradicted",
        "Ferrante does not claim that this compromise settles the principle at stake.",
        "The passage states that the compromise does not settle the principle, which rules out a triumphant ending to the debate."),
      W("scornful, suggesting that she was foolish to leave two thirds of the wall untouched.", "unsupported", None,
        "Nothing in the passage mocks her decision about the untouched portion."),
      W("anxious, warning that the upper portion is likely to deteriorate soon.", "unsupported", None,
        "The passage gives no warning about the condition of the upper portion."),
      W("puzzled, unable to say what Ferrante believes about conservation.", "contradicted",
        "She argued that the right question is not what the artist intended",
        "The passage states her belief about the right question plainly, so the author is not puzzled by it.")],
     "medium"),
    ("lsat.rc.application", "application", "Which one of the following is most analogous to Ferrante's handling of the San Verrano fresco?",
     "An archaeologist unsure about a buried wall opens one trench, records it fully, and leaves the rest buried for better techniques.",
     ["Her team cleaned only the lower third of the wall, documented the work fully, and left the upper two thirds untouched.",
      "a future generation with better techniques can decide what to do with the rest"],
     "One recorded trench with the rest left for later methods mirrors a partial, documented cleaning.",
     [W("A curator who strips every later addition from an old statue so that the statue matches its first design exactly.", "contradicted",
        "rejected both positions as too simple",
        "Removing every later addition is the restorationist position that Ferrante rejected as too simple."),
      W("A curator who forbids any examination of a painting so that nothing is ever disturbed.", "contradicted",
        "each section could be photographed in detail and its pigment sampled before removal",
        "Forbidding all examination conflicts with her detailed photographing and sampling of each section."),
      W("A mayor who repaints an old mural in bright colors to attract visitors.", "unsupported", None,
        "Repainting to attract visitors has no link to documenting evidence or keeping options open."),
      W("A dealer who sells half of a painting so that two buyers can each own part.", "wrong_scope",
        "left the upper two thirds untouched",
        "Dividing the work between owners has no link to leaving part untouched for later decisions.")],
     "hard"),
    ("lsat.rc.reasoning", "cr_strengthen", "Which one of the following, if true, would most support Ferrante's contention that the right question concerns the evidence a decision would destroy?",
     "Later methods have often revealed useful evidence in material that earlier restorers judged worthless and would have destroyed.",
     ["what evidence a particular decision would destroy and what it would reveal"],
     "Useful evidence found in material that restorers would have destroyed shows why a decision's effect on evidence matters.",
     [W("The artist's own letters state which color she intended for the central robe of the figure above the altar.", "contradicted",
        "not what the artist intended",
        "This points to the artist's intention, which Ferrante says is not the right question to ask."),
      W("Visitors to the chapel prefer the red robe to the blue robe.", "wrong_scope",
        "the deep red that visitors had admired for centuries",
        "Visitors' preferences do not bear on what evidence a decision would destroy."),
      W("Chemical analysis of overpaint is cheaper and quicker than the analysis of an original paint surface beneath it.", "unsupported", None,
        "The cost of analysis says nothing about the value of the evidence that a decision would destroy."),
      W("Water damage is the most common reason that frescoes are repainted.", "wrong_scope",
        "probably to repair damage from water",
        "The common causes of repainting do not show why destroyed evidence should guide a decision.")],
     "hard"),
]

# ----------------------------------------------------------------------------- N3 social science
_N3 = (
    "Until the second half of the nineteenth century, the towns of the fictional country of Valdoria kept "
    "their own local time, set by the sun at noon. Local time was a matter of civic pride, and many towns "
    "kept a public clock in the market square. A traveler going from the capital to a port two hundred "
    "kilometers away would find the clocks differing by nearly a quarter of an hour. In 1884 the Valdorian "
    "parliament adopted a single national time, and within a decade nearly every town had followed. "
    "Historians have offered two main explanations of this change.\n\n"
    "The first, associated with the economic historian Hana Lindqvist, emphasizes coordination. By the "
    "1870s the railways ran timetables that had to be printed for dozens of stations, and because each "
    "station's local time required its own conversion table, conversion errors were blamed for several "
    "collisions. A single national time, on this account, was the cheapest solution to a practical problem, "
    "and towns adopted it as soon as it became cheaper to follow the railways than to resist them. "
    "Lindqvist points to records showing that towns on rail lines adopted national time years before towns "
    "in the interior did.\n\n"
    "The second explanation, advanced by the political scientist Tobias Merriweather, emphasizes the state. "
    "He observes that the same parliament that adopted national time also standardized weights, postal "
    "rates and school calendars within that decade, and he argues that these measures were parts of a "
    "deliberate effort to make the population legible and governable from the capital. On this account the "
    "railways were an occasion rather than a cause: a government set on uniformity would have found some "
    "other pretext. Merriweather notes that several interior towns with no railway at all adopted national "
    "time within two years of a law requiring the clocks on town halls to show it.\n\n"
    "The author regards the two explanations as complementary rather than rival, though each has a "
    "weakness. Lindqvist's evidence accounts well for the order in which towns changed, since rail towns "
    "went first, but says little about why parliament acted in 1884 and not a decade earlier, when the "
    "timetables were already tangled. Merriweather's account explains the timing and the law that made "
    "town halls comply, but not why rail towns needed no law and changed on their own. A combined account "
    "would hold that the railways created a practical demand that individual towns began to meet by "
    "themselves, and that the state later turned a partial and uneven practice into a uniform one. What "
    "neither historian has examined is whether ordinary townspeople, as distinct from officials and "
    "railway managers, regarded the change as a gain or a loss. The surviving records are mostly official, "
    "and they may make that question impossible to answer."
)

_N3_Q = [
    ("lsat.rc.main_point", "central_idea", "Which one of the following most accurately expresses the main point of the passage?",
     "Two accounts of Valdoria's adoption of national time each explain part of it and can be combined, though a question about townspeople remains.",
     ["The author regards the two explanations as complementary rather than rival, though each has a weakness.",
      "What neither historian has examined is whether ordinary townspeople"],
     "The final paragraph treats the two accounts as complementary, each partial, and names an unexamined question.",
     [W("Railway collisions were the sole reason that the Valdorian parliament chose to adopt a single national time for the whole country in 1884.", "contradicted",
        "The author regards the two explanations as complementary rather than rival",
        "The author treats both railways and state action as parts of the explanation, so collisions are not presented as the sole reason."),
      W("Merriweather has shown that Lindqvist's explanation of the change is mistaken.", "contradicted",
        "complementary rather than rival",
        "The author calls the accounts complementary rather than rival, so neither is shown to be mistaken."),
      W("Rail towns changed their clocks well ahead of inland towns.", "too_narrow",
        "towns on rail lines adopted national time years before towns in the interior did",
        "This is one piece of Lindqvist's evidence in the second paragraph and not the main point of the passage."),
      W("National clocks have always been imposed on populations against their wishes.", "too_broad", None,
        "The passage is about one country's change and says that townspeople's opinions were never examined.")],
     "medium"),
    ("lsat.rc.detail", "detail", "According to the passage, Lindqvist cites which one of the following as evidence for her explanation?",
     "A difference in when rail towns and interior towns changed to national time.",
     ["Lindqvist points to records showing that towns on rail lines adopted national time years before towns in the interior did."],
     "Lindqvist points to rail towns adopting national time years before interior towns.",
     [W("A law requiring that town hall clocks show national time.", "wrong_scope",
        "a law requiring the clocks on town halls to show it",
        "The town hall law is evidence that Merriweather cites, not Lindqvist."),
      W("The standardizing of weights and postal rates in the same decade.", "wrong_scope",
        "also standardized weights, postal rates and school calendars within that decade",
        "The other standardized measures are part of Merriweather's evidence, not hers."),
      W("A decline in collisions once all stations printed national time.", "unsupported", None,
        "The passage does not report any fall in collisions after the change to national time."),
      W("Letters from ordinary townspeople praising the new clocks.", "contradicted",
        "The surviving records are mostly official",
        "The author says the surviving records are mostly official and that townspeople's views were not examined.")],
     "easy"),
    ("lsat.rc.inference", "inference", "If the combined account described in the passage is correct, which one of the following would most likely be true?",
     "Some rail towns changed their clocks without being compelled by law.",
     ["why rail towns needed no law and changed on their own",
      "individual towns began to meet by themselves"],
     "The combined account has towns acting on their own before the state made the practice uniform.",
     [W("Every interior town changed its clocks before the law was passed.", "unsupported", None,
        "Nothing in the combined account says that interior towns, with no railway, changed before the law."),
      W("Parliament was unaware of the railways' timetables in 1884.", "unsupported", None,
        "The passage never discusses what parliament knew about the timetables."),
      W("Rail towns changed their clocks later than interior towns.", "contradicted",
        "since rail towns went first",
        "Rail towns went first according to the author, so they did not change later than interior towns."),
      W("Local time had never differed between neighboring towns.", "contradicted",
        "would find the clocks differing by nearly a quarter of an hour",
        "The first paragraph reports clocks differing between towns, so local times did differ.")],
     "medium"),
    ("lsat.rc.structure", "purpose_structure", "The author's final two sentences serve primarily to",
     "name a question about townspeople that neither explanation has examined and say it may be impossible to resolve.",
     ["What neither historian has examined is whether ordinary townspeople",
      "and they may make that question impossible to answer"],
     "The sentences name an unexamined question and note that the mostly official records may not answer it.",
     [W("restate the strongest evidence for Merriweather's account over Lindqvist's in order to settle the dispute between them.", "wrong_scope",
        "Merriweather's account explains the timing and the law that made town halls comply",
        "Merriweather's evidence is weighed in earlier sentences, and the closing sentences compare neither account's evidence."),
      W("defend the view that officials and railway managers misjudged the change.", "unsupported", None,
        "Neither closing sentence says that officials or managers misjudged anything."),
      W("show that both historians relied on unofficial sources.", "contradicted",
        "The surviving records are mostly official",
        "The author calls the surviving records mostly official, so the sources were not unofficial."),
      W("argue that national time was harmful to ordinary townspeople.", "unsupported", None,
        "The author says it is unknown whether townspeople saw gain or loss, and does not call the change harmful.")],
     "medium"),
    ("lsat.rc.attitude", "tone", "The author's attitude toward the two historians' explanations is best described as",
     "balanced, saying that each account explains part of the change but leaves something unexplained.",
     ["Lindqvist's evidence accounts well for the order in which towns changed",
      "Merriweather's account explains the timing and the law that made town halls comply"],
     "The author credits each account for what it explains and then notes what it cannot account for.",
     [W("wholehearted approval of Lindqvist's account together with outright rejection of Merriweather's account.", "contradicted",
        "Merriweather's account explains the timing and the law that made town halls comply",
        "The author credits Merriweather's account with explaining the timing and the town hall law, so it is not rejected."),
      W("open contempt for both explanations as the work of amateurs.", "unsupported", None,
        "The author never questions either historian's competence and gives credit to both."),
      W("complete neutrality, declining to say anything about the strengths of either.", "contradicted",
        "Lindqvist's evidence accounts well for the order in which towns changed",
        "The author does say what each account does well, so neutrality that declines to evaluate does not fit."),
      W("enthusiastic certainty that the combined account is proven.", "unsupported", None,
        "The combined account is offered as a proposal, and the author notes a question that cannot be answered.")],
     "medium"),
    ("lsat.rc.application", "application", "Merriweather's reasoning about the railways is most analogous to which one of the following?",
     "A critic who holds that a city's new fares, bike lanes and parking measures are parts of one deliberate effort to cut car use, and that a strike was merely an occasion.",
     ["these measures were parts of a deliberate effort to make the population legible and governable from the capital",
      "the railways were an occasion rather than a cause: a government set on uniformity would have found some other pretext"],
     "A critic who sees one deliberate plan and treats a strike as an occasion matches his view of the railways.",
     [W("A critic who argues that a city's new bike lanes appeared because a single transit strike made driving impractical, with no wider plan behind them.", "contradicted",
        "the railways were an occasion rather than a cause",
        "Treating the strike as the cause makes it the reverse of his view that such an event is merely an occasion."),
      W("A critic who thinks a city's several new rules were adopted by chance and have no common purpose.", "contradicted",
        "a deliberate effort",
        "Rules with no common purpose conflict with his view that the measures formed a deliberate effort."),
      W("A critic who proposes that a city's fare rise was the cheapest answer to a budget shortfall.", "wrong_scope",
        "A single national time, on this account, was the cheapest solution to a practical problem",
        "The cheapest-solution view belongs to Lindqvist's account, not to his emphasis on the state."),
      W("A critic who argues that the residents of a city welcomed its new parking rules.", "unsupported", None,
        "Residents' reactions are the question that no historian examined, so they are no part of his reasoning.")],
     "hard"),
    ("lsat.rc.reasoning", "cr_weaken", "Which one of the following, if true, would most seriously weaken Merriweather's claim that a government set on uniformity would have found some other pretext?",
     "In the decades before any railway was built, the government repeatedly declined to consider uniform measures of any kind.",
     ["the railways were an occasion rather than a cause: a government set on uniformity would have found some other pretext"],
     "A parliament uninterested in uniformity before railways suggests the railways, not the state's aims, brought the change.",
     [W("In the decade of national time, parliament also set common standards for weights, mail charges and school terms.", "contradicted",
        "also standardized weights, postal rates and school calendars within that decade",
        "This is the evidence Merriweather already cites, and it supports his claim rather than weakening it."),
      W("Many town hall clocks were costly to replace when the national time law took effect.", "wrong_scope",
        "a law requiring the clocks on town halls to show it",
        "The cost of replacing clocks does not bear on whether the state would have found another pretext."),
      W("School calendars differed widely from region to region before 1884.", "wrong_scope",
        "school calendars",
        "Differences in school calendars before 1884 say nothing about whether the railways were a cause."),
      W("Some interior towns kept local time for a few years after the law was passed.", "unsupported", None,
        "Late interior towns fit either account and do not show that the state needed the railways as a pretext.")],
     "hard"),
]

# ----------------------------------------------------------------------------- N4 law
_N4 = (
    "For much of the twentieth century, courts in the fictional jurisdiction of Estmere admitted "
    "scientific testimony under a simple test: an expert's method had to be \"generally accepted\" in the "
    "relevant field. The test had the virtue of being easy to apply, since a judge needed only to ask "
    "the experts what their field accepted, and courts liked it because it spared them from making "
    "scientific judgments of their own. Its weakness became apparent in the 1990s, when a series of "
    "convictions resting on forensic techniques, such as the comparison of tool marks, were overturned "
    "after studies found that examiners could not reliably match marks to the tools that made them. The "
    "techniques had been generally accepted precisely because the only people asked were the practitioners "
    "who used them.\n\n"
    "In response, the Estmere Supreme Court in 2003 replaced general acceptance with a reliability "
    "inquiry. Under the new approach, a trial judge must decide before any testimony is heard whether the "
    "method has been tested, whether its error rate is known, and whether independent scholars have "
    "reviewed it. Judges thus became gatekeepers, responsible for keeping unreliable science away from "
    "juries. The court's opinion added that the inquiry was meant to be flexible, so that a new method "
    "would not be shut out merely because few practitioners yet used it. Supporters argue that this is a "
    "proper judicial function, since deciding what evidence a jury may hear has always been a judge's "
    "task.\n\n"
    "Critics raise two objections, neither new in kind, since lawyers have long argued about how much "
    "courts should trust specialists. The first is that few judges have scientific training, so a "
    "reliability inquiry asks them to evaluate studies they may not understand, with the result that the "
    "same technique may be admitted by one judge and excluded by another. The legal scholar Imre Valdes, "
    "a fictional researcher, found that Estmere judges excluded challenged testimony in only a small "
    "fraction of cases, and that exclusions were more frequent in civil trials than in criminal ones. The "
    "second objection is that gatekeeping inverts the proper allocation of roles: weighing conflicting "
    "expert opinion is, critics say, a matter for the jury, and a judge who excludes an expert has "
    "decided a factual dispute that was not hers to decide.\n\n"
    "Valdes herself draws a more modest conclusion than either camp. Her data, she says, cannot show that "
    "judges are poor gatekeepers, since a low exclusion rate may mean only that most challenged testimony "
    "was reliable. What the data do show is that the inquiry is applied unevenly, and she proposes that "
    "courts appoint neutral scientific advisers to assist judges without taking the decision from them. A "
    "neutral adviser, she argues, would answer the first objection by supplying the training that judges "
    "lack, while leaving the second untouched, because the judge would still decide admissibility."
)

_N4_Q = [
    ("lsat.rc.main_point", "central_idea", "Which one of the following most accurately expresses the main point of the passage?",
     "Estmere's move to judicial screening of scientific evidence has drawn criticism, and one scholar's modest reading of the data supports giving judges neutral help.",
     ["Valdes herself draws a more modest conclusion than either camp.",
      "she proposes that courts appoint neutral scientific advisers to assist judges without taking the decision from them"],
     "The passage traces the change of test, the objections to it, and Valdes's modest conclusion and proposal.",
     [W("Estmere's judges have proved themselves unfit to decide what scientific evidence juries may hear, as the data on exclusions plainly show.", "contradicted",
        "Her data, she says, cannot show that judges are poor gatekeepers",
        "Valdes says her data cannot show that judges are poor gatekeepers, so unfitness is not proved."),
      W("The general acceptance test should be restored because it is easier for judges to apply.", "unsupported", None,
        "The passage notes that the old test was easy to apply but never recommends bringing it back."),
      W("Convictions based on tool-mark comparisons were overturned in the 1990s.", "too_narrow",
        "convictions resting on forensic techniques, such as the comparison of tool marks, were overturned",
        "That is background from the first paragraph and not the point that the whole passage makes."),
      W("Courts everywhere have given up trying to keep unreliable science from juries.", "too_broad", None,
        "The passage concerns one jurisdiction and says that its courts adopted a reliability inquiry.")],
     "medium"),
    ("lsat.rc.detail", "detail", "According to the passage, the general acceptance test proved weak because",
     "the experts who were asked to vouch for a method were the same people who relied on it.",
     ["The techniques had been generally accepted precisely because the only people asked were the practitioners who used them."],
     "The passage says the techniques counted as accepted because only their own practitioners were asked.",
     [W("judges were unable to find any experts willing to testify about forensic methods.", "unsupported", None,
        "The passage does not say that experts were unwilling to testify."),
      W("it required judges to study error rates before any testimony was heard.", "wrong_scope",
        "a trial judge must decide before any testimony is heard whether the method has been tested",
        "The error-rate requirement belongs to the replacement inquiry and not to the general acceptance test."),
      W("it allowed juries to decide which scientific methods were reliable.", "unsupported", None,
        "Under the old test the passage says judges asked experts, and it never gives juries that task."),
      W("studies showed that tool-mark examiners agreed with one another too often.", "contradicted",
        "examiners could not reliably match marks to the tools that made them",
        "The studies found that examiners could not reliably match marks, which is a failure of accuracy and not of too much agreement.")],
     "easy"),
    ("lsat.rc.inference", "inference", "The passage most strongly supports which one of the following statements about Valdes's finding that judges rarely excluded challenged testimony?",
     "A low rate of exclusion does not by itself show that judges apply the reliability inquiry badly.",
     ["a low exclusion rate may mean only that most challenged testimony was reliable"],
     "Valdes points out that a low exclusion rate could simply reflect that most challenged testimony was reliable.",
     [W("It establishes that the bulk of the challenged testimony was in fact reliable, as the rate of exclusion indicates.", "contradicted",
        "may mean only that most challenged testimony was reliable",
        "Valdes says the rate may mean this, which falls short of proving it."),
      W("It shows that civil judges are more careful than criminal judges.", "unsupported", None,
        "Greater exclusion in civil trials is reported, but the passage never ties it to greater care."),
      W("It resolves the critics' objection about the roles of judge and jury.", "wrong_scope",
        "a judge who excludes an expert has decided a factual dispute that was not hers to decide",
        "The role objection concerns who decides, and the exclusion rate does not address who should decide."),
      W("It was reported by critics who oppose gatekeeping altogether.", "unsupported", None,
        "Valdes is described as drawing a more modest conclusion than either camp, not as an opponent of gatekeeping.")],
     "medium"),
    ("lsat.rc.structure", "purpose_structure", "The author mentions Valdes's finding that exclusions were more frequent in civil trials than in criminal ones primarily in order to",
     "give an example of the uneven application of the reliability inquiry that the first objection predicts.",
     ["the same technique may be admitted by one judge and excluded by another",
      "What the data do show is that the inquiry is applied unevenly"],
     "The finding is evidence that the inquiry is applied unevenly, as the first objection predicts.",
     [W("show that civil trials involve more scientific testimony than criminal trials do, which explains the higher rate of exclusion.", "unsupported", None,
        "The passage does not compare the amount of scientific testimony in civil and criminal trials."),
      W("support the claim that juries should weigh conflicting expert opinion.", "wrong_scope",
        "weighing conflicting expert opinion is, critics say, a matter for the jury",
        "The jury objection is a separate point, and the finding is not offered in support of it."),
      W("argue that the general acceptance test would have excluded more testimony.", "unsupported", None,
        "No comparison with the number of exclusions under the old test is made."),
      W("prove that judges exclude testimony for reasons unrelated to its reliability.", "contradicted",
        "cannot show that judges are poor gatekeepers",
        "Valdes says the data cannot show poor gatekeeping, so they do not prove unrelated reasons.")],
     "medium"),
    ("lsat.rc.attitude", "tone", "Valdes's stance toward the critics' first objection, as described in the passage, is best characterized as",
     "qualified agreement: she accepts that the inquiry gets applied unevenly but declines to conclude that judges gatekeep poorly.",
     ["What the data do show is that the inquiry is applied unevenly",
      "Her data, she says, cannot show that judges are poor gatekeepers"],
     "She accepts the unevenness the objection predicts but will not infer poor gatekeeping from the data.",
     [W("complete acceptance of the objection, since she holds on the strength of her data that judges gatekeep poorly.", "contradicted",
        "Her data, she says, cannot show that judges are poor gatekeepers",
        "Valdes denies that her data show poor gatekeeping, so her acceptance is not complete."),
      W("flat rejection, since she thinks judges apply the inquiry evenly.", "contradicted",
        "the inquiry is applied unevenly",
        "She says the inquiry is applied unevenly, which does not amount to rejecting the objection."),
      W("amusement at critics who raise a problem that has no practical effect.", "unsupported", None,
        "No amusement is attributed to her and she proposes a remedy for the problem."),
      W("neutrality about whether training would help judges decide admissibility.", "contradicted",
        "would answer the first objection by supplying the training that judges lack",
        "She argues that a neutral adviser would supply the missing training, so she is not neutral on whether training helps.")],
     "hard"),
    ("lsat.rc.application", "application", "Valdes's proposal is most analogous to which one of the following?",
     "A city council that retains an independent engineer to advise and assist its members on a bridge-safety standard but keeps the final decision.",
     ["she proposes that courts appoint neutral scientific advisers to assist judges without taking the decision from them"],
     "An independent adviser who informs a decision that the council still makes parallels advisers who assist judges.",
     [W("A city council that hands the final vote on a bridge-safety standard over to an independent engineer, who alone makes the choice.", "contradicted",
        "without taking the decision from them",
        "Handing the final vote to the engineer takes the decision from the decision-makers, which her proposal avoids."),
      W("A city council that votes on a bridge-safety standard with no outside advice of any kind, relying solely on its own members.", "contradicted",
        "assist judges",
        "Voting with no outside advice provides no assistance, which is the opposite of her proposal."),
      W("A city council that asks the firm that built a particular bridge whether its own design is acceptable to the public.", "wrong_scope",
        "the only people asked were the practitioners who used them",
        "Asking those who use a method whether it is acceptable resembles the old test, not neutral advice."),
      W("A city council that votes on a bridge-safety standard after a public petition is delivered to the council chamber.", "unsupported", None,
        "A petition from the public is not an adviser with scientific expertise helping the council decide.")],
     "medium"),
    ("lsat.rc.reasoning", "cr_strengthen", "Which one of the following, if true, would most strengthen the critics' first objection?",
     "Judges who had taken a statistics course ruled more consistently with one another on the same challenged testimony than judges who had not.",
     ["a reliability inquiry asks them to evaluate studies they may not understand, with the result that the same technique may be admitted by one judge and excluded by another"],
     "Better consistency among trained judges links the lack of training to the inconsistent rulings the objection describes.",
     [W("Jury awards in civil trials in Estmere tend to be larger than the awards made in comparable cases decided in earlier decades.", "wrong_scope",
        "exclusions were more frequent in civil trials than in criminal ones",
        "The size of jury awards has no bearing on whether judges' rulings depend on their training."),
      W("Trials in Estmere that involve forensic testimony usually last longer than trials without it.", "unsupported", None,
        "The length of trials says nothing about the consistency of judges' rulings."),
      W("Examiners who compare tool marks agree with one another more often in laboratory tests than in casework.", "wrong_scope",
        "examiners could not reliably match marks to the tools that made them",
        "The agreement of examiners concerns the forensic technique, not the consistency of judges."),
      W("The Estmere Supreme Court adopted the reliability inquiry after reviewing the studies of tool-mark comparison.", "contradicted",
        "the Estmere Supreme Court in 2003 replaced general acceptance with a reliability inquiry",
        "The court's reasons for the change do not show judges ruling inconsistently under the new inquiry.")],
     "hard"),
]

# ----------------------------------------------------------------------------- C1 humanities pair
_C1 = (
    "Passage A\n"
    "A poem is not a message with decorations. When the fictional poet Esmé Valcourt ended each stanza of "
    "\"The Lantern Tide\" with the same rhyme, the repetition did what her words alone could not: it made "
    "the sea's return feel inevitable. A translator who renders the stanzas in loose prose, conveying only "
    "what the lines say, has delivered a summary and called it the poem. Such a version informs the reader "
    "but does not move the reader in the way the original does. Take away the rhyme and the reader meets the "
    "sea's return only as information, a fact about tides, and never feels the pull of it. For this reason translators of poetry "
    "should treat rhyme and meter as part of what is being translated. The task is hard, and an exact "
    "copy of the original sound is usually impossible in a language with different resources. But "
    "difficulty does not excuse abandoning the effort. A translator who finds a rhyme impossible should "
    "look for an equivalent effect, such as a refrain, an echo of vowels or a steady rhythm, rather than "
    "give up form entirely. The reader who knows no other language has no way of checking what was lost, "
    "and so depends on the translator to preserve whatever can be preserved. Those who call form mere "
    "ornament have rarely tried to write without it themselves.\n\n"
    "Passage B\n"
    "Advocates of form-preserving translation are right that a poem's sound matters, but they "
    "underestimate what the pursuit of rhyme costs. A translator committed to rhyming every stanza soon "
    "chooses words because they sound right rather than because they mean right. In many published "
    "versions of poems like \"The Lantern Tide,\" such choices have added images that the poet never wrote "
    "and removed images that she did. The reader of such a version gets a pleasing poem, but it is a "
    "different poem, and its readers praise the poet for skills that belong to the translator while the "
    "poet's actual choices disappear from view. Cleverness in a translator is no virtue when it replaces the poet's choices. I do not claim that form never matters. Where the form is the point, as in a poem "
    "built around a pun or a repeated word whose meaning shifts, the translator must work to reproduce it. "
    "But in most poems form serves meaning, and when the two conflict the translator's first duty is to "
    "the meaning, because a reader can always add music of their own to an accurate version, whereas no "
    "reader can remove an invented image from a pleasing one. A translator can help such readers by "
    "adding notes on the sound of the original. Such notes respect both the poem and the reader, who is "
    "then free to decide how much weight the sound deserves."
)

_C1_Q = [
    ("lsat.rc.comparative", "cross_text", "Which one of the following most accurately describes the relationship between the two passages?",
     "Passage B accepts a central point of Passage A but argues that acting on it can clash with a duty that matters more.",
     ["translators of poetry should treat rhyme and meter as part of what is being translated",
      "Advocates of form-preserving translation are right that a poem's sound matters",
      "when the two conflict the translator's first duty is to the meaning"],
     "Passage B grants that sound matters yet ranks fidelity of meaning higher when the two conflict.",
     [W("Passage B offers further examples in support of the position that Passage A defends.", "contradicted",
        "they underestimate what the pursuit of rhyme costs",
        "Passage B says the advocates underestimate the cost of pursuing rhyme, so it does not add support for them."),
      W("Passage B disputes Passage A's claim that readers without the original language cannot check what was lost.", "unsupported", None,
        "Passage B never discusses whether readers can check what a translation has lost, so it cannot be disputing that claim."),
      W("Passage B argues that Passage A's position has no merit of any kind.", "contradicted",
        "Advocates of form-preserving translation are right that a poem's sound matters",
        "Passage B begins by granting that the advocates are right about sound, so it finds some merit in their position."),
      W("Both passages recommend that translators give up rhyme entirely in favor of prose.", "contradicted",
        "rather than give up form entirely",
        "Passage A says translators should not give up form entirely, so it does not recommend dropping rhyme for prose.")],
     "hard"),
    ("lsat.rc.agreement", "cross_text", "The authors of the two passages would be most likely to agree with which one of the following?",
     "A rendering that keeps a poem's sense while losing its sound leaves out something that matters.",
     ["Such a version informs the reader but does not move the reader in the way the original does.",
      "Advocates of form-preserving translation are right that a poem's sound matters"],
     "Passage A says a sense-only version fails to move readers and Passage B grants that sound matters.",
     [W("An exact copy of a poem's original sound can nearly always be produced in another language.", "contradicted",
        "an exact copy of the original sound is usually impossible",
        "Passage A says an exact copy of the sound is usually impossible, so the authors would not claim it is nearly always possible."),
      W("Readers who know the original language have no need of a translator's help or notes.", "unsupported", None,
        "Neither passage discusses readers who already know the original language."),
      W("Poems built on puns should be translated into prose that explains the pun.", "contradicted",
        "the translator must work to reproduce it",
        "Passage B says translators must work to reproduce the form where it is the point, as with a pun, rather than explain it."),
      W("The best translations of poems are those that add the most new images.", "unsupported", None,
        "Neither passage praises added images, and Passage B treats invented images as a fault.")],
     "medium"),
    ("lsat.rc.detail", "detail", "According to Passage A, a translator who cannot reproduce a poem's rhyme should",
     "seek an equivalent effect through another device, such as a refrain or a steady rhythm.",
     ["A translator who finds a rhyme impossible should look for an equivalent effect, such as a refrain, an echo of vowels or a steady rhythm"],
     "Passage A advises looking for an equivalent effect such as a refrain, an echo of vowels or a steady rhythm.",
     [W("put the stanzas into plain prose so that the sense comes across clearly.", "contradicted",
        "has delivered a summary and called it the poem",
        "Passage A calls a loose-prose version a summary and not the poem, so it would not advise this."),
      W("decline to translate any poem whose sound cannot be copied exactly.", "contradicted",
        "difficulty does not excuse abandoning the effort",
        "Passage A says difficulty does not excuse abandoning the effort, so declining is not what it advises."),
      W("add notes for the reader describing how the original sounded.", "wrong_scope",
        "A translator can help such readers by adding notes on the sound of the original.",
        "Adding notes is the suggestion of Passage B and not Passage A."),
      W("choose whichever words sound best even if they alter the sense of the lines.", "wrong_scope",
        "chooses words because they sound right rather than because they mean right",
        "Choosing words for sound at the expense of sense is the fault that Passage B describes, not advice from Passage A.")],
     "easy"),
    ("lsat.rc.inference", "inference", "The author of Passage B would most likely say that a translation containing images that the original poet never wrote is",
     "less faithful to the poem than a plainer version in which no images have been added.",
     ["such choices have added images that the poet never wrote and removed images that she did",
      "no reader can remove an invented image from a pleasing one"],
     "Passage B treats invented images as a fault that readers cannot repair, so a plain accurate version is more faithful.",
     [W("acceptable whenever the added images improve the rhyme of a stanza.", "contradicted",
        "the translator's first duty is to the meaning",
        "Passage B says the first duty is to the meaning, so improving rhyme at the expense of the images is not acceptable."),
      W("unavoidable in every translation of a poem from any language.", "too_broad", None,
        "Passage B blames added images on the pursuit of rhyme and does not say they occur in every translation."),
      W("evidence that the translator misunderstood the language of the original.", "unsupported", None,
        "Passage B attributes added images to choosing words for sound, not to misunderstanding the language."),
      W("required for any poem that is built around a pun.", "wrong_scope",
        "Where the form is the point, as in a poem built around a pun or a repeated word whose meaning shifts",
        "A pun calls for reproducing the form, not for inventing images the poet never wrote.")],
     "medium"),
    ("lsat.rc.application", "application", "Which one of the following poems would the author of Passage B be most likely to say calls for the translator to reproduce its form as closely as possible?",
     "A brief poem whose single word returns in every line with a changed meaning, so that the shifting is the whole point.",
     ["Where the form is the point, as in a poem built around a pun or a repeated word whose meaning shifts, the translator must work to reproduce it."],
     "A poem whose repeated word shifts in meaning is a case where the form is the point, as Passage B describes.",
     [W("A long narrative poem in couplets, where the rhymes are a convention and the story carries the interest.", "contradicted",
        "in most poems form serves meaning",
        "Where rhyme is a convention serving the story, Passage B says the meaning takes priority over the form."),
      W("A lyric whose regular meter could be loosened without changing any image or idea in it.", "contradicted",
        "when the two conflict the translator's first duty is to the meaning",
        "Where loosening the meter costs no meaning, nothing makes the form the point, so Passage B does not demand it."),
      W("A poem whose chief interest lies in a series of striking images drawn from the sea.", "wrong_scope",
        "removed images that she did",
        "A poem valued for its images calls for keeping those images, which is the meaning and not the form."),
      W("A poem that its translator has chosen to end with a new rhyme of their own.", "unsupported", None,
        "A rhyme added by the translator is not a case where the original's form is the point.")],
     "hard"),
    ("lsat.rc.structure", "purpose_structure", "The author of Passage A mentions that the reader who knows no other language cannot check what was lost primarily in order to",
     "explain why translators carry a special responsibility, since readers cannot check what was lost.",
     ["The reader who knows no other language has no way of checking what was lost, and so depends on the translator to preserve whatever can be preserved."],
     "The reader's inability to check the loss is offered as the reason that the translator must preserve what can be kept.",
     [W("show that readers who know only one language cannot appreciate poetry at all.", "too_broad", None,
        "Passage A says such readers depend on the translator, not that they cannot appreciate poetry."),
      W("admit that its recommended practice can never be carried out in full.", "wrong_scope",
        "an exact copy of the original sound is usually impossible",
        "The admission that an exact copy is usually impossible comes earlier and is not the purpose of this point about readers."),
      W("criticize translators who add notes describing how the original sounds.", "unsupported", None,
        "Passage A never discusses translators' notes, which appear only in Passage B."),
      W("prove that the poem used as its example was badly translated.", "unsupported", None,
        "Passage A gives no verdict on how any published translation of its example poem was made.")],
     "medium"),
]

# ----------------------------------------------------------------------------- C2 social science pair
_C2 = (
    "Passage A\n"
    "Employers have embraced the open-plan office for a simple reason: removing walls puts people within "
    "sight and earshot of one another, and proximity is the oldest known promoter of cooperation. Studies "
    "of fictional firms such as Harbrook Analytics report that, after a move to open plan, employees were "
    "more likely to say that they had bumped into colleagues and picked up useful information they had not "
    "sought. Chance encounters of this kind, argue the design theorists who champion the layout, are how "
    "organizations discover what they know. A researcher in a private office learns what the person next "
    "door is doing only if one of them arranges a meeting; in an open plan, the knowledge travels as a "
    "by-product of sitting near each other. The layout also has an economic attraction, the theorists add: "
    "it uses less floor space per person, so a firm can keep its teams together in one building instead of "
    "spreading them across several sites, and it is cheaper to rearrange when a team grows. Managers at Harbrook reported that new staff learned the firm's "
    "habits faster when seated among experienced colleagues. The costs, the theorists concede, are real: noise, "
    "distraction and a loss of privacy. But they regard these as the price of a firm's ability to think as "
    "a whole, and they believe the costs can be reduced with quiet rooms for focused work.\n\n"
    "Passage B\n"
    "The claim that open-plan offices increase interaction rests largely on what employees say, and what "
    "employees say is not always what they do. At the fictional firm of Calder & Rowe, researchers fitted "
    "staff with small badges that recorded face-to-face conversations before and after a move to open "
    "plan, a move the firm had made in the hope that proximity would speed the exchange of ideas between its "
    "design and finance teams. The number of such conversations fell by nearly a third, while the number of emails and "
    "messages rose. The researchers interpret this as withdrawal: with colleagues able to overhear, "
    "employees avoid talk that might be thought idle, and wear headphones as a signal that they are not "
    "to be interrupted. The fall was sharpest among staff seated in the busiest parts of the floor, where "
    "overhearing was easiest. This does not show that open plans are always counterproductive, since a single "
    "firm's experience cannot establish that. Such studies are rare, since most evaluations of office design "
    "are carried out soon after a move, when staff are still adjusting. It does show that the benefit of proximity cannot be "
    "assumed, and that a firm that wishes to encourage interaction should measure it rather than infer "
    "it from the layout. Such measurement is cheap, and it is no reason to skip it that the answer might "
    "disappoint."
)

_C2_Q = [
    ("lsat.rc.comparative", "cross_text", "Which one of the following most accurately describes the relationship between the two passages?",
     "Passage B records what employees do, which questions the evidence for Passage A's claim about interaction.",
     ["employees were more likely to say that they had bumped into colleagues and picked up useful information they had not sought",
      "The claim that open-plan offices increase interaction rests largely on what employees say, and what employees say is not always what they do."],
     "Passage A leans on what employees report, and Passage B contrasts that with badge recordings of what they did.",
     [W("Passage B uses recorded data to confirm the benefit that Passage A attributes to open plans.", "contradicted",
        "The number of such conversations fell by nearly a third",
        "Passage B reports a fall in conversations after the move, so its data do not confirm the benefit."),
      W("Passage B shows that email use rises in every firm that adopts an open-plan layout.", "too_broad", None,
        "Passage B reports a rise in messages at one firm only and makes no claim about every firm."),
      W("Passage A answers the badge study described in Passage B by disputing its method.", "unsupported", None,
        "Passage A cites no badge study and contains no reply to the data that Passage B describes."),
      W("Passage B disputes the theorists' admission that open plans bring noise and distraction.", "wrong_scope",
        "The costs, the theorists concede, are real: noise, distraction and a loss of privacy.",
        "Passage B says nothing about noise or distraction, and it treats the layout's benefit, not its costs, as unproven.")],
     "hard"),
    ("lsat.rc.agreement", "cross_text", "Which one of the following is a claim that is supported by both passages?",
     "Moving to an open plan can impose burdens on employees, such as distraction or a wish to avoid being overheard.",
     ["The costs, the theorists concede, are real: noise, distraction and a loss of privacy.",
      "with colleagues able to overhear, employees avoid talk that might be thought idle"],
     "Passage A names noise and loss of privacy as costs, and Passage B describes employees withdrawing under observation.",
     [W("Open plans raise the number of face-to-face conversations among employees.", "contradicted",
        "The number of such conversations fell by nearly a third",
        "Passage B reports that face-to-face conversations fell, so it does not support a rise."),
      W("Quiet areas set aside for concentrated work eliminate every cost of an open plan.", "unsupported", None,
        "Passage A says quiet rooms can reduce the costs, which is weaker than removing all of them, and Passage B does not mention them."),
      W("Badge recordings are the only reliable way to measure noise in an office.", "wrong_scope",
        "small badges that recorded face-to-face conversations",
        "The badges recorded conversations, not noise, and neither passage calls them the only reliable method."),
      W("Employees at every firm that has tried an open plan say afterwards that they prefer private offices to it.", "too_broad", None,
        "Neither passage reports the preferences of employees at every firm.")],
     "medium"),
    ("lsat.rc.detail", "detail", "According to Passage A, the design theorists believe that chance encounters are valuable because they",
     "let people learn what colleagues know without anyone having to arrange a meeting.",
     ["A researcher in a private office learns what the person next door is doing only if one of them arranges a meeting",
      "how organizations discover what they know"],
     "The theorists hold that encounters are how organizations discover what they know without arranged meetings.",
     [W("reduce the noise that employees experience in a shared space.", "contradicted",
        "noise, distraction and a loss of privacy",
        "Passage A lists noise as a cost of open plans, so encounters are not credited with reducing it."),
      W("replace the need for quiet rooms in which to do focused work.", "wrong_scope",
        "the costs can be reduced with quiet rooms for focused work",
        "Quiet rooms are offered as a way to reduce costs and are not linked to the value of encounters."),
      W("record how often employees speak to one another over a year.", "unsupported", None,
        "Passage A does not describe encounters being recorded by any device."),
      W("raise employees' satisfaction with the privacy of their workspace.", "contradicted",
        "a loss of privacy",
        "Passage A says open plans bring a loss of privacy, so encounters do not raise satisfaction with it.")],
     "easy"),
    ("lsat.rc.inference", "inference", "The passage suggests that the researchers in Passage B would explain the fall in face-to-face conversations by pointing to",
     "employees' reluctance to be overheard in casual talk that colleagues might think idle.",
     ["with colleagues able to overhear, employees avoid talk that might be thought idle"],
     "The researchers say employees avoid talk that might be thought idle when colleagues can overhear.",
     [W("the replacement of all staff at the firm shortly before the move.", "unsupported", None,
        "No change of staff at the firm is mentioned in Passage B."),
      W("the preference of managers for communication by email over conversation.", "unsupported", None,
        "Passage B does not report anything about managers' preferences."),
      W("a lack of any place in the new office where employees could talk.", "unsupported", None,
        "Passage B offers withdrawal under observation, not a lack of space, as the researchers' explanation."),
      W("the benefit of chance encounters that Passage A's theorists describe.", "wrong_scope",
        "Chance encounters of this kind, argue the design theorists",
        "Chance encounters are the theorists' explanation of a benefit in Passage A and are not the researchers' explanation of the fall.")],
     "medium"),
    ("lsat.rc.application", "application", "The problem that the author of Passage B identifies in the evidence for open plans is most analogous to which one of the following?",
     "An owner infers that a new menu is popular from what diners say, rather than measuring what they order.",
     ["a firm that wishes to encourage interaction should measure it rather than infer it from the layout"],
     "Relying on what diners say rather than what they order matches relying on what employees say rather than do.",
     [W("A teacher compares each student's scores before and after a lesson to see whether the scores improved.", "contradicted",
        "researchers fitted staff with small badges that recorded face-to-face conversations before and after a move to open plan",
        "Comparing scores before and after a lesson is a behavioral measure like the badges, not the reliance on statements that Passage B faults."),
      W("A tailor concludes that a coat fits well because the customer has paid for it in advance.", "unsupported", None,
        "Payment in advance is not a statement of opinion and has no link to the author's complaint about what people say."),
      W("A farmer decides to plant a second crop after reading the weather reports for the region.", "wrong_scope",
        "a firm that wishes to encourage interaction should measure it",
        "Consulting weather reports before planting involves no reliance on what people say about their own conduct."),
      W("A coach reports that a team improved because its players trained for more hours.", "unsupported", None,
        "Hours trained are a behavioral record, not statements of belief that differ from conduct.")],
     "hard"),
    ("lsat.rc.structure", "purpose_structure", "The author of Passage B states that a single firm's experience cannot establish that open plans are counterproductive primarily in order to",
     "show that the badge data cannot establish a general claim about open plans.",
     ["This does not show that open plans are always counterproductive, since a single firm's experience cannot establish that."],
     "The statement restrains what the badge data are taken to prove, since one firm cannot establish a general result.",
     [W("withdraw the claim that conversations fell after the move to open plan.", "contradicted",
        "The number of such conversations fell by nearly a third",
        "Passage B continues to report that conversations fell, so it does not withdraw that claim."),
      W("argue that the researchers should have studied a larger number of badges.", "unsupported", None,
        "Passage B does not criticize the number of badges the researchers used."),
      W("suggest that firms should set aside quiet rooms for concentrated work.", "wrong_scope",
        "the costs can be reduced with quiet rooms for focused work",
        "Quiet rooms are proposed in Passage A, and Passage B makes no such suggestion."),
      W("show that open plans have been proved to raise the number of messages sent.", "contradicted",
        "since a single firm's experience cannot establish that",
        "Passage B says one firm's experience establishes no general result, so it does not claim that open plans are proved to raise messages.")],
     "medium"),
]


RC_PASSAGES_V16 = [
    ("Coral spawning and its cues", _N1, _N1_Q),
    ("Restoring a damaged fresco", _N2, _N2_Q),
    ("Comparative reading: translating poetry", _C1, _C1_Q),
    ("How Valdoria adopted national time", _N3, _N3_Q),
    ("Judges as gatekeepers of expert evidence", _N4, _N4_Q),
    ("Comparative reading: open-plan offices", _C2, _C2_Q),
]
