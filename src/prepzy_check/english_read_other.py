"""GMAT Reading Comprehension and ACT Reading items (entailment_v2). Original passages."""
from __future__ import annotations

from typing import Any

from prepzy_check.english_reading import reading_item, uniquify_questions

_TB, _TN, _CT, _UN, _WS = "too_broad", "too_narrow", "contradicted", "unsupported", "wrong_scope"
_GM = "Reading Comprehension"

_GMAT_PASSAGES = {
    "pricing": (
        "When a software firm shifted from selling perpetual licenses to selling annual subscriptions, its "
        "reported revenue fell in the first two years, and several analysts treated the decline as evidence that "
        "the change had failed. The firm's managers countered that the comparison was misleading. A perpetual "
        "license books its full price at the time of sale, whereas a subscription spreads the same payment across "
        "the years in which the customer actually uses the product. During a transition, therefore, revenue "
        "recognized in any single year falls even if customers are paying more in total. The managers pointed "
        "instead to the growing share of customers who renewed, which they argued measured whether the new "
        "model delivered value."),
    "survey": (
        "Public-opinion researchers have worried that falling response rates make surveys unreliable, since the "
        "people who agree to answer might differ systematically from those who refuse. Yet a comparison of "
        "surveys with different response rates found that estimates of many opinions barely moved as rates "
        "dropped from sixty percent to twenty. The result does not license complacency. Opinions that are "
        "correlated with willingness to participate, such as attitudes toward civic institutions, did shift. "
        "The researchers conclude that a low response rate is not by itself a measure of bias; what matters "
        "is whether the reasons for refusing are related to the question being asked."),
    "grid": (
        "Engineers designing electrical grids have traditionally built capacity to meet the highest demand "
        "expected on the hottest afternoons, even though that peak occurs only a few hours each year. This "
        "approach guarantees reliability but leaves costly equipment idle most of the time. Utilities that "
        "instead charge higher prices at peak hours have found that some customers shift their use to cooler "
        "times, lowering the peak. Critics reply that such shifting benefits mainly households with flexible "
        "schedules, while those who cannot adjust, such as people who must run medical equipment, pay more. "
        "Supporters accept the objection but note that a price rule can include exemptions for essential use."),
}

_GMAT_ROWS = [
    ("pricing", "gmat.verbal.rc.main_idea", "rc_main_idea", "central_idea", "The primary purpose of the passage is to",
     "explain why falling recognized revenue in a pricing transition need not mean the transition failed.",
     ["During a transition, therefore, revenue recognized in any single year falls even if customers are paying more in total."],
     "The passage uses the managers' reply to show that falling yearly revenue is expected in a transition, not proof of failure.",
     [("argue that subscription pricing is always more profitable than perpetual licensing.", _TB, None, "The passage defends one firm's transition and never claims subscriptions are always more profitable."),
      ("describe how analysts forecast the revenue of software firms.", _UN, None, "Analyst forecasting methods are not discussed; analysts only appear as critics of the change."),
      ("report that the firm's customers renewed at a higher rate than expected.", _TN, "the growing share of customers who renewed", "Renewal is the managers' alternative measure, not the passage's main purpose."),
      ("show that the firm's managers misled the analysts about its revenue.", _CT, "The firm's managers countered that the comparison was misleading.", "The passage says the analysts' comparison was misleading, not the managers' account.")]),
    ("pricing", "gmat.verbal.rc.inference", "rc_inference", "inference", "It can be inferred from the passage that, in the first year after the change, a customer who bought a subscription",
     "added only a fraction of the customer's total payment to the firm's recognized revenue that year.",
     ["a subscription spreads the same payment across the years in which the customer actually uses the product"],
     "Because a subscription's payment is spread across the years of use, only a share of it is recognized in the first year.",
     [("paid more in total over the life of the subscription than a customer who bought a perpetual license did.", _UN, "even if customers are paying more in total", "The passage says customers may pay more in total, not that every subscriber does."),
      ("was less likely to renew than a customer who bought a perpetual license.", _UN, None, "Renewal rates for subscriptions versus licenses are never compared."),
      ("was counted in full in the firm's first-year revenue.", _CT, "a subscription spreads the same payment", "A subscription's payment is spread across years, so it is not counted in full in the first year."),
      ("received a discount for committing to several years of use.", _WS, "a subscription spreads the same payment", "Discounts for multiyear commitments are not mentioned.")]),
    ("pricing", "gmat.verbal.rc.structure", "rc_logical_structure", "purpose_structure", "In the passage, the managers' reference to renewals serves primarily to",
     "propose an alternative indicator of whether the new pricing model succeeded.",
     ["The managers pointed instead to the growing share of customers who renewed, which they argued measured whether the new model delivered value."],
     "The managers cite renewals as a better measure of value delivered than yearly revenue.",
     [("concede that the analysts' concern about falling revenue was justified.", _CT, "countered that the comparison was misleading", "The managers countered the analysts rather than conceding."),
      ("explain why perpetual licenses book revenue when sold.", _WS, "A perpetual license books its full price at the time of sale", "That explanation appears earlier and concerns licenses, not renewals."),
      ("illustrate how revenue is recognized under a subscription.", _TN, "whereas a subscription spreads the same payment", "Revenue recognition is covered in other sentences; the renewal reference is about measuring value."),
      ("predict that renewal rates will continue to grow.", _UN, None, "The passage says the share is growing now but does not predict future renewal rates.")]),
    ("pricing", "gmat.verbal.rc.detail", "rc_detail", "detail", "According to the passage, why does a firm's recognized revenue fall in a year during a shift to subscriptions?",
     "Subscription payments are recognized gradually over the period of use, but a license sale is recognized at once.",
     ["A perpetual license books its full price at the time of sale, whereas a subscription spreads the same payment across the years in which the customer actually uses the product."],
     "The passage explains the fall by the timing of recognition: license revenue is booked at sale and subscription revenue is spread out.",
     [("Customers who switch to subscriptions stop using the product after the first year, so payments end.", _UN, "the growing share of customers who renewed", "Customers leaving after a year is not claimed; the passage reports a growing share who renewed."),
      ("Analysts reduce their estimates of the firm's sales.", _WS, "several analysts treated the decline as evidence", "The analysts' reaction follows the decline and is not what causes recognized revenue to fall."),
      ("Subscription prices are set lower than license prices.", _CT, "even if customers are paying more in total", "The passage says customers may be paying more in total, so lower prices are not the explanation."),
      ("Perpetual licenses are recognized more slowly than subscriptions are, over a longer period of time.", _CT, "A perpetual license books its full price at the time of sale", "A perpetual license is booked in full at the sale, which is faster, not slower, than a subscription.")]),
    ("survey", "gmat.verbal.rc.main_idea", "rc_main_idea", "central_idea", "Which of the following best states the main idea of the passage?",
     "Whether a low response rate harms a survey depends on whether refusal relates to the opinions measured.",
     ["a low response rate is not by itself a measure of bias; what matters is whether the reasons for refusing are related to the question being asked"],
     "The researchers' conclusion links bias to the relationship between refusal and the topic, not to the response rate alone.",
     [("Surveys with response rates below twenty percent are too unreliable to use for any purpose.", _CT, "estimates of many opinions barely moved", "The passage found many estimates barely moved as response rates fell, so low rates are not simply unusable."),
      ("People who refuse to answer surveys tend to distrust civic institutions and public bodies generally.", _UN, None, "The passage only says attitudes toward institutions were correlated with participation, not that refusers distrust them."),
      ("Opinions about civic institutions shifted as response rates fell.", _TN, "did shift", "The shift in institutional attitudes is one example; it omits the researchers' general conclusion."),
      ("Public-opinion research should switch to methods other than surveys.", _TB, None, "The passage does not suggest abandoning surveys.")]),
    ("survey", "gmat.verbal.rc.inference", "rc_inference", "inference", "The passage most strongly suggests which of the following about a survey on attitudes toward civic institutions?",
     "Its results are more likely to be distorted by low response than results on opinions unrelated to participation.",
     ["Opinions that are correlated with willingness to participate, such as attitudes toward civic institutions, did shift."],
     "Attitudes correlated with participation shifted when response rates fell, so such a survey is more exposed to distortion.",
     [("It would produce stable results at any response rate.", _CT, "did shift", "The passage says these attitudes did shift as response rates dropped."),
      ("It would be unaffected by the reasons people give for refusing to take part in it.", _CT, "what matters is whether the reasons for refusing are related", "The researchers say that the reasons for refusing matter."),
      ("It would be more accurate than a survey on any other topic, whatever its response rate.", _TB, None, "The passage claims no survey topic is more accurate than every other."),
      ("It was one of the surveys whose response rate fell below twenty percent in the comparison.", _UN, "from sixty percent to twenty", "The passage gives no information about the response rates of individual surveys on this topic.")]),
    ("survey", "gmat.verbal.rc.application", "rc_application", "application", "Which of the following situations most closely parallels the researchers' conclusion?",
     "A clinic finds that low response biases its booking question, as non-repliers struggled to book, but not its parking question.",
     ["a low response rate is not by itself a measure of bias", "what matters is whether the reasons for refusing are related to the question being asked"],
     "The clinic's low response rate biases only the results tied to why patients did not reply, which matches the researchers' point.",
     [("A school discards any test taken by fewer than half its students, whatever the test measures or why students missed it.", _CT, "a low response rate is not by itself a measure of bias", "Discarding on participation alone is what the researchers warn against."),
      ("A town polls every household on one weekday morning and treats the answers as final.", _UN, None, "Polling on a weekday morning does not involve the link between non-response and the question."),
      ("A company doubles its survey budget to raise its response rate, whatever its questions ask.", _WS, "a low response rate is not by itself a measure of bias", "Spending to raise response rates ignores the researchers' point that the rate alone is not the measure."),
      ("A library counts visitors at its main entrance each day and reports the daily average.", _WS, "Public-opinion researchers have worried that falling response rates make surveys unreliable", "Counting visitors is not a survey where non-response relates to the question asked.")]),
    ("grid", "gmat.verbal.rc.main_idea", "rc_main_idea", "central_idea", "The passage is primarily concerned with",
     "evaluating peak pricing as a way to cut peak demand and the fairness objection critics raise to it.",
     ["Utilities that instead charge higher prices at peak hours have found that some customers shift their use",
      "Critics reply that such shifting benefits mainly households with flexible schedules"],
     "The passage describes peak pricing, its effect on demand, and the fairness objection with a possible answer.",
     [("proving that grids built for peak demand are unreliable and should be replaced.", _CT, "This approach guarantees reliability", "The passage says building for peak demand guarantees reliability."),
      ("describing the equipment used in electrical grids and how it is maintained.", _TN, "leaves costly equipment idle most of the time", "Idle equipment is background; the passage is about a pricing response and its critics."),
      ("arguing that customers who run medical equipment should pay the highest electricity rates of all.", _CT, "such as people who must run medical equipment, pay more", "The passage raises medical users as an example of customers who could be unfairly burdened."),
      ("comparing electricity markets in different countries and their pricing rules.", _WS, "Engineers designing electrical grids", "No countries or markets are compared in the passage.")]),
    ("grid", "gmat.verbal.rc.structure", "rc_logical_structure", "purpose_structure", "The last sentence of the passage functions primarily to",
     "propose peak pricing with exemptions for essential use as an answer to the objection.",
     ["Supporters accept the objection but note that a price rule can include exemptions for essential use."],
     "The final sentence has supporters grant the objection and propose exemptions that address it.",
     [("reject the critics' objection as unfounded and without any merit at all.", _CT, "Supporters accept the objection", "Supporters accept the objection, so they do not reject it."),
      ("introduce a new problem with the traditional approach of building for peak demand.", _UN, None, "The final sentence concerns peak pricing and does not raise a new problem with building capacity."),
      ("summarize the evidence that customers move some demand to cooler hours of the day.", _TN, "some customers shift their use to cooler times", "That evidence appears earlier; the last sentence concerns exemptions."),
      ("predict that utilities will adopt exemptions widely within the next few years.", _TB, None, "The passage says an exemption can be included, not that utilities will adopt them widely.")]),
    ("grid", "gmat.verbal.rc.inference", "rc_inference", "inference", "Which of the following can be inferred about the traditional approach to grid design described in the passage?",
     "It sizes equipment for a demand level reached only a small fraction of the year.",
     ["even though that peak occurs only a few hours each year", "leaves costly equipment idle most of the time"],
     "A peak that lasts only a few hours means equipment sized to it sits mostly unused.",
     [("It tends to produce frequent power outages on the hottest afternoons.", _CT, "This approach guarantees reliability", "The approach is said to guarantee reliability, not to cause frequent outages."),
      ("It is cheaper to operate than a system that uses peak pricing to shift demand.", _UN, None, "The passage does not compare operating costs of the two systems."),
      ("It has been abandoned by most utilities in favor of peak pricing.", _TB, None, "The passage says the approach is traditional but does not say utilities have abandoned it."),
      ("It is designed around the average demand over a year, not the highest demand.", _CT, "highest demand expected on the hottest afternoons", "The approach is designed around the highest expected demand, not the average.")]),
]

_ACT_PASSAGES = {
    "cartographer": (
        "Marisol had inherited her grandfather's workshop along with its unfinished maps. For weeks she traced his "
        "pencil lines without daring to ink them, afraid that a steady hand would turn his tentative guesses into "
        "facts. When a surveyor's letter finally arrived correcting the position of the northern ridge, she felt "
        "relief, not disappointment. She set the old sheet aside, laid a clean one on the table, and began again "
        "with a pen, leaving a narrow margin where, she decided, the corrections of future surveyors could go."),
    "lichen": (
        "Lichens look like a single organism, but each is a partnership between a fungus and an alga. The fungus "
        "provides structure and absorbs water, while the alga uses sunlight to make sugars that feed them both. "
        "This arrangement lets lichens grow on bare rock where neither partner could live alone. It also makes "
        "them sensitive to air pollution, because the fungus takes up airborne chemicals directly through its "
        "surface. Scientists therefore count lichens on tree trunks to judge how clean the air is in a city, "
        "reading a thinning of species as a warning."),
    "tides": (
        "The harbor town of Ostry has always arranged its day around the tide. Fishing boats leave on the ebb "
        "and return on the flood, and the market opens when the first boats are sighted rather than at a set "
        "hour. Visitors find this maddening at first. Then, by the third day, many of them stop checking their "
        "watches and begin to ask the fishermen what the water is doing, as though a different kind of clock "
        "had quietly replaced the one they carried."),
}

_ACT_ROWS = [
    ("cartographer", "act.reading.key_ideas", "Reading: Key Ideas and Details", "key_ideas_details", "inference",
     "Which statement best describes how Marisol feels after the surveyor's letter arrives?",
     "She is relieved that her grandfather's uncertain work can be corrected openly.",
     ["When a surveyor's letter finally arrived correcting the position of the northern ridge, she felt relief, not disappointment."],
     "The passage states she felt relief, because the letter let the uncertain lines be corrected.",
     [("She is angry that a stranger has questioned her grandfather's maps.", _CT, "she felt relief, not disappointment", "She is not angry: the passage says she felt relief, not disappointment."),
      ("She is eager to publish the maps as quickly as possible.", _UN, None, "Publishing the maps is never mentioned."),
      ("She is worried that her own inking will be criticized.", _WS, "afraid that a steady hand would turn his tentative guesses into facts", "Her worry about inking was a fear of turning guesses into facts, and criticism of her work is never raised.")]),
    ("cartographer", "act.reading.craft_structure", "Reading: Craft and Structure", "craft_structure", "purpose_structure",
     "The detail that Marisol leaves a narrow margin on the new sheet mainly shows that she",
     "expects future surveyors to correct the map after she finishes it.",
     ["leaving a narrow margin where, she decided, the corrections of future surveyors could go"],
     "The margin is reserved for future corrections, which shows she expects revision.",
     [("wants to hide the work of her grandfather from the surveyors who visit.", _CT, "She set the old sheet aside", "She sets the old sheet aside but does not hide it, and her margin invites others' work."),
      ("lacks the supplies to finish the map before the surveyors return.", _UN, None, "No shortage of supplies is mentioned."),
      ("doubts that surveyors are reliable enough to correct her grandfather's map.", _CT, "relief, not disappointment", "She welcomes the surveyor's correction, so she does not doubt surveyors.")]),
    ("lichen", "act.reading.key_ideas", "Reading: Key Ideas and Details", "key_ideas_details", "central_idea",
     "Which choice best summarizes the passage?",
     "Lichens are two-organism partnerships that scientists count to judge a city's air quality.",
     ["Lichens look like a single organism, but each is a partnership between a fungus and an alga.", "Scientists therefore count lichens on tree trunks"],
     "The passage defines the partnership, its advantage, and its use in judging air quality.",
     [("Lichens grow only on bare rock, where no other organism can survive.", _TN, "grow on bare rock where neither partner could live alone", "Bare rock is one place lichens can grow; the passage also discusses tree trunks and air quality."),
      ("Air pollution has eliminated lichens from most cities, which scientists now study.", _UN, None, "The passage does not say lichens have disappeared from cities."),
      ("Fungi are better at making food than algae are, which is why lichens thrive on rock.", _CT, "the alga uses sunlight to make sugars", "The passage says the alga makes the sugars, not the fungus.")]),
    ("lichen", "act.reading.integration", "Reading: Integration of Knowledge and Ideas", "integration_of_knowledge", "inference",
     "The passage suggests that a city with clean air would most likely have tree trunks that show",
     "a wide variety of lichen species.",
     ["reading a thinning of species as a warning"],
     "Because fewer species signal poor air, clean air would be marked by many species.",
     [("lichens of a single species covering the bark.", _CT, "reading a thinning of species as a warning", "A thinning of species is read as a warning, so a single species would indicate poor air."),
      ("no lichens at all.", _CT, "sensitive to air pollution", "Lichens are sensitive to pollution, so clean air would not remove them entirely."),
      ("fungi growing without any algae.", _UN, None, "A lichen needs both partners, and the passage does not describe fungi growing alone on trunks.")]),
    ("tides", "act.reading.craft_structure", "Reading: Craft and Structure", "craft_structure", "purpose_structure",
     "The phrase \"a different kind of clock had quietly replaced the one they carried\" mainly suggests that visitors",
     "begin to organize their time around the water instead of their watches.",
     ["many of them stop checking their watches and begin to ask the fishermen what the water is doing"],
     "Visitors stop checking watches and ask about the water, so the tide becomes their clock.",
     [("lose their watches during the stay.", _CT, "stop checking their watches", "The passage says they stop checking their watches, not that the watches are lost."),
      ("are annoyed by the fishermen's schedule for the entire visit.", _CT, "Then, by the third day", "The passage says that by the third day many visitors have adapted, so annoyance does not last throughout."),
      ("prefer markets that open at a set hour.", _UN, None, "The passage does not say visitors prefer set market hours after adapting.")]),
]


def gmat_reading() -> list[dict[str, Any]]:
    out = []
    for i, (pk, skill, task, focus, q, key, spans, why, wr) in enumerate(_GMAT_ROWS, 1):
        out.append(reading_item(f"gmat-v-rc-{i:02d}", "GMAT", _GM, skill, task, focus,
                                f"GMAT passage: {pk}", _GMAT_PASSAGES[pk], q, key, spans, why, wr,
                                difficulty=("medium", "hard", "medium")[i % 3]))
    return uniquify_questions(out)


def act_reading() -> list[dict[str, Any]]:
    out = []
    for i, (pk, skill, area, task, focus, q, key, spans, why, wr) in enumerate(_ACT_ROWS, 1):
        out.append(reading_item(f"act-read-{i:02d}", "ACT", area, skill, task, focus,
                                f"ACT passage: {pk}", _ACT_PASSAGES[pk], q, key, spans, why, wr,
                                difficulty=("easy", "medium", "hard")[i % 3]))
    return uniquify_questions(out)
