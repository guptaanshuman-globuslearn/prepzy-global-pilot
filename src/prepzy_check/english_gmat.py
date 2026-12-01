"""GMAT Verbal: Critical Reasoning (and, in a later commit, Reading Comprehension) items.

Arguments are original. Each wrong option names a misconception from the library and says why it
fails the question that was asked. Keys are derived in code from the key text."""
from __future__ import annotations

from typing import Any

from prepzy_check.english_items import choice_item

_DIFF = ("easy", "medium", "hard")
_IRR = "eng.cr.irrelevant_detail"
_REV = "eng.cr.reverses_direction"
_SCOPE = "eng.cr.scope_shift"
_OVER = "eng.cr.overstates"

# (task_type, skill, argument + question, key, wrongs, corrected step)
_CR = [
    ("cr_assumption", "gmat.verbal.cr.assumption",
     "A manufacturer claims that its new packaging reduces product damage, because customers reported fewer damaged items in the six months after the packaging was introduced than in the six months before. Which of the following is an assumption on which the manufacturer's claim depends?",
     "Customers were no less likely to report damaged items after the new packaging was introduced than before.",
     [("The new packaging costs less to produce than the old packaging.", _IRR, "Production cost has no link between fewer reports and less damage, so the claim does not depend on it."),
      ("Fewer items were shipped in the six months after the packaging was introduced.", _REV, "If fewer items were shipped, fewer damage reports would be expected anyway; this undermines the claim rather than supporting it."),
      ("Most of the damage customers reported was caused by rough handling during delivery.", _OVER, "The claim does not need damage to be mainly from handling; this is stronger than the argument requires."),
      ("Competing manufacturers also introduced new packaging that year.", _SCOPE, "What competing manufacturers did is about other companies, not about whether this manufacturer's reports reflect real damage.")],
     "Negate the key: if customers became less likely to report damage, the drop in reports would not show less damage, and the claim fails."),
    ("cr_strengthen", "gmat.verbal.cr.strengthen",
     "A city plans to add protected bicycle lanes to its busiest commuter corridors, predicting that the number of commuters who cycle to work will rise. Which of the following, if true, most strengthens the prediction?",
     "Many commuters on those corridors who now drive said they would cycle if a protected route linked home and work.",
     [("Cycling to work is permitted on all streets in the city, protected or not, at any hour.", _IRR, "That cycling is already permitted everywhere neither adds a reason to expect more cyclists nor shows lanes will matter."),
      ("Several commuters on those corridors already cycle for recreation on weekends and holidays.", _SCOPE, "Weekend recreation is a different activity from commuting, so it does not show commuters will switch."),
      ("The lanes will run along streets that few commuters currently use to reach their workplaces.", _REV, "Lanes few commuters would use weaken the prediction rather than strengthen it."),
      ("Cities that added protected lanes elsewhere saw an increase in bicycle sales within a year.", _SCOPE, "Bicycle sales are not the same as more people cycling to work, and the evidence concerns other cities.")],
     "The key gives commuters' own stated willingness to switch if the specific lanes were built."),
    ("cr_weaken", "gmat.verbal.cr.weaken",
     "A company concludes that its four-day workweek increased productivity, because total output per employee rose in the six months after the policy began. Which of the following, if true, most seriously weakens the conclusion?",
     "When the policy began, the company also installed automated equipment that handles much routine assembly.",
     [("Employees say they prefer the four-day schedule to the five-day one and would keep it.", _IRR, "Preference is not output, so it neither supports nor weakens a claim about productivity."),
      ("The company announced the schedule change two months before it took effect, in a memo to staff.", _IRR, "The company announced the change two months early, but that does not offer another explanation for the rise in output."),
      ("The company has offices in three cities, and the policy applies to all of them.", _SCOPE, "The number of offices is irrelevant to whether the policy caused the rise in output."),
      ("The company's output per employee is lower than the industry average, as it was before.", _SCOPE, "A comparison of levels with the industry says nothing about whether the change in output was caused by the policy.")],
     "The key offers a rival cause, automation, for the same rise in output."),
    ("cr_evaluate", "gmat.verbal.cr.evaluate",
     "A retailer believes that extending its opening hours will increase total profit. Which of the following would be most useful to know in evaluating this belief?",
     "Whether the extra sales during the new hours would exceed the extra cost of staffing and running the store.",
     [("Whether the store's profit last year was higher than its profit the year before.", _SCOPE, "Past profit trends do not tell us the effect of the new opening hours."),
      ("Whether the store's competitors keep similar opening hours.", _SCOPE, "Competitors' opening hours do not show whether the added hours would earn more than they cost this store."),
      ("Whether the employees who would work the longer hours prefer them to the current schedule.", _IRR, "Employee preference does not measure the added sales and costs that determine profit."),
      ("Whether customers who shop late in the evening are older than those who shop in the morning.", _IRR, "The age of late-evening shoppers does not show whether added hours bring in enough extra sales to cover their costs.")],
     "Profit depends on extra sales against extra costs, so that comparison is what settles the belief."),
    ("cr_flaw", "gmat.verbal.cr.flaw",
     "A survey of 30 members of a private cycling club found that most support a new city policy on cycling. The club's president concludes that most city residents support the policy. The reasoning is flawed because it",
     "treats the opinions of a small group of enthusiasts as representative of the whole city.",
     [("draws a conclusion about support for the policy from a survey that asked only about its cost.", _REV, "The argument says the survey measured support, not cost, so this describes a flaw the argument does not have."),
      ("assumes that popular support alone will make the policy effective.", _SCOPE, "The president draws a conclusion about support, not about effectiveness."),
      ("uses evidence from the past to predict a change that will happen in the future.", _SCOPE, "The argument contains no past-to-future prediction; it generalises from a sample to a population."),
      ("rejects the policy because of the personal motives of the people who proposed it.", _SCOPE, "No one in the argument attacks the proposers' motives.")],
     "The sample, 30 club members, is small and unrepresentative of city residents, which is the flaw."),
    ("cr_method", "gmat.verbal.cr.method",
     "An analyst argues that a proposed congestion fee will reduce peak-hour traffic. As evidence, the analyst compares vehicle counts in two otherwise similar districts, one that already charges such a fee and one that does not. Which of the following best describes the analyst's method of reasoning?",
     "Inferring a policy's likely effect from outcomes in similar places that differ in whether it applies.",
     [("Predicting a future outcome from a long-term trend observed in a single district.", _SCOPE, "The analyst compares two districts at one time; no single-district trend is used."),
      ("Rejecting a policy because its supporters stand to gain from it, whatever its effects.", _SCOPE, "The analyst never rejects the policy or discusses its supporters' motives."),
      ("Deriving a general principle from one extreme case observed in a single district.", _OVER, "The analyst uses two typical, similar districts, not one extreme case."),
      ("Showing that a proposal contradicts a goal its own proponents have stated in public.", _SCOPE, "No stated goal or contradiction appears in the argument.")],
     "The analyst compares two similar districts that differ only in the fee, then applies the result."),
    ("cr_paradox", "gmat.verbal.cr.paradox",
     "A bookstore increased its online advertising spending, yet visits to its website declined over the following quarter. During the same quarter, the store's online sales rose. Which of the following, if true, best resolves the apparent discrepancy?",
     "The new advertisements targeted past customers, who are far more likely than the average visitor to buy.",
     [("The store's physical shops were rebuilt during the quarter, and reopened in the same month.", _IRR, "Rebuilding the physical shops does not explain the pattern of online visits and online sales."),
      ("Website visits declined at most online retailers during the quarter, not only at this store.", _SCOPE, "This explains the fall in visits but not why sales rose, so the discrepancy remains."),
      ("The store's advertising spending rose by more than it had in any previous quarter.", _REV, "A record rise in spending deepens the puzzle of falling visits."),
      ("Online sales rose by a smaller percentage than advertising spending did over the same quarter.", _IRR, "Comparing the two percentages does not explain why visits fell while sales rose.")],
     "Targeting likely buyers explains fewer visits but more sales: visitors who do come are more likely to buy."),
]


def gmat_critical_reasoning() -> list[dict[str, Any]]:
    out = []
    for i, (task, skill, stem, key, wrongs, fix) in enumerate(_CR, 1):
        area = "Critical Reasoning"
        out.append(choice_item(
            f"gmat-v-cr-{i:02d}", "GMAT", area, skill, task, stem, key, wrongs,
            [fix, "Ask what the question requires of the answer, then test the key against that requirement."],
            difficulty=_DIFF[i % 3], template=f"gmat.verbal.{task}.original.v2", letters="ABCDE"))
    return out
