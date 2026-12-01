"""ACT Reading, three original passages with nine questions each (original, v0.15).

The ACT Reading section has 36 questions over four passages; the bank held only eleven. These
three passages (literary narrative, social science, natural science) add 27 hand-written items.
Every item passes the ``entailment_v2`` contract from ``english_reading``: the key cites exact
passage spans with a written rationale, each distractor has a flaw label and its own note, and no
option shares a five-word run with the passage. All people, places and studies are fictional, and
the science is kept general.

Each passage is a question set (``set_id`` / ``set_pos``) served whole.
"""
from __future__ import annotations

from typing import Any

from prepzy_check.english_reading import reading_item

KI = ("Reading: Key Ideas and Details", "act.reading.key_ideas")
CS = ("Reading: Craft and Structure", "act.reading.craft_structure")
IK = ("Reading: Integration of Knowledge and Ideas", "act.reading.integration")


def W(text: str, flaw: str, span: str | None, note: str) -> tuple:
    return (text, flaw, span, note)


# --------------------------------------------------------------------------- passage 1: literary narrative
_P1 = (
    "The bell above the door of Aldous & Daughter Clocks still rang a half-step flat, and Nell stood a "
    "moment on the threshold waiting for it to finish. Four years had passed since she had last heard it. "
    "Her grandfather's workbench ran along the back wall exactly as she remembered, with its rows of "
    "tiny screwdrivers and its magnifying lamp bent like a heron's neck. But the dozens of clocks that "
    "used to cover the shelves had fallen silent, each stopped at a different hour, as though the room "
    "were a crowd of people who had all been interrupted in the middle of a sentence. A faint smell of machine oil hung in the air, so familiar "
    "that it made her chest ache.\n\n"
    "Her brother Tobias had already pulled a ledger from the drawer and was running a finger down its "
    "columns. \"We can sell the building by spring,\" he said, not looking up. \"The tools alone will cover "
    "the back taxes.\" Nell said nothing. She walked the length of the shop and picked up a small brass "
    "carriage clock, and she noticed that the glass had been wiped clean while everything around it wore "
    "a skin of dust. Someone had cared for this one recently, and recently enough that the pendulum, when "
    "she tilted it, swung freely.\n\n"
    "\"Who has been in here?\" she asked. Tobias shrugged. \"Mr. Pell from next door has a key. He "
    "probably winds things now and then out of habit.\" But Nell had found a slip of paper tucked beneath "
    "the clock's base, and she unfolded it carefully. In her grandfather's cramped handwriting it read: "
    "Repair finished. Owner never collected. Keep it running until she does. Nell read it twice. She "
    "thought of all the afternoons she had spent on a stool at this bench, handing him the tiny screws he "
    "asked for, and of how little she had understood then about the patience in his work. Tobias had never shared her "
    "interest; he used to slip out the side door whenever their grandfather began explaining an escapement. She set the "
    "clock back on the shelf and, without quite deciding to, began to wind it. The ticking filled the "
    "room, thin and stubborn, and Tobias finally looked up from the ledger."
)

_P1_Q = [
    (KI, "central_idea", "medium", "Which choice best summarizes the passage?",
     "Visiting her grandfather's shop, a woman finds a note that complicates her brother's plan to sell.",
     ["In her grandfather's cramped handwriting it read: Repair finished. Owner never collected. Keep it running until she does.",
      "We can sell the building by spring"],
     "The passage moves from Tobias's plan to sell toward Nell finding her grandfather's note and winding the clock.",
     [W("Two siblings quarrel bitterly over who deserves to inherit the family business.", "contradicted", "Nell said nothing.",
        "Nell stays silent rather than arguing, and no dispute over inheritance appears in the passage."),
      W("A man calculates how much money the old shop's equipment could raise for the family.", "too_narrow",
        "The tools alone will cover the back taxes.",
        "Tobias's calculation is one detail in the opening scenes, not what the whole passage conveys."),
      W("Small family businesses inevitably fail once the people who founded them are gone.", "too_broad", None,
        "The passage concerns one shop and makes no general claim about all family businesses.")]),
    (KI, "detail", "easy", "What does Nell notice about the brass carriage clock that sets it apart from its surroundings?",
     "Its glass is clean and its pendulum moves, unlike the dust-covered objects near it.",
     ["the glass had been wiped clean while everything around it wore a skin of dust",
      "the pendulum, when she tilted it, swung freely"],
     "The clock's glass is clean and its pendulum swings, while the rest of the room is dusty.",
     [W("It has stopped at the same hour as the other clocks in the shop.", "contradicted",
        "the pendulum, when she tilted it, swung freely",
        "The carriage clock's pendulum swings, so it differs from the stopped clocks."),
      W("It is the most expensive clock her grandfather ever built.", "unsupported", None,
        "The passage never discusses the clock's price or who built it."),
      W("It still bears a price tag marked in her brother's handwriting.", "unsupported", None,
        "No price tag or writing by Tobias appears on the clock in the passage.")]),
    (KI, "inference", "medium", "Based on the passage, which inference about Tobias is best supported?",
     "He sees the building and its tools chiefly as assets to be sold to settle debts.",
     ["We can sell the building by spring", "The tools alone will cover the back taxes."],
     "Tobias proposes selling the building and says the tools alone will pay the taxes, treating them as assets.",
     [W("He is determined to keep the shop open in honor of their grandfather.", "contradicted",
        "We can sell the building by spring",
        "Tobias proposes selling the building within months, which conflicts with keeping the shop open."),
      W("He resents Nell for leaving town four years earlier.", "unsupported", None,
        "Nothing in the passage reveals any resentment toward Nell about her absence."),
      W("He dislikes old objects of every kind and wants to be rid of them.", "too_broad", None,
        "He wants the shop and its debts gone, but nothing shows he dislikes old objects of every kind.")]),
    (KI, "detail", "easy", "According to Tobias, who might be winding the clocks in the shop?",
     "Mr. Pell, who lives next door and can let himself in.",
     ["Mr. Pell from next door has a key"],
     "Tobias names Mr. Pell, who has a key and lives next door, as the likely person winding things.",
     [W("A former apprentice who once trained under their grandfather.", "unsupported", None,
        "No apprentice is mentioned anywhere in the passage."),
      W("Nell herself, during an earlier visit to the shop.", "contradicted",
        "Four years had passed since she had last heard it.",
        "Nell has not been in the shop for four years, so she cannot be the one."),
      W("The customer who never collected the carriage clock.", "wrong_scope", "Owner never collected.",
        "The note says the owner never came back, so that person is not the one winding clocks.")]),
    (CS, "purpose_structure", "medium", "Which choice best describes what the second paragraph does in the passage?",
     "It shows Tobias planning to sell the building as Nell finds a recently tended clock.",
     ["We can sell the building by spring", "Someone had cared for this one recently"],
     "The paragraph pairs Tobias's plan to sell with Nell's discovery of a recently tended clock.",
     [W("It supplies a long flashback to the founding of the family business.", "unsupported", None,
        "The second paragraph contains no flashback or account of how the business began."),
      W("It lists the condition of every tool kept at the workbench.", "too_narrow",
        "The tools alone will cover the back taxes.",
        "Tools are mentioned once, in Tobias's remark, and are not catalogued."),
      W("It shows Nell persuading Tobias to abandon his plan.", "contradicted", "Nell said nothing.",
        "Nell says nothing in this paragraph, so she persuades no one.")]),
    (CS, "words_in_context", "easy", "As used in the last sentence of the passage, \"stubborn\" most nearly means",
     "persistent",
     ["The ticking filled the room, thin and stubborn"],
     "The sound is thin yet keeps going in the silent room, so the word means persistent.",
     [W("quarrelsome", "unsupported", None,
        "Nothing about the ticking suggests a quarrelsome mood, so this meaning does not fit the sentence."),
      W("weak and ready to fade", "contradicted", "The ticking filled the room, thin and stubborn",
        "The ticking fills the room, so it is not described as ready to fade."),
      W("unwilling to listen", "unsupported", None,
        "'Unwilling to listen' describes a person, not a ticking sound, which is described as filling the room.")]),
    (CS, "tone", "medium", "Which choice best describes the tone of the final paragraph?",
     "Quiet and tender, as a ticking that filled the room breaks the silence.",
     ["The ticking filled the room, thin and stubborn, and Tobias finally looked up from the ledger."],
     "The ticking, the memories and the gentle winding create a tender mood in the room.",
     [W("Bitterly mocking, ridiculing the family's decision to sell.", "unsupported", None,
        "No decision to sell has been made, and nothing in the paragraph mocks anyone."),
      W("Detached and clinical, reporting events without feeling.", "contradicted",
        "she had spent on a stool at this bench, handing him the tiny screws he asked for",
        "Nell's affectionate memories of the bench show feeling rather than detachment."),
      W("Anxious and urgent, as if a disaster were approaching.", "unsupported", None,
        "The paragraph is calm and nothing in it suggests an approaching disaster.")]),
    (IK, "evidence_textual", "hard",
     "Which detail from the passage best supports the idea that Nell's grandfather felt responsible to his customers?",
     "A note left with the clock asks that it be kept running for its owner.",
     ["Repair finished. Owner never collected. Keep it running until she does."],
     "The note tells the reader to keep the clock running for its absent owner, showing his sense of duty.",
     [W("The door's bell is slightly out of tune.", "wrong_scope",
        "The bell above the door of Aldous & Daughter Clocks still rang a half-step flat",
        "The bell concerns the shop's atmosphere and says nothing of duty to customers."),
      W("Tobias has taken a ledger out of the drawer.", "wrong_scope",
        "Her brother Tobias had already pulled a ledger from the drawer",
        "The ledger shows Tobias's concern with money, not the grandfather's sense of duty."),
      W("Customers often complained that repairs took too long.", "unsupported", None,
        "The passage never mentions complaints from customers.")]),
    (IK, "application", "hard", "Which situation is most analogous to Nell winding the carriage clock at the end of the passage?",
     "Someone moved by a relative's handwritten note takes up a duty almost without choosing.",
     ["In her grandfather's cramped handwriting it read",
      "without quite deciding to, began to wind it"],
     "Nell is moved by her grandfather's note and takes up the task almost without a deliberate choice.",
     [W("A student who reluctantly obeys a strict rule after being scolded.", "contradicted",
        "without quite deciding to, began to wind it",
        "Nell is not scolded or forced; she acts out of feeling, so the situation does not match."),
      W("A merchant who sells off a relative's inventory to pay overdue bills.", "wrong_scope",
        "The tools alone will cover the back taxes.",
        "This mirrors Tobias's plan to sell rather than Nell's act of continuing the work."),
      W("A worker who repairs a machine because a client has paid for it.", "unsupported", None,
        "Nell receives no payment or request, so a paid repair does not parallel her action.")]),
]

# --------------------------------------------------------------------------- passage 2: social science
_P2 = (
    "The covered market of Brannock opened in 1884 as a purely practical arrangement. The town council "
    "wanted farmers to sell their produce under one roof so that inspectors could check weights and "
    "measures in a single morning. The building was plain, with iron columns, a glass roof, and rows of numbered "
    "stalls that the council assigned by lottery each January. For its first fifty years, the records show, the market was little "
    "more than a trading floor. Stallholders arrived before dawn, sold their goods, and left by noon. "
    "Historian Ilse Varga, who catalogued the market's account books, notes that almost no one lingered, "
    "and that the council fined vendors who left their carts standing after closing hours.\n\n"
    "That changed gradually after the railway station closed in 1938. With fewer travelers passing "
    "through, the lanes around the market emptied, and a handful of vendors began to stay open into the "
    "afternoon simply to keep each other company. Varga's interviews with retired stallholders describe "
    "the first shared tables, set up between a baker and a cheese seller, where customers could sit for a "
    "cup of tea. By the 1950s the market hosted a weekly gathering at which residents traded news along "
    "with vegetables. Attendance, Varga adds, rose slowly but steadily through the decade. Sociologist Orrin Delacroix, who studied Brannock in the 1970s, argued that the "
    "market had become a meeting ground, a place that was neither home nor workplace. He reported that "
    "residents who shopped there weekly could name more of their neighbors than those who bought "
    "groceries elsewhere.\n\n"
    "Not every observer accepts that account. Economist Petra Lindqvist points out that the market's "
    "social role grew only because rents were low. When the council raised stall fees in the 1990s, many "
    "of the small vendors who anchored the afternoon gatherings left, and the tables were removed. Varga "
    "responds that the gatherings survived in altered form, moving to a courtyard cafe run by the "
    "stallholders' children. Both agree, however, that the market's character was never fixed by its "
    "original design. It was shaped by decisions, some deliberate and many accidental, made by the "
    "people who used it. Neither scholar claims that the question is settled."
)

_P2_Q = [
    (KI, "central_idea", "medium", "The passage as a whole is primarily concerned with",
     "how a market built for inspection grew into a social gathering place, and how scholars explain the change.",
     ["That changed gradually after the railway station closed in 1938.",
      "Not every observer accepts that account.",
      "the market's character was never fixed by its original design"],
     "The passage follows the market from practical origins to social uses and then reports scholars' differing explanations.",
     [W("Brannock's council penalized vendors who left carts at the market after closing time.", "too_narrow",
        "the council fined vendors who left their carts standing after closing hours",
        "The fines on vendors are one early detail and do not cover the passage's later history and debate."),
      W("Varga and Lindqvist agree that economic forces alone explain the market's social role.", "contradicted",
        "Varga responds that the gatherings survived in altered form",
        "Varga answers Lindqvist, so the two do not agree that economics alone is the explanation."),
      W("Public buildings everywhere eventually lose the purposes for which they were built.", "too_broad", None,
        "The passage studies one market and makes no claim about public buildings in general.")]),
    (KI, "detail", "easy", "According to the passage, why did the Brannock council originally want farmers to sell in one place?",
     "So that officials could verify weights and measures efficiently.",
     ["so that inspectors could check weights and measures in a single morning"],
     "The council wanted inspectors to check weights and measures quickly, which required a single location.",
     [W("To create a setting where residents could socialize.", "contradicted", "as a purely practical arrangement",
        "The market opened as a purely practical arrangement, not as a social space."),
      W("To collect higher fees from the stallholders.", "unsupported", None,
        "Fees appear in the passage only in the 1990s and not as the original reason."),
      W("To draw more travelers from the railway station.", "unsupported", None,
        "The station closes much later, and the council's stated reason concerned inspection.")]),
    (KI, "detail", "medium", "According to the passage, what led some vendors to remain open into the afternoon?",
     "With the station closed, fewer people came by, so a few vendors stayed for company.",
     ["after the railway station closed in 1938", "simply to keep each other company"],
     "Fewer travelers came after the station closed, and vendors stayed open mainly for each other's company.",
     [W("The council ordered them to extend their hours to improve inspections.", "contradicted",
        "began to stay open into the afternoon simply to keep each other company",
        "The vendors began staying open on their own for company, not under a council order."),
      W("Customers demanded fresh produce late in the day.", "unsupported", None,
        "The passage gives no sign that customers demanded afternoon produce."),
      W("Sociologist Delacroix asked them to take part in his survey.", "wrong_scope",
        "Sociologist Orrin Delacroix, who studied Brannock in the 1970s",
        "Delacroix studied the town in the 1970s, long after vendors began staying open.")]),
    (KI, "inference", "hard", "Which conclusion about the market's first fifty years is best supported by the passage?",
     "The market served commerce, not social life, giving people little reason to linger.",
     ["the market was little more than a trading floor", "almost no one lingered"],
     "A trading floor where almost no one lingered shows a commercial purpose with few social uses.",
     [W("Residents regularly held gatherings there in spite of the council's rules.", "contradicted",
        "almost no one lingered",
        "The records say almost no one lingered, which conflicts with regular gatherings."),
      W("Vendors earned little money because inspectors rejected most of their goods.", "unsupported", None,
        "The passage says nothing about vendor earnings or rejected goods."),
      W("The market was already known as the center of the town's social life.", "contradicted",
        "Stallholders arrived before dawn, sold their goods, and left by noon.",
        "Vendors left by noon, so the market was not yet the center of social life.")]),
    (CS, "purpose_structure", "medium", "Which choice best describes the overall structure of the passage?",
     "It traces the market's early purpose, its change, and scholars' competing accounts.",
     ["That changed gradually after the railway station closed in 1938.", "Not every observer accepts that account."],
     "The three paragraphs move from origin to change to disagreement over the explanation.",
     [W("It argues that one scholar's theory is correct and dismisses the others.", "contradicted",
        "Both agree, however, that the market's character was never fixed by its original design.",
        "The final paragraph presents common ground rather than dismissing any scholar."),
      W("It lists market regulations in the order the council passed them.", "too_narrow",
        "the council fined vendors who left their carts standing after closing hours",
        "Regulations appear only briefly in one early detail and do not organize the passage."),
      W("It compares Brannock's market with markets in several other towns.", "unsupported", None,
        "No other town's market is discussed anywhere in the passage.")]),
    (CS, "words_in_context", "easy", "As used in the last paragraph, \"anchored\" most nearly means",
     "steadied",
     ["many of the small vendors who anchored the afternoon gatherings left"],
     "The vendors gave the gatherings stability, because the tables were removed once they left.",
     [W("hindered", "contradicted",
        "many of the small vendors who anchored the afternoon gatherings left, and the tables were removed",
        "The gatherings faded when these vendors left, so the vendors helped rather than hindered them."),
      W("decorated", "unsupported", None,
        "Nothing suggests the vendors decorated the gatherings; the word concerns support."),
      W("delayed", "unsupported", None,
        "No delay is described, and the vendors' departure ended the gatherings.")]),
    (CS, "tone", "medium", "Which choice best describes the tone of the last paragraph of the Brannock passage?",
     "Even-handed, noting a dispute yet stressing the market's character.",
     ["Both agree, however, that the market's character was never fixed by its original design.",
      "It was shaped by decisions, some deliberate and many accidental"],
     "The paragraph reports disagreement fairly and then highlights what both scholars accept.",
     [W("Nostalgic and mournful about a vanished way of life.", "unsupported", None,
        "The paragraph is analytical and shows no nostalgic or mournful longing for a vanished way of life."),
      W("Sharply critical of the council's fee decisions.", "wrong_scope",
        "When the council raised stall fees in the 1990s",
        "The writer reports the fee decisions as fact and is not sharply critical of them."),
      W("Alarmed that the market may soon close for good.", "unsupported", None,
        "No threat of closure is raised anywhere in the final paragraph.")]),
    (IK, "evidence_textual", "hard",
     "Which finding from the passage most directly supports Delacroix's claim that the market had become a meeting ground?",
     "Weekly shoppers knew more neighbors by name than other residents did.",
     ["residents who shopped there weekly could name more of their neighbors than those who bought groceries elsewhere"],
     "Knowing more neighbors shows the market helped people form local ties, which is the meeting-ground claim.",
     [W("The council once fined vendors who left carts standing at closing time.", "wrong_scope",
        "the council fined vendors who left their carts standing after closing hours",
        "The fines concern early rules and say nothing about neighbors meeting."),
      W("Stall fees were raised in the 1990s.", "wrong_scope", "When the council raised stall fees in the 1990s",
        "The stall fees rising in the 1990s are part of the later debate and not evidence of residents forming ties."),
      W("Most households in Brannock now buy their groceries at large stores.", "unsupported", None,
        "The passage gives no information about households buying groceries at large stores today.")]),
    (IK, "application", "hard", "Lindqvist's argument about rents is most analogous to which claim?",
     "A hall stays lively only because its fees are low, and activity fades when fees rise.",
     ["the market's social role grew only because rents were low",
      "When the council raised stall fees in the 1990s"],
     "Lindqvist ties the market's social life to low costs, as this claim ties the hall's activity to low fees.",
     [W("A club keeps meeting after losing its building by moving to a new location.", "wrong_scope",
        "the gatherings survived in altered form, moving to a courtyard cafe",
        "A club that keeps meeting after losing its building resembles Varga's reply about gatherings surviving, not Lindqvist's point about rents."),
      W("A shop attracts more customers each time it raises its prices.", "contradicted",
        "many of the small vendors who anchored the afternoon gatherings left",
        "Lindqvist says higher costs drove people away, the opposite of attracting more of them."),
      W("A school becomes popular after hiring a famous coach.", "unsupported", None,
        "A school hiring a famous coach has nothing to do with costs, so it does not parallel the rent argument.")]),
]

# --------------------------------------------------------------------------- passage 3: natural science
_P3 = (
    "On a warm summer afternoon near a coast, a gentle wind often begins to blow from the water toward "
    "the land. This sea breeze is a good example of how uneven heating can set the air in motion. Land "
    "and water absorb the same sunlight differently. Soil and rock warm quickly because heat stays near "
    "their surface, while water, which mixes and has a high capacity to store heat, warms slowly. By "
    "midday, the ground can be much warmer than the sea only a short distance away. Anyone who has crossed a sandy beach in summer knows the difference: the dry sand can be too hot "
    "to stand on while the water stays pleasant.\n\n"
    "The air above each surface takes on the temperature beneath it. Warm air is less dense, so the air "
    "over the land expands and rises, leaving slightly lower pressure near the ground. Cooler, denser air "
    "over the water then flows inland to fill that gap, and the rising air is eventually replaced in a "
    "continuous loop. The process can be seen in a small-scale classroom model devised by the teacher Mei "
    "Okafor. Her students place a shallow tray of sand beside a tray of water under a lamp, then hold a "
    "thread of incense smoke at the boundary between them. The smoke drifts toward the sand, a miniature "
    "version of the breeze. Near a real shore, people often notice the cooler air arriving as a welcome "
    "change in the afternoon.\n\n"
    "The pattern reverses at night. After sunset, land loses heat faster than water, so the land becomes "
    "the cooler surface, and a weaker land breeze often flows out toward the sea. The reversal is usually "
    "milder because the temperature contrast is smaller. Forecasters also note that a sea breeze may be "
    "strong or may not appear at all. When a strong prevailing wind blows over the coast, it can "
    "overwhelm the local circulation, which depends on a modest temperature difference to operate. Sailors and kite fliers have long watched these daily shifts, since they make the "
    "wind at the shore more predictable on otherwise calm days."
)

_P3_Q = [
    (KI, "central_idea", "medium", "Which choice best states the central idea of the passage?",
     "Uneven heating of land and water drives coastal winds that change direction between day and night.",
     ["This sea breeze is a good example of how uneven heating can set the air in motion.",
      "The pattern reverses at night."],
     "The passage explains how unequal heating creates a daytime sea breeze and a reversed breeze at night.",
     [W("Classroom trays of sand and water are the best way to study how the wind moves.", "too_narrow",
        "Her students place a shallow tray of sand beside a tray of water under a lamp",
        "The classroom model is one illustration, not the main subject of the passage."),
      W("Water heats up faster than land, which produces onshore winds in the afternoon.", "contradicted",
        "Soil and rock warm quickly",
        "The passage says soil and rock warm quickly while water warms slowly."),
      W("Temperature differences are the single cause of every wind that blows near the coast.", "too_broad", None,
        "The passage itself says prevailing winds can overwhelm the local breeze, so there are other causes.")]),
    (KI, "detail", "easy", "According to the passage, why does the water stay cooler than the land during the day?",
     "Water mixes and can store a great deal of heat, so its temperature rises slowly.",
     ["while water, which mixes and has a high capacity to store heat, warms slowly"],
     "Water's ability to mix and store heat makes it warm slowly compared with soil and rock.",
     [W("It receives far less sunlight than the land does.", "contradicted",
        "Land and water absorb the same sunlight differently.",
        "The passage says both are exposed to the same sunlight, so the difference is in how they absorb it."),
      W("It stores heat deep underground, away from the surface.", "contradicted", "heat stays near their surface",
        "The passage places the quick-warming surface heat in soil and rock, not in water."),
      W("Afternoon clouds reflect most of the sun's warmth away from it.", "unsupported", None,
        "Clouds are never mentioned as a cause of the temperature difference.")]),
    (KI, "detail", "medium", "According to the passage, what directly leads cooler air to flow inland?",
     "Air over the land rises, which reduces pressure at the surface there.",
     ["the air over the land expands and rises, leaving slightly lower pressure near the ground"],
     "Rising warm air leaves lower pressure at the surface, and cooler air moves in to fill the gap.",
     [W("A strong prevailing wind pushes the sea air toward the shore.", "wrong_scope",
        "When a strong prevailing wind blows over the coast, it can overwhelm the local circulation",
        "A prevailing wind is described as disrupting the sea breeze, not causing it."),
      W("The sea surface warms faster, so the air above it expands.", "contradicted", "warms slowly",
        "Water warms slowly, so the air above it does not expand first."),
      W("Water vapor condenses and draws air toward the land.", "unsupported", None,
        "The passage never discusses condensation as a cause of the breeze.")]),
    (KI, "inference", "hard", "Which situation does the passage suggest would be most likely to weaken or prevent a sea breeze?",
     "A powerful regional wind that dominates the shoreline and swamps the local airflow.",
     ["When a strong prevailing wind blows over the coast, it can overwhelm the local circulation"],
     "The passage says a strong prevailing wind can overwhelm the local circulation that forms the breeze.",
     [W("A cloudless day with intense sunshine on the shore.", "contradicted",
        "By midday, the ground can be much warmer than the sea only a short distance away.",
        "Strong sunshine increases the temperature difference that drives a sea breeze."),
      W("A stretch of coast made of dark, bare rock.", "contradicted", "Soil and rock warm quickly",
        "Rock warms quickly, which would favor a stronger temperature contrast, not a weaker breeze."),
      W("A sunny afternoon on a beach of pale, dry sand beside a cool sea.", "unsupported", None,
        "Sun-warmed sand beside cool water sets up the contrast that creates a sea breeze.")]),
    (CS, "purpose_structure", "medium", "Which choice best describes the function of the second paragraph?",
     "It explains how rising warm air draws in cooler air, then adds a model of it.",
     ["Warm air is less dense", "Cooler, denser air over the water then flows inland to fill that gap",
      "The process can be seen in a small-scale classroom model"],
     "The paragraph explains the air movements and then presents a classroom model of them.",
     [W("It argues that classroom models are more reliable than field observations.", "unsupported", None,
        "The paragraph offers no comparison of the reliability of models and observations."),
      W("It focuses entirely on the equipment used in the classroom activity.", "too_narrow",
        "Her students place a shallow tray of sand beside a tray of water under a lamp",
        "Focusing entirely on equipment ignores that the model appears only late, after the explanation of the air movements."),
      W("It describes how the breeze behaves after sunset.", "wrong_scope", "The pattern reverses at night.",
        "Nighttime behavior is described in the third paragraph, not the second.")]),
    (CS, "words_in_context", "easy", "As used in the last sentence of the passage, \"modest\" most nearly means",
     "limited in size",
     ["which depends on a modest temperature difference to operate"],
     "The breeze relies on a small difference, which is why a strong wind can overpower it.",
     [W("unusually large", "contradicted",
        "which depends on a modest temperature difference to operate",
        "A large difference would not be easily overwhelmed, so the word cannot mean large."),
      W("unassuming in personality", "unsupported", None,
        "'Unassuming' describes a person's personality, which does not apply to a temperature difference."),
      W("carefully measured", "unsupported", None,
        "The sentence concerns the size of the difference, not any measurement of it.")]),
    (CS, "tone", "medium", "Which choice best describes the tone of the passage?",
     "Instructive and even, using a familiar example of heating.",
     ["This sea breeze is a good example of how uneven heating can set the air in motion."],
     "The writer calmly explains a process through a familiar coastal example.",
     [W("Urgent, warning readers about hazardous weather.", "unsupported", None,
        "The passage never describes danger or gives warnings to its readers."),
      W("Playful, aimed mainly at entertaining young students.", "wrong_scope", "Her students place a shallow tray",
        "Students appear only in one illustration, and the passage as a whole is explanatory."),
      W("Doubtful, treating the explanation as unproven.", "contradicted",
        "The air above each surface takes on the temperature beneath it.",
        "The passage states its explanation plainly and confidently, without doubt.")]),
    (IK, "evidence_textual", "hard",
     "Which detail from the passage best supports the claim that water warms more slowly than land?",
     "The ground can be noticeably hotter than the sea close by at midday.",
     ["By midday, the ground can be much warmer than the sea only a short distance away."],
     "Under the same sunlight, the ground is warmer than nearby sea, showing the water has warmed less.",
     [W("Students use incense smoke to trace airflow between two trays.", "wrong_scope",
        "then hold a thread of incense smoke at the boundary between them",
        "The smoke shows air movement and does not compare how fast the two surfaces warm."),
      W("Air that is warmer weighs less per volume than cooler air.", "wrong_scope", "Warm air is less dense",
        "This explains why air rises but does not compare the warming rates of land and water."),
      W("Sea breezes are more common in summer than in winter.", "unsupported", None,
        "The passage never compares summer with winter, and a claim about sea breezes says nothing about warming rates.")]),
    (IK, "application", "hard", "Which situation is most analogous to the reversal of the breeze at night?",
     "After sundown, a stone slab loses heat faster than a pond beside it, making the air above the pond the warmer.",
     ["After sunset, land loses heat faster than water, so the land becomes the cooler surface"],
     "Like land, the stone loses heat faster than the pond, so the air over the pond becomes warmer.",
     [W("A pan of water boils sooner than a metal pan placed over the same flame.", "contradicted", "warms slowly",
        "Water warms slowly in the passage, so water heating faster is the opposite pattern."),
      W("A fan keeps blowing in a single direction all day regardless of the room's temperature.", "wrong_scope",
        "When a strong prevailing wind blows over the coast",
        "This resembles an outside wind overpowering the circulation, not a reversal of direction."),
      W("A mountain stream freezes at the surface during winter storms.", "unsupported", None,
        "The passage says nothing about freezing, so this does not parallel the nighttime reversal.")]),
]

_SETS = (
    (_P1, "The Clock Shop", _P1_Q),
    (_P2, "The Brannock Market", _P2_Q),
    (_P3, "How a Sea Breeze Forms", _P3_Q),
)
_TEMPLATE = "act.reading.original.v15"


def act_reading_v15() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p, (passage, title, questions) in enumerate(_SETS, 1):
        for k, (area_skill, focus, diff, question, key, spans, rationale, wrongs) in enumerate(questions, 1):
            area, skill = area_skill
            item = reading_item(f"act-read-15-{p:02d}-{k}", "ACT", area, skill, "act_reading", focus, title,
                                passage, question, key, spans, rationale, wrongs, difficulty=diff,
                                template=_TEMPLATE)
            item["set_id"] = f"act-read-15-{p:02d}"
            item["set_pos"] = k
            out.append(item)
    return out
