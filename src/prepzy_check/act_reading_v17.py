"""ACT Reading paired passages, three original sets with nine questions each (original, v0.17).

The ACT Reading section carries one "Passage A / Passage B" set. These three sets (natural
science, humanities, social science) add 27 hand-written items. Each set is two short passages
by fictional authors on one topic, followed by nine questions: three on Passage A only, three on
Passage B only and three on both passages.

Every item is an ``entailment_v2`` item built by ``english_reading.reading_item`` exactly as in
``act_reading_v15``: the key cites exact passage spans with a rationale, each distractor has a flaw
label and its own note, and no option shares a five-word run with the passages. In addition each
item records ``evidence["paired"]["scope"]`` ("A", "B" or "both"); ``paired_check`` verifies that
the key's cited spans lie in the passage(s) the scope names, so a Passage A question cannot be
keyed from Passage B text, and a "both" question cites evidence from both passages. All people,
places, studies and figures are fictional and written for this bank.

Each set is a question set (``set_id`` / ``set_pos``) served whole.
"""
from __future__ import annotations

from typing import Any

from prepzy_check.english_reading import reading_item

KI = ("Reading: Key Ideas and Details", "act.reading.key_ideas")
CS = ("Reading: Craft and Structure", "act.reading.craft_structure")
IK = ("Reading: Integration of Knowledge and Ideas", "act.reading.integration")


def W(text: str, flaw: str, span: str | None, note: str) -> tuple:
    return (text, flaw, span, note)


def split_pair(passage: str) -> tuple[str, str]:
    """(Passage A text, Passage B text) of a paired stimulus."""
    head, sep, b = passage.partition("\n\nPassage B\n")
    if not sep or not head.startswith("Passage A\n"):
        raise ValueError("a paired stimulus is 'Passage A\\n...\\n\\nPassage B\\n...'")
    return head[len("Passage A\n"):], b


def paired_check(item: dict[str, Any]) -> None:
    """Raise ValueError unless the key's cited spans lie in the passage(s) the item's scope names."""
    a, b = split_pair(item["stimulus"]["passage"])
    scope = item["evidence"]["paired"]["scope"]
    spans = [s for k in item["evidence"]["keys"].values() for s in k["spans"]]
    in_a = [s in a for s in spans]
    in_b = [s in b for s in spans]
    if scope == "A" and not all(in_a):
        raise ValueError(f"{item['id']}: a Passage A item must cite only Passage A")
    if scope == "B" and not all(in_b):
        raise ValueError(f"{item['id']}: a Passage B item must cite only Passage B")
    if scope == "both" and not (any(in_a) and any(in_b)):
        raise ValueError(f"{item['id']}: a both-passage item must cite evidence from Passage A and Passage B")
    if scope not in {"A", "B", "both"}:
        raise ValueError(f"{item['id']}: unknown scope {scope!r}")
    q = item["question"]
    if scope == "A" and "Passage B" in q or scope == "B" and "Passage A" in q:
        raise ValueError(f"{item['id']}: the question names the wrong passage")


# --------------------------------------------------------------------------- set 1: lawn and meadow
_P1 = (
    "Passage A\n"
    "When Harlow Bend turned four acres of its riverside park from mown lawn into native meadow in 2019, "
    "many residents were unhappy. The meadow looked untidy to them, and a few wrote to the council to say "
    "so. Six summers later the letters have stopped, and I think the reason is plain: the meadow has "
    "become the most alive place in the park. Our volunteer counts show more than three times as many "
    "insect species there as on the lawn it replaced, and the swallows, bluebirds and bats that eat those "
    "insects have followed them. On a June evening the air above the grass is busy in a way that no "
    "visitor could have predicted from the old, quiet lawn. I do not claim that every meadow succeeds. "
    "Ours looked poor in its first season, because meadows settle slowly, and a council that judges one "
    "after a single summer will judge it wrongly.\n\n"
    "A lawn is a costly thing to keep. It must be mowed every week from spring to autumn, and in dry "
    "summers it must be watered as well, so the council pays for fuel, labor and water to maintain a "
    "surface that gives almost nothing back to the creatures living around it. The meadow needs mowing "
    "once a year, in late autumn, so the machines run on one day instead of thirty. Its deep-rooted grasses and flowers hold the river bank in place and "
    "soak up storm water that would otherwise run off the paving and into the river. In 2022, when a "
    "heavy storm flooded the lawn at the other end of the park, the meadow drained within an hour.\n\n"
    "Critics say that people need open grass for games and picnics, and they are right that people need "
    "it. But the park has thirty-one acres of lawn and only four of meadow, and nobody proposes taking "
    "the children's football pitch away. What I propose is modest: that the council stop treating mown "
    "grass as the default and ask, for every acre, what the acre is for. Where the honest answer is "
    "\"nothing in particular,\" a meadow is the better choice. I have found that people enjoy a park that "
    "also works for the swallows more than they expected to.\n\n"
    "Passage B\n"
    "I have supervised Harlow Bend's parks for eighteen years, and I admire the riverside meadow. I also "
    "know what it cost to establish. The seed mix, the site preparation and two seasons of hand-weeding "
    "came to more than the council spends on mowing the whole park in a year, and the detail that "
    "Dr. Ashby's essay leaves out is that the weeding has not ended. Without a crew pulling thistle and "
    "bindweed each spring, the meadow's flowers would be crowded out within a few years and the area "
    "would revert to coarse weeds. A meadow is cheaper to keep than a lawn only if nobody counts the "
    "labor of a garden. That labor also takes skill, since a worker must know a thistle from a young "
    "aster, and the work cannot be handed to whoever is free that week.\n\n"
    "Nor is the park's use as simple as her account suggests. On summer weekends the lawn near the "
    "bandstand holds several hundred people, and the surveys we run every year show that picnickers, not "
    "wildlife watchers, make up the large majority of visitors. Tall plants also hide things. Since the "
    "meadow was planted, my staff have collected far more litter from it than from the same area when it "
    "was lawn, and several older visitors have told us they feel uneasy on paths between plants taller "
    "than their shoulders. The council's budget for the next three years is already committed to "
    "repairing the bandstand and the footbridge, which leaves little for new plantings of any kind.\n\n"
    "None of this means the meadow was a mistake. The insect counts are impressive and the drainage "
    "benefit is real; I saw the flood in 2022 myself. My view is that the council should plant meadows "
    "where they are cheap to keep and not frightening to walk through, such as the steep bank behind the "
    "depot, and keep lawns where people gather. Dr. Ashby asks what each acre is for. I agree that it is "
    "the right question, but the answer has to include who will use the acre and who will pay to keep "
    "it. The choice is not between a living park and a dead one. "
    "It is between spending limited money well and spending it where it looks good in a photograph."
)

# --------------------------------------------------------------------------- set 2: scanned maps
_P2 = (
    "Passage A\n"
    "The Corvane City Archive holds 2,400 hand-drawn survey maps made between 1790 and 1900. For most of "
    "the archive's history, a scholar who wanted to read one had to ask for it, wait while a clerk "
    "brought it from the cold store, and unroll it on a table. Every one of those readings did harm. "
    "Paper made from rag fibers cracks along old folds, and the iron-based inks of early surveyors flake "
    "away when a sheet is bent. When we checked the collection in 2018, nearly a third of the maps "
    "showed damage that the catalog notes of 1960 had not recorded. Each request also cost the staff "
    "an hour of preparation, and each opening of the cold store disturbed the steady humidity that the "
    "sheets need.\n\n"
    "Since 2020 we have photographed 1,100 of the maps at a resolution high enough to show individual "
    "pencil strokes, and the result has changed how the collection is used. Requests to see an original "
    "fell from about three hundred a year to about forty, and most of the maps that were scanned have "
    "not been unrolled since. The scans do more than protect paper. A researcher can enlarge a corner of "
    "a sheet until a surveyor's pencilled note appears, a note the naked eye would miss, and can lay two "
    "maps of the same field over each other on one screen. Last spring a farmer on another continent "
    "traced the boundary of his great-grandfather's holding without leaving his kitchen. No reading room "
    "in the old days could have offered him that.\n\n"
    "I therefore propose that originals be brought out only for questions a scan cannot answer. That is "
    "a strict test, but it is the right one. An archive exists to keep its holdings for the people who "
    "come after us, and keeping is not the same as showing. A map unrolled for the hundredth time to "
    "satisfy a curiosity that an image could have satisfied is a map that has been spent rather than "
    "kept. Some colleagues fear that scans will make the originals seem unimportant. I think the "
    "reverse is true: a sheet that is rarely unrolled becomes rarer, and the visit to see it becomes "
    "an occasion.\n\n"
    "Passage B\n"
    "I have worked as a paper conservator at the Corvane archive for twenty years, and I share "
    "Ms. Vandermeer's wish to protect the maps. Handling does damage them, and the scanning program has "
    "been a real success. But a scan is a very good witness, not the only witness, and an archive that "
    "retires its originals gives up evidence it cannot get back.\n\n"
    "Consider the 1834 survey of the Alder Creek parcels. In the scan, the boundary of the disputed "
    "parcel appears as a clean black line, like every other line on the sheet. Only when a colleague "
    "examined the original under raking light and then under ultraviolet did we see that the boundary "
    "had been drawn over an erased line, in a carbon ink unlike the iron-based ink used everywhere else "
    "on the map. The sheet had been altered after it was signed. No resolution of image, however high, "
    "would have shown this, because a scanner records how a surface looks and not what it is made of. "
    "The weight of the paper, the watermark, the thread of a repair, and the creases that show how a map "
    "was folded and carried in a saddlebag all tell us who used it and how. Alterations of this kind are "
    "not rare in survey maps, which were often copied and corrected when land changed hands, and each "
    "correction left a trace in the paper itself.\n\n"
    "Digital files carry risks of their own. A format that every program reads today may be unreadable "
    "in fifty years, and the archive must pay to migrate each file to a new format again and again. Even "
    "a file that survives is only as faithful as the camera, the lighting and the color settings of the "
    "day it was made, and no one can go back later to repeat that day. A sheet of rag paper, kept cool and dry, asks for nothing of the kind.\n\n"
    "I do not want researchers turned away from the originals. I would keep them available, with a "
    "trained member of staff beside the reader, and I would make plain that the scan is a guide to the "
    "sheet and not a replacement for it. A scholar who has seen one map's real surface reads every scan "
    "afterward with sharper eyes."
)

# --------------------------------------------------------------------------- set 3: volunteer shore counts
_P3 = (
    "Passage A\n"
    "In 2016 the Shoreline Watch program asked ordinary people to count sea stars on the rocky coast of "
    "Calder Sound. It began with twelve volunteers and a borrowed folding table, and few professional "
    "biologists believed that amateurs could do the work well. Nine years later, 140 volunteers have "
    "surveyed eighteen stretches of shore, and the program holds more records of sea star numbers than "
    "any university group has gathered along this coast. Several of our counters are retired fishermen "
    "who have known these rocks for fifty years, and the records are open to anyone who asks.\n\n"
    "Scale is the reason for the program's value. A research team has funding to visit perhaps three "
    "sites a year, and it can only visit each at the lowest tides, a few days in each season. Our "
    "volunteers live beside the shore and walk it all year. In 2021 they noticed that the sea stars on "
    "four of our stretches were becoming thin and pale, and they reported it within the month. The "
    "professional survey that confirmed a die-off did not reach those sites until two years later. A "
    "crew paid by the day cannot wait for something to go wrong; a volunteer simply happens to be there.\n\n"
    "Accuracy is the usual worry, and we have tested it. A volunteer trains for one afternoon, learns "
    "to tell the five species of sea star apart by their arms and color, and counts inside a marked "
    "square. At the six sites where professionals counted the same squares in the same week, the "
    "volunteers' totals came within 8 percent of theirs. Each volunteer also logs the weather and the "
    "height of the tide, so that a doubtful number can be examined later.\n\n"
    "I do not say that volunteer data can answer every question. A volunteer cannot dissect a sea star "
    "or test the water; the volunteers are an instrument of a different kind. But a question like \"are the animals disappearing?\" needs many eyes in many "
    "places over many years, and no budget that a university can win will pay for that. The only way "
    "to get such records is to ask the public to help.\n\n"
    "Passage B\n"
    "Ms. Teller is right that Shoreline Watch has gathered a remarkable number of records, and right "
    "that it noticed the pale sea stars early. I do not doubt the volunteers' effort. My concern is "
    "with what the numbers can safely be used to say. I have analyzed counts from many surveys, "
    "professional and volunteer, and the lesson is the same in each: where you look decides what you "
    "find.\n\n"
    "A scientist who wants to know whether sea stars are disappearing along a coast needs the sites "
    "she counts to stand for the whole coast. The program's sites were not chosen that way. Volunteers "
    "count where they like to walk, and an examination of the eighteen stretches shows that sixteen "
    "lie within a ten-minute walk of a parking area. Shores that are easy to reach are also the shores "
    "that are trampled by visitors, so they may hold fewer sea stars than remote shores do. A count "
    "that is high or low in these places may say little about the coast as a whole. A larger number of "
    "such records does not cure this; it only makes the same bias look more certain. Size is not the "
    "same as representativeness.\n\n"
    "The comparison with professionals is also thinner than it sounds. Agreement within 8 percent at "
    "six sites, all chosen by the program, shows that volunteers can count a marked square. It does not "
    "show that the squares represent the sites, or the sites the coast. Nor does the program record how "
    "long each volunteer searched, so a square counted in ten minutes and one counted in an hour are "
    "treated as equals.\n\n"
    "None of this argues for discarding the records. They work well as an early warning, and I would "
    "act on a report of pale sea stars as quickly as Ms. Teller did. What I would change is how the "
    "sites are chosen. If the program assigned some of its squares by lottery, including remote ones, "
    "and trained a few volunteers willing to walk to them, its records could answer the question that "
    "Ms. Teller says only the public can answer, and answer it with confidence."
)

# Question tuples: (area_skill, scope, focus, difficulty, question, key, key_spans, rationale, wrongs)
_P1_Q = [
    (KI, "A", "detail", "easy", "According to Passage A, how did the meadow compare with the lawn it replaced?",
     "It held far more species of insects than the lawn did.",
     ["more than three times as many insect species there as on the lawn it replaced"],
     "Volunteer counts found more than three times the insect species in the meadow than on the old lawn.",
     [W("It needed more mowing because its plants grew taller.", "contradicted", "The meadow needs mowing once a year",
        "Passage A says the meadow is mowed only once a year, so it needs less mowing than the lawn, not more."),
      W("It drew larger crowds of people on summer weekends.", "unsupported", None,
        "Passage A reports no counts of people, crowds or weekends for the meadow or for the lawn."),
      W("It took up a larger share of the park than the lawn did.", "contradicted",
        "the park has thirty-one acres of lawn and only four of meadow",
        "The meadow covers four acres against thirty-one of lawn, so it is the smaller part of the park.")]),
    (KI, "A", "inference", "medium", "According to the author of Passage A, which kind of lawn should be replaced by meadow?",
     "An acre with no particular purpose that anyone could name.",
     ["Where the honest answer is \"nothing in particular,\" a meadow is the better choice.", "ask, for every acre, what the acre is for"],
     "The author tests each acre by asking what it is for, and replaces it where the answer is nothing in particular.",
     [W("Every acre of mown grass in the park, because lawns are wasteful.", "contradicted",
        "nobody proposes taking the children's football pitch away",
        "The author leaves the football pitch alone and wants the question asked acre by acre, so not all lawn goes."),
      W("Lawn along the river, since meadow roots can hold a bank in place.", "wrong_scope",
        "hold the river bank in place",
        "Bank stability is one benefit of the meadow, but the author's stated test is whether an acre has a purpose."),
      W("Lawn that neighbors have asked the council to replace.", "contradicted", "a few wrote to the council to say so",
        "The letters described were complaints against the meadow, and no neighbors asked the council for more of it.")]),
    (CS, "A", "purpose_structure", "medium", "In Passage A, the author mentions the 2022 storm mainly to",
     "show how well the meadow copes with heavy rain compared with the lawn.",
     ["when a heavy storm flooded the lawn at the other end of the park, the meadow drained within an hour"],
     "The storm is a contrast: the lawn flooded while the meadow drained within an hour.",
     [W("explain why residents stopped writing letters of complaint.", "wrong_scope",
        "Six summers later the letters have stopped",
        "The author links the end of the complaints to the meadow becoming lively, not to the storm."),
      W("argue that the football pitch ought to be moved to higher ground.", "unsupported", None,
        "The pitch is not connected to the storm, and no move is proposed anywhere in Passage A."),
      W("prove that severe storms have become more frequent in recent years.", "unsupported", None,
        "Passage A reports a single storm and says nothing about how often storms occur.")]),
    (KI, "B", "detail", "easy", "According to Passage B, the park's yearly surveys show that most visitors",
     "come to picnic rather than to watch wildlife.",
     ["picnickers, not wildlife watchers, make up the large majority of visitors"],
     "The surveys find picnickers, not wildlife watchers, form the large majority.",
     [W("would pick the meadow in preference to the grass by the bandstand.", "contradicted",
        "the lawn near the bandstand holds several hundred people",
        "Passage B reports hundreds of people on the lawn on weekends, not a preference for the meadow."),
      W("are wildlife watchers whose numbers are growing every year.", "unsupported", None,
        "Passage B gives no figures on growth in any group of visitors."),
      W("avoid the bandstand because the area feels unsafe.", "wrong_scope",
        "feel uneasy on paths between plants taller than their shoulders",
        "The unease Passage B describes concerns tall meadow plants, not the bandstand.")]),
    (CS, "B", "tone", "medium", "Which choice best describes the author's attitude toward the riverside meadow in Passage B?",
     "Appreciative of its benefits but wary of its cost and of how visitors use it.",
     ["I admire the riverside meadow", "I also know what it cost to establish", "The insect counts are impressive and the drainage benefit is real"],
     "The author admires the meadow and credits its benefits, while raising its cost and its use by visitors as concerns.",
     [W("Scornful, treating the planting as a wasteful error that never should have been made.", "contradicted", "None of this means the meadow was a mistake.",
        "The author says directly that the meadow was not a mistake, so scorn does not fit."),
      W("Uncritical, accepting every claim made for it without raising any doubt or cost.", "contradicted", "the weeding has not ended",
        "The author challenges the claim of low upkeep by pointing out that weeding goes on."),
      W("Resentful of the council for having paid for a planting that few people wanted.", "unsupported", None,
        "Nothing in Passage B shows resentment toward the council; the author advises it on spending.")]),
    (KI, "B", "inference", "hard", "Based on Passage B, why does the author suggest the steep bank behind the depot as a place for a meadow?",
     "A meadow there would be cheap to keep and would not trouble walkers.",
     ["plant meadows where they are cheap to keep and not frightening to walk through, such as the steep bank behind the depot"],
     "The bank is offered as an example of a site that is cheap to keep and not frightening to walk through.",
     [W("The bank is the place where the insect counts were highest of all.", "unsupported", None,
        "Passage B does not say where on the site the insect counts were taken or which place had the most."),
      W("Many picnickers already gather on the bank.", "contradicted", "keep lawns where people gather",
        "The author keeps lawn where people gather, so a crowded bank would remain lawn."),
      W("The council has already set money aside for planting there.", "contradicted",
        "already committed to repairing the bandstand and the footbridge",
        "The budget is described as committed to repairs, leaving little for new plantings.")]),
    (IK, "both", "cross_text", "medium", "Both passages support which of the following statements about the park's lawns?",
     "Open grass is worth keeping in the parts of the park where visitors gather.",
     ["people need open grass for games and picnics", "keep lawns where people gather"],
     "Passage A accepts that people need open grass and Passage B keeps lawn where people gather.",
     [W("A lawn costs less to keep than a meadow once the meadow is established.", "contradicted",
        "A meadow is cheaper to keep than a lawn only if nobody counts the labor of a garden.",
        "Passage A calls a lawn costly, and Passage B doubts that meadows are cheaper, so they do not agree on this."),
      W("Lawns should be watered through dry summers to keep the park attractive.", "wrong_scope",
        "in dry summers it must be watered as well",
        "Passage A lists watering as a cost of lawns, and Passage B never mentions watering at all."),
      W("Lawns should give way to meadow across the whole park.", "contradicted",
        "nobody proposes taking the children's football pitch away",
        "Neither author wants every lawn replaced, and Passage A leaves the football pitch in place.")]),
    (IK, "both", "cross_text", "hard", "Which claim in Passage A is most directly qualified by the discussion of weeding in Passage B?",
     "The meadow's yearly care amounts to a single mowing.",
     ["The meadow needs mowing once a year, in late autumn", "the weeding has not ended"],
     "Passage A gives one mowing a year as the meadow's care, and Passage B says weeding continues each spring.",
     [W("The meadow holds many more insect species than the lawn did.", "contradicted",
        "The insect counts are impressive",
        "Passage B calls the insect counts impressive, so it does not qualify that claim."),
      W("Storm water drains quickly from the meadow.", "contradicted", "the drainage benefit is real",
        "Passage B says the drainage benefit is real, so weeding is not offered as a challenge to it."),
      W("The park has far more lawn than meadow.", "unsupported", None,
        "Neither passage disputes that the park has more lawn than meadow, and weeding does not touch the acreage.")]),
    (IK, "both", "cross_text", "medium", "Which statement best describes the relationship between Passage B and Passage A?",
     "Passage B grants the benefits reported in Passage A yet urges more selective use of meadows.",
     ["The insect counts are impressive and the drainage benefit is real", "a meadow is the better choice"],
     "Passage B accepts the insect and drainage findings that Passage A reports but would plant meadows only where they are cheap and welcoming.",
     [W("Passage B disputes the insect counts in Passage A with figures of its own.", "contradicted",
        "The insect counts are impressive",
        "Passage B accepts the insect counts and offers no figures of its own to dispute them."),
      W("Passage B shows that lawns support more birds than the meadow does.", "unsupported", None,
        "Passage B says nothing about birds or about lawns as habitat."),
      W("Passage B repeats the case of Passage A with fresh examples of meadows.", "wrong_scope",
        "such as the steep bank behind the depot",
        "The one site Passage B names is offered to limit where meadows go, not to repeat the case in Passage A.")]),
]

_P2_Q = [
    (KI, "A", "detail", "easy", "According to Passage A, what happened to requests to see original maps after the scanning began?",
     "Requests for originals dropped to well below a fifth of their earlier yearly total.",
     ["Requests to see an original fell from about three hundred a year to about forty"],
     "Three hundred requests a year fell to about forty, which is well below a fifth.",
     [W("Requests climbed steadily as more scholars grew curious about the old maps.", "contradicted",
        "Requests to see an original fell from about three hundred a year to about forty",
        "The passage says requests fell sharply, so they did not climb."),
      W("Requests held steady because the scans were hard to read.", "contradicted",
        "a resolution high enough to show individual pencil strokes",
        "The scans are described as detailed enough to show single pencil strokes, not as hard to read."),
      W("Requests from readers living outside the city were refused.", "unsupported", None,
        "Passage A mentions no rule barring requests from outside the city.")]),
    (KI, "A", "inference", "medium", "The author of Passage A would most likely say that a scholar should be shown an original map when",
     "the scholar's question depends on something a scan cannot show.",
     ["originals be brought out only for questions a scan cannot answer"],
     "The author's rule allows an original only for a question that a scan cannot answer.",
     [W("the scholar simply wants to enjoy the look of an old sheet.", "contradicted",
        "A map unrolled for the hundredth time to satisfy a curiosity that an image could have satisfied",
        "The author calls unrolling a map to satisfy curiosity a waste, so mere enjoyment is not enough."),
      W("the map is one of the 1,100 that have already been photographed.", "wrong_scope",
        "photographed 1,100 of the maps",
        "Whether a map has been photographed is not the author's test; the test is whether a scan can answer the question."),
      W("the scholar lives in the same city as the archive.", "unsupported", None,
        "Passage A never ties access to where a scholar lives.")]),
    (CS, "A", "purpose_structure", "medium", "In Passage A, the author mentions the farmer on another continent mainly to",
     "demonstrate that a reader on another continent can study a map without traveling.",
     ["a farmer on another continent traced the boundary of his great-grandfather's holding without leaving his kitchen"],
     "The farmer traced his family's land from his kitchen on another continent, which shows how scans widen access.",
     [W("suggest that maps of farmland are worth more than the other maps in the collection.", "unsupported", None,
        "Passage A never compares the worth of different kinds of maps."),
      W("prove that almost one map in three is damaged.", "wrong_scope", "nearly a third of the maps",
        "The damage figure comes from the archive's 2018 check, not from the farmer's use of a scan."),
      W("criticize the staff for refusing to lend originals to readers who ask.", "unsupported", None,
        "The passage reports no refusal to lend and does not criticize the staff.")]),
    (KI, "B", "detail", "easy", "According to Passage B, what did the examination of the 1834 original reveal about the disputed boundary?",
     "It had been inked over an earlier line, rubbed out, in a different ink.",
     ["the boundary had been drawn over an erased line, in a carbon ink unlike the iron-based ink used everywhere else on the map"],
     "Under raking light and ultraviolet, the boundary proved to lie over an erased line and to be in a different ink.",
     [W("It was drawn in exactly the same ink as the rest of the map, and so was original.", "contradicted",
        "in a carbon ink unlike the iron-based ink used everywhere else on the map",
        "The conservator found a carbon ink unlike the iron-based ink elsewhere, so it was not drawn in the same ink as the rest of the map."),
      W("It had been repaired with a stitch of thread.", "wrong_scope", "the thread of a repair",
        "Thread of a repair is named as one kind of clue a sheet can hold, not as something found on this boundary."),
      W("It looked faint and hard to read even in the scan.", "contradicted",
        "appears as a clean black line",
        "In the scan the boundary shows as a clean black line, which is not faint.")]),
    (CS, "B", "purpose_structure", "medium", "In Passage B, the author discusses the Alder Creek survey primarily to",
     "illustrate that a scanner cannot record what an original reveals about how it is made.",
     ["No resolution of image, however high, would have shown this",
      "a scanner records how a surface looks and not what it is made of"],
     "The survey is an example of a fact visible only on the original sheet and invisible in the scan.",
     [W("show that the scanning program was poorly carried out by the archive staff.", "contradicted",
        "the scanning program has been a real success",
        "The author calls the scanning program a real success, so the example is not a criticism of it."),
      W("argue that disputed boundaries should no longer be mapped.", "unsupported", None,
        "Passage B says nothing about ending the mapping of boundaries."),
      W("explain how the conservator learned to use ultraviolet light.", "wrong_scope",
        "under raking light and then under ultraviolet",
        "The lighting methods are the means of the discovery, not the reason the author tells the story.")]),
    (KI, "B", "inference", "hard", "Based on Passage B, the author would most likely say that digital copies of the maps",
     "serve as a useful guide yet cannot take the place of the physical sheets.",
     ["the scan is a guide to the sheet and not a replacement for it"],
     "The author calls the scan a guide to the sheet and not a replacement for it.",
     [W("should be limited to the maps that are in the best condition.", "unsupported", None,
        "Passage B does not discuss limiting scans to well-preserved maps."),
      W("will outlast paper sheets stored in cool, dry rooms.", "contradicted",
        "A sheet of rag paper, kept cool and dry, asks for nothing of the kind.",
        "The author says paper kept cool and dry needs no migration, while digital files do."),
      W("are as informative as the originals once the resolution is high enough.", "contradicted",
        "No resolution of image, however high, would have shown this",
        "The author says no resolution can show what the original reveals, so the copies are not equal.")]),
    (IK, "both", "cross_text", "medium", "Which statement would both authors most likely accept?",
     "Repeated handling of the original maps can damage them.",
     ["Every one of those readings did harm", "Handling does damage them"],
     "Passage A says every reading harmed the maps and Passage B says handling damages them.",
     [W("Digital images should replace the original maps entirely.", "too_broad", None,
        "Neither author wants originals abolished: Passage B keeps them available and Passage A still allows them when a scan fails."),
      W("The scans have left the way scholars work with the collection unchanged.", "contradicted",
        "the scanning program has been a real success",
        "Passage A reports a large drop in requests since the scans and Passage B calls the program a success, so scholars' work did change."),
      W("Digital files are cheaper to keep than paper maps.", "contradicted",
        "the archive must pay to migrate each file",
        "Passage B says digital files carry a repeated cost of migration, so it does not agree.")]),
    (IK, "both", "cross_text", "hard", "On which of the following questions do the authors most clearly disagree?",
     "Whether access to the original maps should be limited to questions that a scan cannot answer.",
     ["originals be brought out only for questions a scan cannot answer", "I do not want researchers turned away from the originals"],
     "Passage A limits originals to questions a scan cannot answer, while Passage B would keep them open to researchers.",
     [W("Whether handling damages the maps.", "contradicted", "Handling does damage them",
        "Both authors agree that handling damages the maps, so it is not a point of disagreement."),
      W("Whether the maps should be kept for people in the future.", "contradicted",
        "keep its holdings for the people who come after us",
        "Both authors want to protect the maps, and Passage A speaks of keeping them for people who come after."),
      W("Whether farmers and other private owners of land should see the maps free of charge.", "unsupported", None,
        "Neither passage discusses who pays or whether any reader is charged a fee.")]),
    (IK, "both", "application", "medium", "How would the author of Passage A most likely respond to the Alder Creek example in Passage B?",
     "By accepting that it is a question a scan cannot answer, so the original was rightly brought out.",
     ["originals be brought out only for questions a scan cannot answer", "No resolution of image, however high, would have shown this"],
     "Passage B shows a scan cannot show the ink, so Passage A's own rule would let the original be used.",
     [W("By arguing that the whole scan should be redone at a much higher resolution.", "contradicted",
        "No resolution of image, however high, would have shown this",
        "Passage B says no resolution would reveal the ink, so a higher-resolution scan would not settle it."),
      W("By claiming that all maps from the 1830s are too fragile to unroll.", "too_broad", None,
        "The example concerns one map, and Passage A gives no view about the fragility of every map of that decade."),
      W("By urging that the scans be taken down from public view.", "unsupported", None,
        "Nothing in Passage A suggests removing scans; the author praises what they allow.")]),
]

_P3_Q = [
    (KI, "A", "detail", "easy", "According to Passage A, what did the volunteers notice in 2021?",
     "Sea stars along four sections of coast were unusually thin and light in color.",
     ["the sea stars on four of our stretches were becoming thin and pale"],
     "The volunteers saw sea stars on four stretches becoming thin and pale and reported it within a month.",
     [W("A professional team had already confirmed a die-off at those sites.", "contradicted",
        "did not reach those sites until two years later",
        "The professional survey reached those sites two years later, so it had not yet confirmed anything."),
      W("The number of volunteers in the program had begun to fall.", "unsupported", None,
        "Passage A reports growth to 140 volunteers and never mentions a decline in their numbers."),
      W("The five kinds of sea star had begun to resemble each other.", "wrong_scope",
        "learns to tell the five species of sea star apart by their arms and color",
        "The five species appear in the description of volunteer training, not in what was noticed in 2021.")]),
    (KI, "A", "inference", "medium", "The author of Passage A suggests that professional research teams",
     "can watch only a few sites, and only briefly, because of cost and the tides.",
     ["A research team has funding to visit perhaps three sites a year", "it can only visit each at the lowest tides"],
     "A team can fund about three sites a year and can reach each only at the lowest tides.",
     [W("cannot identify sea star species without a good deal of outside help.", "unsupported", None,
        "Passage A never questions the professionals' ability to identify sea star species."),
      W("reached the pale sea stars before the volunteers did.", "contradicted",
        "did not reach those sites until two years later",
        "The professional survey reached those sites two years after the volunteers' report."),
      W("refuse to use any volunteer counts in their own studies.", "unsupported", None,
        "Passage A says professionals counted the same squares as volunteers, but not that they reject volunteer data.")]),
    (CS, "A", "purpose_structure", "medium", "In Passage A, the author states that a volunteer \"cannot dissect a sea star or test the water\" in order to",
     "acknowledge a limit on what volunteer data can show.",
     ["I do not say that volunteer data can answer every question", "A volunteer cannot dissect a sea star or test the water"],
     "The sentence follows the author's admission that volunteer data cannot answer every question.",
     [W("suggest that the one afternoon of volunteer training is too short.", "contradicted",
        "the volunteers' totals came within 8 percent of theirs",
        "The author defends the training by citing how closely volunteers' totals matched the professionals'."),
      W("argue that professional biologists ought to stop dissecting sea stars.", "unsupported", None,
        "Passage A makes no recommendation about the methods that professionals use."),
      W("explain why the program began with so few volunteers.", "wrong_scope",
        "It began with twelve volunteers and a borrowed folding table",
        "The program's small start is described in the first paragraph, and the sentence in question is about the limits of the data.")]),
    (KI, "B", "detail", "easy", "According to Passage B, why might counts at shores that are easy to reach be misleading?",
     "Visitors may have thinned the sea stars there, so the numbers may not stand for remote shores.",
     ["Shores that are easy to reach are also the shores that are trampled by visitors, so they may hold fewer sea stars than remote shores do."],
     "Easy shores are trampled by visitors and may hold fewer sea stars than remote shores.",
     [W("Volunteers at those shores receive less training than volunteers elsewhere.", "unsupported", None,
        "Passage B says nothing about differences in the training that volunteers receive."),
      W("Professional teams will not work at shores near parking areas.", "unsupported", None,
        "Passage B does not discuss where professional teams choose to work."),
      W("Those shores hold so many sea stars that counting grows error-prone.", "contradicted",
        "they may hold fewer sea stars than remote shores do",
        "Passage B suggests these shores may hold fewer sea stars, not a crowd too large to count.")]),
    (CS, "B", "tone", "medium", "Which choice best describes how the author of Passage B regards the Shoreline Watch records?",
     "As valuable warnings whose wider conclusions are limited by how the sites were chosen.",
     ["They work well as an early warning", "What I would change is how the sites are chosen."],
     "The author values the records as an early warning but would change how the sites are chosen.",
     [W("As worthless and fit only to be thrown away.", "contradicted", "None of this argues for discarding the records.",
        "The author says outright that the records are not worthless and that the criticism is no argument for discarding them."),
      W("As fully reliable for every question that could be asked about the whole coast.", "contradicted",
        "A count that is high or low in these places may say little about the coast as a whole.",
        "The author warns that counts from easy-to-reach sites may say little about the whole coast."),
      W("As trustworthy because professionals checked every survey site.", "wrong_scope",
        "Agreement within 8 percent at six sites, all chosen by the program",
        "Only six sites were compared with professional counts, not every site, and the author finds that comparison thin.")]),
    (KI, "B", "inference", "hard", "Based on Passage B, the author would most likely say that recruiting many more volunteers under the present system would",
     "leave in place the bias created by where volunteers choose to count.",
     ["A larger number of such records does not cure this; it only makes the same bias look more certain.",
      "Volunteers count where they like to walk"],
     "The author says more records of the same kind only make the same bias look more certain.",
     [W("cure the problem by making the records more numerous.", "contradicted",
        "A larger number of such records does not cure this",
        "The author says that a larger number of records does not cure the problem."),
      W("push volunteer totals more than 8 percent away from professional totals.", "unsupported", None,
        "Passage B gives no basis for predicting how new volunteers' totals would compare with professionals'."),
      W("reveal whether sea stars are vanishing from remote shores.", "wrong_scope",
        "Volunteers count where they like to walk",
        "New volunteers would also count where they like to walk, so remote shores would stay poorly covered.")]),
    (IK, "both", "cross_text", "medium", "Both authors would most likely agree that",
     "the volunteers' early report of ailing sea stars was valuable.",
     ["they reported it within the month", "They work well as an early warning"],
     "Passage A says volunteers reported the pale sea stars within a month and Passage B calls the records an early warning.",
     [W("volunteer counts should take the place of professional surveys.", "contradicted",
        "A volunteer cannot dissect a sea star or test the water",
        "Passage A admits volunteers cannot do everything professionals do, and Passage B wants better site selection, not replacement."),
      W("the program's current sites are a fair sample of the whole coast.", "contradicted",
        "The program's sites were not chosen that way.",
        "Passage B states that the sites were not chosen to represent the whole coast."),
      W("volunteer training ought to be extended to several weeks.", "unsupported", None,
        "Neither passage proposes lengthening training, and Passage A defends a single afternoon.")]),
    (IK, "both", "cross_text", "hard", "Which claim in Passage A does Passage B's discussion of the six comparison sites most directly qualify?",
     "That volunteer counts were tested against professional counts and found accurate.",
     ["the volunteers' totals came within 8 percent of theirs",
      "shows that volunteers can count a marked square",
      "It does not show that the squares represent the sites, or the sites the coast."],
     "Passage A offers close agreement at six sites as proof of accuracy, and Passage B says it shows only that volunteers can count a square.",
     [W("That volunteers can learn to identify five kinds of sea star.", "wrong_scope",
        "learns to tell the five species of sea star apart by their arms and color",
        "Passage B's discussion of the six sites concerns whether sites represent the coast, not species identification."),
      W("That a research team can visit only a few sites in a year.", "unsupported", None,
        "Passage B says nothing about the schedules or funding of professional research teams."),
      W("That the volunteers were among the first to detect the pale animals.", "contradicted",
        "right that it noticed the pale sea stars early",
        "Passage B accepts that the volunteers noticed the pale sea stars early, so it does not qualify that claim.")]),
    (IK, "both", "application", "medium", "Which change would the author of Passage B most likely say would help the program answer the question that Passage A calls central?",
     "Placing some of the counting squares by lottery, remote ones included.",
     ["a question like \"are the animals disappearing?\" needs many eyes in many places over many years",
      "If the program assigned some of its squares by lottery, including remote ones"],
     "Passage A names the question of whether the animals are vanishing, and Passage B says lottery squares, remote ones included, would let the records answer it.",
     [W("Replacing the volunteers with professional teams at every site.", "contradicted",
        "None of this argues for discarding the records.",
        "Passage B wants to keep the records and improve site selection, not replace the volunteers."),
      W("Counting only at shores near parking areas, where volunteers are most numerous.", "wrong_scope",
        "Volunteers count where they like to walk",
        "Passage B names the habit of counting where volunteers like to walk as the source of the bias."),
      W("Holding back reports of pale sea stars until professionals confirm them.", "contradicted",
        "I would act on a report of pale sea stars as quickly as Ms. Teller did",
        "Passage B would act on such a report as quickly as Passage A's author did, without waiting.")]),
]

_SETS: list[tuple[str, str, list]] = [
    (_P1, "Lawn or Meadow", _P1_Q),
    (_P2, "Scanned Maps and Originals", _P2_Q),
    (_P3, "Volunteers on the Shore", _P3_Q),
]
_TEMPLATE = "act.reading.original.v17"


def act_reading_v17() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p, (passage, title, questions) in enumerate(_SETS, 1):
        for k, (area_skill, scope, focus, diff, question, key, spans, rationale, wrongs) in enumerate(questions, 1):
            area, skill = area_skill
            item = reading_item(f"act-read-17-{p:02d}-{k}", "ACT", area, skill, "act_reading", focus, title,
                                passage, question, key, spans, rationale, wrongs, difficulty=diff,
                                template=_TEMPLATE)
            item["evidence"]["paired"] = {"scope": scope}
            paired_check(item)
            item["set_id"] = f"act-read-17-{p:02d}"
            item["set_pos"] = k
            out.append(item)
    return out
