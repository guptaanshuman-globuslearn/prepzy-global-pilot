"""Original IELTS-style Academic Reading practice test 1 (all studies, names and figures are invented)."""
from prepzy_check.ielts_tests import I, M, T, TF, X, choice_group, completion, matching_group, tf_group

# =================================================================== Passage 1
P1_PARAS = [
    (None, "For most of the twentieth century, the River Lenne was managed with a single purpose: to carry water away from farmland as fast as possible. Engineers straightened its bends, deepened its channel and built embankments along both banks. The result was a river that behaved like a pipe. Older residents still remember the summer of 1976, when the water at Marrow fell so low that children could walk across the riverbed. After heavy rain, water raced downstream and flooded the town of Marrow, forty kilometres from the source, while in dry summers the channel shrank to a thin, warm trickle in which few fish could survive."),
    (None, "In 2009 a group of landowners, ecologists and local councillors formed the Lenne Valley Partnership to try a different approach. Rather than building higher embankments, they proposed to let the river reconnect with its floodplain, the flat land on either side of it, so that high water could spread out and drain slowly. The idea was controversial. Several farmers feared that they would lose their best fields, and the town council worried about the cost of a scheme that had never been tried in the region."),
    (None, "The Partnership began with a modest experiment on a 3-kilometre stretch near the village of Aldwick. Contractors removed the embankments, and the straightened channel was allowed to wander again. Fallen trees were left in the water instead of being cleared away, and gravel was added to create shallow riffles where fish could spawn. Within two years, the number of young trout counted in the experimental stretch had risen from 12 to 94 per 100 square metres. Birdwatchers reported that kingfishers, which had not nested on the river for decades, returned to the banks near the village. Elsewhere on the stretch, otter tracks were recorded for the first time in living memory."),
    (None, "The effects on flooding were harder to measure, because large floods are rare. However, in the winter of 2015 an exceptional storm brought the highest river levels for thirty years. Monitors at Marrow recorded that the flood peak arrived two hours later than it would have done before the project, and it was 15 centimetres lower. This was a modest change, but it gave residents extra time to move belongings from basements, and the town escaped serious damage for the first time in a generation. Engineers caution that one storm cannot prove how the scheme will perform in every future flood."),
    (None, "Not everyone was convinced. Farmers on the restored stretch lost around 40 hectares of grazing, and although the Partnership paid compensation, some argued that the sums did not reflect the long-term value of the land. A survey carried out in 2016 found that residents of the valley were divided: half thought the project had been worth the cost, a quarter disagreed, and the rest had no opinion. Several farmers who were at first hostile have since changed their minds, partly because the wetter fields now attract wading birds and walkers who spend money in the village shop."),
    (None, "The Partnership has since extended the work to a further 11 kilometres of the river. Where possible, it now uses a lighter-touch method called \"process-led restoration\", in which engineers do the minimum necessary and let the river itself reshape the channel over time. This is cheaper than digging, and the results often look more natural. But it requires patience, and landowners must accept that the river will move. The Partnership acknowledges that in some places, such as the centre of Marrow, there is simply no room for the river to roam, and traditional flood walls will always be needed there."),
    (None, "Looking ahead, the Partnership's main challenge is money. Most of the early work was funded by a three-year grant, which has now ended. The project leaders hope that the savings in flood damage will persuade insurers to contribute, but this has not yet happened. In the meantime, volunteers carry out much of the monitoring, counting fish and measuring water levels at weekends. The Partnership has also begun to train local schoolchildren to collect samples, which it hopes will build support among the next generation of residents and keep the valley's long-term experiment alive. Visitors have noticed the difference, too: the restored stretch is now a popular place for walking, and the village has begun to hold a small festival there each spring."),
]
P1_TF = tf_group("tfng", [
    TF(1, "Before the Partnership was formed, the Lenne had been altered so that water would leave the land more quickly.", "true",
       "Engineers straightened its bends, deepened its channel and built embankments along both banks.",
       link=["Engineers straightened its bends, deepened its channel", "altered so that water would leave the land more quickly"]),
    TF(2, "All of the landowners in the valley supported the Partnership's proposal from the start.", "false",
       "Several farmers feared that they would lose their best fields, and the town council worried about the cost of a scheme that had never been tried in the region.",
       flip=["supported the Partnership's proposal", "feared that they would lose"]),
    TF(3, "The experiment near Aldwick was sited there because the stretch contained the town's oldest bridge.", "not_given",
       "The Partnership began with a modest experiment on a 3-kilometre stretch near the village of Aldwick.",
       topic=["The Partnership began with a modest experiment on a 3-kilometre stretch near the village of Aldwick."], absent=["bridge"]),
    TF(4, "The young trout population in the experimental stretch grew considerably in the first two years.", "true",
       "Within two years, the number of young trout counted in the experimental stretch had risen from 12 to 94 per 100 square metres.",
       link=["had risen from 12 to 94 per 100 square metres", "grew considerably"]),
    TF(5, "The flood peak at Marrow in 2015 was higher than it would have been without the project.", "false",
       "Monitors at Marrow recorded that the flood peak arrived two hours later than it would have done before the project, and it was 15 centimetres lower.",
       flip=["higher than it would have been", "15 centimetres lower"]),
    TF(6, "The Partnership aims to restore the whole of the Lenne within ten years.", "not_given",
       "The Partnership has since extended the work to a further 11 kilometres of the river.",
       topic=["The Partnership has since extended the work to a further 11 kilometres of the river."], absent=["ten years"]),
])
P1_SUMMARY_LAYOUT = ("The Partnership has extended its work to a further 11 kilometres of river. Where possible it now uses {7}, "
                     "in which engineers do as little as possible and let the river reshape its {8} over time. This approach is "
                     "cheaper than {9}, and the results often look more {10}. However, it requires {11} from everyone involved, "
                     "and landowners must accept that the river will {12}. In the centre of Marrow there is no room, so "
                     "traditional {13} will always be needed.")
P1_SUM = completion("summary_completion", P1_SUMMARY_LAYOUT, [
    I(7, "process-led restoration", "a lighter-touch method called \"process-led restoration\"", traps=[T("lighter-touch method", "wrong_detail", "The lighter-touch method is how the passage describes the approach, whereas the gap needs the name the Partnership gives it.")]),
    I(8, "channel", "let the river itself reshape the channel over time", traps=[T("time", "wrong_detail", "Time comes after the gap in the passage; the gap needs what the river reshapes.")]),
    I(9, "digging", "This is cheaper than digging, and the results often look more natural.", traps=[T("cost", "wrong_detail", "Cost appears only in the town council's worry earlier on, whereas the cheaper method is compared with an activity.")]),
    I(10, "natural", "the results often look more natural", traps=[T("cheaper", "wrong_detail", "Cheaper is the cost advantage already stated in the previous clause, and the gap asks how the results look.")]),
    I(11, "patience", "But it requires patience, and landowners must accept that the river will move.", traps=[T("money", "wrong_detail", "Money is described as the Partnership's main challenge in the last paragraph, not as what this method asks of those involved.")]),
    I(12, "move", "landowners must accept that the river will move", traps=[T("roam", "wrong_detail", "Roam is used later for places without room, and the gap needs the verb describing what landowners must accept the river will do.")]),
    I(13, "flood walls", "traditional flood walls will always be needed there", traps=[T("embankments", "wrong_detail", "Embankments are what the engineers built in the twentieth century, while the passage says traditional flood walls will still be needed in the town centre.")]),
], words=2, number_ok=False, instruction="Complete the summary below.", source="passage")

PASSAGE_1 = {"part": 1, "title": "Reading passage 1: Letting the River Lenne Return", "paragraphs": P1_PARAS,
             "groups": [P1_TF, P1_SUM]}

# =================================================================== Passage 2
P2_PARAS = [
    ("A", "A cargo bike looks like an ordinary bicycle that has been stretched. Its frame is longer, its wheels are often smaller, and a box, a platform or a pair of seats sits ahead of or behind the rider. Bicycles built to carry loads were once a common sight on city streets, but vans and lorries pushed them out during the twentieth century. Over the last decade they have come back. In the northern city of Brandt, the number of registered cargo bikes rose from 200 to 3,500, and similar growth has been reported elsewhere in Europe. Manufacturers have responded with models that fold in the middle, tilt into corners or carry up to 200 kilograms."),
    ("B", "The first customers were businesses. In central districts, delivery vans spend much of their time stuck in traffic or hunting for somewhere to stop, and drivers are fined when they park illegally. A cargo bike, by contrast, can use cycle lanes and stop at the door. A trial run by the Brandt Parcel Cooperative compared the two over six months in the old town and found that riders completed 20 per cent more deliveries per hour than van drivers. The cooperative's manager admits that the gap would disappear in the suburbs, where roads are clear and distances are longer."),
    ("C", "Families came next. Parents discovered that a cargo bike could carry two children and a week's shopping with room to spare, and that the school run became a pleasure rather than a chore. A survey of 600 Brandt parents who had bought a cargo bike found that 40 per cent had sold a second car or stopped using one. Few of them described the change as a sacrifice. Many said that the main surprise was how much more they talked to their children on the way to school."),
    ("D", "Price remains the biggest obstacle. A good cargo bike costs between 2,000 and 6,000 euros, several times the price of a standard bicycle, and electric models are dearer still. To help households that cannot afford the outlay, Brandt's council now pays one third of the purchase price, up to a limit of 1,000 euros, to any resident who gives up a car permit. Other cities have been slower to follow. Critics point out that such schemes mainly benefit wealthier families, who can pay the remainder, but supporters reply that the long-term savings on fuel and parking soon repay the cost."),
    ("E", "Streets, however, have not caught up. Most cycle lanes were designed for ordinary bicycles and are barely one metre wide, while a cargo bike may be as long as 2.5 metres and nearly a metre across. Barriers meant to stop cars from entering paths often trap cargo bikes as well, and kerbs that an ordinary rider hops over can be impassable for a loaded bike. Engineers in Brandt have started to widen lanes on main routes and to replace fixed posts with ones that can be bent aside, and they say the changes cost little compared with building roads for cars."),
    ("F", "Safety is a more difficult question. A heavy bike with a child on board takes longer to stop and is harder to balance, and some insurers have begun to ask for proof that riders have been trained. The evidence on accidents is thin: so few people rode cargo bikes until recently that no study has yet been able to compare their risks with those of cars or ordinary bicycles. Brandt now offers a free two-hour course, and the early signs are that riders who have attended it are less likely to report a fall."),
    ("G", "Whether cargo bikes will ever do more than supplement vans is open to debate. Electric assistance has already extended the distance a rider can comfortably cover, and several companies are testing small neighbourhood depots where lorries unload and bikes take over for the final kilometre. Sceptics note that no bike can replace a lorry on a motorway. Yet the evidence from Brandt suggests that, within a dense city, a good share of local trips can be made without an engine, and most planners expect that bikes will complement lorries rather than replace them. The next few years, as more cities publish their own figures, should show how far that early promise can be repeated elsewhere."),
]
HEADINGS = {"A": "A rival to the delivery van", "B": "Parents who have given up a second car", "C": "Why price still holds buyers back",
            "D": "Streets not designed for loads", "E": "Unanswered questions about safety",
            "F": "A long history of failed designs", "G": "Plans for a national cycling network"}
P2_HEAD = matching_group("headings", HEADINGS, [
    X(14, "Paragraph B", "A", "A trial run by the Brandt Parcel Cooperative compared the two over six months in the old town and found that riders completed 20 per cent more deliveries per hour than van drivers.", ["riders completed 20 per cent more deliveries per hour than van drivers", "A rival to the delivery van"], region="B"),
    X(15, "Paragraph C", "B", "A survey of 600 Brandt parents who had bought a cargo bike found that 40 per cent had sold a second car or stopped using one.", ["sold a second car or stopped using one", "second car"], region="C"),
    X(16, "Paragraph D", "C", "Price remains the biggest obstacle.", ["Price remains the biggest obstacle", "price"], region="D"),
    X(17, "Paragraph E", "D", "Streets, however, have not caught up.", ["have not caught up", "not designed for loads"], region="E"),
    X(18, "Paragraph F", "E", "Safety is a more difficult question.", ["Safety is a more difficult question", "safety"], region="F"),
], instruction="The passage has seven paragraphs, A-G. Choose the correct heading for paragraphs B-F from the list of headings below. Write the correct letter, A-G, next to Questions 14-18.",
    distractors={"F": ("detail_not_main", "the passage mentions older load-carrying bicycles only in one sentence of its introduction and never calls their designs failures, so this heading fits no paragraph.", "Bicycles built to carry loads were once a common sight on city streets, but vans and lorries pushed them out during the twentieth century."),
                 "G": ("unsupported", "no paragraph describes any plan for a national cycling network, so this heading is not supported by any part of the passage.")},
    title="List of headings")
INFO = {c: f"Paragraph {c}" for c in "ABCDEFG"}
TOPICS = {"A": "the return of cargo bikes to Brandt", "B": "a trial against delivery vans", "C": "parents and second cars",
          "D": "price and a council subsidy", "E": "street design", "F": "safety and training", "G": "electric assistance and depots"}
P2_INFO = matching_group("info", INFO, [
    X(19, "a financial incentive offered by a local authority", "D", "Brandt's council now pays one third of the purchase price, up to a limit of 1,000 euros, to any resident who gives up a car permit.", ["council now pays one third of the purchase price", "financial incentive"]),
    X(20, "an explanation of why some street features obstruct cargo bikes", "E", "Barriers meant to stop cars from entering paths often trap cargo bikes as well", ["Barriers meant to stop cars from entering paths often trap cargo bikes", "street features"]),
    X(21, "a comparison of how quickly two types of vehicle complete deliveries", "B", "riders completed 20 per cent more deliveries per hour than van drivers", ["more deliveries per hour than van drivers", "two types of vehicle"]),
    X(22, "a development that has increased the distance riders can travel", "G", "Electric assistance has already extended the distance a rider can comfortably cover", ["extended the distance a rider can comfortably cover", "distance riders can travel"]),
], instruction="Which paragraph contains the following information? Write the correct letter, A-G, next to Questions 19-22. You may use any letter more than once.", topics=TOPICS, title="Information")
P2_MC = choice_group("reading_multiple_choice", [
    M(23, "What did the Brandt Parcel Cooperative's trial in the old town show?", {"A": "Vans were slowed down mainly by parking fines.", "B": "Riders delivered more parcels in an hour than drivers.", "C": "Cargo bikes were unreliable in bad weather.", "D": "Vans are quicker than bikes on suburban roads."}, "B",
      "found that riders completed 20 per cent more deliveries per hour than van drivers", ["riders completed 20 per cent more deliveries per hour", "more parcels in an hour"],
      "The trial found that riders completed more deliveries per hour than van drivers did in the old town.",
      {"A": ("partial_match", "Fines for illegal parking are mentioned as a problem for drivers, but the trial's result concerns deliveries per hour, not the cause of delay.", "drivers are fined when they park illegally"),
       "C": ("unsupported", "Weather is never mentioned in connection with the trial, so reliability in bad weather has no support in the passage."),
       "D": ("wrong_scope", "The manager says the gap would disappear in the suburbs, which is different from saying vans would be quicker there, and the trial itself took place in the old town.", "the gap would disappear in the suburbs")}),
    M(24, "What does the survey of parents suggest?", {"A": "Most cargo bike owners resent giving up their cars.", "B": "Many buyers needed their cars less once they owned a cargo bike.", "C": "Forty per cent of parents in Brandt own a cargo bike.", "D": "Cargo bikes appeal mainly to parents with a single child."}, "B",
      "found that 40 per cent had sold a second car or stopped using one", ["sold a second car or stopped using one", "needed their cars less"],
      "A large share of the surveyed buyers sold or stopped using a second car after buying a cargo bike.",
      {"A": ("contradicted", "The passage says few of the parents described the change as a sacrifice, so most owners do not resent giving up their cars.", "Few of them described the change as a sacrifice."),
       "C": ("wrong_scope", "The 40 per cent figure refers only to the 600 parents who had already bought a cargo bike, not to all parents in Brandt.", "A survey of 600 Brandt parents who had bought a cargo bike"),
       "D": ("unsupported", "The number of children is mentioned only as a capacity of the bike, and nothing says buyers mostly have a single child.")}),
    M(25, "Why have engineers in Brandt begun to widen some cycle lanes?", {"A": "Cargo bikes are too big for many existing lanes.", "B": "Councils wish to keep cyclists away from lorries.", "C": "Ordinary cyclists have asked for faster routes.", "D": "Wider lanes cost less than building more roads."}, "A",
      "Most cycle lanes were designed for ordinary bicycles and are barely one metre wide, while a cargo bike may be as long as 2.5 metres and nearly a metre across.", ["barely one metre wide, while a cargo bike may be as long as 2.5 metres", "too big for"],
      "Existing lanes are about one metre wide but a loaded bike can be longer and wider than that.",
      {"B": ("unsupported", "Separating cyclists from lorries is never given as a reason for widening lanes, so this motive is not in the passage."),
       "C": ("unsupported", "Nothing says ordinary riders asked for faster routes, so the passage gives no support for this reason."),
       "D": ("partial_match", "Engineers do say the changes cost little compared with building roads, but that is a comparison of cost, not the reason for widening the lanes.", "they say the changes cost little compared with building roads for cars")}),
    M(26, "What does the writer say about the future of cargo bikes in the last paragraph?", {"A": "They will replace lorries in most large cities.", "B": "They will probably serve alongside lorries, not take their place.", "C": "They will remain a luxury for richer households.", "D": "They are unlikely to be useful outside the old town."}, "B",
      "most planners expect that bikes will complement lorries rather than replace them", ["complement lorries rather than replace them", "not take their place"],
      "The final paragraph says most planners expect bikes to complement lorries rather than replace them.",
      {"A": ("too_broad", "The final paragraph says sceptics doubt that bikes can replace a lorry on a motorway and planners expect them to complement lorries, so replacing lorries in most cities goes too far.", None),
       "C": ("unsupported", "Richer households are mentioned only in the discussion of the subsidy, so the claim that cargo bikes will remain a luxury for them is not what the final paragraph says."),
       "D": ("contradicted", "The final paragraph says that within a dense city a good share of local trips can be made without an engine, so bikes are expected to be useful beyond the old town.", "within a dense city, a good share of local trips can be made without an engine")}),
], instruction="Choose the correct letter, A, B, C or D.")
PASSAGE_2 = {"part": 2, "title": "Reading passage 2: The Cargo Bike Comes of Age", "paragraphs": P2_PARAS,
             "groups": [P2_HEAD, P2_INFO, P2_MC]}

# =================================================================== Passage 3
P3_PARAS = [
    (None, "Every few months, a new headline warns that the internet is eroding our minds. People who once memorised telephone numbers now cannot recall their own, the story goes, and a generation that can search for any fact in seconds is said to be forgetting how to think. Much of the public alarm, I will argue, rests on a misunderstanding of what memory is for."),
    (None, "The most cited evidence comes from an experiment led by Dr Ingrid Halvorsen. Her team asked volunteers to type 40 short trivia statements into a computer. Half the volunteers were told that the computer would save what they typed; the other half were told that it would be erased. After a short unrelated puzzle task, everyone was asked to write down as many statements as they could remember. Those who believed the file had been saved recalled an average of 14 statements, compared with 23 for those who thought it had been erased. Dr Halvorsen concluded that people remember less when they expect to be able to look something up again, treating the computer as a kind of external memory. Similar patterns have been reported in several other laboratories, using different materials and different groups of volunteers."),
    (None, "It is tempting to read this result as proof that screens make people unable to learn. I do not read this result as proof of anything of the kind. The volunteers were not incapable of remembering; they simply invested less effort when they expected the information to remain available. A student who relies on a diary to record appointments is not suffering from a memory disorder. She is allocating her attention sensibly, and so, on this evidence, were the volunteers. Psychologists have long known that people adjust how hard they try to the demands of the task in front of them."),
    (None, "Other researchers have shown that the habit runs deeper than this. Professor Amara Mbeki found that volunteers who were given a list of facts remembered the folder in which each fact was saved far better than the facts themselves. In effect, people store the address rather than the contents. Dr Kenji Ito, meanwhile, studied people who had just used a search engine to answer difficult questions, and discovered that they rated their own knowledge more highly than those who had not, as if the information on the screen had become part of their own minds."),
    (None, "Not every finding is so benign. Dr Lucia Castellan has suggested that people who always follow turn-by-turn directions may develop a weaker sense of direction, because they never build a mental map of the streets they travel. The evidence here is thinner than in the other studies, and I would not want to claim more than the data allow. I suspect, however, that the effect is real for those who never navigate without help, and I have noticed that my own habit of following the arrow has left me lost in streets I have walked for years."),
    (None, "What should we conclude? First, that memory has always been distributed. Before writing, communities relied on elders and storytellers; after it, on books; now, on search. At each stage, people have kept in their heads what they could not easily look up and left the rest to the tool. Nothing suggests that human memory is about to become redundant, because judgement still depends on what we actually know. A doctor who must look up every symptom cannot see a pattern; an editor who checks every comma cannot read for sense."),
    (None, "Second, there is a lesson for education. If people remember less of what they expect to find again, then schools should not spend their energy on facts that are easy to find. Schools, then, should teach pupils how to judge what deserves a place in memory, and how to check what the screen tells them. That is a skill that no search engine can supply on anyone's behalf, and it is one that teachers are better placed to develop than any piece of software."),
    (None, "None of this means we should be complacent. Attention is limited, and screens are designed to compete for it. But the right response is to be deliberate about what we hand over, not to pine for a time when everyone carried numbers in their heads. Tools have always changed memory. The question is whether we choose how, and whether the next generation of learners is taught to make that choice well."),
]
P3_YN = tf_group("ynng", [
    TF(27, "In the writer's view, popular worry about technology damaging memory is largely misplaced.", "yes",
       "Much of the public alarm, I will argue, rests on a misunderstanding of what memory is for.",
       link=["rests on a misunderstanding", "largely misplaced"]),
    TF(28, "The writer regards the Halvorsen result as proof that screens make people unable to learn.", "no",
       "I do not read this result as proof of anything of the kind.",
       flip=["regards the Halvorsen result as proof", "I do not read this result as proof"]),
    TF(29, "The writer has personally switched off the navigation app on a smartphone.", "not_given",
       "Dr Lucia Castellan has suggested that people who always follow turn-by-turn directions may develop a weaker sense of direction",
       topic=["Dr Lucia Castellan has suggested that people who always follow turn-by-turn directions may develop a weaker sense of direction"], absent=["smartphone"]),
    TF(30, "The writer believes schools should help pupils decide what is worth memorising.", "yes",
       "Schools, then, should teach pupils how to judge what deserves a place in memory, and how to check what the screen tells them.",
       link=["how to judge what deserves a place in memory", "decide what is worth memorising"]),
    TF(31, "The writer predicts that human memory will become redundant.", "no",
       "Nothing suggests that human memory is about to become redundant, because judgement still depends on what we actually know.",
       flip=["predicts", "Nothing suggests"]),
])
RES = {"A": "Dr Halvorsen", "B": "Professor Mbeki", "C": "Dr Ito", "D": "Dr Castellan", "E": "Dr Park"}
P3_FEAT = matching_group("features", RES, [
    X(32, "People remember less when they expect to be able to look something up again.", "A", "Dr Halvorsen concluded that people remember less when they expect to be able to look something up again, treating the computer as a kind of external memory.", ["remember less when they expect to be able to look something up again", "remember less when they expect"], anchor="Halvorsen"),
    X(33, "People recall where information is kept better than the information itself.", "B", "Professor Amara Mbeki found that volunteers who were given a list of facts remembered the folder in which each fact was saved far better than the facts themselves.", ["remembered the folder in which each fact was saved far better than the facts themselves", "recall where information is kept"], anchor="Mbeki"),
    X(34, "Using a search engine can make people overrate how much they know.", "C", "Dr Kenji Ito, meanwhile, studied people who had just used a search engine to answer difficult questions, and discovered that they rated their own knowledge more highly than those who had not", ["used a search engine to answer difficult questions, and discovered that they rated their own knowledge more highly", "Using a search engine"], anchor="Ito"),
    X(35, "Relying on navigation devices may weaken a person's sense of direction.", "D", "Dr Lucia Castellan has suggested that people who always follow turn-by-turn directions may develop a weaker sense of direction", ["may develop a weaker sense of direction", "weaken a person's sense of direction"], anchor="Castellan"),
], instruction="Look at the following statements and the list of researchers below. Match each statement with the correct researcher, A-E. Write the correct letter, A-E, next to Questions 32-35.",
    distractors={"E": ("unsupported", "Dr Park is not mentioned anywhere in the passage, so no finding can be attributed to this researcher.")},
    title="List of researchers")
FLOW_LINES = ["Volunteers type {36} trivia statements into a computer",
              "Half are told the computer will {37} what they type; half are told it will be erased",
              "All do an unrelated {38} task",
              "All write down what they remember: the group told the file was saved recall an average of {39}",
              "Dr Halvorsen concludes that people remember less when they can use the computer as an external {40}"]
import re
P3_FLOW = completion("diagram_labels", "\n".join(FLOW_LINES), [
    I(36, "40", "Her team asked volunteers to type 40 short trivia statements into a computer.", variants=[{"text": "forty", "kind": "number_format"}], traps=[T("14", "wrong_detail", "The number 14 is the average recalled by the group told the file was saved, not the number of statements the volunteers typed.")]),
    I(37, "save", "Half the volunteers were told that the computer would save what they typed; the other half were told that it would be erased.", traps=[T("erased", "wrong_detail", "Erased is what the other half are told, and the box describes what the first half are told the computer will do.")]),
    I(38, "puzzle", "After a short unrelated puzzle task, everyone was asked to write down as many statements as they could remember.", traps=[T("trivia", "wrong_detail", "Trivia describes the statements typed at the start, whereas this step is the unrelated task done before recalling.")]),
    I(39, "14", "Those who believed the file had been saved recalled an average of 14 statements, compared with 23 for those who thought it had been erased.", variants=[{"text": "fourteen", "kind": "number_format"}], traps=[T("23", "wrong_detail", "The number 23 is the average for those who thought the file had been erased, not for the group told it was saved.")]),
    I(40, "memory", "Dr Halvorsen concluded that people remember less when they expect to be able to look something up again, treating the computer as a kind of external memory.", traps=[T("diary", "wrong_detail", "The diary is the writer's own comparison in a later paragraph, not Dr Halvorsen's conclusion about the computer.")]),
], words=1, number_ok=True, instruction="Complete the flow chart below.", source="passage",
    figure={"type": "flow", "title": "The Halvorsen experiment", "boxes": [re.sub(r"\{(\d+)\}", r"(\1) ____", x) for x in FLOW_LINES],
            "alt": "Flow chart of the Halvorsen experiment in five steps: volunteers type statements, are told they will be saved or erased, do an unrelated task, recall statements, and the researcher draws a conclusion."})
PASSAGE_3 = {"part": 3, "title": "Reading passage 3: Is the Internet Changing How We Remember?", "paragraphs": P3_PARAS,
             "groups": [P3_YN, P3_FEAT, P3_FLOW]}

TEST = {"id": "ielts-rdg-t01", "module": "reading", "title": "IELTS Academic Reading practice test 1",
        "variant": "Academic", "parts": [PASSAGE_1, PASSAGE_2, PASSAGE_3]}
