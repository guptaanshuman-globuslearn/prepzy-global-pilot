"""LSAT Reading Comprehension and prose Logical Reasoning (original, v0.15).

v0.14's LSAT bank held 400 truth-table-proven formal-logic items and nothing else, so the most
common LR families (assumption, strengthen, weaken, flaw, main point) and the whole Reading
Comprehension section were missing. These items are hand-written and pass the same
``entailment_v2`` contract as the SAT/GRE/GMAT reading items: the key cites exact passage
spans with a written rationale, every distractor carries a labelled flaw and its own note, and
no option can be found by matching a phrase of the passage. All passages are original; the
people, places and studies in them are fictional.

Reading Comprehension passages are question sets (set_id): the four passages are served whole,
one of them a comparative-reading pair, as on the current LSAT.
"""
from __future__ import annotations

from typing import Any

from prepzy_check.english_reading import reading_item

RC = "Reading Comprehension"
LR = "Logical Reasoning"
_DIFF = ("easy", "medium", "hard")


def W(text: str, flaw: str, span: str | None, note: str) -> tuple:
    return (text, flaw, span, note)


# --------------------------------------------------------------------------- Reading Comprehension
# (title, passage, [(skill, focus, question, key, spans, rationale, wrongs, difficulty)])

_P1 = ("In many coastal villages, fishing grounds were long governed not by statute but by unwritten "
       "agreements among the people who worked them. Economists once predicted that such shared resources "
       "would inevitably be exhausted, since each fisher gains the full benefit of an extra catch while the "
       "cost of depletion is spread across everyone. Yet field studies of fictional communities such as "
       "Torvik and Maelen describe arrangements that lasted for generations.\n\n"
       "The researchers who documented these communities emphasize three features. First, the boundaries of "
       "the fishing ground and the membership of the group were clearly understood, so outsiders could be "
       "recognized. Second, the people who followed the rules also took part in revising them, which made the "
       "rules fit local conditions such as the timing of spawning runs. Third, monitoring was done by the "
       "fishers themselves, and penalties began small: a first violation brought a warning, and only repeated "
       "violations led to exclusion from the best sites.\n\n"
       "These findings have encouraged some legal scholars to argue that national regulators should recognize "
       "local arrangements rather than replace them. Critics respond that informal systems work only in small, "
       "stable groups, and that rising populations and new technology can overwhelm them. The researchers "
       "concede the point in part: in Maelen, the arrival of motorized trawlers from other regions broke down "
       "an arrangement that had lasted for decades, because the newcomers had no stake in the local rules and "
       "the villagers had no authority over them.")

_P1_Q = [
    ("lsat.rc.main_point", "central_idea", "Which one of the following most accurately expresses the main point of the passage?",
     "Community-devised arrangements have often lasted for generations in shared fisheries, yet can break down when outsiders arrive.",
     ["Yet field studies of fictional communities such as Torvik and Maelen describe arrangements that lasted for generations.",
      "the arrival of motorized trawlers from other regions broke down an arrangement that had lasted for decades"],
     "The passage presents evidence that local rules sustained fishing grounds and then notes the limits shown in Maelen.",
     [W("Economists have proved that every shared resource will eventually be exhausted by its users.", "contradicted",
        "Yet field studies of fictional communities such as Torvik and Maelen describe arrangements that lasted for generations.",
        "The passage reports field studies that cut against the economists' prediction, so it does not endorse it."),
      W("National regulators should immediately replace all informal fishing rules with written statutes.", "contradicted",
        "national regulators should recognize local arrangements rather than replace them",
        "The scholars mentioned argue the opposite, that regulators should recognize rather than replace local arrangements."),
      W("Penalties for breaking fishing rules in Torvik began with a warning before stronger sanctions.", "too_narrow",
        "a first violation brought a warning",
        "Graduated penalties are one of three features described, a detail rather than the passage's main point."),
      W("Motorized trawlers have harmed coastal villages in every region where they have been introduced.", "too_broad", None,
        "The passage describes one case, Maelen, and makes no claim about every region with trawlers.")], "medium"),
    ("lsat.rc.detail", "detail", "According to the passage, the first violation of a fishing rule in the communities studied typically resulted in",
     "a warning rather than being shut out of the best sites right away.",
     ["a first violation brought a warning, and only repeated violations led to exclusion from the best sites"],
     "The passage says penalties began small, with a warning first and exclusion only after repeated violations.",
     [W("permanent removal of the violator from the fishing group.", "contradicted", "only repeated violations led to exclusion",
        "Exclusion followed only repeated violations, so a first violation did not bring removal."),
      W("a fine paid to a national fisheries regulator.", "unsupported", None,
        "The passage mentions no fines and says monitoring was done by the fishers, not by a national regulator."),
      W("a public vote by the whole village on the offender's punishment.", "unsupported", None,
        "No vote on punishment is described anywhere in the account of the penalties."),
      W("loss of the right to help revise the community's rules.", "wrong_scope",
        "the people who followed the rules also took part in revising them",
        "Taking part in revising rules is a separate feature and is never described as a penalty.")], "easy"),
    ("lsat.rc.inference", "inference", "It can be inferred from the passage that the researchers would most likely agree with which one of the following?",
     "Rule-makers who lack authority over newcomers may be unable to protect a shared fishing ground.",
     ["the newcomers had no stake in the local rules and the villagers had no authority over them"],
     "The Maelen case shows an arrangement failing because villagers had no authority over outside trawlers.",
     [W("Informal arrangements succeed regardless of how large or unstable a group becomes.", "contradicted",
        "The researchers concede the point in part",
        "The researchers partly concede the critics' point that informal systems can be overwhelmed."),
      W("Economists were correct that shared fishing grounds are always exhausted quickly.", "contradicted",
        "describe arrangements that lasted for generations",
        "The studies describe arrangements lasting generations, which conflicts with rapid exhaustion."),
      W("Torvik's arrangement collapsed for the same reason that Maelen's did.", "unsupported", None,
        "The passage reports a collapse only in Maelen and says nothing about Torvik failing."),
      W("Monitoring by outside officials is more effective than monitoring by fishers.", "unsupported", None,
        "The passage credits monitoring by fishers and never compares it with outside officials.")], "medium"),
    ("lsat.rc.structure", "purpose_structure", "The author mentions the motorized trawlers in the final paragraph primarily in order to",
     "give an example of an arrangement that is broken down when newcomers arrive with motorized boats.",
     ["in Maelen, the arrival of motorized trawlers from other regions broke down an arrangement that had lasted for decades"],
     "The trawlers illustrate the critics' worry that new technology and outsiders can overwhelm informal systems.",
     [W("prove that national regulation always outperforms local arrangements.", "too_broad", None,
        "One breakdown cannot show that national regulation always outperforms local rules, and the author never claims it."),
      W("describe the technology that Torvik's fishers adopted to increase their catch.", "contradicted",
        "motorized trawlers from other regions",
        "The trawlers came from other regions and were not adopted by Torvik's fishers."),
      W("explain how Maelen's villagers first designed their fishing rules.", "wrong_scope",
        "an arrangement that had lasted for decades",
        "The trawlers relate to the end of Maelen's arrangement, not to how its rules were first designed."),
      W("criticize the field researchers for ignoring economic theory.", "unsupported", None,
        "The author never criticizes the researchers, who themselves acknowledge the trawler case.")], "medium"),
    ("lsat.rc.attitude", "tone", "The author's attitude toward the legal scholars' proposal is best described as",
     "measured, presenting it alongside a criticism that the researchers partly accept.",
     ["Critics respond that informal systems work only in small, stable groups", "The researchers concede the point in part"],
     "The author reports the proposal, then the critics' reply and the researchers' partial concession, without taking sides.",
     [W("enthusiastic, urging regulators to adopt it at once.", "unsupported", None,
        "The author never urges regulators to act and reports objections to the proposal."),
      W("dismissive, treating it as plainly unworkable.", "contradicted", "The researchers concede the point in part",
        "Only a partial concession is reported, which falls short of treating the proposal as plainly unworkable."),
      W("confused, unable to describe what the proposal recommends.", "contradicted",
        "national regulators should recognize local arrangements rather than replace them",
        "The author states the recommendation clearly, so confusion does not fit."),
      W("hostile toward the economists who first studied shared resources.", "wrong_scope",
        "Economists once predicted",
        "The economists' prediction is a separate topic, and the author shows no hostility toward them.")], "hard"),
    ("lsat.rc.application", "application", "Which one of the following situations most closely fits the features that the researchers credit for the success of the fishing arrangements?",
     "A neighborhood garden whose plot holders revise their own rules, monitor one another, and start first-time offenders with a small penalty.",
     ["a first violation brought a warning, and only repeated violations led to exclusion from the best sites", "the people who followed the rules also took part in revising them",
      "monitoring was done by the fishers themselves, and penalties began small"],
     "The garden matches self-made rules, monitoring by members and graduated penalties, as the researchers describe.",
     [W("A city park whose rules are set by a distant agency and enforced with heavy fines for any violation.", "contradicted",
        "penalties began small", "Rules set from afar and heavy first fines conflict with local rule-making and graduated penalties."),
      W("A library that admits anyone at all and keeps no record of who borrows its books.", "contradicted",
        "the membership of the group were clearly understood",
        "Open admission with no records conflicts with a clearly understood membership."),
      W("A company that hires outside inspectors to check whether employees follow safety rules.", "wrong_scope",
        "monitoring was done by the fishers themselves",
        "Outside inspectors replace the self-monitoring that the researchers credit."),
      W("A club that has never had any written or unwritten rules about how members behave.", "unsupported", None,
        "A group with no rules at all shares none of the features the researchers describe.")], "hard"),
    ("lsat.rc.words", "words_in_context", "As used in the second paragraph, the word \"fit\" most nearly means",
     "suit", ["which made the rules fit local conditions such as the timing of spawning runs"],
     "Rules that fit local conditions are rules that suit those conditions, such as spawning times.",
     [W("strengthen", "unsupported", None, "Nothing in the sentence concerns making the conditions stronger."),
      W("measure", "unsupported", None, "The rules are not described as measuring the timing of spawning runs."),
      W("restrain", "contradicted", "which made the rules fit local conditions such as the timing of spawning runs", "The rules adapt to local conditions rather than holding them back."),
      W("qualify", "unsupported", None, "In this sentence the rules are not said to be eligible for anything.")], "easy"),
]

_P2 = ("Microscopic animals called tardigrades can survive drying out almost completely, a state researchers "
       "call cryptobiosis. For decades the leading explanation held that a sugar called trehalose was "
       "responsible: as the animal dries, the sugar was thought to replace water inside its cells and set into "
       "a glassy solid that holds delicate proteins in place.\n\n"
       "The explanation was persuasive because trehalose plays exactly this role in some other organisms, such "
       "as certain yeasts and brine shrimp. But when a team led by the fictional biologist Ines Arkwright "
       "measured trehalose in several tardigrade species, they found that some species that survive drying "
       "produce little or none of it. The team then identified a family of proteins found only in tardigrades "
       "that become more abundant as the animals dry. When the genes for these proteins were added to bacteria, "
       "the bacteria survived drying far better than unaltered bacteria did.\n\n"
       "Arkwright does not claim that trehalose plays no part. In the species that do produce it, the sugar may "
       "work alongside the proteins. Her conclusion is narrower: the sugar cannot be the general explanation, "
       "because cryptobiosis occurs without it. The proteins, she suggests, are the better candidate for a "
       "mechanism shared across tardigrades, although she notes that bacteria are not animals and that the "
       "result must still be confirmed in tardigrades themselves.")

_P2_Q = [
    ("lsat.rc.main_point", "central_idea", "Which one of the following best states the thesis that the passage supports?",
     "Evidence suggests that tardigrade-specific proteins, not trehalose alone, may best explain how tardigrades survive drying.",
     ["some species that survive drying produce little or none of it",
      "The proteins, she suggests, are the better candidate for a mechanism shared across tardigrades"],
     "The passage moves from the trehalose account to evidence favoring proteins as the shared mechanism.",
     [W("Trehalose has been shown to play no role whatever in tardigrade survival.", "contradicted",
        "Arkwright does not claim that trehalose plays no part",
        "Arkwright explicitly declines to say trehalose plays no part."),
      W("Yeasts and brine shrimp survive drying by the same means as all tardigrades.", "contradicted",
        "some species that survive drying produce little or none of it",
        "Some tardigrades lack the sugar used by yeasts and brine shrimp, so the means differ."),
      W("Bacteria given tardigrade genes survived drying better than unaltered bacteria.", "too_narrow",
        "the bacteria survived drying far better than unaltered bacteria did",
        "The bacteria result is one piece of supporting evidence rather than the main point."),
      W("Every organism able to survive drying relies on a family of special proteins.", "too_broad", None,
        "The passage discusses tardigrades and does not generalize to every organism.")], "medium"),
    ("lsat.rc.detail", "detail", "According to the passage, why was the trehalose explanation once considered persuasive?",
     "The sugar performs the protective role in some organisms other than tardigrades.",
     ["trehalose plays exactly this role in some other organisms, such as certain yeasts and brine shrimp"],
     "The passage says the explanation persuaded because trehalose plays that role in yeasts and brine shrimp.",
     [W("Arkwright's team detected large amounts of it in every species it studied.", "contradicted",
        "some species that survive drying produce little or none of it",
        "Her team found that some species produce little or none of the sugar."),
      W("The sugar had been added to bacteria that then survived drying.", "contradicted",
        "When the genes for these proteins were added to bacteria",
        "Protein genes, not the sugar, were added to the bacteria."),
      W("It is the only sugar that can form a glassy solid inside cells.", "unsupported", None,
        "No claim that it is the only such sugar appears in the passage."),
      W("Tardigrades were known to produce it only while drying out.", "unsupported", None,
        "When tardigrades produce the sugar is never discussed in the passage.")], "easy"),
    ("lsat.rc.inference", "inference", "The passage most strongly supports which one of the following about the bacteria experiment?",
     "Its results would be strengthened by a similar demonstration in tardigrades themselves.",
     ["bacteria are not animals and that the result must still be confirmed in tardigrades themselves"],
     "Arkwright notes that bacteria are not animals, so confirming the result in tardigrades would strengthen it.",
     [W("It proved that trehalose protects bacteria from drying.", "contradicted",
        "When the genes for these proteins were added to bacteria",
        "The experiment involved protein genes, so it says nothing about trehalose in bacteria."),
      W("It showed that the proteins work only in combination with trehalose.", "unsupported", None,
        "The experiment is not described as testing the proteins together with the sugar."),
      W("It settled the question of how all tardigrades survive drying.", "contradicted",
        "the result must still be confirmed in tardigrades themselves",
        "Arkwright says the result still needs confirmation, so it settles nothing."),
      W("It used bacteria that already produced the tardigrade proteins.", "contradicted",
        "the bacteria survived drying far better than unaltered bacteria did",
        "The comparison group was unaltered bacteria, which lacked the added genes.")], "medium"),
    ("lsat.rc.structure", "purpose_structure", "The primary function of the third paragraph is to",
     "indicate that Arkwright's conclusion is narrow, not a general explanation, and admit that confirmation in tardigrades is still pending.",
     ["Her conclusion is narrower: the sugar cannot be the general explanation",
      "the result must still be confirmed in tardigrades themselves"],
     "The paragraph narrows what Arkwright claims and notes that the bacterial result needs confirmation.",
     [W("introduce the trehalose explanation for the first time.", "contradicted",
        "For decades the leading explanation held that a sugar called trehalose was responsible",
        "The trehalose explanation is introduced in the first paragraph, not the third."),
      W("describe the method used to measure trehalose levels.", "unsupported", None,
        "No measurement method is described in the third paragraph."),
      W("reject every alternative to the protein explanation.", "contradicted",
        "In the species that do produce it, the sugar may work alongside the proteins",
        "The paragraph allows that the sugar may still help in some species."),
      W("compare tardigrades with yeasts and brine shrimp in detail.", "wrong_scope",
        "such as certain yeasts and brine shrimp",
        "Yeasts and brine shrimp are mentioned only in the second paragraph, briefly.")], "medium"),
    ("lsat.rc.reasoning", "evidence_textual", "Which one of the following, if true, would most support Arkwright's conclusion about trehalose?",
     "A further tardigrade species that produces no trehalose is also found to survive drying.",
     ["the sugar cannot be the general explanation, because cryptobiosis occurs without it", "some species that survive drying produce little or none of it"],
     "Another species surviving drying without trehalose adds to the evidence that the sugar is not the general explanation.",
     [W("Brine shrimp are found to produce more trehalose than previously measured.", "wrong_scope",
        "such as certain yeasts and brine shrimp",
        "Brine shrimp are not tardigrades, so their trehalose levels do not bear on her conclusion."),
      W("Every tardigrade species is found to produce large amounts of trehalose.", "contradicted",
        "some species that survive drying produce little or none of it",
        "Universal production would undercut her point that survival occurs without the sugar."),
      W("Bacteria given trehalose genes are found to survive drying poorly.", "unsupported", None,
        "Bacteria with trehalose genes were never part of the study described."),
      W("Some yeasts are found to die when dried slowly.", "unsupported", None,
        "How yeasts respond to slow drying is not connected to her conclusion about tardigrades.")], "hard"),
    ("lsat.rc.attitude", "tone", "Arkwright's stance toward her own findings, as described in the passage, is best characterized as",
     "cautious, restricting her conclusion and noting what must still be confirmed.",
     ["Her conclusion is narrower", "she notes that bacteria are not animals and that the result must still be confirmed"],
     "She narrows her conclusion and notes that the result must still be confirmed in tardigrades.",
     [W("dismissive of any role for trehalose in any species.", "contradicted",
        "In the species that do produce it, the sugar may work alongside the proteins",
        "She allows that the sugar may help in species that make it."),
      W("certain that the proteins explain survival in all animals.", "too_broad", None,
        "She discusses tardigrades only and calls the proteins a candidate, not a certainty."),
      W("indifferent to whether the results apply to tardigrades.", "contradicted",
        "the result must still be confirmed in tardigrades themselves",
        "Her call to confirm the result in tardigrades shows she cares whether it applies."),
      W("apologetic for having contradicted earlier researchers.", "unsupported", None,
        "No apology appears anywhere in the account of her conclusions.")], "medium"),
    ("lsat.rc.words", "words_in_context", "As used in the first paragraph, the word \"set\" most nearly means",
     "harden", ["set into a glassy solid that holds delicate proteins in place"],
     "Setting into a glassy solid means hardening into it.",
     [W("arrange", "wrong_scope", "set into a glassy solid that holds delicate proteins in place", "This sense of set means to put things in order, not to solidify."),
      W("establish", "unsupported", None, "The sugar is not establishing a rule or a fact here."),
      W("assign", "unsupported", None, "Nothing is assigned to anyone in this description."),
      W("adjust", "unsupported", None, "The sugar is not adjusting a setting or level.")], "easy"),
]

_P3 = ("Passage A\nCourts in several fictional jurisdictions have begun allowing judges to refer minor "
       "offenders to restorative conferences, in which the offender meets the person harmed, hears how the "
       "offense affected them, and agrees on a way to make amends. Supporters point to studies in which "
       "participants were less likely to reoffend than comparable offenders who went through ordinary "
       "sentencing. They argue that facing the person harmed makes the consequences of an offense concrete in "
       "a way that a fine never can.\n\n"
       "Passage B\nThe enthusiasm for restorative conferences should be tempered. Because participation is "
       "voluntary, the offenders who agree to meet the people they harmed may already be more remorseful than "
       "those who refuse, and remorseful offenders are less likely to reoffend under any process. Comparisons "
       "with ordinary sentencing therefore cannot show how much the conferences themselves contribute. The "
       "conferences may still be worthwhile, since many people who were harmed report that the meetings helped "
       "them, but claims about reoffending require studies in which offenders are assigned to one process or "
       "the other by chance.")

_P3_Q = [
    ("lsat.rc.comparative", "cross_text", "Which one of the following most accurately describes the relationship between the two passages?",
     "Passage B questions whether the reoffending studies cited in Passage A show what supporters say they show.",
     ["Supporters point to studies in which participants were less likely to reoffend",
      "Comparisons with ordinary sentencing therefore cannot show how much the conferences themselves contribute"],
     "Passage A cites reoffending studies; Passage B argues that those comparisons cannot isolate the conferences' effect.",
     [W("Passage B rejects restorative conferences as worthless for everyone involved.", "contradicted",
        "The conferences may still be worthwhile",
        "Passage B says the conferences may still be worthwhile, so it does not reject them as worthless."),
      W("Passage A responds to an objection raised in Passage B.", "unsupported", None,
        "Passage A raises no objection from Passage B and does not respond to one."),
      W("Both passages agree that the reoffending studies settle the debate.", "contradicted",
        "claims about reoffending require studies in which offenders are assigned to one process or the other by chance",
        "Passage B says better studies are needed, so it does not think the debate is settled."),
      W("Passage B offers new evidence that fines reduce reoffending more than conferences do.", "unsupported", None,
        "Passage B presents no evidence about fines and only questions the existing comparisons.")], "hard"),
    ("lsat.rc.detail", "detail", "According to Passage A, supporters believe that restorative conferences work because",
     "meeting the person harmed makes an offense's consequences feel real to the offender.",
     ["facing the person harmed makes the consequences of an offense concrete"],
     "Passage A says facing the person harmed makes the consequences concrete in a way a fine cannot.",
     [W("judges are more lenient toward offenders who attend them.", "unsupported", None,
        "Passage A never says anything about how lenient the judges are."),
      W("offenders who attend are assigned to them by chance.", "contradicted",
        "the offenders who agree to meet the people they harmed",
        "Passage B notes that participation is voluntary, and Passage A describes no random assignment."),
      W("they cost the courts less than ordinary sentencing.", "unsupported", None,
        "Cost is never mentioned in either passage."),
      W("they replace fines in every fictional jurisdiction.", "too_broad", None,
        "Passage A mentions several jurisdictions allowing referrals, not universal replacement of fines.")], "easy"),
    ("lsat.rc.inference", "inference", "The author of Passage B would most likely regard which one of the following as the best way to test the supporters' claim about reoffending?",
     "Randomly assigning comparable offenders either to a conference or to ordinary sentencing and comparing later offenses.",
     ["claims about reoffending require studies in which offenders are assigned to one process or the other by chance"],
     "Passage B says reoffending claims need studies in which offenders are assigned by chance to one process.",
     [W("Asking offenders who chose conferences whether they felt remorse afterward.", "wrong_scope",
        "the offenders who agree to meet the people they harmed may already be more remorseful",
        "Self-reports from volunteers do not remove the selection problem that Passage B raises."),
      W("Surveying people who were harmed about whether the meetings helped them.", "wrong_scope",
        "many people who were harmed report that the meetings helped them",
        "Passage B treats such reports as bearing on worth, not on reoffending."),
      W("Counting how many jurisdictions allow judges to refer offenders.", "unsupported", None,
        "The number of jurisdictions says nothing about whether conferences reduce reoffending."),
      W("Comparing volunteers for conferences with offenders who refused to attend.", "contradicted",
        "Comparisons with ordinary sentencing therefore cannot show how much the conferences themselves contribute",
        "This is the kind of comparison Passage B says cannot isolate the conferences' effect.")], "medium"),
    ("lsat.rc.agreement", "cross_text", "The authors of both passages would most likely agree that",
     "restorative conferences can have worth that ordinary sentencing, such as a fine, does not provide.",
     ["makes the consequences of an offense concrete in a way that a fine never can",
      "The conferences may still be worthwhile, since many people who were harmed report that the meetings helped them"],
     "Passage A praises the conferences' concreteness, and Passage B grants that they may be worthwhile for those harmed.",
     [W("the existing studies prove that conferences reduce reoffending.", "contradicted",
        "Comparisons with ordinary sentencing therefore cannot show how much the conferences themselves contribute",
        "The author of Passage B denies that the existing studies prove this."),
      W("participation in conferences should be made compulsory.", "unsupported", None,
        "Neither author proposes making participation compulsory."),
      W("fines are the most effective response to minor offenses.", "contradicted",
        "a way that a fine never can",
        "Passage A suggests conferences do something fines cannot, so it does not favor fines."),
      W("remorseful offenders rarely agree to attend conferences.", "contradicted",
        "the offenders who agree to meet the people they harmed may already be more remorseful",
        "Passage B suggests remorseful offenders are the ones more likely to agree.")], "hard"),
    ("lsat.rc.structure", "purpose_structure", "Passage B's mention of remorse primarily serves to",
     "propose that offenders who volunteer, rather than the conferences, may account for the reduced reoffending.",
     ["may already be more remorseful than those who refuse, and remorseful offenders are less likely to reoffend under any process"],
     "Remorse among volunteers could explain lower reoffending without crediting the conferences themselves.",
     [W("explain why harmed people find the meetings helpful.", "wrong_scope",
        "many people who were harmed report that the meetings helped them",
        "The remorse point concerns offenders' reoffending, not why harmed people value the meetings."),
      W("show that conferences cause offenders to become remorseful.", "contradicted",
        "may already be more remorseful",
        "Passage B says volunteers may already be remorseful before the conference, not made so by it."),
      W("argue that judges should refuse to refer any offenders.", "unsupported", None,
        "Passage B never says judges should stop referring offenders."),
      W("praise the design of the studies cited in Passage A.", "contradicted",
        "therefore cannot show how much the conferences themselves contribute",
        "Passage B criticizes these studies rather than praising them.")], "medium"),
    ("lsat.rc.words", "words_in_context", "As used in Passage B, the word \"tempered\" most nearly means",
     "moderated", ["The enthusiasm for restorative conferences should be tempered"],
     "Tempering enthusiasm means moderating it, which fits Passage B's cautions.",
     [W("hardened", "wrong_scope", "The enthusiasm for restorative conferences should be tempered", "Passage B wants less enthusiasm, not a firmer version of it."),
      W("angered", "unsupported", None, "Nothing suggests the enthusiasm should be made angry."),
      W("heated", "unsupported", None, "Heating would increase rather than restrain the enthusiasm."),
      W("delayed", "unsupported", None, "Passage B is concerned with degree, not with timing.")], "easy"),
]

_P4 = ("When the fictional novelist Ruth Okafor published The Salt Road, reviewers praised its long, "
       "looping sentences as a bold experiment. Few noticed that Okafor had borrowed the technique from the "
       "oral storytellers she grew up hearing, whose tales circle back to earlier moments before moving ahead. "
       "Okafor later explained that she wanted readers to feel time as her grandmother's listeners had felt it: "
       "not as a straight line but as a path that keeps revisiting familiar ground.\n\n"
       "Some critics have argued that this debt diminishes Okafor's originality. That objection rests on a "
       "narrow idea of originality, as if a writer must invent every device from nothing. Okafor's achievement "
       "lies in translating a spoken form, which depends on a teller's voice and an audience's response, into "
       "printed prose that a reader meets alone. The repetitions that keep listeners oriented in an oral tale "
       "would weary a reader if copied directly, so Okafor varies each return, adding a detail or shifting the "
       "point of view, so that the familiar ground looks slightly different each time.\n\n"
       "Her method also changes what counts as an ending. Where a conventional novel resolves its conflicts in "
       "a final chapter, The Salt Road closes by returning to its opening scene, now understood differently. "
       "Readers who expect a resolution may feel cheated, but the return is the resolution: the meaning of the "
       "first scene is what has changed.")

_P4_Q = [
    ("lsat.rc.main_point", "central_idea", "Which one of the following most accurately conveys what the passage as a whole argues?",
     "Okafor's adaptation of an oral storytelling technique to written prose is itself an original achievement.",
     ["Okafor's achievement lies in translating a spoken form", "Some critics have argued that this debt diminishes Okafor's originality"],
     "The author answers critics by arguing that adapting the oral form to print is where Okafor's originality lies.",
     [W("Okafor invented the looping sentence with no outside influence.", "contradicted",
        "Okafor had borrowed the technique from the oral storytellers",
        "The passage says Okafor borrowed the technique from oral storytellers."),
      W("Reviewers of The Salt Road ignored its looping sentences entirely.", "contradicted",
        "reviewers praised its long, looping sentences as a bold experiment",
        "Reviewers praised the looping sentences rather than ignoring them."),
      W("The novel's ending revisits the scene with which it began.", "too_narrow",
        "The Salt Road closes by returning to its opening scene",
        "The ending is one feature discussed, not the main point."),
      W("All novels should abandon conventional endings in favor of circular ones.", "too_broad", None,
        "The author defends one novel's ending and does not prescribe circular endings for all novels.")], "medium"),
    ("lsat.rc.detail", "detail", "According to the passage, Okafor varies each return to an earlier moment because",
     "exact repetition would tire readers who are reading alone rather than listening.",
     ["The repetitions that keep listeners oriented in an oral tale would weary a reader if copied directly"],
     "The passage says repetition copied directly from oral tales would weary readers, so she varies each return.",
     [W("her grandmother told each story differently every time.", "unsupported", None,
        "The passage never says how often her grandmother varied her stories."),
      W("reviewers had complained about repetition in her earlier books.", "unsupported", None,
        "No earlier books or complaints about them are mentioned."),
      W("oral storytellers never return to earlier moments.", "contradicted",
        "whose tales circle back to earlier moments before moving ahead",
        "The passage says oral tales do circle back to earlier moments."),
      W("printed prose cannot describe the same scene twice.", "contradicted",
        "The Salt Road closes by returning to its opening scene",
        "The novel itself returns to its opening scene in print.")], "easy"),
    ("lsat.rc.inference", "inference", "The author would most likely agree with which one of the following statements about originality?",
     "A writer can be original in how an inherited technique is reshaped for a new form.",
     ["That objection rests on a narrow idea of originality, as if a writer must invent every device from nothing",
      "Okafor's achievement lies in translating a spoken form"],
     "The author rejects the view that originality requires inventing every device and locates it in Okafor's translation of a form.",
     [W("Originality requires inventing every device without any model.", "contradicted",
        "as if a writer must invent every device from nothing",
        "The author calls this a narrow idea of originality and rejects it."),
      W("Writers who borrow techniques should acknowledge them in a preface.", "unsupported", None,
        "Prefaces and acknowledgments are never discussed."),
      W("Oral storytellers are more original than novelists.", "unsupported", None,
        "The author never ranks storytellers above novelists in originality."),
      W("Critics are usually right to doubt borrowed techniques.", "contradicted",
        "That objection rests on a narrow idea of originality",
        "The author disputes the critics' objection to the borrowed technique.")], "medium"),
    ("lsat.rc.structure", "purpose_structure", "Which one of the following best describes the organization of the passage?",
     "A technique is traced to its source, an objection to it is rebutted, and a further consequence of it is explained.",
     ["Okafor had borrowed the technique from the oral storytellers", "That objection rests on a narrow idea of originality",
      "Her method also changes what counts as an ending"],
     "Paragraph one traces the source, paragraph two rebuts the critics, and paragraph three explains the effect on endings.",
     [W("A theory is proposed, tested with evidence, and finally abandoned.", "unsupported", None,
        "No theory is abandoned; the author defends Okafor throughout."),
      W("Two novels are compared and one is judged superior.", "contradicted",
        "When the fictional novelist Ruth Okafor published The Salt Road",
        "Only one novel, The Salt Road, is discussed."),
      W("A historical event is described and its causes are listed in order.", "unsupported", None,
        "The passage is literary criticism and lists no causes of an event."),
      W("A reviewer's praise is quoted and then endorsed without qualification.", "wrong_scope",
        "reviewers praised its long, looping sentences as a bold experiment",
        "Reviewers' praise is mentioned briefly; the passage's focus is the source and defense of the technique.")], "hard"),
    ("lsat.rc.application", "application", "Which one of the following works would the author most likely consider comparable in method to The Salt Road?",
     "A film that adapts a folk song's refrain, varying the point of view slightly each time the refrain returns.",
     ["Okafor varies each return, adding a detail or shifting the point of view, so that the familiar ground looks slightly different each time"],
     "The film adapts a repeated element from another form and varies each return, as Okafor does.",
     [W("A film that plays the same scene several times without any change.", "contradicted",
        "would weary a reader if copied directly",
        "Unchanged repetition is what the author says Okafor avoids."),
      W("A novel written in short sentences with a single straight timeline.", "contradicted",
        "not as a straight line but as a path that keeps revisiting familiar ground",
        "A straight timeline is the opposite of the novel's circling structure."),
      W("A poem invented without reference to any earlier tradition.", "unsupported", None,
        "The comparison turns on adapting a tradition, which this poem does not do."),
      W("A recorded oral tale played back exactly as it was told.", "wrong_scope",
        "translating a spoken form",
        "Playing back a recording does not translate the form into a new medium.")], "hard"),
    ("lsat.rc.attitude", "tone", "The author's attitude toward the ending of The Salt Road is best described as",
     "appreciative, holding that its return to the opening scene is a genuine resolution.",
     ["but the return is the resolution: the meaning of the first scene is what has changed"],
     "The author defends the ending, saying the return to the first scene is itself the resolution.",
     [W("disappointed, agreeing that readers are cheated by it.", "contradicted",
        "Readers who expect a resolution may feel cheated, but the return is the resolution",
        "The author grants that some readers may feel cheated but argues they are mistaken."),
      W("neutral, declining to evaluate it at all.", "contradicted", "the return is the resolution",
        "The author clearly evaluates the ending as a resolution."),
      W("puzzled, unsure what the ending is meant to do.", "contradicted",
        "the meaning of the first scene is what has changed",
        "The author explains exactly what the ending does."),
      W("hostile, preferring conventional final chapters.", "unsupported", None,
        "The author never states a preference for conventional final chapters.")], "medium"),
    ("lsat.rc.words", "words_in_context", "As used in the second paragraph, the word \"debt\" refers to",
     "influence", ["Some critics have argued that this debt diminishes Okafor's originality"],
     "The debt is what Okafor owes to the oral storytellers, that is, their influence on her technique.",
     [W("money", "unsupported", None, "No financial obligation is discussed in the passage."),
      W("guilt", "unsupported", None, "The word is not about Okafor feeling guilty."),
      W("payment", "unsupported", None, "Nothing is being paid to anyone in this sentence."),
      W("loan", "wrong_scope", "Okafor had borrowed the technique from the oral storytellers", "The borrowing here concerns a technique, so a literal loan misreads it.")], "easy"),
]

_P5 = ("The Court of Appeal of Marrowgate, a fictional jurisdiction, has long followed a rule it calls "
       "\"settled direction\": a decision of the court binds later panels unless the earlier ruling was reached "
       "through a clear mistake or the surrounding law has since changed. Defenders of the rule say that it lets "
       "citizens plan their affairs, since a contract drafted today can be judged tomorrow by the standards that "
       "applied when it was signed. They add that the rule restrains individual judges, who must justify any "
       "departure by pointing to something outside their own preferences. The rule dates from a nineteenth-century decision and "
       "has been reaffirmed many times since.\n\n"
       "In recent decades, however, the court has quietly begun to apply the rule unevenly. Legal historian Dara "
       "Venn examined some four hundred opinions issued between 1990 and 2020 and found that panels were far more "
       "willing to set aside an earlier ruling in criminal cases than in commercial ones. Venn does not accuse the "
       "judges of bad faith. She observes that errors in a criminal case can cost a defendant liberty, which makes "
       "a mistaken precedent feel intolerable, whereas errors in a commercial case usually cost only money, and "
       "businesses often adjust their contracts to the court's rulings. In her view the court has, without "
       "announcing it, created two different standards for what counts as a clear mistake.\n\n"
       "Venn's critics reply that a flexible standard is not a defect. They contend that no rule can specify in "
       "advance every circumstance in which an old decision should yield, and that the unevenness she found "
       "reflects reasoned sensitivity to the stakes. Venn answers that sensitivity is acceptable only when the "
       "court says openly what it is doing. A standard applied differently in different fields, but described as "
       "uniform, deprives litigants of the very predictability that justified the rule, since lawyers cannot "
       "advise clients about a test whose real content is hidden. She therefore proposes not that the court "
       "abandon flexibility but that it state, in its published opinions, the factors that lead it to depart "
       "from earlier rulings.")

_P5_Q = [
    ("lsat.rc.main_point", "central_idea", "Which one of the following best summarizes the central claim of the passage?",
     "Venn argues that Marrowgate's court applies its precedent rule unevenly across fields and should openly state the factors behind departures.",
     ["In her view the court has, without announcing it, created two different standards",
      "that it state, in its published opinions, the factors that lead it to depart from earlier rulings"],
     "The passage reports Venn's finding of two unannounced standards and her proposal that the court disclose its factors.",
     [W("The court should abandon the settled-direction rule altogether because it prevents judges from correcting errors.", "contradicted",
        "proposes not that the court abandon flexibility",
        "Venn proposes keeping flexibility and adding openness, not discarding the court's approach to precedent."),
      W("Judges on the Marrowgate court have acted in bad faith by favoring criminal defendants.", "contradicted",
        "Venn does not accuse the judges of bad faith.",
        "The passage says outright that Venn makes no accusation of bad faith against the judges."),
      W("Panels of the court have been quicker to overturn earlier rulings in criminal matters than in commercial disputes.", "too_narrow",
        "found that panels were far more willing to set aside an earlier ruling in criminal cases than in commercial ones",
        "This finding is one piece of Venn's evidence, not the overall point about unannounced standards and disclosure."),
      W("Courts in every jurisdiction apply precedent more flexibly in criminal matters than in commercial ones.", "too_broad", None,
        "The passage studies one fictional court and makes no claim about courts everywhere.")], "medium"),
    ("lsat.rc.detail", "detail", "According to the passage, defenders of the settled-direction rule claim that it benefits citizens by",
     "allowing them to expect that an agreement will be judged by the standards in force when it was made.",
     ["a contract drafted today can be judged tomorrow by the standards that applied when it was signed"],
     "Defenders say citizens can plan because a contract is judged by the standards that applied when it was signed.",
     [W("letting judges ignore earlier rulings whenever they disagree with them.", "contradicted",
        "who must justify any departure by pointing to something outside their own preferences",
        "Defenders say the rule forces judges to justify any departure, so it does not let them ignore rulings."),
      W("shielding defendants from the cost of a mistaken ruling in criminal matters.", "wrong_scope",
        "errors in a criminal case can cost a defendant liberty",
        "The cost of criminal errors is Venn's observation about uneven treatment, not the defenders' claimed benefit."),
      W("guaranteeing that judges are selected for their neutrality.", "unsupported", None,
        "The selection of judges is never discussed in the passage."),
      W("making the court's published opinions shorter and quicker to read.", "unsupported", None,
        "No claim about the length or readability of opinions appears in the passage.")], "easy"),
    ("lsat.rc.inference", "inference", "Venn would most likely regard which one of the following practices as objectionable?",
     "A court that applies different tests for departing from precedent in different fields while calling its test the same throughout.",
     ["A standard applied differently in different fields, but described as uniform",
      "deprives litigants of the very predictability that justified the rule"],
     "Venn faults a standard that differs by field yet is described as uniform, because it destroys predictability.",
     [W("A court that sets out in each judgment the reasons it has overruled an earlier decision.", "contradicted",
        "state, in its published opinions, the factors that lead it to depart",
        "Venn urges courts to state the factors behind departures, so she would welcome such a practice."),
      W("A court that tells litigants openly that it takes the stakes of a case into account.", "contradicted",
        "sensitivity is acceptable only when the court says openly what it is doing",
        "Venn accepts sensitivity to stakes when the court is open about it."),
      W("A court that overrules an earlier decision after the legislature rewrites the governing statute.", "wrong_scope",
        "the surrounding law has since changed",
        "A change in the surrounding law is a ground the rule itself recognizes, not the concealment Venn criticizes."),
      W("A court that publishes fewer opinions than it did in earlier decades.", "unsupported", None,
        "The number of opinions published over time is never discussed in the passage.")], "medium"),
    ("lsat.rc.structure", "purpose_structure", "The author mentions that businesses often adjust their contracts primarily in order to",
     "offer a reason why errors in commercial cases may seem less costly to the court than errors in criminal cases.",
     ["whereas errors in a commercial case usually cost only money, and businesses often adjust their contracts to the court's rulings"],
     "Venn uses the adjustment of contracts to explain why commercial mistakes feel less intolerable than criminal ones.",
     [W("show that commercial litigants are treated more harshly than criminal defendants.", "contradicted",
        "errors in a commercial case usually cost only money",
        "The passage says commercial errors are tolerated more readily, so commercial litigants are not treated more harshly."),
      W("indicate that the critics of Venn are right to defend flexibility.", "wrong_scope",
        "Venn's critics reply that a flexible standard is not a defect",
        "The critics' reply comes in a later paragraph and is not what the contract remark is used for."),
      W("prove that the court deliberately favors businesses over defendants.", "contradicted",
        "Venn does not accuse the judges of bad faith.",
        "Venn rejects any charge of bad faith, so the remark cannot be offered as proof of deliberate favoritism."),
      W("suggest that commercial disputes take longer to resolve than criminal cases.", "unsupported", None,
        "How long disputes take is never mentioned in the passage.")], "medium"),
    ("lsat.rc.attitude", "tone", "Venn's attitude toward the Marrowgate judges, as described in the passage, is best characterized as",
     "charitable toward the judges' motives yet critical of their concealing what they are doing.",
     ["Venn does not accuse the judges of bad faith.", "sensitivity is acceptable only when the court says openly what it is doing"],
     "Venn declines to impugn the judges' motives but insists that the court must be open about its practice.",
     [W("hostile, accusing the judges of deliberate bias.", "contradicted",
        "Venn does not accuse the judges of bad faith.",
        "Venn explicitly refrains from accusing the judges, so hostility does not fit."),
      W("approving, praising the court's flexibility whether or not it is disclosed.", "contradicted",
        "sensitivity is acceptable only when the court says openly what it is doing",
        "Venn accepts flexibility only if disclosed, so she does not approve of it regardless."),
      W("indifferent to whether the court's practice is made public.", "contradicted",
        "since lawyers cannot advise clients about a test whose real content is hidden",
        "Venn stresses the harm of a hidden test, so she is not indifferent to disclosure."),
      W("resigned, convinced that no reform could be achieved.", "unsupported", None,
        "Venn makes a concrete reform proposal and never says reform is impossible.")], "hard"),
    ("lsat.rc.application", "application", "Which one of the following is most analogous to the practice that Venn criticizes?",
     "A school that applies its lateness rule differently to different pupils, while describing the rule to parents as uniform.",
     ["A standard applied differently in different fields, but described as uniform",
      "deprives litigants of the very predictability that justified the rule"],
     "The school applies one stated rule unevenly while presenting it as uniform, as Venn says the court does.",
     [W("A transit authority that announces in advance that fares will differ for peak and off-peak travel.", "contradicted",
        "sensitivity is acceptable only when the court says openly what it is doing",
        "Announced differences are open, which Venn treats as acceptable."),
      W("A school that changes its lateness rule after a new law sets different opening hours.", "wrong_scope",
        "the surrounding law has since changed",
        "A change in the governing law is a legitimate ground for departure, not uneven concealed application."),
      W("A company that has no written rules about lateness at all.", "unsupported", None,
        "Having no rules is not the same as applying a stated rule unevenly while calling it uniform."),
      W("A school that applies one lateness rule to every pupil but rarely reviews it.", "unsupported", None,
        "Applying a rule evenly is the opposite of the uneven practice Venn criticizes.")], "hard"),
    ("lsat.rc.words", "words_in_context", "As used in the first paragraph, the word \"restrains\" most nearly means",
     "keeps in check", ["the rule restrains individual judges, who must justify any departure"],
     "A rule that makes judges justify departures keeps them in check.",
     [W("disciplines", "wrong_scope", "who must justify any departure by pointing to something outside their own preferences",
        "Judges are required to justify departures, which is a check on them but not a punishment."),
      W("assists", "unsupported", None, "The rule is described as limiting judges and not as helping them."),
      W("informs", "unsupported", None, "Nothing in the sentence suggests the rule gives judges information."),
      W("represents", "unsupported", None, "The rule is not described as standing in for the judges.")], "easy"),
]

_P6 = ("Lichenometry is a technique for dating rock surfaces recently exposed by retreating glaciers. Because "
       "lichens colonize bare stone and grow outward at a slow, roughly steady pace, the diameter of the largest "
       "lichen on a surface is taken to indicate how long the surface has been ice-free. Researchers measure "
       "lichens on surfaces of known age to build a growth curve, then use the curve to date surfaces whose ages "
       "are unknown. The method has a long record. Since the 1950s it has been applied from Alaska to Patagonia, "
       "and it remains attractive because it is cheap: a researcher needs little more than a tape measure and a "
       "patient eye, whereas laboratory dating of rock surfaces can cost thousands of dollars per sample.\n\n"
       "In 2019 the fictional geologist Tomas Reyes challenged the method's reliability after studying moraines "
       "beside the Orvane Glacier. On surfaces that historical photographs showed to be about eighty years old, "
       "the largest lichens varied in diameter by more than a factor of two. Reyes traced the variation to "
       "microclimate: lichens on slopes facing the valley's prevailing wind were smaller, apparently because they "
       "were scoured by blowing grit and snow, while those in sheltered hollows grew larger. A single growth "
       "curve, he argued, therefore conflates the effect of age with the effect of exposure, and dates "
       "calculated from it may be wrong by decades.\n\n"
       "Reyes did not conclude that the technique should be abandoned. In a follow-up paper he and a colleague, "
       "Hana Lindqvist, constructed separate growth curves for sheltered and exposed sites and found that, "
       "within each category, lichen size tracked the age of the surface closely. They recommend that "
       "researchers record the exposure of every site and date surfaces only against a curve built for the same "
       "kind of site. Other glaciologists have welcomed the refinement but caution that it demands far more "
       "reference surfaces of known age than most valleys offer, which may limit the method to regions with good "
       "photographic records. Reyes himself calls the refinement modest, a change in how existing measurements are "
       "sorted rather than a new instrument.")

_P6_Q = [
    ("lsat.rc.main_point", "central_idea", "The passage is primarily concerned with establishing which one of the following?",
     "A dating method that uses lichen size is distorted by site exposure, yet can be refined by building separate growth curves for different kinds of sites.",
     ["A single growth curve, he argued, therefore conflates the effect of age with the effect of exposure",
      "constructed separate growth curves for sheltered and exposed sites"],
     "The passage describes a flaw Reyes found in lichenometry and the refinement that addresses it.",
     [W("Lichenometry should be abandoned because it cannot yield reliable dates.", "contradicted",
        "Reyes did not conclude that the technique should be abandoned",
        "Reyes explicitly stops short of abandoning the technique and instead refines it."),
      W("Wind-scoured slopes support larger lichens than sheltered hollows do.", "contradicted",
        "lichens on slopes facing the valley's prevailing wind were smaller",
        "The passage reports smaller lichens on wind-facing slopes, the reverse of this claim."),
      W("On surfaces of similar age near the Orvane Glacier, the largest lichens differed greatly in size.", "too_narrow",
        "the largest lichens varied in diameter by more than a factor of two",
        "This is the observation that prompted the study, not the passage's overall point."),
      W("Every method of dating rock surfaces is distorted by differences in local climate.", "too_broad", None,
        "The passage concerns lichenometry only and says nothing about every dating method.")], "medium"),
    ("lsat.rc.detail", "detail", "According to the passage, Reyes attributed the variation in lichen size on surfaces of similar age to",
     "differences in how strongly the lichens were hit by wind and the grit and snow it carried.",
     ["lichens on slopes facing the valley's prevailing wind were smaller, apparently because they were scoured by blowing grit and snow, while those in sheltered hollows grew larger"],
     "Reyes traced the variation to microclimate, with wind-scoured lichens smaller than sheltered ones.",
     [W("differences in the ages of the photographs used to date the surfaces.", "wrong_scope",
        "surfaces that historical photographs showed to be about eighty years old",
        "The photographs were used to establish the surfaces' ages, not offered as a source of the variation."),
      W("faster growth by lichens on the windward slopes of the valley.", "contradicted",
        "lichens on slopes facing the valley's prevailing wind were smaller",
        "Lichens on wind-facing slopes were smaller, not faster growing."),
      W("mistakes by researchers in measuring lichen diameters.", "unsupported", None,
        "Measurement error is never offered as an explanation in the passage."),
      W("variation in the type of rock found in the moraines.", "unsupported", None,
        "The passage never mentions rock type as a factor.")], "easy"),
    ("lsat.rc.inference", "inference", "The passage most strongly supports which one of the following about dates produced by a single growth curve?",
     "Dates calculated this way may be wrong for surfaces whose exposure differs from the sites used to build the curve.",
     ["dates calculated from it may be wrong by decades", "conflates the effect of age with the effect of exposure"],
     "Reyes says a single curve mixes age with exposure, so dates for differently exposed surfaces may be badly wrong.",
     [W("They are dependable for any surface whose age is documented by photographs.", "contradicted",
        "the largest lichens varied in diameter by more than a factor of two",
        "Surfaces of documented age still showed large variation, so documentation alone does not make the dates dependable."),
      W("They are less reliable than dates obtained from photographs alone.", "unsupported", None,
        "The passage never compares lichen dates with dates from photographs."),
      W("They can never be corrected by recording the exposure of sites.", "contradicted",
        "They recommend that researchers record the exposure of every site",
        "Recording exposure is exactly the correction that Reyes and Lindqvist recommend."),
      W("They tend to place surfaces as older than their true ages.", "unsupported", None,
        "The passage says dates may be wrong but never says in which direction.")], "medium"),
    ("lsat.rc.structure", "purpose_structure", "The author's discussion of the follow-up paper in the third paragraph serves primarily to",
     "show how the problem Reyes identified was addressed by modifying the technique rather than discarding it.",
     ["Reyes did not conclude that the technique should be abandoned", "constructed separate growth curves for sheltered and exposed sites"],
     "The paragraph describes a modification of lichenometry that answers the problem raised in the second paragraph.",
     [W("retract Reyes's original claim about the effect of microclimate.", "contradicted",
        "found that, within each category, lichen size tracked the age of the surface closely",
        "The follow-up work builds on the microclimate claim by separating sites into categories."),
      W("introduce a rival technique that replaces lichenometry.", "contradicted",
        "date surfaces only against a curve built for the same kind of site",
        "The follow-up work keeps lichenometry and changes how its curves are built."),
      W("argue that lichenometry cannot be used in regions that lack photographs.", "wrong_scope",
        "which may limit the method to regions with good photographic records",
        "That limit is a caution raised by other glaciologists, not the function of the follow-up paper."),
      W("describe how the Orvane Glacier first began to retreat.", "unsupported", None,
        "The glacier's early retreat is never discussed in the passage.")], "medium"),
    ("lsat.rc.reasoning", "evidence_textual", "Which one of the following, if true, would most strengthen the case for building separate growth curves for sheltered and exposed sites?",
     "Lichens of the same age that are kept in sheltered plots and in wind-scoured plots end up at clearly different sizes.",
     ["lichens on slopes facing the valley's prevailing wind were smaller, apparently because they were scoured by blowing grit and snow, while those in sheltered hollows grew larger"],
     "Controlled evidence that exposure alone changes lichen size supports treating the two kinds of site separately.",
     [W("Lichens of the same age on sheltered and exposed sites are found to grow to identical sizes.", "contradicted",
        "those in sheltered hollows grew larger",
        "Identical sizes would remove the basis for separate curves, which rests on larger lichens in hollows."),
      W("Historical photographs of other valleys are found to be dated inaccurately.", "wrong_scope",
        "surfaces that historical photographs showed to be about eighty years old",
        "Photographs of other valleys are irrelevant to whether exposure should shape the growth curves."),
      W("Glaciers in the region are found to be retreating faster than they were a century ago.", "unsupported", None,
        "The speed of retreat does not bear on how exposure affects lichen size."),
      W("Every lichen species grows at the same rate in all climates.", "too_broad", None,
        "A universal claim like this would undercut the effect of microclimate rather than support it.")], "hard"),
    ("lsat.rc.attitude", "tone", "The author's treatment of Reyes's work is best described as",
     "evenhanded, describing both his challenge to the method's reliability and his work to improve it.",
     ["challenged the method's reliability", "Reyes did not conclude that the technique should be abandoned"],
     "The author reports Reyes's criticism of the method and then his effort to repair it, without taking a side.",
     [W("dismissive, treating his conclusions as poorly supported.", "contradicted",
        "found that, within each category, lichen size tracked the age of the surface closely",
        "The follow-up results are reported as confirming a close link between size and age within categories."),
      W("uncritical, endorsing every recommendation without noting limits.", "contradicted",
        "caution that it demands far more reference surfaces of known age than most valleys offer",
        "The passage records the limits that other glaciologists raise."),
      W("ambivalent, unable to say whether the method has any value.", "contradicted",
        "They recommend that researchers record the exposure of every site",
        "The passage presents a workable recommendation, which shows the method is treated as valuable."),
      W("admiring, calling Reyes the most important glaciologist of his generation.", "unsupported", None,
        "No ranking of Reyes among his peers appears anywhere in the passage.")], "medium"),
    ("lsat.rc.words", "words_in_context", "As used in the second paragraph, the word \"conflates\" most nearly means",
     "confuses", ["conflates the effect of age with the effect of exposure"],
     "A curve that conflates age with exposure fails to separate the two, so it confuses one with the other.",
     [W("compares", "wrong_scope", "conflates the effect of age with the effect of exposure",
        "Comparing two effects would distinguish them, which is the opposite of what the curve fails to do."),
      W("multiplies", "unsupported", None, "The sentence does not describe the effects as being multiplied."),
      W("reduces", "unsupported", None, "Nothing suggests the curve lessens either effect."),
      W("replaces", "unsupported", None, "The curve is not said to substitute one effect for the other.")], "medium"),
]

RC_PASSAGES = [("Shared fishing grounds", _P1, _P1_Q), ("Tardigrade survival", _P2, _P2_Q),
               ("Restorative conferences (comparative reading)", _P3, _P3_Q), ("A novelist's borrowed form", _P4, _P4_Q),
               ("Marrowgate and precedent", _P5, _P5_Q), ("Dating with lichens", _P6, _P6_Q)]

RC_SKILLS = {
    "lsat.rc.main_point": "RC: Main point",
    "lsat.rc.detail": "RC: Specific detail",
    "lsat.rc.inference": "RC: Inference",
    "lsat.rc.structure": "RC: Purpose and organization",
    "lsat.rc.attitude": "RC: Author's attitude",
    "lsat.rc.application": "RC: Application and analogy",
    "lsat.rc.reasoning": "RC: Strengthen and evidence",
    "lsat.rc.words": "RC: Meaning in context",
    "lsat.rc.comparative": "RC: Comparative reading",
    "lsat.rc.agreement": "RC: Points of agreement",
}


def lsat_rc() -> list[dict[str, Any]]:
    """Twelve passages: the six of v0.15 (ids lsat-rc-15-NN) and six of v0.16 (lsat-rc-16-NN, lsat_v16_rc.py)."""
    from prepzy_check.lsat_v16_rc import RC_PASSAGES_V16
    out = []
    numbered = [(f"lsat-rc-15-{p:02d}", x) for p, x in enumerate(RC_PASSAGES, 1)]
    numbered += [(f"lsat-rc-16-{p:02d}", x) for p, x in enumerate(RC_PASSAGES_V16, 1)]
    for sid, (title, passage, qs) in numbered:
        for k, (skill, focus, question, key, spans, why, wrongs, diff) in enumerate(qs, 1):
            item = reading_item(f"{sid}-{k}", "LSAT", RC, skill, "lsat_reading_comprehension", focus,
                                title, passage, question, key, spans, why, wrongs, difficulty=diff,
                                template="lsat.rc.original.v15")
            item.update(set_id=sid, set_pos=k)
            out.append(item)
    return out


# --------------------------------------------------------------------------- prose Logical Reasoning
_ASM = "The argument depends on assuming which one of the following?"
_STR = "Which one of the following, if true, most strengthens the argument?"
_WEAK = "Which one of the following, if true, most seriously weakens the argument?"
_FLAW = "The reasoning in the argument is flawed because the argument"
_MAIN = "Which one of the following most accurately expresses the conclusion drawn in the argument?"
_ASM_2 = "Which one of the following is an assumption on which the argument relies?"
_ASM_3 = "The argument requires which one of the following assumptions?"
_ASM_4 = "Which one of the following is a required assumption of the argument?"
_ASM_5 = "The reasoning above relies on which one of the following assumptions?"
_STR_2 = "Which one of the following, if true, provides the most support for the conclusion above?"
_STR_3 = "Which one of the following, if true, gives the strongest additional reason to accept the argument?"
_STR_4 = "The argument's conclusion would be most helped by the discovery of which one of the following?"
_STR_5 = "Which one of the following, if true, most helps to justify the reasoning above?"
_WEAK_2 = "Which one of the following, if true, most undermines the reasoning above?"
_WEAK_3 = "Which one of the following, if true, casts the most doubt on the conclusion drawn?"
_WEAK_4 = "The argument would be most called into question by the discovery of which one of the following?"
_WEAK_5 = "Which one of the following, if true, most damages the case for the conclusion?"
_FLAW_2 = "The argument is open to criticism in that it"
_FLAW_3 = "A questionable step in the reasoning above is that the argument"
_FLAW_4 = "The method of reasoning used above is flawed in that the argument"
_FLAW_5 = "The argument is most vulnerable to criticism on the grounds that it"
_MAIN_2 = "The main conclusion of the argument is best stated by which one of the following?"
_MAIN_3 = "Which one of the following statements best captures the overall conclusion of the argument?"
_MAIN_4 = "The argument as a whole is designed to establish which one of the following?"
_MAIN_5 = "Which one of the following is the claim that the argument is primarily intended to support?"

# (skill, focus, title, stimulus, question, key, spans, rationale, wrongs, difficulty)
_LR: list[tuple] = [
    ("lsat.lr.assumption", "cr_assumption", "Reading app",
     "Students at Calloway School who used a new vocabulary app for a semester scored higher on the year-end "
     "vocabulary test than students who did not use it. The principal concludes that the app improved students' "
     "vocabulary and plans to buy it for every class.",
     _ASM, "The students who chose the app did not already have stronger vocabularies than those who did not.",
     ["students who did not use it", "the app improved students' vocabulary"],
     "If app users already had stronger vocabularies, the higher scores would not show that the app improved them.",
     [W("Every student at the school would enjoy using the app.", "unsupported", None,
        "Enjoyment of the app is not needed for the claim that it improved vocabulary."),
      W("The year-end test measured mathematics as well as vocabulary.", "contradicted", "the year-end vocabulary test",
        "The passage calls it a vocabulary test, so this option conflicts with the stimulus."),
      W("Vocabulary apps improve every skill that students are taught.", "too_broad", None,
        "The argument concerns vocabulary only and needs no claim about every skill."),
      W("Some teachers prefer printed word lists to apps.", "wrong_scope", "plans to buy it for every class",
        "Teachers' preferences bear on adoption, not on whether the app caused the higher scores.")], "medium"),
    ("lsat.lr.assumption", "cr_assumption", "Bridge tolls",
     "The city's bridge has become congested at rush hour. The transport council proposes doubling the toll during "
     "rush hour, reasoning that many drivers will shift their trips to other times, which will relieve the congestion.",
     _ASM_2, "A substantial number of rush-hour drivers are able to travel across the bridge at other times of day.",
     ["many drivers will shift their trips to other times", "which will relieve the congestion"],
     "The plan works only if enough drivers can actually change when they cross; otherwise they will pay and stay.",
     [W("The toll revenue will be spent on repairing the bridge.", "unsupported", None,
        "How the revenue is spent does not affect whether drivers will change their travel times."),
      W("No driver will ever cross the bridge during rush hour again.", "too_broad", None,
        "The council needs only enough drivers to shift, not every driver."),
      W("Rush-hour congestion on the bridge has been decreasing for years.", "contradicted",
        "The city's bridge has become congested at rush hour",
        "The passage says congestion has become a problem, which this option contradicts."),
      W("Other cities have doubled their tolls without public complaint.", "wrong_scope", "The transport council proposes doubling the toll",
        "Public reaction in other cities does not show whether drivers here will shift their trips.")], "medium"),
    ("lsat.lr.strengthen", "cr_strengthen", "Night shifts and sleep",
     "In a study of hospital workers, nurses who worked night shifts reported poorer sleep than nurses who worked only "
     "day shifts. A researcher concludes that working night shifts disrupts sleep.",
     _STR, "When nurses moved from day shifts to night shifts, their own reports of sleep quality became worse.",
     ["nurses who worked night shifts reported poorer sleep", "working night shifts disrupts sleep"],
     "A change within the same nurses after switching shifts rules out pre-existing differences between the groups.",
     [W("Nurses who already slept poorly were more likely to request night shifts.", "contradicted",
        "working night shifts disrupts sleep", "This suggests poor sleep came first, which weakens rather than strengthens the conclusion."),
      W("Many hospital workers other than nurses also work at night.", "unsupported", None,
        "The presence of other night workers says nothing about whether night shifts disrupt sleep."),
      W("Night shifts disrupt every aspect of a worker's health.", "too_broad", None,
        "A sweeping claim about all of health goes far beyond the evidence and does not support the specific link."),
      W("Day-shift nurses at the hospital earn less than night-shift nurses.", "wrong_scope", "nurses who worked only day shifts",
        "Pay differences do not bear on whether the shifts cause poor sleep.")], "medium"),
    ("lsat.lr.strengthen", "cr_strengthen", "Hedgerows and birds",
     "Farms in the Tarn Valley that have kept their hedgerows have more nesting songbirds than farms that removed them. "
     "An ecologist argues that hedgerows provide nesting sites that songbirds need, and so restoring hedgerows will "
     "increase the valley's songbird population.",
     _STR_2, "On farms that replanted hedgerows, the number of nesting songbirds rose in the following years.",
     ["restoring hedgerows will increase the valley's songbird population", "hedgerows provide nesting sites that songbirds need"],
     "A rise in nesting songbirds after replanting is direct evidence that restoring hedgerows increases the population.",
     [W("Farms that removed hedgerows also sprayed more insecticide, which kills the insects songbirds eat.", "contradicted",
        "hedgerows provide nesting sites that songbirds need",
        "This offers another explanation for fewer birds, which weakens the ecologist's argument."),
      W("Songbirds are the most widely studied birds in the valley.", "unsupported", None,
        "How often songbirds are studied does not bear on whether hedgerows help them."),
      W("Hedgerows are the only habitat any bird species can use.", "too_broad", None,
        "The claim about all bird species is extreme and not needed to support the argument."),
      W("Hedgerows on Tarn Valley farms are mostly made of hawthorn.", "wrong_scope", "Farms in the Tarn Valley that have kept their hedgerows",
        "The plants in the hedgerows are a side detail and do not support the causal claim.")], "hard"),
    ("lsat.lr.weaken", "cr_weaken", "Library hours",
     "After Brenwood Library extended its evening opening hours, the number of books borrowed each month rose by a "
     "quarter. The library board concludes that the longer hours caused the increase in borrowing.",
     _WEAK, "In the same month the hours changed, the library also doubled the number of new books on its shelves.",
     ["the number of books borrowed each month rose by a quarter", "the longer hours caused the increase in borrowing"],
     "A simultaneous doubling of new books offers another explanation for the rise in borrowing.",
     [W("Most of the extra borrowing took place during the newly added evening hours.", "contradicted",
        "the longer hours caused the increase in borrowing",
        "Borrowing concentrated in the new hours supports, rather than weakens, the board's conclusion."),
      W("Libraries in other towns have also extended their opening hours.", "unsupported", None,
        "What other libraries did does not affect why borrowing rose at Brenwood."),
      W("Longer hours always increase borrowing at every library.", "too_broad", None,
        "This sweeping generalization would support the board, not weaken it."),
      W("Some library staff were unhappy about working evenings.", "wrong_scope", "extended its evening opening hours",
        "Staff feelings concern the change's costs, not whether it caused the increase.")], "medium"),
    ("lsat.lr.weaken", "cr_weaken", "Electric buses",
     "The town of Merrow replaced its diesel buses with electric ones. Since then, the level of fine particles in "
     "the town's air has fallen. The mayor credits the electric buses for the cleaner air.",
     _WEAK_5, "Over the same period, a large factory on the edge of Merrow that emitted fine particles closed down.",
     ["the level of fine particles in the town's air has fallen", "The mayor credits the electric buses for the cleaner air", "The town of Merrow replaced its diesel buses with electric ones"],
     "The factory's closure is an alternative cause of the fall in fine particles.",
     [W("Electric buses emit no fine particles from their exhausts.", "contradicted", "The mayor credits the electric buses for the cleaner air",
        "This fact makes the mayor's explanation more plausible, so it does not weaken it."),
      W("Some residents prefer the quieter electric buses.", "unsupported", None,
        "Residents' preferences say nothing about the cause of cleaner air."),
      W("Electric buses are cheaper to run than diesel buses in every town.", "too_broad", None,
        "Running costs everywhere are irrelevant to what caused Merrow's air to improve."),
      W("Merrow plans to replace its taxis with electric cars next year.", "wrong_scope", "replaced its diesel buses with electric ones",
        "A future plan cannot explain an improvement that has already happened.")], "easy"),
    ("lsat.lr.flaw", "cr_flaw", "Online reviews",
     "Every restaurant in Halden that has more than a hundred online reviews has an average rating above four stars. "
     "So if a Halden restaurant gets more reviews, its rating will rise.",
     _FLAW, "takes for granted that a pattern among restaurants shows that more reviews cause higher ratings.",
     ["Every restaurant in Halden that has more than a hundred online reviews has an average rating above four stars",
      "So if a Halden restaurant gets more reviews, its rating will rise"],
     "The association could run the other way: highly rated restaurants attract more diners and so more reviews.",
     [W("relies on the reviews of people who have never eaten at the restaurants.", "unsupported", None,
        "Nothing in the argument concerns reviewers who never ate at the restaurants."),
      W("attacks the character of restaurant owners rather than their food.", "unsupported", None,
        "The argument says nothing about restaurant owners' character."),
      W("concludes that every restaurant worldwide has over a hundred reviews.", "too_broad", None,
        "The argument makes no claim about restaurants outside Halden or about how many reviews all of them have."),
      W("ignores that some Halden restaurants have more than a hundred reviews.", "contradicted",
        "Every restaurant in Halden that has more than a hundred online reviews",
        "The argument explicitly discusses restaurants with more than a hundred reviews.")], "medium"),
    ("lsat.lr.flaw", "cr_flaw", "Club survey",
     "A survey of members of the Ridgeway Cycling Club found that most respondents support building a new cycle lane "
     "on Ash Street. The club's president concludes that most residents of the town support the new lane.",
     _FLAW_5, "infers what most of the town's residents think from the views of a few cycling club members, who are unlikely to be typical.",
     ["A survey of members of the Ridgeway Cycling Club", "most residents of the town support the new lane"],
     "Members of a cycling club are more likely than other residents to favor a cycle lane, so they do not represent the town.",
     [W("assumes that the cycle lane will be built on a street other than Ash Street.", "contradicted",
        "building a new cycle lane on Ash Street", "The argument concerns a lane on Ash Street, so this misdescribes it."),
      W("relies on the testimony of an expert in an unrelated field.", "unsupported", None,
        "No expert testimony is cited; the argument rests on a survey."),
      W("presumes that every club member answered the survey.", "unsupported", None,
        "The argument speaks of respondents and does not assume every member answered."),
      W("concludes that cycle lanes reduce traffic in every town.", "too_broad", None,
        "The argument makes no claim about traffic or about other towns.")], "easy"),
    ("lsat.lr.main_point", "central_idea", "Museum fees",
     "The Westholm Museum should not introduce an entry fee. Although a fee would raise money in the short term, "
     "the museum's grants depend on high visitor numbers, and visitor numbers fell sharply at every comparable museum "
     "that started charging.",
     _MAIN, "Westholm Museum ought to keep its entry free of charge.",
     ["The Westholm Museum should not introduce an entry fee"],
     "Everything else in the passage is offered as a reason for the opening claim that the museum should not charge.",
     [W("Entry fees raise money for museums in the short term.", "too_narrow", "a fee would raise money in the short term",
        "This is a concession the argument makes on the way to its conclusion, not the conclusion itself."),
      W("Museum funding is tied to how many people visit.", "too_narrow", "the museum's grants depend on high visitor numbers",
        "This is a premise supporting the conclusion rather than the conclusion."),
      W("Every museum in the country should be free to enter.", "too_broad", None,
        "The argument is about one museum and does not generalize to every museum."),
      W("Visitor numbers at Westholm have already fallen sharply.", "contradicted",
        "visitor numbers fell sharply at every comparable museum that started charging",
        "The fall described happened at comparable museums that charged, not at Westholm.")], "medium"),
    ("lsat.lr.main_point", "central_idea", "Four-day week",
     "Some managers argue that a four-day working week will reduce output. But firms that trialled it reported that "
     "staff took fewer sick days and wasted less time in meetings. So a four-day week need not reduce output.",
     _MAIN_5, "A shift to a week of four working days need not cut a firm's output.",
     ["So a four-day week need not reduce output"],
     "The final sentence states the conclusion, which the trial reports are given to support.",
     [W("Firms that trialled a four-day week reported fewer sick days.", "too_narrow",
        "staff took fewer sick days", "This is evidence offered for the conclusion, not the conclusion."),
      W("Some managers believe a four-day week will reduce output.", "contradicted",
        "Some managers argue that a four-day working week will reduce output",
        "This is the view the argument opposes, so it cannot be the argument's conclusion."),
      W("Every firm should adopt a four-day week immediately.", "too_broad", None,
        "The argument claims only that output need not fall, not that every firm should switch."),
      W("Meetings are the main cause of lost working time.", "unsupported", None,
        "The argument mentions less time wasted in meetings but never ranks causes of lost time.")], "easy"),
    # ---- second set: 15 further items
    ("lsat.lr.assumption", "cr_assumption", "Parking permits",
     "The council of Dunmere plans to charge residents for street parking permits. It argues that the charge will "
     "reduce the number of cars parked on residential streets, since households will give up their second cars "
     "rather than pay for a second permit. The council therefore expects congestion on these streets to ease within "
     "a year of the charge being introduced, and it intends to use that result to justify extending the scheme to "
     "other districts.",
     _ASM_3, "Many households with two cars would sooner dispose of one than pay the permit charge for it.",
     ["households will give up their second cars rather than pay for a second permit",
      "The council of Dunmere plans to charge residents for street parking permits"],
     "The plan reduces parked cars only if enough two-car households would part with a car rather than pay.",
     [W("The revenue from the permits will be spent on improving public transport.", "unsupported", None,
        "The use of permit revenue has no bearing on whether households will give up a second car."),
      W("No household in Dunmere owns more than one car.", "contradicted", "households will give up their second cars",
        "The argument speaks of second cars, so it presupposes that some households own more than one."),
      W("Every household in Dunmere will give up all of its cars.", "too_broad", None,
        "The argument needs only many second cars to go, not every car in every household."),
      W("Congestion on residential streets is worse in Dunmere than in neighboring towns.", "wrong_scope",
        "congestion on these streets to ease",
        "A comparison with other towns does not show that the charge will make households give up cars.")], "medium"),
    ("lsat.lr.assumption", "cr_assumption", "School canteens",
     "Last year the schools in Oldcastle replaced fried food in their canteens with baked alternatives. Since then, "
     "absences due to illness among pupils have fallen noticeably. The health department therefore concludes that "
     "the healthier canteen food has made pupils less susceptible to illness, and it recommends that every school "
     "in the region adopt the same menus.",
     _ASM_4, "No other development, such as a milder flu season, was responsible for the fall in pupils' absences from illness.",
     ["absences due to illness among pupils have fallen noticeably", "the healthier canteen food has made pupils less susceptible to illness"],
     "The department credits the menu change, which requires that nothing else explains the drop in illness absences.",
     [W("Fried food is unhealthy for adults as well as for children.", "unsupported", None,
        "Adults' health is not part of the department's reasoning about pupils."),
      W("Pupils who eat canteen meals are absent less often than pupils who bring packed lunches.", "unsupported", None,
        "The argument compares periods, not canteen eaters with packed-lunch pupils."),
      W("Pupils' absences from school have not fallen since the canteens changed their menus.", "contradicted",
        "absences due to illness among pupils have fallen noticeably",
        "The stimulus reports that illness absences have fallen, so this denies a premise."),
      W("All illness among children in the region has decreased.", "too_broad", None,
        "The argument is about pupils' absences and does not need a claim about all illness.")], "medium"),
    ("lsat.lr.assumption", "cr_assumption", "Data course",
     "Westbank Academy advertises that every graduate of its data-skills course found work within six months of "
     "finishing. From this it claims that anyone who enrolls in the course can expect to find work soon after "
     "finishing. The academy's brochure adds that the course is taught by experienced professionals and that its "
     "classes are small, with no more than twenty students each.",
     _ASM_5, "Graduates of the course are not unusually well placed to find work compared with all who enroll in it.",
     ["every graduate of its data-skills course found work within six months of finishing",
      "anyone who enrolls in the course can expect to find work soon after finishing"],
     "The inference from graduates to all enrollees fails if graduates were already better placed to find work.",
     [W("The skills taught in the course are valued by employers in every industry.", "too_broad", None,
        "The claim needs only the course's own graduates to find work, not demand across all industries."),
      W("Several graduates of the course took more than six months to find work.", "contradicted",
        "every graduate of its data-skills course found work within six months of finishing",
        "This denies the advertised premise instead of supporting the inference drawn from it."),
      W("Westbank Academy charges less for its courses than other providers do.", "wrong_scope", "Westbank Academy advertises",
        "Pricing relative to rivals does not link graduates' success to that of all who enroll."),
      W("Some graduates took jobs unrelated to data skills.", "unsupported", None,
        "The argument is about finding work, so the type of job is not needed.")], "hard"),
    ("lsat.lr.strengthen", "cr_strengthen", "Puffin chicks",
     "Biologists studying Kelmar Island found that the number of puffin chicks fledged each year fell sharply after "
     "rats were accidentally introduced there. Over the same period, no other major change in the island's habitat "
     "or climate was recorded. The biologists conclude that the rats are preying on puffin eggs and chicks and that "
     "removing the rats would allow the puffin population to recover.",
     _STR_3, "Cameras placed at puffin burrows recorded rats carrying off eggs and chicks.",
     ["the rats are preying on puffin eggs and chicks"],
     "Direct footage of rats taking eggs and chicks confirms the predation that the conclusion alleges.",
     [W("Puffin chicks fledged just as poorly on nearby islands that have no rats.", "contradicted",
        "fell sharply after rats were accidentally introduced there",
        "Poor fledging without rats points to another cause, so it weakens the biologists' explanation."),
      W("Puffins are among the seabirds most often photographed by tourists.", "unsupported", None,
        "Tourist interest in puffins says nothing about what is reducing their chicks."),
      W("Introduced rats are the main cause of seabird decline worldwide.", "too_broad", None,
        "A worldwide pattern does not show what is happening to puffins on this island."),
      W("Puffin populations on other islands recovered after volunteers built nest boxes.", "wrong_scope",
        "removing the rats would allow the puffin population to recover",
        "Recovery on other islands by another method is not evidence about rats on this island.")], "medium"),
    ("lsat.lr.strengthen", "cr_strengthen", "Late start times",
     "A school district moved the start of the school day at its high schools from 7:30 to 8:30 a.m. In the following "
     "year, the average grades of high school students rose. The superintendent argues that the later start improved "
     "grades because students were getting more sleep, and she proposes extending the later start to the district's "
     "middle schools as well.",
     _STR_4, "Students whose sleep increased the most after the change showed the largest gains in grades.",
     ["the later start improved grades because students were getting more sleep", "the average grades of high school students rose"],
     "A match between larger sleep gains and larger grade gains supports sleep as the link between start time and grades.",
     [W("Grades rose just as much at high schools in other districts that kept their earlier start times.", "contradicted",
        "the later start improved grades",
        "Equal gains where nothing changed suggest the later start was not the cause."),
      W("Parents in the district strongly favor later school start times.", "wrong_scope",
        "extending the later start to the district's middle schools",
        "Parental opinion bears on the proposal's popularity, not on whether sleep raised grades."),
      W("Most students at the district's high schools travel to school by bus.", "unsupported", None,
        "How students travel is unconnected to the claimed effect of sleep on grades."),
      W("Teenagers in the district sleep less than teenagers nationwide.", "unsupported", None,
        "A comparison with national sleep levels does not show that the later start raised grades.")], "medium"),
    ("lsat.lr.strengthen", "cr_strengthen", "Orchestra commissions",
     "The Stockton Orchestra began commissioning pieces by living composers three seasons ago. Ticket sales for its "
     "concerts have risen every season since then, although its hall seats no more people than before. The "
     "orchestra's manager argues that audiences are drawn to new "
     "music, and she plans to double the number of commissions next year.",
     _STR_5, "In each season, concerts that included a new commission sold more tickets than concerts that did not.",
     ["Ticket sales for its concerts have risen every season since then", "audiences are drawn to new music"],
     "Higher sales for programs containing new works within the same season ties the rise to the music itself.",
     [W("The orchestra lowered its ticket prices at the same time that it began commissioning new pieces.", "contradicted",
        "Ticket sales for its concerts have risen every season since then",
        "Cheaper tickets offer another explanation for rising sales, which weakens the manager's claim."),
      W("Orchestras in other cities seldom commission pieces from living composers.", "wrong_scope",
        "began commissioning pieces by living composers three seasons ago",
        "The practice of other orchestras says nothing about why this orchestra's sales rose."),
      W("Music critics generally praise new compositions.", "unsupported", None,
        "Critical opinion is not shown to affect audiences or ticket sales."),
      W("Living composers are paid less than they were a generation ago.", "unsupported", None,
        "Composers' fees have no bearing on what draws audiences to concerts.")], "hard"),
    ("lsat.lr.weaken", "cr_weaken", "Fenwick garden",
     "Residents of Fenwick Road started a community garden on a vacant lot at the end of their street. Over the "
     "following year, reported crime on the street dropped by a third. The residents' association says that the "
     "garden deterred crime by bringing more people outdoors, and it urges other neighborhoods to start gardens of "
     "their own.",
     _WEAK_2, "The police increased their patrols on Fenwick Road around the time the garden opened.",
     ["reported crime on the street dropped by a third", "Residents of Fenwick Road started a community garden"],
     "Extra police patrols at the same time give an alternative explanation for the fall in crime.",
     [W("Vacant lots elsewhere in the city have mostly been turned into parking areas.", "wrong_scope",
        "started a community garden on a vacant lot at the end of their street",
        "What happened to other lots does not bear on why crime fell on Fenwick Road."),
      W("Gardens give residents a sense of shared ownership of their neighborhoods.", "contradicted",
        "the garden deterred crime by bringing more people outdoors",
        "Shared ownership would reinforce the association's explanation instead of weakening it."),
      W("The garden's vegetables are given free to neighbors who attend working days.", "unsupported", None,
        "Free vegetables have no clear link to the fall in crime."),
      W("Crime on Fenwick Road remains higher than in the rest of the city.", "unsupported", None,
        "A continuing gap with the city says nothing about whether the garden caused the drop.")], "medium"),
    ("lsat.lr.weaken", "cr_weaken", "Green tea",
     "A long-term study found that people who drink green tea daily have lower rates of heart disease than people who "
     "rarely drink it. On this basis a health magazine concludes that drinking green tea protects against heart "
     "disease, and it advises readers to drink several cups a day. The article describes the finding as a "
     "breakthrough in preventive medicine.",
     _WEAK_3, "People in the study who drank green tea daily were also far more likely to exercise regularly and avoid smoking.",
     ["people who drink green tea daily have lower rates of heart disease", "drinking green tea protects against heart disease"],
     "Exercise and not smoking offer other reasons for lower heart disease among daily drinkers.",
     [W("Green tea contains substances known to relax blood vessels.", "contradicted",
        "drinking green tea protects against heart disease",
        "A known protective mechanism would make the magazine's claim more plausible, not less."),
      W("Green tea is the most widely consumed beverage in many countries.", "unsupported", None,
        "How widely tea is drunk does not bear on whether it protects the heart."),
      W("Heart disease is among the leading causes of death in the countries studied.", "wrong_scope",
        "lower rates of heart disease",
        "The importance of heart disease does not address what explains the lower rates among drinkers."),
      W("Some people who rarely drink green tea drink coffee instead.", "unsupported", None,
        "The beverages of the comparison group do not explain the difference in heart disease.")], "medium"),
    ("lsat.lr.weaken", "cr_weaken", "Bakery prices",
     "Last quarter the Harlow Bakery chain raised its prices by ten percent, and its profits rose compared with the "
     "previous quarter. The chain's owner concludes that customers do not mind higher prices and announces that she "
     "will raise prices by a further ten percent next quarter. The chain operates twelve shops across the "
     "region, all of which followed the same pricing.",
     _WEAK_4, "Profits rose only because ingredient costs fell, while many customers left.",
     ["its profits rose compared with the previous quarter", "customers do not mind higher prices"],
     "If customers left and profit came from cheaper ingredients, the rise does not show customers accept higher prices.",
     [W("Other bakeries in the area charge less than the chain does.", "unsupported", None,
        "Rival prices do not show whether the chain's own customers minded the increase."),
      W("A further twenty percent increase would raise profits more than ten percent would.", "wrong_scope",
        "she will raise prices by a further ten percent next quarter",
        "A hypothetical larger rise is not what the owner plans or what her inference concerns."),
      W("The chain's owner has run bakeries for many years.", "unsupported", None,
        "The owner's experience does not show that customers accepted the higher prices."),
      W("Customers at the chain have said they are happy to pay more.", "contradicted",
        "customers do not mind higher prices",
        "Customers saying they accept the prices supports the owner's conclusion.")], "hard"),
    ("lsat.lr.flaw", "cr_flaw", "Airline pilots",
     "Safety records at Calder Airlines are reviewed every year. Every pilot who has flown for Calder Airlines for ten "
     "years has a perfect safety record. Marta, a pilot, also has a perfect safety record. So Marta must have flown "
     "for Calder Airlines for ten years, and the airline should invite her to join its senior training panel.",
     _FLAW_2, "takes a feature shared by every pilot who has served ten years as proof that anyone with that feature has served ten years.",
     ["Every pilot who has flown for Calder Airlines for ten years has a perfect safety record",
      "So Marta must have flown for Calder Airlines for ten years"],
     "A trait common to all long-serving pilots can also belong to pilots who have not served as long.",
     [W("bases a conclusion about all Calder pilots on the record of Marta alone.", "contradicted",
        "So Marta must have flown for Calder Airlines for ten years",
        "The conclusion is about Marta herself, not about all of the airline's pilots."),
      W("relies on the testimony of a source with a financial interest in the airline.", "unsupported", None,
        "No source with a financial stake is cited in the argument."),
      W("confuses the number of years a pilot has flown with the number of flights completed.", "wrong_scope",
        "has flown for Calder Airlines for ten years",
        "The argument speaks only of years of service and never mentions flights completed."),
      W("assumes that a perfect safety record is possible for pilots at any airline.", "too_broad", None,
        "The argument concerns one airline's pilots and makes no claim about every airline.")], "medium"),
    ("lsat.lr.flaw", "cr_flaw", "Library budget",
     "Councilor Ruiz has proposed trimming the library budget by ten percent in order to fund road repairs. But Ruiz "
     "was fined twice for filing a tax return late, and a person with a record like that cannot be trusted on matters "
     "of public money. So the proposal to trim the library budget should be rejected.",
     _FLAW_3, "rejects a proposal because of the proposer's lapses, such as filing late, rather than on its merits.",
     ["Ruiz was fined twice for filing a tax return late", "So the proposal to trim the library budget should be rejected"],
     "The proposal is rejected because of its author's record, which says nothing about whether the cut is wise.",
     [W("assumes that the library budget can be trimmed without any loss of service.", "unsupported", None,
        "The argument never asserts that the cut would be harmless."),
      W("infers that road repairs are unnecessary from the councilor's fines.", "wrong_scope", "in order to fund road repairs",
        "The argument does not say anything about whether road repairs are needed."),
      W("presumes that every councilor has been fined for filing late.", "too_broad", None,
        "The argument concerns Ruiz alone and says nothing about other councilors."),
      W("relies on a survey of councilors that may be unrepresentative.", "unsupported", None,
        "No survey of councilors is mentioned in the argument.")], "easy"),
    ("lsat.lr.flaw", "cr_flaw", "Efficient machines",
     "Every machine on the assembly line at Westfield's factory has been rated highly energy-efficient. The plant "
     "manager therefore concludes that the assembly line as a whole uses little energy, and that the factory's energy "
     "bill will not be a concern when the line is expanded to run around the clock.",
     _FLAW_4, "assumes that what holds of each machine on the line must hold of the line as a whole, regardless of how many machines it contains.",
     ["Every machine on the assembly line at Westfield's factory has been rated highly energy-efficient",
      "the assembly line as a whole uses little energy"],
     "Efficient parts can still add up to heavy total use if there are many machines or they run constantly.",
     [W("assumes without justification that energy-efficient machines are costly to buy.", "unsupported", None,
        "The purchase cost of the machines is never mentioned in the argument."),
      W("draws a conclusion about every factory from the record of a single plant.", "too_broad", None,
        "The conclusion is about the Westfield line only, not about factories in general."),
      W("ignores that the machines on the line have been rated for efficiency at all.", "contradicted",
        "Every machine on the assembly line at Westfield's factory has been rated highly energy-efficient",
        "The rating is the argument's stated premise, so it is not ignored."),
      W("accepts the machines' ratings as accurate without checking how the ratings were produced.", "wrong_scope",
        "has been rated highly energy-efficient",
        "The doubt about the ratings' origin is not what makes the move to the whole line faulty.")], "hard"),
    ("lsat.lr.main_point", "central_idea", "New roads",
     "Many people think cities should stop building new roads because new roads simply attract more traffic. Yet when "
     "a congested road is widened, travel times on it fall for several years before congestion returns. Moreover, the "
     "rise in traffic after a widening reflects more people being able to make trips they value. So the claim that "
     "new roads are a waste cannot be sustained.",
     _MAIN_2, "The view that building new roads is a waste cannot be defended.",
     ["So the claim that new roads are a waste cannot be sustained"],
     "The last sentence draws the conclusion that the two preceding points are meant to support.",
     [W("Widening a congested road shortens travel times for several years.", "too_narrow",
        "travel times on it fall for several years before congestion returns",
        "This is a premise given in support of the conclusion rather than the conclusion."),
      W("Cities ought to stop building new roads.", "contradicted",
        "So the claim that new roads are a waste cannot be sustained",
        "This is the position the argument rejects, so it cannot be the argument's conclusion."),
      W("The added traffic that follows a widening comes from people who can now make trips they value.", "too_narrow",
        "the rise in traffic after a widening reflects more people being able to make trips they value",
        "This is a second premise supporting the conclusion, not the conclusion itself."),
      W("Every congested road in every city should be widened.", "too_broad", None,
        "The argument defends road building against one objection and recommends no sweeping policy.")], "medium"),
    ("lsat.lr.main_point", "central_idea", "Harwick Charter",
     "Historians once believed the Harwick Charter was forged because its seal was made of a wax that did not exist in "
     "the period. But chemical analysis now shows that the wax was produced locally, and that it was used on other "
     "documents known to be genuine. The only argument for forgery has thus failed, and the charter should be treated "
     "as authentic.",
     _MAIN_3, "There is no longer reason to regard the Harwick Charter as a forgery, so it should be accepted as genuine.",
     ["The only argument for forgery has thus failed, and the charter should be treated as authentic"],
     "The final sentence states what follows from the new analysis of the wax and is the point of the argument.",
     [W("The wax in the seal was produced locally.", "too_narrow", "the wax was produced locally",
        "This is evidence from the chemical analysis that supports the conclusion."),
      W("Historians once believed that the charter was a forgery.", "wrong_scope",
        "Historians once believed the Harwick Charter was forged",
        "This is the earlier view that the argument sets out to overturn, not its conclusion."),
      W("All medieval documents with unusual seals are authentic.", "too_broad", None,
        "The argument concerns a single charter and makes no claim about all documents."),
      W("Chemical analysis can date any wax seal exactly.", "unsupported", None,
        "The argument never claims that analysis can date seals precisely.")], "easy"),
    ("lsat.lr.main_point", "central_idea", "Remote claims",
     "Many employers doubt that people working from home can match the output of office staff. Yet an audit of "
     "Clarendon Insurance found that remote staff processed as many claims per week as office staff did, and made "
     "fewer errors. Clearly, at least in claims processing, working remotely does not lower productivity.",
     _MAIN_4, "Staff who work remotely are no less productive, at least where insurance claims are processed.",
     ["at least in claims processing, working remotely does not lower productivity"],
     "The closing sentence draws a conclusion from the audit results reported just before it.",
     [W("Remote staff at Clarendon Insurance made fewer errors than their office colleagues did.", "too_narrow",
        "processed as many claims per week as office staff did, and made fewer errors",
        "This is part of the audit evidence rather than the conclusion drawn from it."),
      W("Many employers are right that working from home reduces output.", "contradicted",
        "at least in claims processing, working remotely does not lower productivity",
        "The argument sets out to show the employers' doubt is unfounded in claims processing."),
      W("Remote work raises productivity in every industry.", "too_broad", None,
        "The argument is limited to claims processing and claims no gain in productivity."),
      W("Remote staff at Clarendon Insurance are paid less than office staff.", "unsupported", None,
        "Pay is never mentioned in the argument.")], "medium"),
]

LR_SKILLS = {
    "lsat.lr.assumption": "LR: Assumption", "lsat.lr.strengthen": "LR: Strengthen",
    "lsat.lr.weaken": "LR: Weaken", "lsat.lr.flaw": "LR: Flaw", "lsat.lr.main_point": "LR: Main conclusion",
    # v0.16 (lsat_v16_lr.py)
    "lsat.lr.sufficient_assumption": "LR: Sufficient assumption", "lsat.lr.principle": "LR: Principle",
    "lsat.lr.parallel_flaw": "LR: Parallel flawed reasoning", "lsat.lr.method": "LR: Method of reasoning",
    "lsat.lr.inference": "LR: Must be true", "lsat.lr.strongly_supported": "LR: Most strongly supported",
    "lsat.lr.paradox": "LR: Resolve the paradox", "lsat.lr.role": "LR: Role of a statement",
    # v0.17 (lsat_v17_lr.py)
    "lsat.lr.parallel": "LR: Parallel reasoning", "lsat.lr.evaluate": "LR: Evaluate",
}


def lsat_prose_lr() -> list[dict[str, Any]]:
    """The 25 prose items of v0.15 (lsat-lr-15-NN), the 66 of v0.16 (lsat-lr-16-NN) and the 20 of v0.17
    (lsat-lr-17-pNN parallel reasoning, lsat-lr-17-eNN evaluate)."""
    from prepzy_check.lsat_v16_lr import lsat_prose_lr_v16
    from prepzy_check.lsat_v17_lr import lsat_prose_lr_v17
    return _lsat_prose_lr_v15() + lsat_prose_lr_v16() + lsat_prose_lr_v17()


def _lsat_prose_lr_v15() -> list[dict[str, Any]]:
    out = []
    for i, (skill, focus, title, stim, question, key, spans, why, wrongs, diff) in enumerate(_LR, 1):
        out.append(reading_item(f"lsat-lr-15-{i:02d}", "LSAT", LR, skill, "lsat_logical_reasoning", focus,
                                f"Argument: {title}", stim, question, key, spans, why, wrongs, difficulty=diff,
                                template="lsat.lr.original.v15"))
    return out
