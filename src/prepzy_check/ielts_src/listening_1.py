"""Original IELTS-style Listening practice test 1 (all names, places and figures are invented)."""
from prepzy_check.ielts_tests import I, M, T, X, choice_group, completion, matching_group

F, MALE = "female", "male"

# ------------------------------------------------------------------ Part 1: form completion
P1_TURNS = [
    ("Receptionist", "Riverside Leisure Centre, good morning. How can I help you?"),
    ("Caller", "Hello. I've just moved to the area and I'd like to find out about joining the centre, please."),
    ("Receptionist", "Of course. I can take a few details now and book you into an induction session. Could I start with your surname?"),
    ("Caller", "It's Hargreaves. That's H-A-R-G-R-E-A-V-E-S."),
    ("Receptionist", "Thank you, Mr Hargreaves. And which street do you live on?"),
    ("Caller", "I'm at number forty-one, Alder Road, just beside the old railway bridge."),
    ("Receptionist", "Lovely, that's very close. Now, we have three kinds of membership. Standard covers the pool and the gym only. Premium adds the fitness classes and the sauna. And there is a family option, but that is for three or more people."),
    ("Caller", "I live alone, so I think premium sounds right. How much is that?"),
    ("Receptionist", "Premium is £45 a month. Oh, sorry, that's last year's price. It's £48 a month now."),
    ("Caller", "That's fine. And is there a joining fee?"),
    ("Receptionist", "Normally there is, but we're waiving it for anyone who signs up this month."),
    ("Caller", "Wonderful. When could I have the induction?"),
    ("Receptionist", "Let me see. We have one on 12 March, but the pool is closed for cleaning that day, so the next one is on 14 March, at ten in the morning."),
    ("Receptionist", "And what will you mainly use the centre for?"),
    ("Caller", "Swimming, mostly. I'm training for a charity swim in July, so I need to build up my distance."),
    ("Receptionist", "Good for you. The classes run in the evenings, so which day would suit you best?"),
    ("Caller", "Fridays would be ideal. Oh, no, actually I work late on Fridays. Saturday is better."),
    ("Receptionist", "Saturday it is. And may I ask how you heard about the centre?"),
    ("Caller", "A neighbour told me about it. She comes to the Tuesday yoga class."),
    ("Receptionist", "Great. Last thing, you can have a locker for your belongings. Locker 37 was free earlier, but someone has just taken it, so I'll put you in locker 52."),
    ("Caller", "Perfect. Thank you for your help."),
    ("Receptionist", "You're welcome, Mr Hargreaves. We'll see you then."),
]
P1_LAYOUT = """Riverside Leisure Centre: membership enquiry
Customer's surname: {1}
Street: {2}
Type of membership: {3}
Monthly cost: {4}
Induction session on: {5}
Main activity: {6}
Reason for joining: training for a {7} swim
Preferred day for classes: {8}
Heard about the centre from a {9}
Locker number: {10}"""
P1 = completion("form_completion", P1_LAYOUT, [
    I(1, "Hargreaves", "It's Hargreaves.", traps=[T("Hargreves", "spelling", "Hargreves drops the second a that the speaker spells out in H-A-R-G-R-E-A-V-E-S, so the surname is misspelled.")]),
    I(2, "Alder Road", "I'm at number forty-one, Alder Road, just beside the old railway bridge.", traps=[T("railway bridge", "wrong_detail", "The railway bridge is only the landmark next to the house; the street name the form asks for is the one before it.")]),
    I(3, "premium", "I live alone, so I think premium sounds right.", traps=[T("standard", "wrong_detail", "Standard is the first type the receptionist describes, but the caller chooses the one that adds classes and the sauna.")]),
    I(4, "£48", "It's £48 a month now.", aliases=["£48 a month"], variants=[{"text": "48", "kind": "number_format"}], traps=[T("£45", "mentioned_then_changed", "£45 is last year's price, which the receptionist corrects straight away to the current monthly cost.")]),
    I(5, "14 March", "We have one on 12 March, but the pool is closed for cleaning that day, so the next one is on 14 March, at ten in the morning.", traps=[T("12 March", "mentioned_then_changed", "12 March is offered first, but the pool is closed for cleaning that day, so the induction moves to a later date.")]),
    I(6, "swimming", "Swimming, mostly.", traps=[T("yoga", "wrong_detail", "Yoga is the class the neighbour attends, not the activity the caller says they will mainly do at the centre.")]),
    I(7, "charity", "I'm training for a charity swim in July, so I need to build up my distance.", traps=[T("distance", "wrong_detail", "Distance is what the caller needs to build up, while the gap asks what kind of swim the training is for.")]),
    I(8, "Saturday", "Fridays would be ideal. Oh, no, actually I work late on Fridays. Saturday is better.", traps=[T("Fridays", "mentioned_then_changed", "Fridays is the caller's first idea, but they take it back because of working late and choose another day.")]),
    I(9, "neighbour", "A neighbour told me about it.", variants=[{"text": "neighbor", "kind": "spelling"}], traps=[T("yoga class", "wrong_detail", "The yoga class is where the neighbour goes, not the person who told the caller about the centre.")]),
    I(10, "52", "Locker 37 was free earlier, but someone has just taken it, so I'll put you in locker 52.", traps=[T("37", "mentioned_then_changed", "Locker 37 was free earlier, but someone has just taken it, so the caller is given a different locker.")]),
], words=2, number_ok=True, instruction="Complete the form below.")

# ------------------------------------------------------------------ Part 2: monologue (MC + plan)
P2_TURNS = [
    ("Guide", "Good morning, everyone, and welcome to Marlow Wetland Centre. I'm Dan, one of the wardens, and before you set off I'd like to run through a few practical points."),
    ("Guide", "First, our opening hours. Until last year we opened at ten o'clock, but we now open at nine. We made that change after a survey in which most visitors said they wanted to see the birds early in the day, when the lake is at its quietest."),
    ("Guide", "Second, parking. Normally you would leave your car in the main car park by the entrance, but it is being resurfaced until the end of May. Instead, please use the car park behind the village hall, which is only a two-minute walk from here. We have put up signs to show you the way."),
    ("Guide", "Third, our newest feature. In April we opened the floating boardwalk across the reed bed, which was paid for by a local business, and it is already our most popular route. Some people expected us to build a new hide first, and we may well do that next year, but the boardwalk came first because it gives wheelchair users level access to the water for the first time."),
    ("Guide", "Fourth, what to bring. The paths are very muddy after rain, so sturdy waterproof boots matter far more than a raincoat. We can't lend boots, I'm afraid, although we do hire out binoculars at the desk if you haven't brought your own."),
    ("Guide", "Fifth, volunteering. We always welcome help, but the biggest shortage this year is in the education team, where we are looking for people to lead pond-dipping sessions for school groups. Gardening volunteers are plentiful, and the café is fully staffed, so please don't feel you have to offer there."),
    ("Guide", "Now for the plan, which you will find on the back of your leaflet. We are standing in the visitor centre at the bottom of the plan, and the car park is on the left. When you leave the visitor centre, turn left and follow the path clockwise round the lake."),
    ("Guide", "The first building you come to, on your left, is the education barn, where school groups start their visits. Just beyond it, at the top corner, you will see the wildflower garden, also on your left; it is at its best in June."),
    ("Guide", "Now, if you look across the path from the education barn, on the lake side, you will see the pond-dipping platform; it sticks out into the water just opposite the barn."),
    ("Guide", "At the north-west corner the path turns right. The heron hide is the first building on your left after the corner, so it looks out over the northern end of the lake. Right next to it, further along, is the picnic meadow, where you can eat your lunch, though please keep clear of the reeds."),
    ("Guide", "At the north-east corner the path turns right again and heads back south. The sensory garden is the first building on your left, and it was designed with visually impaired visitors in mind. The last building before the café, also on your left, is the otter screen, and that is where most people see the otters at dusk, so I'd save it for the end of your visit."),
    ("Guide", "Finally, the gift shop sits between the visitor centre and the café, and it stays open until the last visitors leave. Enjoy your day, and if you have any questions, any of us in the green jackets will be happy to help."),
]
P2_MC = choice_group("listening_multiple_choice", [
    M(11, "Why has the centre changed its opening time?", {"A": "The wardens asked for a longer working day.", "B": "A visitor survey showed what people wanted.", "C": "Early mornings are when the lake is busiest."}, "B",
      "We made that change after a survey in which most visitors said they wanted to see the birds early in the day, when the lake is at its quietest.",
      ["a survey in which most visitors said", "visitor survey"],
      "The guide says the earlier opening followed a survey of what visitors said they wanted.",
      {"A": ("unsupported", "The wardens' working day is never mentioned as a reason, so this option invents a motive the guide does not give."),
       "C": ("contradicted", "The guide says the lake is at its quietest early in the day, so calling early mornings the busiest time reverses what is said.", "when the lake is at its quietest")}),
    M(12, "Where should visitors leave their cars at the moment?", {"A": "At the main car park near the gate", "B": "At the car park of the village hall", "C": "In the field beside the boardwalk"}, "B",
      "Instead, please use the car park behind the village hall, which is only a two-minute walk from here.",
      ["use the car park behind the village hall", "village hall"],
      "The main car park is being resurfaced, so the guide directs visitors to the village hall car park instead.",
      {"A": ("mentioned_then_changed", "The main car park is the normal place, but the guide says it is being resurfaced until the end of May, so it is not available now.", "Normally you would leave your car in the main car park by the entrance, but it is being resurfaced until the end of May."),
       "C": ("unsupported", "No field beside the boardwalk is offered for parking anywhere in the talk, so this option has no support.")}),
    M(13, "The floating boardwalk was built first mainly because it", {"A": "was affordable thanks to a local sponsor", "B": "replaced a hide that was falling apart", "C": "lets wheelchair users reach the water"}, "C",
      "the boardwalk came first because it gives wheelchair users level access to the water for the first time.",
      ["gives wheelchair users level access to the water", "wheelchair users reach the water"],
      "The guide gives level access to the water for wheelchair users as the reason the boardwalk came first.",
      {"A": ("partial_match", "A local business did pay for the boardwalk, but the guide gives access for wheelchair users, not low cost, as the reason it came first.", "which was paid for by a local business"),
       "B": ("mentioned_then_changed", "A new hide is mentioned only as something people expected and which may come next year, so a hide was not replaced by the boardwalk.", "Some people expected us to build a new hide first, and we may well do that next year")}),
    M(14, "What does the guide say visitors should be sure to bring?", {"A": "binoculars for watching birds", "B": "strong footwear that keeps water out", "C": "a coat to keep the rain off"}, "B",
      "The paths are very muddy after rain, so sturdy waterproof boots matter far more than a raincoat.",
      ["sturdy waterproof boots", "strong footwear"],
      "Sturdy waterproof boots are called far more important than a raincoat because the paths are muddy.",
      {"A": ("contradicted", "Binoculars can be hired at the desk, so the guide does not say visitors must bring their own.", "we do hire out binoculars at the desk if you haven't brought your own"),
       "C": ("partial_match", "A raincoat is mentioned, but only to say that waterproof boots matter far more, so a coat is not what the guide stresses.", "matter far more than a raincoat")}),
    M(15, "Which volunteers does the centre need most this year?", {"A": "people to run the café", "B": "people to look after the gardens", "C": "people to lead school activities"}, "C",
      "the biggest shortage this year is in the education team, where we are looking for people to lead pond-dipping sessions for school groups.",
      ["lead pond-dipping sessions for school groups", "lead school activities"],
      "The biggest shortage is in the education team, which needs people to lead sessions for school groups.",
      {"A": ("contradicted", "The guide says the café is fully staffed, so people to run the café are not the shortage.", "the café is fully staffed"),
       "B": ("contradicted", "Gardening volunteers are described as plentiful, so the gardens are not where help is most needed.", "Gardening volunteers are plentiful")}),
], instruction="Choose the correct letter, A, B or C.")

PLAN = {"type": "plan", "alt": "Plan of Marlow Wetland Centre. The visitor centre is at the bottom with the car park to its left and a gift shop and cafe to its right. A path runs clockwise round a lake, with lettered buildings A to H beside it.",
        "caption": "Plan of Marlow Wetland Centre",
        "spec": {"width": 560, "height": 340,
                 "roads": [{"points": [[285, 268], [285, 246], [170, 246], [170, 72], [430, 72], [430, 246], [285, 246]], "width": 14}],
                 "places": [
                     {"x": 240, "y": 270, "w": 90, "h": 50, "name": "Visitor centre"},
                     {"x": 40, "y": 270, "w": 110, "h": 50, "name": "Car park"},
                     {"x": 450, "y": 266, "w": 90, "h": 48, "name": "Cafe"},
                     {"x": 250, "y": 110, "w": 130, "h": 90, "name": "Lake"},
                     {"x": 60, "y": 150, "w": 90, "h": 60, "letter": "A"},
                     {"x": 60, "y": 76, "w": 90, "h": 56, "letter": "B"},
                     {"x": 190, "y": 14, "w": 90, "h": 40, "letter": "C"},
                     {"x": 310, "y": 14, "w": 90, "h": 40, "letter": "D"},
                     {"x": 452, "y": 76, "w": 90, "h": 56, "letter": "E"},
                     {"x": 452, "y": 160, "w": 90, "h": 60, "letter": "F"},
                     {"x": 182, "y": 112, "w": 56, "h": 70, "letter": "G"},
                     {"x": 338, "y": 270, "w": 90, "h": 50, "letter": "H"}],
                 "marks": [{"x": 285, "y": 334, "text": "Entrance"}]}}
LETTERS = {c: f"Position {c} on the plan" for c in "ABCDEFGH"}
P2_MAP = matching_group("map_labelling", LETTERS, [
    X(16, "Where is the education barn on the plan?", "A", "The first building you come to, on your left, is the education barn, where school groups start their visits.", ["on your left, is the education barn", "education barn"]),
    X(17, "Where is the heron hide on the plan?", "C", "The heron hide is the first building on your left after the corner, so it looks out over the northern end of the lake.", ["The heron hide is the first building on your left", "heron hide"]),
    X(18, "Where is the picnic meadow on the plan?", "D", "Right next to it, further along, is the picnic meadow, where you can eat your lunch, though please keep clear of the reeds.", ["further along, is the picnic meadow", "picnic meadow"]),
    X(19, "Where is the pond-dipping platform on the plan?", "G", "you will see the pond-dipping platform; it sticks out into the water just opposite the barn.", ["just opposite the barn", "pond-dipping platform"]),
    X(20, "Where is the otter screen on the plan?", "F", "The last building before the café, also on your left, is the otter screen, and that is where most people see the otters at dusk, so I'd save it for the end of your visit.", ["The last building before the café", "otter screen"]),
], instruction="Label the plan below. Choose the correct letter, A-H, for each place.", figure=PLAN,
    distractors={"B": ("wrong_scope", "this is where the guide puts the wildflower garden, just beyond the barn, not the building being asked about.", "Just beyond it, at the top corner, you will see the wildflower garden, also on your left; it is at its best in June."),
                 "E": ("wrong_scope", "this is the sensory garden, the first building on the left after the north-east corner, not the place being asked about.", "The sensory garden is the first building on your left, and it was designed with visually impaired visitors in mind."),
                 "H": ("wrong_scope", "this is where the guide puts the gift shop, between the visitor centre and the café, not the place being asked about.", "the gift shop sits between the visitor centre and the café, and it stays open until the last visitors leave")})

# ------------------------------------------------------------------ Part 3: discussion (MC + matching)
P3_TURNS = [
    ("Dr Okafor", "Come in, both of you, and sit down. I've read your draft report on green roofs, and I'd like to talk it through before you submit it."),
    ("Priya", "Thanks for making the time, Dr Okafor."),
    ("Dr Okafor", "Before we get to the draft itself, remind me how you settled on this topic. I thought you were going to study urban beekeeping."),
    ("Marcus", "We were, actually. You suggested it in the first seminar, and we did start reading about it. But then Priya saw the news about the council's new rule that every large new building must have a green roof, and we thought a topic that connects to a real decision would be more useful."),
    ("Priya", "Yes, it felt much more relevant. Finding data was the hard part, though, not the easy part."),
    ("Dr Okafor", "Fair enough. Now, your sample. You measured roof temperatures on only six buildings. That's small, isn't it?"),
    ("Marcus", "We know. We wanted twenty, but only six owners gave us access."),
    ("Dr Okafor", "I wouldn't worry too much. Six is acceptable for a pilot study, as long as you state the limitation clearly in your discussion and don't make big claims."),
    ("Priya", "Should we try to add more roofs before the deadline?"),
    ("Dr Okafor", "No, there isn't time, and rushed data would be worse than a small sample."),
    ("Priya", "The bigger problem was the data loggers. Two of them stopped recording after about a week. Marcus thought a cleaner had moved one, but when we collected it we found the battery had simply run out."),
    ("Marcus", "We should have checked the battery levels more often, honestly."),
    ("Dr Okafor", "And how did you handle the missing readings?"),
    ("Priya", "We nearly left gaps in the graph and said nothing, but then we found that the nearest weather station publishes hourly temperatures, so we used those to estimate the missing values and explained that in the methods section."),
    ("Dr Okafor", "Good. That's honest and sensible. What about the presentation?"),
    ("Marcus", "I wanted to open with a short video of the roof sites, but Priya thinks that would take too long."),
    ("Priya", "Two minutes of video in a ten-minute slot is too much. I'd rather start with a few photographs and keep the video in reserve for questions."),
    ("Dr Okafor", "I agree with Priya. Photographs will make a stronger opening."),
    ("Marcus", "Fine, photographs it is."),
    ("Dr Okafor", "Right, let's go through the draft section by section. In the introduction, you use terms like albedo and thermal mass without explaining them, so a reader outside your field would be lost."),
    ("Priya", "We'll add short definitions. And the literature review?"),
    ("Dr Okafor", "Most of your sources are from before 2010, and this field has moved quickly. Add some recent studies and the section will be much stronger."),
    ("Marcus", "Okay. What did you think of the methods?"),
    ("Dr Okafor", "Probably the best section. It is clearly written, and someone could repeat your study from the description alone."),
    ("Dr Okafor", "The results are where I had most questions. In the third figure, the axes have no labels, so I couldn't tell whether the values were in degrees or in hours."),
    ("Priya", "That's an easy fix. What about the conclusion?"),
    ("Dr Okafor", "It mostly repeats what you already said in the discussion. Cut it down and say something new about what the council should do."),
    ("Dr Okafor", "Don't worry about length, by the way. You are well within the word limit, and the argument in the discussion is easy to follow."),
    ("Priya", "Thank you. We'll send the revised version on Friday."),
]
FEED = {"A": "The argument is hard to follow", "B": "It needs more recent sources", "C": "It should be shorter",
        "D": "It is clear and well organised", "E": "The figures need better labels", "F": "Some terms need defining",
        "G": "It repeats earlier material"}
P3_MC = choice_group("listening_multiple_choice", [
    M(21, "Why did the students change from beekeeping to green roofs?", {"A": "Dr Okafor advised them to do so.", "B": "It linked to a real decision by the council.", "C": "Good data was easier to collect."}, "B",
      "Priya saw the news about the council's new rule that every large new building must have a green roof, and we thought a topic that connects to a real decision would be more useful.",
      ["connects to a real decision", "real decision"],
      "The students say a topic connected to a real council decision would be more useful, which led to the change.",
      {"A": ("contradicted", "Dr Okafor is the person who suggested beekeeping in the first seminar, so the change did not come from her advice.", "You suggested it in the first seminar"),
       "C": ("contradicted", "Priya says finding data was the hard part, so collecting good data was not easier with green roofs.", "Finding data was the hard part, though, not the easy part.")}),
    M(22, "What does Dr Okafor say about the sample of six buildings?", {"A": "It is too small to be of any use.", "B": "It is acceptable if the limit is stated.", "C": "It must grow before the deadline."}, "B",
      "Six is acceptable for a pilot study, as long as you state the limitation clearly in your discussion and don't make big claims.",
      ["Six is acceptable for a pilot study", "It is acceptable"],
      "Dr Okafor calls six acceptable for a pilot study provided the limitation is stated clearly.",
      {"A": ("contradicted", "Dr Okafor says she would not worry too much and calls six acceptable, so she does not say the sample is too small to be of any use.", "I wouldn't worry too much."),
       "C": ("contradicted", "When Priya asks about adding roofs, Dr Okafor says there is no time, so the sample does not have to grow before the deadline.", "No, there isn't time, and rushed data would be worse than a small sample.")}),
    M(23, "What made two of the data loggers stop recording?", {"A": "A cleaner had moved them.", "B": "Their batteries ran out.", "C": "The roofs became too hot."}, "B",
      "when we collected it we found the battery had simply run out.",
      ["the battery had simply run out", "batteries ran out"],
      "After collecting the logger, the students found its battery had simply run out.",
      {"A": ("mentioned_then_changed", "Marcus first thought a cleaner had moved one, but the students found a flat battery when they collected it.", "Marcus thought a cleaner had moved one"),
       "C": ("unsupported", "Nothing in the discussion says the roofs got too hot for the loggers, so this cause is not supported.")}),
    M(24, "How did the students deal with the missing readings?", {"A": "They left gaps and explained why.", "B": "They took the measurements again.", "C": "They estimated them from weather data."}, "C",
      "we found that the nearest weather station publishes hourly temperatures, so we used those to estimate the missing values",
      ["used those to estimate the missing values", "estimated them from weather data"],
      "They used hourly weather station temperatures to estimate the missing values and explained this in the methods.",
      {"A": ("mentioned_then_changed", "Priya says they nearly left gaps and said nothing, but they changed their plan once they found weather station data.", "We nearly left gaps in the graph and said nothing"),
       "B": ("unsupported", "Nobody mentions repeating any measurements, and Dr Okafor has already said there is no time for more data.")}),
    M(25, "How will the students begin their presentation?", {"A": "With a short film of the sites", "B": "With some photographs of the sites", "C": "With a summary of their results"}, "B",
      "I'd rather start with a few photographs and keep the video in reserve for questions.",
      ["start with a few photographs", "photographs of the sites"],
      "Priya prefers to start with photographs, Dr Okafor agrees, and Marcus accepts that photographs it is.",
      {"A": ("mentioned_then_changed", "Marcus wanted to open with a short video, but Priya objects and he accepts photographs instead, keeping the video for questions.", "I wanted to open with a short video of the roof sites"),
       "C": ("unsupported", "No one suggests opening with a summary of results, so this option has no support in the discussion.")}),
], instruction="Choose the correct letter, A, B or C.")
P3_MATCH = matching_group("listening_matching", FEED, [
    X(26, "The introduction", "F", "In the introduction, you use terms like albedo and thermal mass without explaining them, so a reader outside your field would be lost.", ["without explaining them", "introduction"]),
    X(27, "The literature review", "B", "Most of your sources are from before 2010, and this field has moved quickly.", ["Most of your sources are from before 2010", "literature review"]),
    X(28, "The methods section", "D", "Probably the best section. It is clearly written, and someone could repeat your study from the description alone.", ["It is clearly written", "methods"]),
    X(29, "The results section", "E", "In the third figure, the axes have no labels, so I couldn't tell whether the values were in degrees or in hours.", ["the axes have no labels", "results"]),
    X(30, "The conclusion", "G", "It mostly repeats what you already said in the discussion.", ["mostly repeats what you already said", "conclusion"]),
], instruction="What does Dr Okafor say about each part of the students' draft report? Choose FIVE answers from the box and write the correct letter, A-G, next to Questions 26-30.",
    distractors={"A": ("unsupported", "Dr Okafor says the argument in the discussion is easy to follow, so no part of the draft is called hard to follow.", "the argument in the discussion is easy to follow"),
                 "C": ("contradicted", "Dr Okafor says not to worry about length because the draft is well within the word limit, so no section needs shortening for that reason.", "You are well within the word limit")},
    title="Comments on the draft report")

# ------------------------------------------------------------------ Part 4: lecture (note completion)
P4_TURNS = [
    ("Lecturer", "Good afternoon. Today I want to talk about salt marshes, which are often overlooked in discussions of coastal protection, even though they do a remarkable amount of work for very little cost."),
    ("Lecturer", "A salt marsh forms in a sheltered place, typically where a river meets the sea and the water moves slowly enough for fine mud to settle. The first plants to arrive are specialist species such as cord grass, which can survive being covered by salt water twice a day."),
    ("Lecturer", "The stems of cord grass slow the flow of the water, so that sediment is trapped around the roots. Over many years the ground level rises as this material builds up, and that allows other plants to move in and the marsh to grow."),
    ("Lecturer", "So why does this matter? Firstly, flood defence. A study of the Halden Estuary recorded how waves behaved as they crossed a marsh 100 metres wide. They lost up to 50 percent of their height before they reached the sea wall."),
    ("Lecturer", "This has an obvious consequence. A sea wall behind a healthy marsh can be lower, and therefore cheaper to build and to maintain, than a wall that stands alone against the open water."),
    ("Lecturer", "Secondly, carbon storage. Marsh plants take in carbon dioxide, and because the soil is permanently waterlogged, dead material decays very slowly. The carbon stays locked in the mud instead of returning to the air. In the Halden marshes, researchers measured more carbon per hectare than in the nearby plantation of pine trees."),
    ("Lecturer", "Thirdly, wildlife. Marshes act as nurseries for young fish, which shelter among the plants until they are big enough to survive in open water. And every autumn the marsh provides food for thousands of migrating birds on their way south."),
    ("Lecturer", "Unfortunately, marshes are under threat, and the most serious threat is often the sea wall itself. As sea level rises, a marsh would normally move inland, but a wall prevents that. The marsh is squeezed between the water and the wall until it disappears, and this process is known as coastal squeeze."),
    ("Lecturer", "There is, however, a remedy that has been tried at several sites. In managed realignment, engineers deliberately breach the old wall and allow the sea to flood the farmland behind it. Within a few years, new marsh begins to develop, and a new, lower wall is built further inland."),
    ("Lecturer", "Before I go on, a word about method. The figures I have quoted come from long-term monitoring rather than a single visit. Instruments were left on the marsh through several storm seasons, and the readings were checked against records kept by the harbour authority. That matters because one calm week can make a marsh look far less effective, or far more effective, than it really is. When you read any claim about natural flood defences, always ask how long the measurements ran and how many sites were compared."),
    ("Lecturer", "Of course, this is not popular with everyone. Farmers lose land, and compensation has to be negotiated carefully. In the next part of the lecture I'll look at how those negotiations have worked in practice."),
]
P4_LAYOUT = """Salt marshes and coastal protection
Formation
- Marshes form in {31} places, usually where a river meets the sea
- Cord grass stems trap {32} around the roots
Flood defence
- Halden study: waves crossed a marsh {33} metres wide
- Waves lost up to {34} percent of their height
- A sea wall behind a marsh can be {35}
Carbon
- Carbon stays locked in the {36}
- More carbon per hectare than in the nearby {37}
Wildlife
- In autumn the marsh feeds migrating {38}
Threats and solutions
- A wall stops the marsh moving inland: this is called coastal {39}
- Managed realignment: the sea is allowed to flood {40}"""
P4 = completion("note_completion", P4_LAYOUT, [
    I(31, "sheltered", "A salt marsh forms in a sheltered place, typically where a river meets the sea", traps=[T("slow", "wrong_detail", "Slow describes the water movement later in the sentence, but the gap needs the word that describes the kind of place where marshes form.")]),
    I(32, "sediment", "The stems of cord grass slow the flow of the water, so that sediment is trapped around the roots.", traps=[T("water", "wrong_detail", "Water is what the stems slow down, and it is not what gets trapped around the roots.")]),
    I(33, "100", "recorded how waves behaved as they crossed a marsh 100 metres wide.", traps=[T("50", "wrong_detail", "The figure 50 is the percentage of wave height lost, not the width of the marsh in metres.")]),
    I(34, "50", "They lost up to 50 percent of their height before they reached the sea wall.", traps=[T("100", "wrong_detail", "The figure 100 is the width of the marsh in metres, while the gap asks for the percentage of wave height lost.")], variants=[{"text": "fifty", "kind": "number_format"}]),
    I(35, "lower", "A sea wall behind a healthy marsh can be lower, and therefore cheaper to build and to maintain", traps=[T("cheaper", "wrong_detail", "Cheaper is the result the lecturer adds afterwards, and the gap needs the word describing the wall itself.")]),
    I(36, "mud", "The carbon stays locked in the mud instead of returning to the air.", traps=[T("air", "wrong_detail", "Air is where the carbon would go if it were released, not where it stays locked.")]),
    I(37, "plantation", "researchers measured more carbon per hectare than in the nearby plantation of pine trees.", traps=[T("pine", "wrong_detail", "Pine describes the trees in the plantation, but the notes ask for the kind of place that the marsh is compared with.")]),
    I(38, "birds", "every autumn the marsh provides food for thousands of migrating birds on their way south.", traps=[T("fish", "wrong_detail", "Fish are the young animals that shelter in the marsh, not the migrating animals that feed there in autumn.")]),
    I(39, "squeeze", "The marsh is squeezed between the water and the wall until it disappears, and this process is known as coastal squeeze.", traps=[T("wall", "wrong_detail", "The wall causes the problem, but the process the lecturer names is a different word that follows coastal.")]),
    I(40, "farmland", "engineers deliberately breach the old wall and allow the sea to flood the farmland behind it.", traps=[T("wall", "wrong_detail", "The old wall is what the engineers breach, while the notes ask what the sea is allowed to flood.")]),
], words=1, number_ok=True, instruction="Complete the notes below.")

VOICES_1 = {"Receptionist": {"gender": F, "rate": 0.95, "pitch": 1.1}, "Caller": {"gender": MALE, "rate": 0.95, "pitch": 0.9}}
VOICES_2 = {"Guide": {"gender": MALE, "rate": 0.92, "pitch": 1.0}}
VOICES_3 = {"Dr Okafor": {"gender": F, "rate": 0.92, "pitch": 0.95}, "Priya": {"gender": F, "rate": 1.0, "pitch": 1.2},
            "Marcus": {"gender": MALE, "rate": 1.0, "pitch": 0.9}}
VOICES_4 = {"Lecturer": {"gender": F, "rate": 0.9, "pitch": 1.0}}

TEST = {"id": "ielts-lis-t01", "module": "listening", "title": "IELTS Listening practice test 1",
        "variant": "Academic and General Training (same Listening test)",
        "parts": [
            {"part": 1, "title": "Part 1: Joining a leisure centre", "context": "You will hear a telephone conversation between a new resident and a leisure centre receptionist.", "turns": P1_TURNS, "voices": VOICES_1, "groups": [P1]},
            {"part": 2, "title": "Part 2: Welcome talk at a wetland centre", "context": "You will hear a warden giving a welcome talk to visitors at a wetland centre.", "turns": P2_TURNS, "voices": VOICES_2, "groups": [P2_MC, P2_MAP]},
            {"part": 3, "title": "Part 3: Feedback on a draft report", "context": "You will hear two students discussing their draft report with their tutor.", "turns": P3_TURNS, "voices": VOICES_3, "groups": [P3_MC, P3_MATCH]},
            {"part": 4, "title": "Part 4: Salt marshes and coastal protection", "context": "You will hear part of a university lecture about salt marshes.", "turns": P4_TURNS, "voices": VOICES_4, "groups": [P4]},
        ]}
