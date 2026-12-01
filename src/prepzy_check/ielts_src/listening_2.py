"""Original IELTS-style Listening practice test 2 (all names, places and figures are invented)."""
import re

from prepzy_check.ielts_tests import I, M, T, X, choice_group, completion, matching_group

F, MALE = "female", "male"


def gaps(line: str) -> str:
    return re.sub(r"\{(\d+)\}", r"(\1) ____", line)


# ------------------------------------------------------------------ Part 1: table completion
P1_TURNS = [
    ("Receptionist", "Harbour Arts Centre, good afternoon."),
    ("Caller", "Hello. I saw your leaflet about the weekend courses and I'd like to check a few things before I book, please."),
    ("Receptionist", "Of course. Which course are you interested in?"),
    ("Caller", "I'm not sure yet. I'd like to try pottery, but I might do something else as well. How much is the pottery course?"),
    ("Receptionist", "The pottery course is on Saturday mornings. It's £65. Hold on, that price includes the glazing for the advanced group. The beginners' course is £60."),
    ("Caller", "That's fine, I'm a complete beginner. Do I need to bring anything?"),
    ("Receptionist", "We provide the clay, but please bring an apron, because it gets very messy."),
    ("Caller", "Good to know. What about photography? The leaflet says Saturday afternoon, I think."),
    ("Receptionist", "It did, but that's changed. It's on Sunday mornings now, and the price is £35. We can lend you a camera if you don't have one, but you must bring a memory card."),
    ("Caller", "I've got both, so that's no problem. And what's the printmaking course like?"),
    ("Receptionist", "That one is on Fridays and costs £52. It takes place in the print room, which is on the second floor, so if you have difficulty with stairs, there is a lift beside the café."),
    ("Caller", "Thanks. Is there anything on in the afternoon on Sundays?"),
    ("Receptionist", "Yes, watercolour, which is £28. You buy your own paints, but paper is provided free."),
    ("Caller", "Lovely. Are there any discounts?"),
    ("Receptionist", "Students don't get a reduction, I'm afraid, but people over sixty get 10 per cent off any course. And if you book two courses together, you get a free coffee voucher."),
    ("Caller", "I'm not that old yet! When do I have to book by?"),
    ("Receptionist", "Bookings used to close on 14 February, but we've extended the deadline to 28 February because of the bad weather."),
    ("Caller", "Great. Who should I ask for when I come in to pay?"),
    ("Receptionist", "Ask for Ms Delacroix. That's D-E-L-A-C-R-O-I-X. She looks after all the course bookings."),
    ("Caller", "And where's the best place to park? I don't want to be late on the first day."),
    ("Receptionist", "The Mill Lane car park is usually full at weekends, so try Harbour Street instead. It's only a two-minute walk away, and it's cheaper too."),
    ("Caller", "Thank you very much. You've been really helpful."),
]
P1_LAYOUT = """Harbour Arts Centre: weekend courses
Course | Day | Cost | Extra information
Pottery | Saturday | {1} | bring an {2}
Photography | {3} | £35 | you must bring a {4}
Printmaking | Friday | £52 | held in the {5}
Watercolour | Sunday | £28 | {6} is provided free

Over-sixties discount: {7} per cent off
Booking deadline: {8}
Ask for: Ms {9}
Best car park: {10}"""
P1 = completion("table_completion", P1_LAYOUT, [
    I(1, "£60", "The beginners' course is £60.", variants=[{"text": "60", "kind": "number_format"}], traps=[T("£65", "mentioned_then_changed", "£65 is the first price the receptionist mentions, but it covers the advanced group, and the beginners' price is different.")]),
    I(2, "apron", "We provide the clay, but please bring an apron, because it gets very messy.", traps=[T("clay", "wrong_detail", "The centre provides the clay, so it is not something the caller has to bring.")]),
    I(3, "Sunday", "It's on Sunday mornings now, and the price is £35.", traps=[T("Saturday", "mentioned_then_changed", "Saturday is the day on the old leaflet, but the receptionist says the photography course has moved to a different day.")]),
    I(4, "memory card", "We can lend you a camera if you don't have one, but you must bring a memory card.", traps=[T("camera", "wrong_detail", "The centre can lend a camera, so the thing a student must bring is the other item.")]),
    I(5, "print room", "It takes place in the print room, which is on the second floor", traps=[T("second floor", "wrong_detail", "The second floor says where the room is, but the gap asks for the name of the room where the course is held.")]),
    I(6, "paper", "You buy your own paints, but paper is provided free.", traps=[T("paints", "wrong_detail", "Students buy their own paints, so paints are not the thing that the centre provides free.")]),
    I(7, "10", "people over sixty get 10 per cent off any course.", variants=[{"text": "ten", "kind": "number_format"}], traps=[T("coffee voucher", "wrong_detail", "The free coffee voucher is for booking two courses together, not the discount for people over sixty.")]),
    I(8, "28 February", "Bookings used to close on 14 February, but we've extended the deadline to 28 February because of the bad weather.", traps=[T("14 February", "mentioned_then_changed", "14 February was the old closing date, but the receptionist says the deadline has been extended to a later one.")]),
    I(9, "Delacroix", "Ask for Ms Delacroix.", traps=[T("Delacroy", "spelling", "Delacroy replaces the last letters of the name that the receptionist spells out as D-E-L-A-C-R-O-I-X.")]),
    I(10, "Harbour Street", "The Mill Lane car park is usually full at weekends, so try Harbour Street instead.", traps=[T("Mill Lane", "mentioned_then_changed", "Mill Lane is usually full at weekends, so the receptionist recommends a different car park.")]),
], words=2, number_ok=True, instruction="Complete the table and notes below.")

# ------------------------------------------------------------------ Part 2: monologue (plan + sentences)
P2_TURNS = [
    ("Curator", "Welcome to the Eastgate Maritime Museum. I'm Helen, one of the curators, and I'd like to give you a quick orientation before you explore on your own. We reopened last month after a long refit, so some things have moved."),
    ("Curator", "When you come in through the main entrance, you are standing at the bottom of the plan on the back of your ticket, and the atrium is straight ahead of you. Everything is arranged around it."),
    ("Curator", "The first room on your left as you walk into the atrium is the cinema, which shows a short film about the harbour every half hour. Beyond the cinema, in the north-west corner, is the navigation room, where you can try plotting a course with old instruments."),
    ("Curator", "On the opposite side of the atrium, directly across from the cinema, is the children's workshop, which is open at weekends and in the school holidays. Beyond the workshop, in the north-east corner, you will find the ship models gallery, which is our largest collection."),
    ("Curator", "Straight ahead, at the far end of the atrium, a door leads to the temporary exhibition hall, where the current exhibition is about lighthouses. The shop is to the right of the main entrance, and the cloakroom is to the left."),
    ("Curator", "Now a few practical points. Our audio guide is available in six languages, and you can borrow one at the desk for a small deposit. If you would rather have a person, our volunteer guides can be recognised by their blue badges, and they are glad to answer questions."),
    ("Curator", "A word about entry. We used to offer free entry on the first Saturday of each month, but since the refit it is the first Sunday instead, which turned out to be much better for families. On other days there is a charge, though children under five are always free."),
    ("Curator", "Some of you will want to know what the most valuable object in the building is. It is a chronometer made in 1760, which is kept in a glass case in the navigation room. It was lost for many years before it was found in a private collection."),
    ("Curator", "If you need a rest at any point, the café on the ground floor serves lunch until two o'clock, and there are quiet seats on every landing. Lifts serve all floors, and wheelchairs can be borrowed free of charge at the desk. Your ticket also lets you come back as often as you like within a week, so there is no need to try to see everything today."),
    ("Curator", "Finally, please remember that photography is welcome in most galleries, but you are not allowed to use flash, because bright light damages the old paper and textiles. If you want to take a better picture, there is a special viewing area in the models gallery."),
    ("Curator", "I hope you enjoy your visit, and please ask any of us if you need help finding your way around."),
]
FPLAN = {"type": "plan", "alt": "Floor plan of the Eastgate Maritime Museum. The entrance is at the bottom, with a central atrium straight ahead. Rooms A and B are on the west side, C and D on the east side, E at the north end, and F and G beside the entrance.",
         "caption": "Floor plan of the museum",
         "spec": {"width": 560, "height": 340,
                  "places": [
                      {"x": 190, "y": 110, "w": 180, "h": 140, "name": "Atrium"},
                      {"x": 230, "y": 262, "w": 100, "h": 50, "name": "Entrance hall"},
                      {"x": 20, "y": 28, "w": 150, "h": 100, "letter": "A"},
                      {"x": 20, "y": 150, "w": 150, "h": 100, "letter": "B"},
                      {"x": 390, "y": 28, "w": 150, "h": 100, "letter": "C"},
                      {"x": 390, "y": 150, "w": 150, "h": 100, "letter": "D"},
                      {"x": 190, "y": 20, "w": 180, "h": 74, "letter": "E"},
                      {"x": 350, "y": 268, "w": 120, "h": 46, "letter": "F"},
                      {"x": 90, "y": 268, "w": 120, "h": 46, "letter": "G"}],
                  "marks": [{"x": 280, "y": 334, "text": "Main entrance"}]}}
ROOMS = {c: f"Room {c} on the plan" for c in "ABCDEFG"}
P2_PLAN = matching_group("map_labelling", ROOMS, [
    X(11, "Where is the cinema on the plan?", "B", "The first room on your left as you walk into the atrium is the cinema, which shows a short film about the harbour every half hour.", ["The first room on your left as you walk into the atrium", "cinema"]),
    X(12, "Where is the navigation room on the plan?", "A", "Beyond the cinema, in the north-west corner, is the navigation room, where you can try plotting a course with old instruments.", ["in the north-west corner, is the navigation room", "navigation room"]),
    X(13, "Where is the children's workshop on the plan?", "D", "On the opposite side of the atrium, directly across from the cinema, is the children's workshop, which is open at weekends and in the school holidays.", ["directly across from the cinema, is the children's workshop", "children's workshop"]),
    X(14, "Where is the ship models gallery on the plan?", "C", "Beyond the workshop, in the north-east corner, you will find the ship models gallery, which is our largest collection.", ["in the north-east corner, you will find the ship models gallery", "ship models gallery"]),
    X(15, "Where is the temporary exhibition hall on the plan?", "E", "Straight ahead, at the far end of the atrium, a door leads to the temporary exhibition hall, where the current exhibition is about lighthouses.", ["at the far end of the atrium, a door leads to the temporary exhibition hall", "temporary exhibition hall"]),
], instruction="Label the plan below. Choose the correct letter, A-G, for each room.", figure=FPLAN,
    distractors={"F": ("wrong_scope", "this is the position the curator gives to the shop, to the right of the main entrance, so it is not the room being asked about.", "The shop is to the right of the main entrance, and the cloakroom is to the left."),
                 "G": ("wrong_scope", "this is the position the curator gives to the cloakroom, to the left of the main entrance, so it is not the room being asked about.", "The shop is to the right of the main entrance, and the cloakroom is to the left.")})
P2_LAYOUT = """The audio guide is available in six {16}.
Volunteer guides wear {17} badges.
Entry is free on the first {18} of each month.
The most valuable object is a {19} made in 1760.
Visitors must not use {20} when taking photographs."""
P2_SENT = completion("listening_sentence_completion", P2_LAYOUT, [
    I(16, "languages", "Our audio guide is available in six languages, and you can borrow one at the desk for a small deposit.", traps=[T("deposit", "wrong_detail", "A deposit is what you pay to borrow a guide, but the gap asks what the guide is available in six of.")]),
    I(17, "blue", "our volunteer guides can be recognised by their blue badges, and they are glad to answer questions.", traps=[T("volunteer", "wrong_detail", "Volunteer already appears in the sentence, so the gap needs the colour of the badges.")]),
    I(18, "Sunday", "it is the first Sunday instead, which turned out to be much better for families.", traps=[T("Saturday", "mentioned_then_changed", "Saturday was the old free day before the refit, but the curator says the free day is now a different one.")]),
    I(19, "chronometer", "It is a chronometer made in 1760, which is kept in a glass case in the navigation room.", traps=[T("instrument", "paraphrase", "Instrument is a general word for the object, but the curator names it more precisely as the item in the glass case.")]),
    I(20, "flash", "you are not allowed to use flash, because bright light damages the old paper and textiles.", traps=[T("light", "wrong_detail", "Bright light is the reason given for the rule, whereas the gap needs the kind of photography that is banned.")]),
], words=1, number_ok=False, instruction="Complete the sentences below.")

# ------------------------------------------------------------------ Part 3: discussion (MC + short answer)
P3_TURNS = [
    ("Mr Lindqvist", "Hello, Chloe, hello, Dev. Let's talk about your project on language-learning apps. Tell me where you've got to."),
    ("Chloe", "We've decided to survey first-year students. We picked them because they've just arrived and are still deciding how to study, so their app habits are fresh and still forming."),
    ("Dev", "Admittedly, they're also easy to reach through the residence office, but that wasn't the main reason."),
    ("Mr Lindqvist", "That makes sense. How did the questionnaire go in the pilot?"),
    ("Dev", "Not brilliantly. The first draft had 20 questions, but the one about daily use only offered yes or no, so we had no way of showing how long students actually spent on the apps."),
    ("Chloe", "It wasn't too long, though. We timed it at about eight minutes. And the wording was fine, because everyone in the pilot group understood it."),
    ("Mr Lindqvist", "Then fix the scale. I'd suggest cutting it to 12 questions, but keep the time question and give it a scale in minutes."),
    ("Dev", "Okay. And what about the sample?"),
    ("Mr Lindqvist", "Aim for at least a hundred responses, but spread them across several departments rather than taking everyone from the Languages department. Otherwise your results will only describe language students."),
    ("Chloe", "Should we wait until after the exams to make it easier to get responses?"),
    ("Mr Lindqvist", "No, that would be too late for your deadline. Start in November."),
    ("Dev", "We first thought we'd hand out paper copies at the end of lectures."),
    ("Chloe", "But that would take far too long to type up, so now we're going to put it online and ask the student union to include the link in its newsletter."),
    ("Mr Lindqvist", "Sensible. Who will analyse the data?"),
    ("Dev", "I will. Chloe thinks a spreadsheet would be enough, but I'd rather use the free statistics package that the library offers, because it can run the tests we need."),
    ("Mr Lindqvist", "Good. And for the presentation, I've booked you a slot at the end of the term."),
    ("Chloe", "We asked for Room 204, but I heard it's already taken."),
    ("Mr Lindqvist", "Yes, so you're in Lecture Theatre B instead. It holds more people, which is better. And remember, you must hand in a one-page summary the day before, so that I can read it in advance."),
    ("Dev", "Right. So what should we do first?"),
    ("Mr Lindqvist", "Next week, test your revised questionnaire on a small group of five or six people. Don't launch it until you've seen whether the new time question works."),
    ("Chloe", "Okay. We'll do that on Tuesday, and then send you the final version."),
    ("Mr Lindqvist", "One more thing. Keep a log of every change you make to the questionnaire, with the date and the reason. When you write the methods section you will need to explain why the final version differs from the first draft, and it is much easier if you have kept notes along the way."),
    ("Dev", "Good idea. We'll keep a shared document, and I'll record how long each person in the pilot group takes to complete it."),
    ("Mr Lindqvist", "Excellent. I look forward to seeing how it turns out."),
]
P3_MC = choice_group("listening_multiple_choice", [
    M(21, "Why did the students choose first-year students for their survey?", {"A": "They are convenient to contact.", "B": "Their study habits are still developing.", "C": "They volunteered to take part."}, "B",
      "We picked them because they've just arrived and are still deciding how to study, so their app habits are fresh and still forming.",
      ["app habits are fresh and still forming", "study habits are still developing"],
      "Chloe says first-years are still deciding how to study, so their habits are still forming.",
      {"A": ("partial_match", "Dev admits first-years are convenient to contact through the residence office, but he says that was not the main reason for the choice.", "but that wasn't the main reason"),
       "C": ("unsupported", "No one says the first-year students offered to take part, so this reason has no support in the discussion.")}),
    M(22, "What was wrong with the first draft of the questionnaire?", {"A": "It took too long to finish.", "B": "It gave no way to show time spent on apps.", "C": "Its wording confused the pilot group."}, "B",
      "the one about daily use only offered yes or no, so we had no way of showing how long students actually spent on the apps.",
      ["no way of showing how long students actually spent", "no way to show time spent"],
      "The daily use question offered only yes or no, so it could not show how long students used apps.",
      {"A": ("contradicted", "Chloe says it was not too long, because they timed it at about eight minutes, so length was not the problem.", "It wasn't too long, though."),
       "C": ("contradicted", "Chloe says the wording was fine because everyone in the pilot group understood it, so confusion was not the fault.", "the wording was fine, because everyone in the pilot group understood it")}),
    M(23, "What advice does Mr Lindqvist give about the sample?", {"A": "Include students from several departments.", "B": "Use only students of the Languages department.", "C": "Delay the survey until after the exams."}, "A",
      "Aim for at least a hundred responses, but spread them across several departments rather than taking everyone from the Languages department.",
      ["spread them across several departments", "students from several departments"],
      "Mr Lindqvist tells them to spread responses across several departments rather than use one department.",
      {"B": ("contradicted", "Mr Lindqvist warns against taking everyone from the Languages department, because the results would then describe only language students.", "rather than taking everyone from the Languages department"),
       "C": ("contradicted", "When Chloe asks about waiting until after the exams, Mr Lindqvist says that would be too late for their deadline.", "No, that would be too late for your deadline.")}),
    M(24, "How will the students collect their responses?", {"A": "On paper after lectures", "B": "Through a link in a newsletter", "C": "By phoning students at home"}, "B",
      "now we're going to put it online and ask the student union to include the link in its newsletter.",
      ["include the link in its newsletter", "a link in a newsletter"],
      "Chloe says they will put the questionnaire online and ask the student union to share the link in its newsletter.",
      {"A": ("mentioned_then_changed", "Handing out paper copies was the first idea, but Chloe says it would take far too long to type up, so they chose another method.", "We first thought we'd hand out paper copies at the end of lectures."),
       "C": ("unsupported", "Nobody mentions phoning students, so this method has no support anywhere in the discussion.")}),
    M(25, "What will the students do next week?", {"A": "Practise giving their presentation", "B": "Try out the new questionnaire on a few people", "C": "Analyse the first set of results"}, "B",
      "Next week, test your revised questionnaire on a small group of five or six people.",
      ["test your revised questionnaire on a small group", "Try out the new questionnaire on a few people"],
      "Mr Lindqvist tells them to test the revised questionnaire on a small group next week.",
      {"A": ("unsupported", "The presentation is booked for the end of term, and no one mentions rehearsing it next week.")  ,
       "C": ("contradicted", "Mr Lindqvist says not to launch the survey until the new time question has been tested, so there are no results to analyse yet.", "Don't launch it until you've seen whether the new time question works.")}),
], instruction="Choose the correct letter, A, B or C.")
P3_LAYOUT = """Which month will the main survey begin? {26}
How many questions should the final questionnaire have? {27}
What will Dev use to analyse the data? {28}
Where will the final presentation take place? {29}
What must the students hand in the day before? {30}"""
P3_SHORT = completion("listening_short_answer", P3_LAYOUT, [
    I(26, "November", "No, that would be too late for your deadline. Start in November.", traps=[T("exams", "wrong_detail", "The exams are the time Chloe suggests waiting for, which Mr Lindqvist rejects, and the gap asks for the month they will begin.")]),
    I(27, "12", "I'd suggest cutting it to 12 questions, but keep the time question and give it a scale in minutes.", variants=[{"text": "twelve", "kind": "number_format"}], traps=[T("20", "mentioned_then_changed", "20 is the length of the first draft, which Mr Lindqvist suggests cutting down to a shorter final questionnaire.")]),
    I(28, "statistics package", "I'd rather use the free statistics package that the library offers, because it can run the tests we need.", traps=[T("spreadsheet", "mentioned_then_changed", "Chloe thinks a spreadsheet would be enough, but Dev says he prefers a different tool because it can run the tests they need.")]),
    I(29, "Lecture Theatre B", "Yes, so you're in Lecture Theatre B instead.", traps=[T("Room 204", "mentioned_then_changed", "Room 204 is the room the students asked for, but Mr Lindqvist says it is taken and gives them a different venue.")]),
    I(30, "one-page summary", "you must hand in a one-page summary the day before, so that I can read it in advance.", aliases=["a one-page summary"], traps=[T("final version", "wrong_detail", "The final version is what Chloe says the students will send to Mr Lindqvist after testing, not what they hand in the day before the presentation.")]),
], words=3, number_ok=True, instruction="Answer the questions below.")

# ------------------------------------------------------------------ Part 4: lecture (flow chart + sentences)
P4_TURNS = [
    ("Lecturer", "Today's lecture is about natural indigo, the blue dye that has been used for centuries, and I'm going to describe how it is made in the village of Kolo, which I visited last year."),
    ("Lecturer", "The process begins with harvesting. Workers cut the leaves of the indigo plant at dawn, because the leaves contain the most dye in the cool of the morning, and they pack them tightly into large stone tanks."),
    ("Lecturer", "Next, the tanks are filled with water and the leaves are left to ferment for about a day. The surprising thing is that the leaves themselves are not blue. The colour only appears later, when the liquid meets the air."),
    ("Lecturer", "After fermentation, the yellow-green liquid is drained into a second tank. Here, workers beat the liquid with wooden paddles for several hours. This adds air, and as the oxygen reacts, the liquid slowly turns a deep blue."),
    ("Lecturer", "Once the colour has developed, lime is added to the tank. This makes the particles of dye clump together and sink, so that they settle on the bottom as a thick blue sediment."),
    ("Lecturer", "The water is then drained off, and the sediment is scooped out and pressed into small cakes. The cakes are left in the sun to dry, and in this form the dye can be stored for years or sold to textile workers."),
    ("Lecturer", "Now, why does this matter today? The dye is best known for colouring denim, and for much of the twentieth century almost all denim was dyed with synthetic chemicals. In Kolo, natural production fell sharply after 1990, when the cheaper synthetic version arrived in the local markets."),
    ("Lecturer", "The plant itself grows best in tropical climates, which is why production has always been concentrated in a few regions. A drought in a single year can reduce the whole harvest, and that makes the price of natural dye unstable."),
    ("Lecturer", "There is also an environmental side to the story. The used liquid from the tanks cannot simply be poured into the river, because it would harm the fish. The cooperative therefore passes it through a series of shallow ponds planted with reeds, which clean the water before it leaves the village, and the villagers regularly test it to be sure."),
    ("Lecturer", "In recent years, though, a village cooperative has revived the craft. It now sells mainly to fashion designers who want a dye with a story, and who are willing to pay far more for it than a factory would."),
    ("Lecturer", "The cooperative also runs a workshop, and visitors can book a place to learn the whole process, from the first stone tank to the final drying of the cakes. Many of them tell me it changed how they look at their own jeans."),
    ("Lecturer", "To finish, I would like you to think about a question. If natural indigo is so much more expensive, who is it really for? We'll discuss that in the seminar. Thank you."),
]
FLOW_LINES = ["Leaves are cut at dawn and packed into stone {31}",
              "Tanks are filled with water and the leaves {32} for about a day",
              "The liquid is drained into a second tank and workers {33} it with paddles",
              "{34} is added so the dye particles sink",
              "The blue sediment is pressed into {35} and left to dry in the sun"]
P4_FLOW = completion("flowchart_completion", "\n".join(FLOW_LINES), [
    I(31, "tanks", "they pack them tightly into large stone tanks.", traps=[T("leaves", "wrong_detail", "The leaves are what is packed into the stone containers, so they cannot also be the containers the gap asks for.")]),
    I(32, "ferment", "the tanks are filled with water and the leaves are left to ferment for about a day.", traps=[T("water", "wrong_detail", "Water is what fills the tank, and the gap asks what the leaves are left to do for a day.")]),
    I(33, "beat", "workers beat the liquid with wooden paddles for several hours.", variants=[], traps=[T("paddles", "wrong_detail", "Paddles are the tool workers use, while the gap asks for the action they perform on the liquid.")]),
    I(34, "Lime", "Once the colour has developed, lime is added to the tank.", traps=[T("oxygen", "wrong_detail", "Oxygen reacts with the liquid to produce the blue colour earlier, but it is not what is added so the dye particles sink.")]),
    I(35, "cakes", "the sediment is scooped out and pressed into small cakes.", traps=[T("sediment", "wrong_detail", "Sediment is what is being pressed, so it cannot be the shape it is pressed into.")]),
], words=1, number_ok=False, instruction="Complete the flow chart below.",
    figure={"type": "flow", "title": "Making natural indigo in Kolo", "boxes": [gaps(x) for x in FLOW_LINES],
            "alt": "Flow chart of five steps for making indigo: leaves packed into tanks, fermented in water, liquid beaten in a second tank, lime added, sediment pressed into cakes and dried."})
P4_LAYOUT = """Indigo dye is best known for colouring {36}.
Natural production in Kolo fell sharply after {37}.
The indigo plant grows best in {38} climates.
The cooperative now sells mainly to {39} designers.
Visitors can book a {40} to learn the whole process."""
P4_SENT = completion("listening_sentence_completion", P4_LAYOUT, [
    I(36, "denim", "The dye is best known for colouring denim, and for much of the twentieth century almost all denim was dyed with synthetic chemicals.", traps=[T("chemicals", "wrong_detail", "Synthetic chemicals are what most denim was dyed with for much of the twentieth century, not the material that natural indigo is best known for colouring.")]),
    I(37, "1990", "In Kolo, natural production fell sharply after 1990, when the cheaper synthetic version arrived in the local markets.", traps=[T("twentieth", "wrong_detail", "The twentieth century is the period when most denim was dyed synthetically, whereas the gap needs the year after which production in Kolo fell.")]),
    I(38, "tropical", "The plant itself grows best in tropical climates, which is why production has always been concentrated in a few regions.", traps=[T("cool", "wrong_detail", "Cool describes the early morning when leaves are cut, not the kind of climate in which the plant grows best.")]),
    I(39, "fashion", "It now sells mainly to fashion designers who want a dye with a story", traps=[T("textile", "wrong_detail", "Textile workers are the people who buy the dried cakes in storage, not the designers to whom the cooperative sells mainly now.")]),
    I(40, "workshop", "The cooperative also runs a workshop, and visitors can book a place to learn the whole process", traps=[T("seminar", "wrong_detail", "The seminar is where the lecture's closing question will be discussed, whereas visitors book a place on the cooperative's own activity.")]),
], words=1, number_ok=True, instruction="Complete the sentences below.")

VOICES_1 = {"Receptionist": {"gender": F, "rate": 0.95, "pitch": 1.05}, "Caller": {"gender": MALE, "rate": 0.95, "pitch": 0.95}}
VOICES_2 = {"Curator": {"gender": F, "rate": 0.92, "pitch": 1.0}}
VOICES_3 = {"Mr Lindqvist": {"gender": MALE, "rate": 0.92, "pitch": 0.85}, "Chloe": {"gender": F, "rate": 1.0, "pitch": 1.15},
            "Dev": {"gender": MALE, "rate": 1.0, "pitch": 1.0}}
VOICES_4 = {"Lecturer": {"gender": MALE, "rate": 0.9, "pitch": 0.95}}

TEST = {"id": "ielts-lis-t02", "module": "listening", "title": "IELTS Listening practice test 2",
        "variant": "Academic and General Training (same Listening test)",
        "parts": [
            {"part": 1, "title": "Part 1: Weekend courses at an arts centre", "context": "You will hear a telephone conversation about weekend courses at an arts centre.", "turns": P1_TURNS, "voices": VOICES_1, "groups": [P1]},
            {"part": 2, "title": "Part 2: Orientation at a maritime museum", "context": "You will hear a curator giving a short orientation talk at a museum.", "turns": P2_TURNS, "voices": VOICES_2, "groups": [P2_PLAN, P2_SENT]},
            {"part": 3, "title": "Part 3: Planning a survey project", "context": "You will hear two students discussing their project with their tutor.", "turns": P3_TURNS, "voices": VOICES_3, "groups": [P3_MC, P3_SHORT]},
            {"part": 4, "title": "Part 4: Natural indigo dye", "context": "You will hear part of a lecture about how natural indigo is made.", "turns": P4_TURNS, "voices": VOICES_4, "groups": [P4_FLOW, P4_SENT]},
        ]}
