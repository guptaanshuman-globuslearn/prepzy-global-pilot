"""More GRE Verbal items: single-blank Text Completion, Sentence Equivalence and argument-driven
Reading Comprehension. Original text.

Sentence Equivalence rule: the four wrong options never contain a second pair that fits the blank."""
from __future__ import annotations

from typing import Any

from prepzy_check.english_items import choice_item, multi_item
from prepzy_check.english_read_sat import _sentences
from prepzy_check.english_reading import reading_item, uniquify_questions

_TC = "eng.gre.tc."
_SE = "eng.gre.se."
_OPP, _TONE, _CTX = _TC + "opposite_meaning", _TC + "tone_mismatch", _TC + "ignores_context"
_ANT, _NOP = _SE + "antonym_of_clue", _SE + "no_partner"
_DIFF = ("easy", "medium", "hard")
_TB, _TN, _CT, _UN, _WS = "too_broad", "too_narrow", "contradicted", "unsupported", "wrong_scope"

_TEXT_COMPLETION = [
    ("Critics found the novel's plot so ___ that readers could predict each twist chapters in advance.", "formulaic",
     [("inventive", _OPP, "'inventive' means original, the opposite of a plot whose twists readers could predict."),
      ("baffling", _OPP, "'baffling' means confusing, but predictable twists are easy to follow."),
      ("elegant", _CTX, "'elegant' praises style, while the clause is about how predictable the plot was."),
      ("brief", _CTX, "'brief' concerns length and says nothing about predictable twists.")],
     "Predictable twists describe a 'formulaic' plot."),
    ("The mayor's ___ response to the crisis, issuing statements but taking no action, drew sharp criticism.", "perfunctory",
     [("decisive", _OPP, "'decisive' means acting firmly, but the mayor took no action."),
      ("vigorous", _OPP, "'vigorous' means energetic, the reverse of statements with no action."),
      ("candid", _CTX, "'candid' means frank, which the clause about statements without action does not address."),
      ("generous", _CTX, "'generous' concerns giving, and the clause is about minimal effort.")],
     "Statements without action show a 'perfunctory', merely formal, response."),
    ("Far from being ___, the composer's first symphony sounds entirely her own, with no trace of her teachers.", "derivative",
     [("original", _OPP, "'original' would repeat the clue instead of contrasting with it; 'Far from being' needs the opposite."),
      ("ambitious", _CTX, "'ambitious' says nothing about borrowing from teachers."),
      ("popular", _CTX, "'popular' concerns audiences, but the clue concerns resemblance to the teachers' work."),
      ("unfinished", _CTX, "'unfinished' concerns completeness, not whether the music copies her teachers.")],
     "Sounding entirely her own contrasts with 'derivative'."),
    ("The treaty's language was deliberately ___, allowing each side to claim that it had won the key concession.", "ambiguous",
     [("explicit", _OPP, "'explicit' means clearly stated, which would stop each side claiming a win."),
      ("emphatic", _TONE, "'emphatic' means forceful, and forceful wording would not let both sides claim victory."),
      ("archaic", _CTX, "'archaic' concerns old-fashioned wording, not the double claim to victory."),
      ("lengthy", _CTX, "'lengthy' concerns size and does not explain how both sides could claim the concession.")],
     "Language that lets both sides claim victory is 'ambiguous'."),
    ("Even a ___ observer could see that the experiment's design favored one outcome, so the committee asked for a redesign.", "casual",
     [("meticulous", _OPP, "'meticulous' means very careful, which would not fit 'Even a' observer noticing something obvious."),
      ("veteran", _OPP, "'veteran' means experienced, but 'Even a' signals someone least likely to notice."),
      ("hostile", _CTX, "'hostile' describes attitude and does not fit the idea of an easily noticed flaw."),
      ("weary", _CTX, "'weary' describes tiredness, not how closely someone examines a design.")],
     "'Even a' signals the least observant kind of reader, a 'casual' one."),
    ("The scientist's ___ about the preliminary data, refusing to speculate until replication, frustrated journalists seeking a headline.", "reticence",
     [("enthusiasm", _OPP, "'enthusiasm' contradicts a scientist who refuses to speculate."),
      ("arrogance", _CTX, "'arrogance' is pride, which the refusal to speculate does not show."),
      ("carelessness", _OPP, "'carelessness' contradicts waiting for replication."),
      ("eloquence", _CTX, "'eloquence' is skill with words, and the clue is about withholding comment.")],
     "Refusing to speculate shows 'reticence' about the data."),
    ("Though the company's profits were ___ last year, analysts expect sharp growth once the new factory opens.", "stagnant",
     [("soaring", _OPP, "'soaring' contradicts 'Though' and the expectation that growth will come later."),
      ("illegal", _CTX, "'illegal' concerns lawfulness, not the level of profit."),
      ("unexpected", _CTX, "'unexpected' describes surprise, but the clause contrasts weak profits with future growth."),
      ("volatile", _CTX, "'volatile' means changing sharply, which does not contrast with expected growth.")],
     "A contrast with expected sharp growth means profits were 'stagnant'."),
    ("Her ___ prose, free of ornament and every unnecessary word, made even complex ideas easy to follow.", "spare",
     [("ornate", _OPP, "'ornate' means heavily decorated, the reverse of prose free of ornament."),
      ("turgid", _OPP, "'turgid' means swollen and hard to read, which contradicts easy-to-follow prose."),
      ("nostalgic", _CTX, "'nostalgic' concerns longing for the past, not plainness of style."),
      ("hasty", _CTX, "'hasty' concerns speed, not the absence of ornament.")],
     "Prose free of ornament and extra words is 'spare'."),
    ("The bridge was declared ___ after inspectors found cracks in three of its supports, and engineers closed it at once.", "unsafe",
     [("historic", _CTX, "'historic' concerns age and does not explain closing the bridge."),
      ("remarkable", _CTX, "'remarkable' is praise, which cracks in the supports do not support."),
      ("sturdy", _OPP, "'sturdy' contradicts cracks in three supports."),
      ("idle", _CTX, "'idle' means unused, and the closure was caused by the cracks.")],
     "Cracked supports and an immediate closure show the bridge was 'unsafe'."),
    ("The two scholars' views, once seen as ___, turn out to rest on nearly identical assumptions.", "irreconcilable",
     [("compatible", _OPP, "'compatible' would not contrast with 'turn out to rest on nearly identical assumptions'."),
      ("outdated", _CTX, "'outdated' concerns age, not whether the two views conflict."),
      ("fashionable", _CTX, "'fashionable' concerns popularity and not agreement."),
      ("trivial", _CTX, "'trivial' concerns importance, which the identical assumptions do not address.")],
     "Views that once seemed opposed but share assumptions were seen as 'irreconcilable'."),
    ("The committee's ___ was evident when it approved the proposal after only a few minutes and without asking a single question.", "complacency",
     [("skepticism", _OPP, "'skepticism' means doubt, which approval without any questions contradicts."),
      ("generosity", _CTX, "'generosity' concerns giving and does not explain quick approval without questions."),
      ("ingenuity", _CTX, "'ingenuity' is cleverness, not a lack of scrutiny."),
      ("caution", _OPP, "'caution' contradicts approving a proposal without questions.")],
     "Quick approval without questions shows 'complacency'."),
    ("Because the instrument is so ___, even a slight change in temperature can alter its readings.", "sensitive",
     [("robust", _OPP, "'robust' means resistant to change, the reverse of readings altered by slight temperature shifts."),
      ("obsolete", _CTX, "'obsolete' concerns age and does not explain readings that change with temperature."),
      ("portable", _CTX, "'portable' concerns being carried and not reacting to temperature."),
      ("expensive", _CTX, "'expensive' concerns cost, not how easily readings change.")],
     "Readings that shift with slight temperature changes show an instrument that is 'sensitive'."),
]

_SENTENCE_EQUIVALENCE = [
    ("The senator's speech was so ___ that even her allies admitted they could not summarize its main point.", ("rambling", "disjointed"),
     [("concise", _ANT, "'concise' is the reverse of a speech whose main point nobody could summarize."),
      ("forceful", _NOP, "'forceful' concerns strength and has no synonym among the options."),
      ("polished", _ANT, "'polished' would mean well organized, which contradicts a speech nobody could summarize."),
      ("lyrical", _NOP, "'lyrical' concerns poetic style and does not explain the missing main point.")],
     "A speech without a summarizable point is 'rambling' and 'disjointed'."),
    ("The explorer's account of the journey was frequently ___, and later researchers found that many of the distances he reported were inflated.", ("exaggerated", "embellished"),
     [("modest", _ANT, "'modest' is the opposite of an account with inflated distances."),
      ("accurate", _ANT, "'accurate' contradicts distances that researchers found inflated."),
      ("brief", _NOP, "'brief' concerns length and says nothing about inflated distances."),
      ("cautious", _ANT, "'cautious' means careful, which does not describe inflated distances.")],
     "Inflated distances make the account 'exaggerated' and 'embellished'."),
    ("The new regulations were meant to ___ the spread of the disease, not to eliminate it, since eradication was considered unrealistic.", ("curb", "restrain"),
     [("accelerate", _ANT, "'accelerate' means speed up, the reverse of limiting the spread."),
      ("ignore", _ANT, "'ignore' contradicts regulations aimed at the spread."),
      ("predict", _NOP, "'predict' means to forecast and has no synonym among the options."),
      ("document", _NOP, "'document' means to record, which is not what regulations 'meant to' do about the spread.")],
     "Limiting without eliminating spread means to 'curb' or 'restrain' it."),
    ("Though the author's earlier novels were praised for their warmth, her latest is strikingly ___, observing its characters with cool detachment.", ("aloof", "dispassionate"),
     [("affectionate", _ANT, "'affectionate' repeats the warmth that 'Though' contrasts with."),
      ("sentimental", _ANT, "'sentimental' is emotional, the reverse of cool detachment."),
      ("lengthy", _NOP, "'lengthy' concerns size, not emotional distance."),
      ("obscure", _NOP, "'obscure' concerns clarity, not emotional distance.")],
     "Cool detachment is 'aloof' and 'dispassionate'."),
    ("The mountain pass is ___ in winter: snow buries the road for months and no vehicle can cross it.", ("impassable", "blocked"),
     [("scenic", _NOP, "'scenic' concerns views, and the colon explains why nothing can cross."),
      ("convenient", _ANT, "'convenient' contradicts a road buried in snow."),
      ("ancient", _NOP, "'ancient' concerns age, not whether vehicles can cross."),
      ("crowded", _NOP, "'crowded' concerns traffic, but no vehicle can cross at all.")],
     "A road buried so that no vehicle can cross is 'impassable' and 'blocked'."),
    ("The professor's lecture was so ___ that students who arrived without background knowledge were completely lost.", ("esoteric", "abstruse"),
     [("accessible", _ANT, "'accessible' means easy to understand, the reverse of leaving students lost."),
      ("lively", _NOP, "'lively' concerns energy and does not explain why newcomers were lost."),
      ("brief", _NOP, "'brief' concerns length, not difficulty."),
      ("familiar", _ANT, "'familiar' contradicts students who needed background knowledge they lacked.")],
     "A lecture only experts can follow is 'esoteric' and 'abstruse'."),
    ("The senator's ___ refusal to compromise, even on minor points, stalled the negotiations for weeks.", ("obstinate", "intransigent"),
     [("flexible", _ANT, "'flexible' is the opposite of refusing to compromise even on minor points."),
      ("courteous", _NOP, "'courteous' concerns manners and has no synonym among the options."),
      ("hasty", _NOP, "'hasty' concerns speed, but the refusal stalled talks for weeks."),
      ("ambivalent", _ANT, "'ambivalent' means undecided, which contradicts a firm refusal.")],
     "Refusing any compromise is 'obstinate' and 'intransigent'."),
    ("Rather than fading with age, the painting's colors have remained remarkably ___, as if freshly applied.", ("vivid", "vibrant"),
     [("muted", _ANT, "'muted' means subdued, the opposite of colors that look freshly applied."),
      ("faded", _ANT, "'faded' contradicts 'Rather than fading'."),
      ("uniform", _NOP, "'uniform' concerns sameness, not brightness."),
      ("somber", _ANT, "'somber' means dark and dull, which does not fit colors that look fresh.")],
     "Colors that look freshly applied are 'vivid' and 'vibrant'."),
    ("The mediator's ___ remarks, careful never to offend either side, helped the parties finally agree on terms.", ("tactful", "diplomatic"),
     [("blunt", _ANT, "'blunt' means harsh, the reverse of remarks careful never to offend."),
      ("indifferent", _NOP, "'indifferent' means uncaring and does not describe carefully chosen remarks."),
      ("stubborn", _NOP, "'stubborn' concerns refusing to yield, not avoiding offense."),
      ("reckless", _NOP, "'reckless' means careless, which contradicts remarks 'careful never to offend'.")],
     "Remarks careful never to offend are 'tactful' and 'diplomatic'."),
    ("Because the witness had a financial stake in the outcome, the jury viewed her testimony as ___.", ("suspect", "questionable"),
     [("reliable", _ANT, "'reliable' contradicts a jury doubting a witness with a financial stake."),
      ("unbiased", _ANT, "'unbiased' is the reverse of testimony from someone with a stake in the outcome."),
      ("lengthy", _NOP, "'lengthy' concerns duration, not trustworthiness."),
      ("emotional", _NOP, "'emotional' concerns feeling and has no synonym among the options.")],
     "A financial stake makes testimony 'suspect' and 'questionable'."),
    ("The chemist's methods were so ___ that other laboratories needed months to reproduce even a single step.", ("elaborate", "intricate"),
     [("simple", _ANT, "'simple' contradicts methods that took months to reproduce."),
      ("crude", _ANT, "'crude' means rough, which does not fit methods needing months of careful work."),
      ("secret", _NOP, "'secret' concerns hiding and does not explain the difficulty of reproducing steps."),
      ("novel", _NOP, "'novel' concerns newness, not complexity.")],
     "Methods that take months to reproduce are 'elaborate' and 'intricate'."),
    ("Though the proposal seemed ___ at first, the committee soon discovered that it concealed several serious flaws.", ("appealing", "attractive"),
     [("flawed", _ANT, "'flawed' repeats what the committee found later, but 'at first' and 'Though' need the opposite."),
      ("unworkable", _ANT, "'unworkable' contradicts a proposal that seemed good at first."),
      ("lengthy", _NOP, "'lengthy' concerns size and not first impressions."),
      ("unusual", _NOP, "'unusual' concerns rarity, not appeal.")],
     "Concealed flaws contrast with a proposal that first seemed 'appealing' and 'attractive'."),
]

_PASSAGES = {
    "review": (
        "Defenders of anonymous peer review say that hiding authors' names protects junior scholars from "
        "the prejudice of famous referees. The argument seems sound until one asks how anonymity works in "
        "narrow specialties, where a handful of researchers know one another's methods and favorite phrases. "
        "In such fields a referee can often guess the author from the topic alone, yet the guess may be "
        "wrong in ways that harm precisely the newcomers the policy was meant to protect: a manuscript "
        "mistaken for a rival's is judged by the rival's reputation. Anonymity is therefore less a "
        "guarantee of fairness than a gamble whose odds depend on the size of the field."),
    "dams": (
        "Proponents of removing aging dams usually cite the return of migratory fish, which have been shut "
        "out of upstream spawning grounds for generations. Their case is strong, but it understates a "
        "complication: the sediment trapped behind a dam often contains industrial contaminants deposited "
        "decades ago, and removal can release them downstream. Where a dam is small and the river's industrial "
        "history short, the risk may be negligible, and rapid removal is then the better course. The sensible position is neither to preserve "
        "every dam nor to dismantle every dam, but to survey the sediment first, since a removal that frees "
        "the fish while poisoning the river would defeat its own purpose."),
    "attention": (
        "Many people believe that they work better when switching rapidly between tasks, citing the "
        "satisfaction of keeping several projects moving. Laboratory studies, however, find that each switch "
        "carries a cost: after turning to a new task, people take measurably longer to reach full "
        "concentration, and they make more errors in the minutes that follow. Even a modest interruption, such as "
        "glancing at a message, seems to leave a residue of divided attention that outlasts the glance. That people feel productive is "
        "not in dispute; the point is that the feeling and the performance diverge. A worker who "
        "consults the evidence instead of the sensation might schedule long blocks of uninterrupted effort."),
    "species": (
        "Biologists have never agreed on a single definition of a species. The most familiar, which groups "
        "organisms that can interbreed, fails for organisms that reproduce without mating and for "
        "populations separated by geography that have never had the chance to meet. Rather than treat "
        "the disagreement as a flaw in the science, some philosophers regard it as evidence that "
        "'species' names a family of related ideas, each suited to a different question. If so, asking "
        "which definition is correct may be as unproductive as asking which map of a region is the true one."),
    "biography": (
        "Biographers tend to choose subjects whose lives already contain a dramatic arc: early obscurity, "
        "a struggle, a triumph. The preference is understandable, since readers enjoy a shaped story, but "
        "it quietly distorts the record. Publishers reinforce the habit, since a subject with a recognizable "
        "story is easier to market than one whose achievements must be explained. Lives that unfold slowly, or that end without a clear "
        "achievement, are rarely written about, and the resulting shelf suggests that significant "
        "lives are always dramatic. A more accurate library would include more subjects whose importance "
        "lay in steady, unremarkable work, however difficult that work is to turn into narrative."),
}

# (passage key, task_type, focus, question, key, spans, rationale, wrongs)
_RC = [
    ("review", "gre_rc_main_idea", "central_idea", "Which of the following best states the main point of the passage?",
     "Anonymous review may protect newcomers less reliably in small specialties than its defenders assume.",
     ["Anonymity is therefore less a guarantee of fairness than a gamble whose odds depend on the size of the field."],
     "The final sentence concludes that anonymity's fairness depends on field size, which is the key's claim.",
     [("Famous referees should be barred from reviewing manuscripts by junior scholars.", _UN, None, "The passage never proposes barring famous referees from review."),
      ("Peer review should be abolished in narrow specialties.", _TB, None, "The author questions anonymity's reliability and does not call for abolishing review."),
      ("Referees can always identify an author from a manuscript's topic.", _CT, "can often guess the author", "The passage says a referee can often guess, not always, and that guesses may be wrong.")]),
    ("review", "gre_rc_inference", "inference", "The passage suggests that a manuscript from a newcomer could be harmed under anonymous review when a referee",
     "wrongly credits the manuscript to an established rival and judges it by that person's standing.",
     ["a manuscript mistaken for a rival's is judged by the rival's reputation"],
     "The author describes harm caused when a manuscript is mistaken for a rival's and judged by that reputation.",
     [("recognizes the newcomer's methods and favors them over those of other authors.", _UN, None, "Favoring a recognized newcomer is not described as a harm in the passage."),
      ("refuses to review work outside the referee's specialty, however narrow.", _WS, "narrow specialties", "The passage concerns referees inside narrow specialties and not those outside them."),
      ("learns the author's name from the journal's editor before writing the report.", _UN, None, "Editors revealing names are never mentioned in the passage.")]),
    ("review", "gre_rc_purpose", "purpose_structure", "The author's reference to \"narrow specialties\" serves primarily to",
     "identify the circumstances in which the defenders' argument weakens.",
     ["The argument seems sound until one asks how anonymity works in narrow specialties"],
     "The phrase marks the setting where the argument that seemed sound stops holding.",
     [("show that referees in narrow specialties are more biased than others.", _UN, None, "The passage does not claim referees in narrow fields are more biased."),
      ("support the defenders' claim that anonymity works.", _CT, "The argument seems sound until", "The sentence says the defenders' argument seems sound only until narrow fields are considered."),
      ("argue that junior scholars should avoid narrow fields.", _UN, None, "The passage gives no advice to junior scholars about choosing fields.")]),
    ("dams", "gre_rc_main_idea", "central_idea", "The primary purpose of the passage is to",
     "recommend surveying sediment before removing a dam, since removal can harm the river.",
     ["The sensible position is neither to preserve every dam nor to dismantle every dam, but to survey the sediment first"],
     "The passage's recommendation is to survey the sediment first, for the reasons it gives about contaminants.",
     [("argue that dams should never be removed.", _CT, "neither to preserve every dam nor to dismantle every dam", "Never removing dams is the position the author rejects, along with dismantling every dam."),
      ("describe how migratory fish reach upstream spawning grounds.", _TN, "migratory fish, which have been shut out of upstream spawning grounds", "The fish are one consideration within a passage whose main purpose is the recommendation."),
      ("compare the cost of removing dams with the cost of repairing them.", _UN, None, "Costs of removal and repair are never discussed.")]),
    ("dams", "gre_rc_inference", "inference", "It can be inferred from the passage that the author believes the case for removing dams",
     "is strong but incomplete without knowing what the sediment holds.",
     ["Their case is strong, but it understates a complication"],
     "The author calls the case strong but says it understates a complication involving sediment.",
     [("is weakened because migratory fish cannot spawn in rivers.", _CT, "Their case is strong", "The author calls the case strong, so the fish argument is not weakened."),
      ("has been refuted by industrial contaminants found in the sediment.", _TB, "can release them downstream", "Contaminants complicate removal and only may be released; the author does not say they refute the case."),
      ("applies only to dams built decades ago, before modern industry.", _WS, "aging dams", "The passage concerns aging dams generally and does not limit the case to dams built decades ago.")]),
    ("dams", "gre_rc_application", "application", "Which of the following is most analogous to the approach the author recommends?",
     "A city tests the soil at an old factory site first, since demolition could release buried poisons.",
     ["to survey the sediment first, since a removal that frees the fish while poisoning the river would defeat its own purpose"],
     "Testing for hidden hazards before acting mirrors surveying the sediment before removing a dam.",
     [("A town demolishes a bridge as soon as it becomes unpopular with local drivers.", _CT, "survey the sediment first", "Demolishing a bridge as soon as it is unpopular ignores the author's advice to investigate first."),
      ("A school keeps an old building because it has always stood there, whatever it costs.", _CT, "neither to preserve every dam", "Keeping something simply because it exists is the position the author rejects."),
      ("A farmer plants a new crop in every field at once without testing the soil.", _UN, None, "Planting a crop everywhere does not involve checking for hidden hazards first.")]),
    ("attention", "gre_rc_main_idea", "central_idea", "Which of the following best describes the main point of the passage?",
     "People's sense of productivity when switching tasks diverges from their measured performance.",
     ["That people feel productive is not in dispute; the point is that the feeling and the performance diverge."],
     "The passage's central claim is that the feeling of productivity and the actual performance diverge.",
     [("Multitasking is impossible for human beings, whatever the task or the training.", _TB, None, "The passage claims switching has costs, not that it is impossible."),
      ("People who switch tasks rarely feel productive, whatever their workload.", _CT, "That people feel productive is not in dispute", "The passage grants that people feel productive when switching."),
      ("Errors increase in the minutes after a switch, as concentration returns slowly.", _TN, "they make more errors in the minutes that follow", "More errors is one measured cost and omits the contrast between feeling and performance.")]),
    ("attention", "gre_rc_purpose", "purpose_structure", "The sentence beginning \"That people feel productive is not in dispute\" serves primarily to",
     "grant that people feel productive before stressing that feeling and performance diverge.",
     ["That people feel productive is not in dispute; the point is that the feeling and the performance diverge."],
     "The author grants the feeling and then pivots to the claim that performance differs.",
     [("introduce evidence from a laboratory study of switching costs and errors.", _WS, "Laboratory studies, however, find", "The laboratory evidence is in the preceding sentences, not in this one."),
      ("deny that multitasking has any appeal for workers who juggle several projects.", _CT, "That people feel productive is not in dispute", "Denying any appeal conflicts with the sentence, which grants that switching is satisfying."),
      ("recommend a schedule of long uninterrupted blocks of effort for workers.", _WS, "might schedule long blocks of uninterrupted effort", "The recommendation about scheduling comes in the final sentence.")]),
    ("attention", "gre_rc_inference", "inference", "The author would most likely agree that a worker who feels productive while switching tasks",
     "may nonetheless be performing worse than the worker believes.",
     ["the feeling and the performance diverge"],
     "Because feeling and performance diverge, a worker who feels productive may be doing worse than believed.",
     [("is deliberately misleading managers about the work done.", _UN, None, "Deliberately misleading managers is never suggested; the passage concerns a mismatch of feeling and performance."),
      ("will reach full concentration immediately after each switch.", _CT, "take measurably longer to reach full concentration", "The passage says it takes longer to reach full concentration after a switch."),
      ("should stop working on several projects entirely.", _TB, "might schedule long blocks of uninterrupted effort", "The author suggests long blocks of effort, not abandoning all but one project.")]),
    ("species", "gre_rc_main_idea", "central_idea", "The passage suggests that some philosophers believe the disagreement about the definition of a species",
     "reflects that the term names a family of linked concepts, each fitting its own purpose.",
     ["some philosophers regard it as evidence that 'species' names a family of related ideas, each suited to a different question"],
     "The philosophers read the disagreement as evidence that the term names a family of ideas.",
     [("shows that biology is not a genuine science, since its terms are unstable.", _CT, "Rather than treat the disagreement as a flaw in the science", "The philosophers decline to treat the disagreement as a flaw in the science."),
      ("will be resolved once organisms can be crossed in laboratories and tested.", _UN, None, "Laboratory crossing as a solution is never mentioned."),
      ("is limited to organisms that never mate and to isolated populations.", _TN, "organisms that reproduce without mating", "Asexual organisms are one case where the interbreeding definition fails and not the scope of the disagreement.")]),
    ("species", "gre_rc_purpose", "purpose_structure", "The comparison to maps of a region serves primarily to",
     "suggest that no single definition need be the correct one for every purpose.",
     ["asking which definition is correct may be as unproductive as asking which map of a region is the true one"],
     "The map analogy illustrates that different representations can each be right for different uses.",
     [("show that biologists neglect geography in their work.", _WS, "populations separated by geography", "Geography appears as a factor in the interbreeding definition, not as a topic neglected in the map comparison."),
      ("illustrate how organisms are classified by region.", _UN, None, "The comparison is to maps and does not describe classification by region."),
      ("argue that the interbreeding definition is the most accurate.", _CT, "fails for organisms that reproduce without mating", "The passage says the interbreeding definition fails in some cases.")]),
    ("species", "gre_rc_inference", "inference", "Which of the following can be inferred about the interbreeding definition of a species?",
     "It cannot cover asexual reproducers or isolated populations that never meet.",
     ["fails for organisms that reproduce without mating and for populations separated by geography that have never had the chance to meet"],
     "The passage names two kinds of cases the interbreeding definition cannot handle.",
     [("It is the definition biologists use most widely today, in every branch of biology.", _TB, "The most familiar", "The passage calls it the most familiar, which does not establish it as the most widely used today."),
      ("It was proposed by philosophers who study the nature of classification.", _UN, None, "The passage never says who proposed the interbreeding definition."),
      ("It succeeds in every case involving geographic separation or asexual reproduction.", _CT, "populations separated by geography", "The passage says it fails for geographically separated populations.")]),
    ("biography", "gre_rc_main_idea", "central_idea", "The primary purpose of the passage is to",
     "argue that biographers' taste for dramatic lives skews the picture of significant lives.",
     ["it quietly distorts the record", "the resulting shelf suggests that significant lives are always dramatic"],
     "The passage argues that preferring dramatic subjects distorts the record of significant lives.",
     [("praise biographers for choosing exciting subjects that readers enjoy.", _CT, "it quietly distorts the record", "Praise for biographers is not the point: the author calls the preference a distortion, though an understandable one."),
      ("describe how modern biographies are written, edited and marketed to the public.", _TN, "Biographers tend to choose subjects whose lives already contain a dramatic arc", "The passage covers choice of subjects only, not how biographies are written."),
      ("explain why readers prefer biography to fiction in their leisure time.", _UN, None, "Readers' preferences between biography and fiction are not discussed.")]),
    ("biography", "gre_rc_inference", "inference", "The author would most likely agree that a person whose importance lay in steady, unremarkable work",
     "is rarely chosen as a biographer's subject, since such a life lacks drama.",
     ["Lives that unfold slowly, or that end without a clear achievement, are rarely written about"],
     "The passage says slowly unfolding lives are rarely written about, so such a person is less likely to be a subject.",
     [("made a smaller contribution than a person with a dramatic life.", _CT, "however difficult that work is to turn into narrative", "A smaller contribution is not claimed: the author says such work can be important, only hard to narrate."),
      ("would be easy to write about because the work was steady.", _CT, "however difficult that work is to turn into narrative", "The passage says steady work is difficult to turn into narrative."),
      ("deserves a biography only if the work won public prizes.", _UN, None, "Prizes are never mentioned as a condition for a biography.")]),
    ("biography", "gre_rc_purpose", "purpose_structure", "The sentence beginning \"The preference is understandable\" serves primarily to",
     "concede the preference is understandable before saying it distorts the record.",
     ["The preference is understandable, since readers enjoy a shaped story, but it quietly distorts the record."],
     "The sentence concedes why biographers prefer drama and then turns to the distortion that results.",
     [("refute the claim that readers enjoy shaped stories and early struggles.", _CT, "readers enjoy a shaped story", "The sentence accepts that readers enjoy shaped stories."),
      ("introduce an example of a dramatic life from a famous biography.", _UN, None, "No individual life is described as an example in this sentence."),
      ("recommend a new method for choosing subjects based on lasting influence.", _WS, "A more accurate library would include", "A new method for choosing subjects is only hinted at in the final sentence about including more steady lives.")]),
]

# the GRE offers five options, so each item gets a fourth distractor
_EXTRA = {
    1: ("Junior scholars are harmed by anonymous review more often than established scholars are.", _UN, None, "Comparative rates of harm between junior and established scholars are never given."),
    2: ("reads the manuscript only after learning who funded the research and where it was done.", _UN, None, "Funding sources for the research are never mentioned in the passage."),
    3: ("explain why famous referees are less prejudiced than other referees.", _UN, None, "The passage never compares the prejudice of famous referees with that of other referees."),
    4: ("report that migratory fish have returned to every river where a dam was removed.", _TB, None, "The passage gives no results from removals and claims nothing about every river."),
    5: ("has been accepted by most engineers who have studied the question.", _UN, None, "The opinions of engineers are not discussed anywhere in the passage."),
    6: ("A company ships goods by river instead of by road to avoid congestion on highways.", _WS, "the sediment trapped behind a dam", "Choosing a shipping route has no parallel to checking for hidden hazards before acting."),
    7: ("Long uninterrupted blocks of work are enjoyable for most people who try them.", _UN, None, "Enjoyment of long blocks is not discussed; the author recommends them only on grounds of performance."),
    8: ("summarize the findings of several laboratories on how long concentration takes.", _WS, "Laboratory studies, however, find", "The laboratory findings appear earlier, while this sentence concedes a point."),
    9: ("rarely experiences errors after returning to a task.", _CT, "they make more errors in the minutes that follow", "The passage says people make more errors in the minutes after a switch."),
    10: ("will eventually adopt the interbreeding definition universally.", _UN, None, "No prediction about universal adoption of the interbreeding definition is made."),
    11: ("compare how maps and definitions are drawn in different sciences.", _TB, None, "The passage compares one definition with maps and mentions no other sciences."),
    12: ("It does not apply to organisms that interbreed, such as most animals.", _CT, "groups organisms that can interbreed", "The definition is built on organisms that can interbreed, so it applies to them."),
    13: ("catalog the achievements of famous subjects, from soldiers to poets, in order.", _WS, "Biographers tend to choose subjects", "The passage discusses how subjects are chosen and does not catalog achievements."),
    14: ("has been overlooked by every biographer who has written about the period.", _TB, "rarely written about", "The passage says such lives are rarely written about, not that every biographer overlooked them."),
    15: ("show that biographers distort facts deliberately to please publishers.", _UN, None, "The passage calls the distortion quiet and never charges biographers with deliberate falsehood."),
}


def gre_more_vocab() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i, (stem, key, wrongs, fix) in enumerate(_TEXT_COMPLETION, 13):
        out.append(choice_item(
            f"gre-tc-{i:03d}", "GRE", "Text Completion", "gre.verbal.text_completion", "text_completion",
            stem, key, wrongs, [fix, "Predict the missing word from the clue before reading the options."],
            difficulty=_DIFF[i % 3], template="gre.text_completion.original.v2", letters="ABCDE"))
    prefix = "Select the TWO choices that best complete the sentence with equivalent meanings: "
    for i, (stem, pair, wrongs, fix) in enumerate(_SENTENCE_EQUIVALENCE, 11):
        out.append(multi_item(
            f"gre-se-{i:03d}", "GRE", "Sentence Equivalence", "gre.verbal.sentence_equivalence",
            "sentence_equivalence", prefix + stem, pair, wrongs,
            [fix, "Both selected words must fit the sentence and give it the same meaning."],
            key_check={"type": "synonym_pair", "pair": list(pair)}, difficulty=_DIFF[i % 3],
            template="gre.sentence_equivalence.original.v2"))
    return out


def gre_more_reading() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    n = 15
    for i, (pk, task, focus, question, key, spans, why, wrongs) in enumerate(_RC, 1):
        out.append(reading_item(
            f"gre-rc-{n + i:02d}", "GRE", "Reading Comprehension", "gre.verbal.reading_comprehension", task, focus,
            f"GRE passage: {pk}", _PASSAGES[pk], question, key, _sentences(_PASSAGES[pk], spans), why,
            wrongs + [_EXTRA[i]], difficulty=_DIFF[i % 3]))
    return uniquify_questions(out)
