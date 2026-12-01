"""Original TOEFL Reading multistage Form A: router, easier (lower) and harder (upper) modules.

Per path (router + one second module): 30 Complete the Words gaps (3 paragraphs), 10 Read in Daily
Life questions, 10 Read an Academic Passage questions = 50 items. Every text, key and distractor is
original. Distractor tuples are (option text, flaw, exposing span or None, flaw note).
"""
from __future__ import annotations

from typing import Any

from prepzy_check.toefl_ms import ctw_item, reading_mc

_TB, _TN, _CT, _UN, _WS = "too_broad", "too_narrow", "contradicted", "unsupported", "wrong_scope"

# ----------------------------------------------------------------------------- Complete the Words
CTW = {
    ("router", 1, "medium"): (
        "Our neighborhood opened a community garden last spring on an empty lot beside the library. "
        "Volunteers [[prepared]] the soil, built wooden boxes, and planted the first [[vegetables]] in April. "
        "Each family receives a small [[section]] where it can grow whatever it prefers. Members usually "
        "[[arrive]] early because the afternoon sun is [[extremely]] hot in summer. Last month the group "
        "organized a [[market]], and residents bought tomatoes, herbs, and flowers. The money [[collected]] "
        "will pay for new [[equipment]] and repairs. Anyone who wants to [[participate]] can speak with a "
        "volunteer at the front gate. Many [[neighbors]] now meet there every weekend."),
    ("lower", 1, "easy"): (
        "Last weekend my cousin and I visited the science museum in the city center. We bought [[tickets]] "
        "early because the line becomes [[extremely]] long after lunch. The first hall showed how "
        "[[machines]] were built a hundred years ago, and a [[guide]] let us touch some old tools. "
        "In the next room, a [[display]] explained how the human heart pumps blood. My cousin liked the "
        "space exhibit [[because]] it had a small rocket that visitors could sit inside. Before we left, "
        "we ate sandwiches in the [[garden]]. I would "
        "[[recommend]] the museum to anyone who enjoys [[science]] and [[history]]."),
    ("lower", 2, "easy"): (
        "Learning to cook has changed the way I spend my evenings. At first I could only make [[simple]] "
        "dishes, and my first [[attempt]] at bread was too hard to eat. Then a [[neighbor]] taught me to "
        "follow a recipe [[carefully]] and to taste the food while it cooks. Now I shop for fresh "
        "[[ingredients]] every Saturday and plan the meals for the whole week. This habit saves money "
        "because I rarely [[waste]] food. My [[friends]] often [[arrive]] hungry on Sunday, and they "
        "always ask for a second [[portion]] of my soup. Cooking has also made me more [[patient]] and calm."),
    ("upper", 1, "hard"): (
        "Historians once believed that the medieval fair was merely a place to buy and sell goods. "
        "Recent [[research]] suggests a broader [[function]]. Merchants [[travelled]] long distances to "
        "attend, and [[contracts]] signed there were often honored in distant towns. Because fairs "
        "attracted traders from many regions, local [[officials]] had to [[establish]] common standards "
        "for weights and measures. Some scholars argue that this [[cooperation]] helped to reduce "
        "disputes. Others remain [[skeptical]], noting that surviving records come mainly from "
        "[[wealthy]] merchants whose experiences may not have been [[typical]]."),
    ("upper", 2, "hard"): (
        "Sleep matters for learning. Researchers have long observed that memory improves after a night of "
        "rest, but the mechanism remains [[debated]]. One [[hypothesis]] proposes that the brain replays "
        "recent experiences during sleep, which [[strengthens]] the connections that store them. A competing "
        "view holds that sleep mainly [[weakens]] unimportant connections, leaving the [[essential]] ones "
        "easier to retrieve. [[Experiments]] on animals have [[produced]] support for both ideas, yet "
        "measuring such processes in humans is [[difficult]]. Because the two hypotheses are not "
        "mutually exclusive, many scientists [[suspect]] that sleep serves several [[purposes]]."),
}

# ----------------------------------------------------------------------------- Read in Daily Life
# text key -> (title, passage)
DAILY = {
    "r1": ("Email: pottery class", (
        "Subject: Change to Thursday's pottery class\n\n"
        "Hello everyone,\n\n"
        "Because the kiln needs repairs, Thursday's pottery class will be held in Room 12 at the community "
        "center instead of the art studio. The class will start at 6:30 p.m., thirty minutes later than "
        "usual, so that staff have time to move the clay and tools. Please bring your own apron. If you "
        "cannot attend, tell Ms. Okafor by Wednesday noon so that she can hold your seat for the next "
        "session.\n\n"
        "Thanks,\nRiverside Community Center")),
    "l1": ("Notice: bus route change", (
        "Starting Monday, the number 14 bus will no longer stop at Maple Street. Buses will instead stop "
        "one block north, at the corner of Maple Street and Fifth Avenue, in front of the pharmacy. The "
        "change is temporary while workers replace a water pipe on Maple Street. Riders who need a "
        "ramp should wait at the new stop, where drivers have been told to expect them. Regular service "
        "will return in about three weeks.")),
    "l2": ("Gym schedule", (
        "Campus Fitness Center: autumn hours. The center is open from 6:00 a.m. to 10:00 p.m. on weekdays "
        "and from 9:00 a.m. to 5:00 p.m. on weekends. The swimming pool closes two hours earlier than the "
        "rest of the building on weekdays. Students may borrow towels at the front desk by showing a "
        "student card. Group classes are listed on the board near the entrance and fill up quickly, so "
        "arrive early if you want a place.")),
    "l3": ("Email: apartment maintenance", (
        "Dear residents,\n\n"
        "Next Tuesday, a technician will inspect the heating system in every apartment in Building C. "
        "The visit takes about fifteen minutes, and someone over eighteen must be at home. If nobody is "
        "available, you may leave a key with the building manager, who will accompany the technician. "
        "Please move any large furniture away from the radiators beforehand. We will inspect the "
        "apartments on the top floors first, starting at 9:00 a.m.\n\n"
        "Thank you,\nGreenfield Housing Office")),
    "u1": ("Email: assignment policy", (
        "Subject: Late work in History 210\n\n"
        "Dear students,\n\n"
        "Several of you have asked about extensions on the research paper. I am willing to grant them, "
        "but only under certain conditions. Requests must reach me at least two days before the deadline, "
        "and each request must explain what you have already completed. I will not accept requests "
        "that arrive afterward unless there is a documented emergency. An approved extension lasts "
        "one week; papers submitted after that will lose a letter grade for each additional day. "
        "I would much rather read a finished paper late than an unfinished one on time.\n\n"
        "Professor Alvarez")),
    "u2": ("Advertisement: bakery", (
        "Harvest Lane Bakery has changed hands, and the new owners are inviting the neighborhood to taste "
        "the difference. The recipes, many of them handed down from the founder, remain the same, but the "
        "flour now comes from a mill forty kilometers away rather than from a distributor overseas. "
        "Loaves cost slightly more as a result, though the owners say the price reflects better bread "
        "rather than higher profit. To mark the reopening, the first fifty customers each Saturday in May "
        "will receive a free pastry with any purchase over ten dollars.")),
    "u3": ("Posting: room to sublet", (
        "Sublet available: a furnished room in a shared apartment, June through August. The apartment is "
        "a ten-minute walk from the engineering campus and has a fully equipped kitchen. Rent is $450 "
        "per month, and utilities are split among the three residents. The current tenant is traveling "
        "for a summer research placement and prefers a subtenant who is a student, since the landlord "
        "has asked that the lease not be passed to anyone with a full-time job elsewhere in the city. "
        "No pets, please; one of the roommates is allergic. Interested applicants should send a short "
        "message describing their summer plans.")),
}

# (set key, [(question, focus, key, spans, rationale, wrongs, difficulty)])
DAILY_Q = {
    "r1": [
        ("Why is Thursday's class being moved?", "detail",
         "Equipment used in the class must be repaired.",
         ["Because the kiln needs repairs"],
         "The kiln, a piece of class equipment, needs repairs, and that is the reason given for the move.",
         [("Staff need longer to carry materials between rooms.", _WS, "so that staff have time to move the clay and tools",
           "Moving the clay and tools explains the later start time, not the change of room."),
          ("The class will now meet in the art studio.", _CT, "instead of the art studio",
           "The notice says the class leaves the art studio for Room 12, so the studio is not the new location."),
          ("Too few students signed up for Thursday.", _UN, None,
           "Low student numbers are never mentioned; the only reason stated is the kiln repair.")], "easy"),
        ("What should a person do if they cannot attend?", "detail",
         "Let Ms. Okafor know before Wednesday afternoon.",
         ["tell Ms. Okafor by Wednesday noon so that she can hold your seat for the next session"],
         "The email tells absent members to inform Ms. Okafor by Wednesday noon, which is before the afternoon.",
         [("Bring an apron to Room 12 anyway.", _WS, "Please bring your own apron.",
           "The apron request is for people who attend; it does not tell absent members what to do."),
          ("Pay for the next session in advance.", _UN, None,
           "Paying in advance for the next session is not mentioned; absent members only have to inform Ms. Okafor."),
          ("Wait until the class begins to cancel.", _CT, "by Wednesday noon",
           "Cancelling when class begins ignores the Wednesday noon deadline the email sets.")], "medium"),
        ("What can be inferred about the class's usual starting time?", "inference",
         "It usually begins at six o'clock.",
         ["The class will start at 6:30 p.m., thirty minutes later than usual"],
         "Thirty minutes before 6:30 p.m. is six o'clock, so that is the usual starting time.",
         [("It usually begins at seven o'clock.", _CT, "thirty minutes later than usual",
           "Seven o'clock is later than 6:30, but the new time is described as later than usual."),
          ("It usually begins at half past six.", _CT, "thirty minutes later than usual",
           "Half past six is the new time, which the email calls later than the usual time."),
          ("It is different every week.", _UN, None,
           "Nothing suggests the start time changes weekly; the email names one usual time.")], "medium"),
    ],
    "l1": [
        ("Why is the bus stop moving?", "detail",
         "Workers are fixing underground piping on the street.",
         ["workers replace a water pipe on Maple Street"],
         "The notice says the stop moves temporarily while a water pipe is replaced on the street.",
         [("The pharmacy asked buses to stop in front of it.", _UN, None,
           "No request from the pharmacy is mentioned; the pharmacy only marks where the new stop is."),
          ("Fewer riders now use the number 14 bus.", _UN, None,
           "Declining ridership is never given as a reason; the notice names pipe work."),
          ("Drivers will need ramps at the old stop.", _WS, "Riders who need a ramp should wait at the new stop",
           "Ramps concern where riders wait, not why the stop was moved off Maple Street.")], "easy"),
        ("How long will the change last?", "detail",
         "Roughly three weeks.",
         ["Regular service will return in about three weeks."],
         "The final sentence says normal service returns in about three weeks, so the change lasts that long.",
         [("Until the pharmacy moves.", _UN, None,
           "The pharmacy is only a landmark; its moving is not connected to the length of the change."),
          ("Only for the next Monday.", _CT, "Starting Monday", "The notice says the change starts Monday and lasts for weeks, not one day."),
          ("Permanently, starting next week.", _CT, "The change is temporary",
           "The notice states the change is temporary, so describing it as permanent contradicts it.")], "easy"),
    ],
    "l2": [
        ("When does the swimming pool close on weekdays?", "inference",
         "Two hours before the building closes, at eight in the evening.",
         ["The center is open from 6:00 a.m. to 10:00 p.m. on weekdays", "The swimming pool closes two hours earlier than the rest of the building on weekdays."],
         "The building closes at 10:00 p.m. and the pool two hours earlier, which is eight in the evening.",
         [("At ten in the evening, when the building closes.", _CT, "The swimming pool closes two hours earlier than the rest of the building on weekdays.",
           "Ten in the evening is the building's closing time; the pool closes two hours before it."),
          ("At five in the afternoon, the weekend closing time.", _WS, "from 9:00 a.m. to 5:00 p.m. on weekends",
           "Five in the afternoon is the weekend closing time for the building, not the weekday pool hour."),
          ("At six in the morning, when the center opens.", _UN, None,
           "Six in the morning is the weekday opening time, so it cannot be a closing time for the pool.")], "medium"),
        ("What must students do to borrow a towel?", "detail",
         "Show their student identification at the desk.",
         ["Students may borrow towels at the front desk by showing a student card."],
         "Towels are borrowed at the front desk by showing a student card, which is student identification.",
         [("Sign up for a group class first.", _WS, "Group classes are listed on the board near the entrance",
           "Group classes are a separate topic; the text never links them to borrowing towels."),
          ("Pay a small fee at the pool.", _UN, None,
           "No small fee at the pool is mentioned for towels; students only need to show identification."),
          ("Arrive before the center opens.", _UN, None,
           "Arriving early is advised for group classes, not for borrowing towels.")], "easy"),
    ],
    "l3": [
        ("What is the purpose of the email?", "purpose_structure",
         "To tell residents about an upcoming inspection.",
         ["a technician will inspect the heating system in every apartment in Building C"],
         "The email announces that a technician will inspect each apartment's heating system next Tuesday.",
         [("To announce that the heating will be replaced.", _CT, "a technician will inspect the heating system",
           "The email describes an inspection of the heating system, not a replacement of it."),
          ("To ask residents to move out of Building C.", _UN, None,
           "Moving out is never suggested; residents only need to arrange access and clear radiators."),
          ("To explain why the rent is increasing.", _UN, None,
           "Rent is not mentioned at all, so the purpose cannot be explaining an increase.")], "easy"),
        ("What can residents do if nobody can be at home?", "detail",
         "Give the building manager a key.",
         ["you may leave a key with the building manager, who will accompany the technician"],
         "The email allows residents to leave a key with the building manager who will go with the technician.",
         [("Ask a neighbor to let the technician in.", _UN, None,
           "A neighbor is not mentioned; the email names the building manager as the substitute."),
          ("Clear the area in front of the radiators.", _WS, "Please move any large furniture away from the radiators beforehand.",
           "Clearing the area in front of the radiators is a request for everyone, not what to do when nobody is home."),
          ("Cancel the visit by calling the technician.", _UN, None,
           "Cancelling the technician's visit is not offered as an option.")], "medium"),
        ("Which apartments will be inspected first?", "detail",
         "Those on the highest floors.",
         ["We will inspect the apartments on the top floors first, starting at 9:00 a.m."],
         "The last paragraph says the top-floor apartments come first, beginning at 9:00 a.m.",
         [("Those with the largest furniture.", _WS, "Please move any large furniture away from the radiators beforehand.",
           "Large furniture is mentioned only as something to move, not as a way to order the visits."),
          ("Those on the ground floor.", _CT, "apartments on the top floors first",
           "The ground floor is not first; the text says the top floors are inspected first."),
          ("Those whose residents are over eighteen.", _WS, "someone over eighteen must be at home",
           "Residents over eighteen are only the people who must be at home, which says nothing about the order of inspection.")], "medium"),
    ],
    "u1": [
        ("What does the professor imply about extension requests that arrive less than two days before the deadline?", "inference",
         "They will normally be refused without a documented emergency.",
         ["I will not accept requests that arrive afterward unless there is a documented emergency."],
         "Late requests are refused unless an emergency is documented, so such requests will usually be refused.",
         [("They will be granted for a much shorter time.", _UN, None,
           "A shorter extension is never described; late requests are refused unless an emergency exists."),
          ("They will cost the student a letter grade at once.", _WS, "papers submitted after that will lose a letter grade for each additional day",
           "The letter-grade penalty applies to papers handed in after an approved extension ends."),
          ("They will be reviewed by the whole department.", _UN, None,
           "A department review is not mentioned; the professor alone decides.")], "hard"),
        ("What is the professor's attitude toward late work?", "tone",
         "Accepting of late papers that are finished.",
         ["I would much rather read a finished paper late than an unfinished one on time."],
         "The professor prefers a complete late paper to an incomplete punctual one, and asks for proof of progress.",
         [("Strongly opposed to any delay.", _CT, "I am willing to grant them",
           "The professor says extensions can be granted, so opposition to any delay is wrong."),
          ("Indifferent to the quality of the paper.", _CT, "I would much rather read a finished paper late",
           "The professor cares about finished work, so indifference to quality contradicts the email."),
          ("Eager to receive every paper early.", _UN, None,
           "Early submission is not encouraged; the professor's concern is completeness.")], "hard"),
    ],
    "u2": [
        ("What is one change the new owners have made?", "detail",
         "They buy flour from a nearby source.",
         ["the flour now comes from a mill forty kilometers away rather than from a distributor overseas"],
         "Flour now comes from a mill forty kilometers away instead of from an overseas distributor, so it is local.",
         [("They created new recipes.", _CT, "The recipes, many of them handed down from the founder, remain the same",
           "The advertisement says the recipes remain the same, so no new recipes were created."),
          ("They hired the founder's family.", _UN, None,
           "Hiring the founder's family is never mentioned; the founder is only credited with the recipes."),
          ("They lowered the price of loaves.", _CT, "Loaves cost slightly more as a result",
           "Loaves cost slightly more, so a lower price contradicts the advertisement.")], "medium"),
        ("Who will receive a free pastry?", "detail",
         "Early customers on May Saturdays spending over ten dollars.",
         ["the first fifty customers each Saturday in May will receive a free pastry with any purchase over ten dollars"],
         "The offer goes to the first fifty customers on Saturdays in May who buy more than ten dollars' worth.",
         [("Every customer who visits during the whole month of May.", _TB, None,
           "The offer is limited to fifty customers on Saturdays, not everyone for the whole month."),
          ("Anyone who tastes the new flour at the counter.", _UN, None,
           "Tasting flour is not a condition; the offer depends on a purchase over ten dollars."),
          ("Only customers who attended the reopening in June.", _CT, "each Saturday in May",
           "The offer runs in May, so a reopening event in June contradicts the stated dates.")], "medium"),
    ],
    "u3": [
        ("Why does the tenant prefer a student?", "inference",
         "The landlord does not want the lease passed to a full-time worker.",
         ["the landlord has asked that the lease not be passed to anyone with a full-time job elsewhere in the city"],
         "The landlord restricted subletting to people without full-time jobs elsewhere, so a student fits the restriction.",
         [("A student can pay more rent than a working person.", _UN, None,
           "Higher payments are never mentioned; rent is fixed at $450 per month."),
          ("The tenant studies at the same university as the roommates.", _UN, None,
           "Nothing says the tenant studies at the same school; the tenant is away on a research placement."),
          ("Students are allergic to fewer animals than workers.", _WS, "No pets, please; one of the roommates is allergic.",
           "The allergy explains the rule on pets and has nothing to do with preferring a student.")], "hard"),
        ("What is true about the apartment?", "detail",
         "Its three residents share the cost of utilities.",
         ["utilities are split among the three residents"],
         "The posting states that utilities are split among the three residents, so they share that cost.",
         [("It is far from the engineering campus.", _CT, "a ten-minute walk from the engineering campus",
           "The apartment is a ten-minute walk from the engineering campus, which is not far."),
          ("Pets are allowed in the shared rooms.", _CT, "No pets, please",
           "The posting asks for no pets, so allowing them in shared rooms contradicts it."),
          ("It includes a private parking space.", _UN, None,
           "Parking is never mentioned; the posting lists only the kitchen, the rent, and the utilities.")], "medium"),
        ("What should interested applicants do?", "detail",
         "Describe their summer plans in a brief message.",
         ["Interested applicants should send a short message describing their summer plans."],
         "Applicants are told to send a short message about their summer plans.",
         [("Visit the apartment on a weekday.", _UN, None,
           "A visit is not requested; applicants only need to send a message."),
          ("Contact the landlord about a full-time job.", _WS, "the lease not be passed to anyone with a full-time job",
           "The full-time job rule limits who can sublet; applicants are not asked to contact the landlord about it."),
          ("Pay the first month's rent in advance.", _UN, None,
           "No advance payment is mentioned in the posting.")], "easy"),
    ],
}

# ----------------------------------------------------------------------------- Academic passages
ACAD = {
    "r1": ("Heat in cities", (
        "Cities are often several degrees warmer than the countryside around them, a pattern known as the "
        "urban heat island effect. Dark roofs and paved roads absorb sunlight during the day and release the "
        "stored heat slowly after sunset, so urban neighborhoods stay warm well into the night. Buildings also "
        "block wind, which would otherwise carry heat away, and the loss of trees removes the cooling that "
        "comes from water evaporating from leaves.\n\n"
        "Planners have tested several remedies. Painting roofs white reflects sunlight and can lower the "
        "temperature inside buildings, but it does little for people standing on the street. Planting trees "
        "shades pavement and cools the air directly, although young trees take years to grow and need water "
        "during dry spells. A study of two districts in the same city found that the district with more street "
        "trees was cooler by about two degrees on summer afternoons, even though both had similar buildings. "
        "Researchers caution that this single comparison cannot prove trees were the only cause, since the "
        "districts also differed in how close they were to a river. Most planners therefore recommend "
        "combining several measures rather than relying on one.")),
    "l1": ("Why leaves change color", (
        "In many parts of the world, the leaves of certain trees turn red, orange, or yellow in autumn. During "
        "spring and summer, leaves are green because they contain chlorophyll, a substance that captures "
        "sunlight and helps the tree make food. As days grow shorter and temperatures fall, the tree stops "
        "producing chlorophyll, and the green color fades.\n\n"
        "The yellow and orange colors were present in the leaf all along; they were simply hidden by the "
        "green. Red is different. Red colors are produced only in autumn, when sugars remain trapped in the "
        "leaf. Bright sunshine and cool nights make the red stronger, which is why some years produce more "
        "colorful forests than others. Eventually the tree seals the base of each leaf, and the leaf falls. "
        "By dropping its leaves, the tree saves energy during the winter, when there is too little "
        "sunlight to make food.")),
    "u1": ("A town's own money", (
        "In the 1930s, many towns faced a shortage of ordinary currency, and some responded by issuing their "
        "own paper notes. Economists later studied one such experiment, in which a small town printed "
        "notes that lost value if they were not spent within a month. Residents quickly learned to spend the "
        "notes rather than keep them, and local shops reported steady business while neighboring towns "
        "struggled.\n\n"
        "Supporters concluded that the notes had revived the town's economy by keeping money in "
        "circulation. Yet later analysts urged caution. The town was small, and its experiment lasted only "
        "a little over a year; a larger area could not easily have avoided trade with outsiders who did not "
        "accept the notes. Moreover, the authorities who ended the program argued that it interfered with "
        "the national currency. Historians now regard the episode less as a model to copy than as evidence "
        "that how quickly people spend money, and not only how much exists, can shape local prosperity. "
        "Whether the same effect would appear in a modern economy, with its complex financial system, "
        "remains an open question.")),
}

ACAD_Q = {
    "r1": [
        ("What is the passage mainly about?", "central_idea",
         "Why cities grow warmer than rural areas and how planners respond.",
         ["Cities are often several degrees warmer than the countryside around them, a pattern known as the urban heat island effect."],
         "The passage defines the heat island effect, explains its causes, and then reviews remedies planners have tried.",
         [("How reflective paint cools the rooms beneath a roof.", _TN, "Painting roofs white reflects sunlight and can lower the temperature inside buildings",
           "White roofs are only one remedy mentioned, so this covers just a small part of the passage."),
          ("How human activity is changing the world's climate.", _TB, None,
           "The passage concerns temperature differences within a region, not global climate change."),
          ("Which kinds of trees grow best along busy city streets.", _UN, None,
           "Tree species are never compared; trees appear only as one cooling measure.")], "medium"),
        ("According to the passage, why do urban neighborhoods stay warm after sunset?", "detail",
         "Roads and roofs give off the heat they took in during the day.",
         ["Dark roofs and paved roads absorb sunlight during the day and release the stored heat slowly after sunset"],
         "Roofs and roads store sunlight by day and release the heat slowly after dark.",
         [("Air conditioners release warm air into the streets.", _UN, None,
           "Air conditioning is not discussed; the passage names roofs and roads as the source."),
          ("Trees trap heat beneath their leaves.", _CT, "the loss of trees removes the cooling that comes from water evaporating from leaves",
           "Trees cool the air by evaporating water, so saying they trap heat contradicts the passage."),
          ("Strong winds push warm air into the city.", _CT, "Buildings also block wind, which would otherwise carry heat away",
           "The passage says buildings block wind that would carry heat away, not that winds bring heat in.")], "easy"),
        ("Why does the author mention a study of two districts in the same city?", "purpose_structure",
         "To give evidence that street trees may lower temperatures.",
         ["the district with more street trees was cooler by about two degrees on summer afternoons"],
         "The study compares a leafier district with another and found it cooler, which supports the cooling effect of street trees.",
         [("To show that buildings have no effect on temperature.", _TB, None,
           "The districts had similar buildings only to make the comparison fair; the passage does not say buildings are irrelevant."),
          ("To prove that a nearby river is the main cause of cooling.", _UN, None,
           "A river is mentioned only as a difference that might affect results, not as the proven main cause."),
          ("To describe how the city chooses where to plant trees.", _WS, "A study of two districts in the same city found",
           "The study compares temperatures; the passage does not explain how planting sites are chosen.")], "medium"),
        ("What can be inferred about white roofs from the passage?", "inference",
         "They may help people indoors more than people outdoors.",
         ["can lower the temperature inside buildings, but it does little for people standing on the street"],
         "White roofs cool interiors but do little for pedestrians, so their benefit is greater indoors.",
         [("They are the most effective remedy planners have tested.", _CT, "Most planners therefore recommend combining several measures rather than relying on one.",
           "Planners recommend combining measures, so no single remedy such as white roofs is called the most effective."),
          ("They cool streets faster than trees do.", _CT, "it does little for people standing on the street",
           "The passage says white roofs do little for people on the street, so they do not cool streets faster."),
          ("They need regular watering to work.", _UN, None,
           "Watering is mentioned only for young trees, not for roofs.")], "hard"),
        ("Why do researchers caution about the two-district comparison?", "detail",
         "The districts differed in another way that matters.",
         ["the districts also differed in how close they were to a river"],
         "The researchers note that the districts differed in distance from a river, which could also account for the temperature gap.",
         [("The districts had very different buildings and traffic.", _CT, "even though both had similar buildings",
           "The districts are described as having similar buildings, so this contradicts the passage."),
          ("Newly planted trees need many years to mature fully.", _WS, "although young trees take years to grow and need water during dry spells",
           "Slow tree growth is a limit on planting, not the researchers' reason for doubting the comparison."),
          ("Temperatures were measured in only one season of the year.", _UN, None,
           "The passage mentions summer afternoons but never criticizes the study for covering one season.")], "hard"),
    ],
    "l1": [
        ("What is the passage mainly about?", "central_idea",
         "How and why tree leaves change color in the fall.",
         ["In many parts of the world, the leaves of certain trees turn red, orange, or yellow in autumn."],
         "The passage explains the process that produces autumn colors and why leaves drop.",
         [("How trees survive extremely cold winters.", _TB, None,
           "Winter survival is mentioned only briefly at the end, so this is broader than the passage."),
          ("Why some forests are colder than others.", _UN, None,
           "Differences in forest temperature are not discussed; colors are the topic."),
          ("How chlorophyll is produced in spring.", _TN, "leaves are green because they contain chlorophyll",
           "Chlorophyll production is only part of the explanation, not the whole passage.")], "easy"),
        ("According to the passage, why are leaves green in summer?", "detail",
         "They hold a substance that gathers sunlight.",
         ["leaves are green because they contain chlorophyll, a substance that captures sunlight"],
         "Leaves are green because chlorophyll, which captures sunlight, is present in summer.",
         [("They receive more water in summer.", _UN, None,
           "Water supply is not given as the cause of the green color."),
          ("They have not yet produced any sugars.", _UN, None,
           "Sugar production is linked only to red colors in autumn, never offered as the cause of green leaves."),
          ("They are hidden by yellow colors.", _CT, "they were simply hidden by the green",
           "The yellow colors are hidden by the green, not the other way around.")], "easy"),
        ("What does the passage say about red leaves?", "detail",
         "Their color is made only in autumn.",
         ["Red colors are produced only in autumn, when sugars remain trapped in the leaf."],
         "The passage says red colors appear only in autumn, formed when sugars stay trapped.",
         [("They were hidden in the leaf all summer.", _CT, "Red colors are produced only in autumn",
           "Hiding in the leaf all summer describes yellow and orange; red is produced only in autumn."),
          ("They appear equally bright every year.", _CT, "which is why some years produce more colorful forests than others",
           "The passage says some years are more colorful than others, so brightness varies."),
          ("They appear before the days get shorter.", _UN, None,
           "The passage links color change to shorter days and cooler temperatures, not to earlier timing.")], "medium"),
        ("Why does a tree drop its leaves, according to the passage?", "detail",
         "To save energy when sunlight is scarce.",
         ["By dropping its leaves, the tree saves energy during the winter, when there is too little sunlight to make food."],
         "Leaf drop saves energy in winter, when sunlight is too weak for the tree to make food.",
         [("To make the red colors stronger.", _CT, "Bright sunshine and cool nights make the red stronger",
           "Sunshine and cool nights make the red colors stronger; dropping leaves has nothing to do with that."),
          ("To seal the base of the branches.", _WS, "Eventually the tree seals the base of each leaf, and the leaf falls.",
           "Sealing the leaf base describes how a leaf falls, not why the tree drops leaves."),
          ("To produce more chlorophyll in winter.", _CT, "the tree stops producing chlorophyll",
           "The tree stops producing chlorophyll in autumn, so producing more contradicts the passage.")], "medium"),
        ("What can be inferred about autumn colors?", "inference",
         "Weather conditions affect how strong they are.",
         ["Bright sunshine and cool nights make the red stronger, which is why some years produce more colorful forests than others."],
         "Because sunshine and cool nights strengthen red, weather helps explain why some years are more colorful.",
         [("They are the same in every region.", _TB, None,
           "The passage says only that many parts of the world see color changes, not that they are identical everywhere."),
          ("They appear only in very cold places.", _UN, None,
           "Cold places are not singled out; the passage mentions cool nights and shorter days."),
          ("They begin as soon as leaves fall.", _CT, "the green color fades",
           "The colors show as the green fades, before the leaf falls, not after.")], "hard"),
    ],
    "u1": [
        ("What is the main purpose of the passage?", "central_idea",
         "To weigh what the episode of a local currency experiment actually shows.",
         ["Historians now regard the episode less as a model to copy than as evidence that how quickly people spend money, and not only how much exists, can shape local prosperity."],
         "The passage describes the experiment, reports the claims made for it, then weighs the doubts about what it proves.",
         [("To argue that modern towns should print their own money.", _TB, "Whether the same effect would appear in a modern economy",
           "The passage says it is an open question whether the effect would appear today, not that towns should print money."),
          ("To explain why national governments issue currency.", _UN, None,
           "National currency appears only as the reason authorities ended the program."),
          ("To describe how a town's notes were designed.", _TN, "notes that lost value if they were not spent within a month",
           "How the notes were designed is one detail; the passage goes on to evaluate the whole experiment.")], "medium"),
        ("What happened to the notes if they were not spent within a month?", "detail",
         "They lost some of their value.",
         ["notes that lost value if they were not spent within a month"],
         "The notes were designed to lose value when held for more than a month, which pushed residents to spend.",
         [("They were exchanged for national currency.", _UN, None,
           "Exchanging the notes for national currency is not described."),
          ("They could no longer be used in local shops.", _CT, "local shops reported steady business",
           "Shops accepted the notes and did steady business, so the notes were still usable."),
          ("They were collected by the authorities.", _WS, "the authorities who ended the program",
           "Authorities appear later when the program was ended, not as a penalty for holding notes.")], "easy"),
        ("According to the passage, what limited the lessons that could be drawn from the experiment?", "inference",
         "Bigger regions would struggle to stay apart from outside trade.",
         ["a larger area could not easily have avoided trade with outsiders who did not accept the notes"],
         "Because outsiders refused the notes, a bigger area could not have copied the small town's isolated trial.",
         [("The residents refused to use the notes in local shops.", _CT, "Residents quickly learned to spend the notes rather than keep them",
           "Residents spent the notes quickly, so refusing them contradicts the passage."),
          ("Neighboring towns copied the experiment right away.", _UN, None,
           "Imitation by neighboring towns is not mentioned; they are said to have struggled."),
          ("The experiment lasted several decades before ending.", _CT, "its experiment lasted only a little over a year",
           "The passage says it lasted only a little over a year, so several decades is wrong.")], "hard"),
        ("The word \"circulation\" in the passage is closest in meaning to", "words_in_context",
         "constant movement from person to person.",
         ["by keeping money in circulation"],
         "Keeping money in circulation means keeping it moving through repeated spending, from one person to the next.",
         [("storage in a safe place.", _CT, "lost value if they were not spent within a month",
           "Safe storage is the opposite of what the notes encouraged, since holding them cost value."),
          ("the amount printed by the government.", _WS, "the authorities who ended the program argued that it interfered with the national currency",
           "Government printing relates to national currency, which is a different matter from how money moves."),
          ("a gradual decrease in worth.", _WS, "notes that lost value",
           "Losing worth describes the notes' design, not the meaning of keeping money moving.")], "hard"),
        ("What does the author suggest about the experiment's importance?", "tone",
         "It shows that the speed of spending can influence local prosperity.",
         ["how quickly people spend money, and not only how much exists, can shape local prosperity"],
         "The author says historians see it as evidence that spending speed, not just money supply, matters locally.",
         [("It proves that local currencies always revive economies.", _TB, "Whether the same effect would appear in a modern economy",
           "The passage calls the modern effect an open question, so 'always' overstates what the experiment shows."),
          ("It is a model other towns should copy at once.", _CT, "less as a model to copy",
           "Historians regard the episode less as a model to copy, so recommending it contradicts the passage."),
          ("It demonstrates that national currency is unnecessary.", _UN, None,
           "The passage never claims national currency is unnecessary; it only notes authorities ended the program.")], "hard"),
    ],
}

SHAPE = {  # module -> (CTW keys, DAILY keys, ACAD keys)
    "router": ([1], ["r1"], ["r1"]),
    "lower": ([1, 2], ["l1", "l2", "l3"], ["l1"]),
    "upper": ([1, 2], ["u1", "u2", "u3"], ["u1"]),
}


def build_reading() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for module, (ctws, dailies, acads) in SHAPE.items():
        for n in ctws:
            (key, text), = [(k, v) for k, v in CTW.items() if k[0] == module and k[1] == n]
            rows.append(ctw_item(f"toefl-ms-a-{module}-cw{n}", text, module=module,
                                 set_id=f"toefl-ms-a-{module}-cw{n}", set_pos=1, difficulty=key[2]))
        for d in dailies:
            title, passage = DAILY[d]
            for pos, (q, focus, key, spans, why, wrongs, diff) in enumerate(DAILY_Q[d], 1):
                rows.append(reading_mc(f"toefl-ms-a-{module}-dl-{d}-{pos}", "daily", title, passage, q, focus, key,
                                       spans, why, wrongs, module=module, set_id=f"toefl-ms-a-{module}-dl-{d}",
                                       set_pos=pos, difficulty=diff))
        for a in acads:
            title, passage = ACAD[a]
            for pos, (q, focus, key, spans, why, wrongs, diff) in enumerate(ACAD_Q[a], 1):
                rows.append(reading_mc(f"toefl-ms-a-{module}-ap-{a}-{pos}", "academic", title, passage, q, focus, key,
                                       spans, why, wrongs, module=module, set_id=f"toefl-ms-a-{module}-ap-{a}",
                                       set_pos=pos, difficulty=diff))
    return rows
