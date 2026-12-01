"""Original IELTS-style General Training Reading practice test 1 (all places, firms and people are invented)."""
from prepzy_check.ielts_tests import I, M, T, TF, X, choice_group, completion, matching_group, tf_group

# =================================================================== Section 1: three everyday texts
S1_TEXTS = [
    ("Text A", "Marlowe Park Pool - winter opening times.\nFrom Monday 6 January the pool will be open as follows. Monday to Friday: 6.30 am to 8.30 pm. Saturday: 8.00 am to 6.00 pm. Sunday: 9.00 am to 4.00 pm. The pool is closed on public holidays. Lane swimming takes place every weekday between 6.30 am and 9.00 am and again from 12.00 noon to 1.30 pm. At all other times the main pool is open for family swimming, and a roped-off shallow area is reserved for children under eight, who must be accompanied by an adult who is in the water with them. Children aged eight to twelve may swim in the shallow area without an adult only if they have passed the pool's free water-safety check, which is held on the first Saturday of each month at 10.00 am. Day tickets cost £5 for adults and £3 for children and are sold at the desk until 45 minutes before closing time. Lockers take a £1 coin, which is returned when you open the locker again. Swimmers with long hair are asked to tie it back, and anyone who has felt unwell in the last two days should not swim. Hot drinks are not allowed on the poolside, but they can be bought in the cafe on the first floor, which stays open until half an hour before the pool closes. Lost property is kept for 28 days at the desk and is then given to a local charity."),
    ("Text B", "Eastgate Reuse Centre - autumn furniture sale.\nLooking for a bargain? Every Saturday in October, the Reuse Centre at 14 Quarry Lane is selling donated furniture at up to 70 per cent below shop prices. All items have been checked by our volunteers and cleaned, and anything with an electrical plug has been tested by a qualified electrician. Highlights this month include oak dining tables from £45, six-drawer chests from £30 and a good selection of bookcases, most priced under £20. Armchairs and sofas are sold with their original fire-safety labels. We do not sell mattresses. The centre is run by a charity that trains unemployed people in repair skills, and all the money raised pays for the training courses. Opening hours are 9.30 am to 4.00 pm. Parking is free in the car park behind the centre, but spaces are limited, so we recommend arriving before 11 am. If you cannot carry your purchase, our van can deliver within ten miles for a fee of £15; deliveries are made on Tuesdays and Thursdays only, and must be booked at least two days ahead. Goods may be returned within seven days if you keep the receipt, but we cannot give refunds on items sold as damaged, which are marked with a red label. We always welcome donations of clean, working furniture, although unfortunately we cannot collect them. Our volunteers are happy to help you load your car. To join the volunteer team, ask at the desk for an application form."),
    ("Text C", "Route 14 - changes from 5 January.\nStoneford Buses will change the Route 14 service between the railway station and the hospital from Monday 5 January. The route will no longer pass through Mill Street, which is to be closed for six months while the council replaces the water pipes. Instead, buses will use Canal Road and stop outside the library, where a temporary stop will be set up. The stop at the Mill Street market will not be served during this time; the nearest alternative is the stop on Canal Road, a five-minute walk away. Buses will run every 15 minutes between 7 am and 7 pm, instead of every 20 minutes, and every 30 minutes in the evening until 11.30 pm. The last bus on Sundays will leave the station at 9.30 pm. Passengers who hold a monthly pass do not need to do anything, since the pass is valid on the new route. Single fares stay at £2.40, and the cap on daily travel remains £5. Anyone who needs help with planning a journey can telephone the information line on weekdays between 8 am and 6 pm, or collect a printed timetable from the station kiosk. Passengers in wheelchairs will find that the Canal Road stops have raised kerbs, and the drivers are trained to use the ramps. We apologise for any inconvenience this may cause."),
]
TXT = {"A": "Text A", "B": "Text B", "C": "Text C"}
TOP_S1 = {"A": "a swimming pool and its rules", "B": "a sale of second-hand furniture", "C": "changes to a bus service"}
S1_INFO = matching_group("info", TXT, [
    X(1, "a suggestion to arrive early in order to find a place to park", "B",
      "spaces are limited, so we recommend arriving before 11 am",
      ["spaces are limited", "arrive early in order to find a place to park"]),
    X(2, "a coin that the user receives back", "A",
      "Lockers take a £1 coin, which is returned when you open the locker again.",
      ["a £1 coin, which is returned", "a coin that the user receives back"]),
    X(3, "the reason why a road is going to be closed", "C",
      "Mill Street, which is to be closed for six months while the council replaces the water pipes",
      ["closed for six months while the council replaces the water pipes", "why a road is going to be closed"]),
    X(4, "what the money raised by the organisation is spent on", "B",
      "all the money raised pays for the training courses",
      ["the money raised pays for the training courses", "money raised"]),
    X(5, "a rule about children being supervised", "A",
      "children under eight, who must be accompanied by an adult who is in the water with them",
      ["must be accompanied by an adult", "children being supervised"]),
], instruction="The reading passage has three texts, A-C. Which text contains the following information? Write the correct letter, A-C, next to Questions 1-5. You may use any letter more than once.",
    topics=TOP_S1, title="Texts")
S1_TF = tf_group("tfng", [
    TF(6, "The pool is open for fewer hours on Sundays than on Saturdays.", "true",
       "Saturday: 8.00 am to 6.00 pm. Sunday: 9.00 am to 4.00 pm.",
       link=["Sunday: 9.00 am to 4.00 pm", "on Sundays"]),
    TF(7, "A child of ten may swim in the shallow area without an adult even if they have not passed the safety check.", "false",
       "Children aged eight to twelve may swim in the shallow area without an adult only if they have passed the pool's free water-safety check",
       flip=["even if they have not passed the safety check", "only if they have passed the pool's free water-safety check"]),
    TF(8, "Stoneford Buses plans to introduce a cheaper fare for students next year.", "not_given",
       "Single fares stay at £2.40, and the cap on daily travel remains £5.",
       topic=["Single fares stay at £2.40, and the cap on daily travel remains £5."], absent=["students"]),
    TF(9, "After 5 January, Route 14 buses will run less often during the day.", "false",
       "Buses will run every 15 minutes between 7 am and 7 pm, instead of every 20 minutes",
       flip=["run less often during the day", "every 15 minutes between 7 am and 7 pm, instead of every 20 minutes"]),
])
S1_SHORT_LAYOUT = """How long is lost property kept at the pool desk? {10}
How much does it cost to have furniture delivered from the Reuse Centre? {11}
Outside which building will a temporary Route 14 stop be set up? {12}
At what time does the last bus on Sundays leave the station? {13}
Where can passengers collect a printed timetable? {14}"""
S1_SHORT = completion("short_answer", S1_SHORT_LAYOUT, [
    I(10, "28 days", "Lost property is kept for 28 days at the desk",
      traps=[T("45 minutes", "wrong_detail", "Forty-five minutes is the time before closing when day tickets stop being sold, not how long lost property is kept.")]),
    I(11, "£15", "our van can deliver within ten miles for a fee of £15",
      traps=[T("£30", "wrong_detail", "The figure of £30 is the starting price of six-drawer chests, not the fee charged for delivery by the van.")]),
    I(12, "library", "buses will use Canal Road and stop outside the library", aliases=["the library"],
      traps=[T("hospital", "wrong_detail", "The hospital is where the route ends, whereas the temporary stop is outside a different building on Canal Road.")]),
    I(13, "9.30 pm", "The last bus on Sundays will leave the station at 9.30 pm.", aliases=["9.30"],
      traps=[T("11.30 pm", "wrong_detail", "The time 11.30 pm is when evening buses run until on other days, not when the last Sunday bus leaves the station.")]),
    I(14, "station kiosk", "collect a printed timetable from the station kiosk", aliases=["the station kiosk"],
      traps=[T("information line", "wrong_detail", "The information line is a telephone service for help with planning a journey, and it does not provide printed timetables.")]),
], words=3, number_ok=True, instruction="Answer the questions below.", source="passage")
SECTION_1 = {"part": 1, "title": "General Training Reading, Section 1: Everyday texts", "paragraphs": S1_TEXTS,
             "groups": [S1_INFO, S1_TF, S1_SHORT]}

# =================================================================== Section 2: two work-related texts
S2_TEXTS = [
    (None, "Text 1 - Flexible working at Brightwater Logistics: a guide for office staff"),
    ("A", "Brightwater Logistics introduced flexible working three years ago, and this guide explains how the scheme operates for staff in the office. It does not apply to warehouse and driving staff, whose shifts are set by their managers. Every employee who has completed a six-month probationary period may apply."),
    ("B", "To apply, complete the form on the staff intranet and send it to your line manager at least four weeks before you want to change your pattern. Your manager will meet you within ten working days and must give a written reply within five working days of the meeting. A request can be refused only for business reasons, such as the need to keep the customer helpline staffed, and the reasons must be explained in writing."),
    ("C", "All office staff must be available between 10.00 am and 3.00 pm, which are called core hours. Outside these hours you may start work as early as 7.00 am or finish as late as 7.00 pm, provided you complete your contracted hours across the week. Time worked beyond contracted hours can be taken back as extra leave, up to a maximum of two days in any month, but it is not paid as overtime."),
    ("D", "Staff may work from home for up to two days each week if their job does not require them to be on site. Brightwater supplies a laptop and a headset but does not pay for broadband or heating. Employees working at home must be reachable by telephone and email during core hours, and should attend the office for team meetings, which are held on the first Monday of every month."),
    ("E", "Any new arrangement begins with a trial period of three months. At the end of the trial, you and your manager review how the arrangement has worked, and either of you can ask to change it or end it. If the trial succeeds, the arrangement becomes permanent, though it can be reviewed again once a year."),
    ("F", "Employees who are unhappy with a refusal can appeal to the Human Resources department within 14 days. The appeal is heard by a manager from a different team, who will not have been involved in the original decision. HR also runs a monthly workshop on managing time at home, and staff with caring duties receive priority when requests are considered."),
    (None, "Text 2 - The Brightwater Skills Academy"),
    (None, "Brightwater Logistics runs a Skills Academy for warehouse staff who hope to become team leaders. Places are limited to twelve a year, and applicants must have worked for the company for at least eighteen months. Unlike many training schemes, the Academy does not require candidates to have any formal qualifications; instead, applicants take a practical assessment in which they plan the loading of a delivery lorry within a time limit and explain their reasoning to a panel. Those who succeed are offered a place on a nine-month course."),
    (None, "Trainees spend three days a week in their normal jobs and the other two on the Academy programme, which combines classroom sessions with placements in other departments. The classroom sessions cover managing a rota, resolving disputes between colleagues and keeping accurate stock records. The placements are intended to give trainees an understanding of the pressures that other teams face, since many problems in a warehouse begin when one department does not know what another needs. A recent trainee, Marta Kowal, said that spending a fortnight in the customer-service office changed the way she planned deliveries."),
    (None, "Brightwater pays full wages during the course, as well as the course fees. In return, trainees agree to remain with the company for two years after finishing; anyone who leaves earlier must repay part of the fees, on a sliding scale. The company says this is not meant to trap people but to ensure that the investment benefits the business. About nine in ten graduates have been promoted within six months, and the first group's team has recorded the lowest rate of picking errors in the company."),
    (None, "Applications open each March and close after four weeks. Staff interested in applying are encouraged to talk to their current supervisor first, because the application must include a supervisor's statement. Those who are unsuccessful may reapply the following year, and the Academy offers a short feedback session to help them prepare."),
]
H_S2 = {"A": "Working away from the office", "B": "A trial period before a permanent change",
        "C": "Set hours and flexible hours", "D": "Making a request and getting a reply",
        "E": "Appealing against a refusal", "F": "Who is allowed to take part", "G": "Payment for extra hours"}
S2_HEAD = matching_group("headings", H_S2, [
    X(15, "Paragraph B", "D", "Your manager will meet you within ten working days and must give a written reply within five working days of the meeting.",
      ["written reply", "getting a reply"], region="B"),
    X(16, "Paragraph C", "C", "All office staff must be available between 10.00 am and 3.00 pm, which are called core hours.",
      ["core hours", "Set hours"], region="C"),
    X(17, "Paragraph D", "A", "Staff may work from home for up to two days each week if their job does not require them to be on site.",
      ["work from home", "away from the office"], region="D"),
    X(18, "Paragraph E", "B", "Any new arrangement begins with a trial period of three months.",
      ["trial period", "trial period"], region="E"),
    X(19, "Paragraph F", "E", "Employees who are unhappy with a refusal can appeal to the Human Resources department within 14 days.",
      ["can appeal", "Appealing"], region="F"),
], instruction="Text 1 has six paragraphs, A-F. Choose the correct heading for paragraphs B-F from the list of headings below. Write the correct letter, A-G, next to Questions 15-19.",
    distractors={"F": ("wrong_scope", "this heading describes only the opening paragraph, which says who may apply, and none of paragraphs B to F is mainly about that.",
                       "Every employee who has completed a six-month probationary period may apply."),
                 "G": ("detail_not_main", "pay for extra hours is mentioned only as a passing detail in one paragraph, where it is said that such time is not paid as overtime.",
                       "but it is not paid as overtime")},
    title="List of headings")
S2_SENT_LAYOUT = """Only staff who have completed a six-month {20} may apply.
A manager has {21} working days after the meeting to give a written reply.
Staff may start work as early as {22} if they complete their contracted hours.
People working at home must be reachable by telephone and email during {23}."""
S2_SENT = completion("sentence_completion", S2_SENT_LAYOUT, [
    I(20, "probationary period", "Every employee who has completed a six-month probationary period may apply.",
      traps=[T("trial period", "wrong_detail", "The trial period is the three months given to a new working arrangement, not what staff must complete before applying.")]),
    I(21, "five", "must give a written reply within five working days of the meeting", variants=[{"text": "5", "kind": "number_format"}],
      traps=[T("ten", "wrong_detail", "Ten working days is the time within which the manager must meet the employee, not the time allowed for the written reply.")]),
    I(22, "7.00 am", "you may start work as early as 7.00 am or finish as late as 7.00 pm", aliases=["7.00"],
      traps=[T("10.00 am", "wrong_detail", "The time 10.00 am is when the core hours begin, which is the latest that staff can be required to be available.")]),
    I(23, "core hours", "Employees working at home must be reachable by telephone and email during core hours",
      traps=[T("team meetings", "wrong_detail", "Team meetings are the occasions when home workers should visit the office, not the times when they must be reachable.")]),
], words=2, number_ok=True, instruction="Complete the sentences below. Use words from Text 1.", source="passage")
S2_MC = choice_group("reading_multiple_choice", [
    M(24, "What must someone have done before applying to the Skills Academy?",
      {"A": "Gained a recognised qualification in warehouse management", "B": "Completed at least a year and a half of service with the company",
       "C": "Obtained a recommendation from a manager in another department", "D": "Spent some time running a rota for colleagues"}, "B",
      "applicants must have worked for the company for at least eighteen months", ["at least eighteen months", "a year and a half"],
      "Applicants must have worked for the firm for eighteen months, which is a year and a half of service.",
      {"A": ("contradicted", "The text says the Academy does not require any formal qualifications, so a recognised qualification is not needed.",
             "the Academy does not require candidates to have any formal qualifications"),
       "C": ("unsupported", "The only statement required with an application comes from the applicant's own supervisor, and no manager in another department is mentioned."),
       "D": ("unsupported", "Managing a rota is taught in the classroom sessions, and the text does not say that applicants must have done it before.")}),
    M(25, "Why do trainees spend time on placements in other departments?",
      {"A": "To decide which team they would like to join", "B": "To cover for colleagues who are away from work",
       "C": "To earn extra money during the course", "D": "To learn what pressures other teams are under"}, "D",
      "The placements are intended to give trainees an understanding of the pressures that other teams face", ["pressures that other teams face", "pressures other teams"],
      "The placements exist so that trainees understand the pressures that other teams face.",
      {"A": ("unsupported", "Nothing in the text suggests that trainees choose a new team after the placements, as they stay in their usual jobs."),
       "B": ("unsupported", "The text never says that trainees cover for colleagues who are away from work while they are on placement."),
       "C": ("contradicted", "The text says full wages are paid during the course, so the placements are not a way to earn extra money.",
             "Brightwater pays full wages during the course")}),
    M(26, "What happens to a trainee who leaves the company within two years of finishing the course?",
      {"A": "They lose their pay for the final month", "B": "They are not allowed to apply again",
       "C": "They have to pay back some of what the course cost", "D": "They must repeat the last stage of the training"}, "C",
      "anyone who leaves earlier must repay part of the fees, on a sliding scale", ["must repay part of the fees", "pay back some of what the course cost"],
      "Anyone leaving earlier than agreed must repay part of the fees on a sliding scale.",
      {"A": ("unsupported", "Nothing says a trainee will lose their pay for the final month; the text says only that part of the fees must be repaid."),
       "B": ("unsupported", "The text does not say that anyone who leaves is banned from applying again."),
       "D": ("unsupported", "Repeating a stage of training is never mentioned, and the penalty described concerns fees.")}),
    M(27, "What does the text say about applicants who do not get a place?",
      {"A": "They may apply again and are offered advice", "B": "They are moved to a different department",
       "C": "They must wait two years before applying again", "D": "They are asked to pay for a different course"}, "A",
      "Those who are unsuccessful may reapply the following year, and the Academy offers a short feedback session to help them prepare.", ["may reapply the following year", "apply again"],
      "Unsuccessful applicants may try again the next year and are offered a feedback session.",
      {"B": ("unsupported", "Nothing is said about moving unsuccessful applicants to a different department."),
       "C": ("contradicted", "The text says unsuccessful applicants may reapply the following year, not after a wait of two years.",
             "may reapply the following year"),
       "D": ("unsupported", "No other course is mentioned for unsuccessful applicants, and nobody is asked to pay for one.")}),
], instruction="Choose the correct letter, A, B, C or D.")
SECTION_2 = {"part": 2, "title": "General Training Reading, Section 2: Work-related texts", "paragraphs": S2_TEXTS,
             "groups": [S2_HEAD, S2_SENT, S2_MC]}

# =================================================================== Section 3: one longer text
S3_PARAS = [
    (None, "On a Saturday morning in the northern town of Ashby Fenn, a queue forms outside a converted bus depot. Nobody is waiting for tickets. They are waiting to borrow drills, wheelbarrows, hedge trimmers and, most popular of all, a steam cleaner for removing wallpaper. The depot houses the town's tool library, which opened six years ago and now has 1,900 members. For an annual fee of £25, a household can borrow any of more than 700 items, for a week at a time, and return them without charge. When I first heard of the idea I assumed it was a gimmick. After a morning watching the queue I changed my mind."),
    (None, "The founder, a retired carpenter named Desmond Okafor, got the idea from a neighbour's garage. 'He owned a pressure washer he had used twice,' Desmond recalls. 'Every house on our street had one thing like that, and every one of us had bought something we could have borrowed.' He started by lending out his own equipment from a shed, with a notebook to record who had what. Within a year, a local newspaper had printed a short article about his experiment, the notebook had been replaced by a computer system and the shed by a rented room. The depot itself was offered by the bus company at a low rent, in return for the use of one corner as a storage area."),
    (None, "Not everything has been easy. Early on, some tools came back damaged, and a few did not come back at all. The library responded not with deposits, which Desmond believes put people off, but with short training sessions: anyone wishing to borrow a power saw, for instance, must first attend a 40-minute demonstration. Losses fell sharply, and the sessions have had an unexpected benefit, since many members now stay on to share their skills with strangers. Volunteers repair broken tools in the back room, and last year they mended 310 items that would otherwise have gone to a landfill site."),
    (None, "Economists are divided about the wider effects of such libraries. Supporters point to the money saved. A study by a university in the region estimated that a typical member saves around £180 a year, though the researchers admitted that they relied on members' own estimates. Sceptics argue that the savings are small beside the cost of running a depot, which in Ashby Fenn comes to about £60,000 a year, most of it paid by grants from the council. My own view is that this misses the point. The library's main product is not cheap drills but a town where neighbours know one another's names, and that is not easily measured."),
    (None, "There is also an environmental argument. A drill is made from metal, plastic and a motor, and manufacturing it uses energy and raw materials, yet the typical household drill is thought to work for less than an hour in its entire life. If ten households share one drill, nine fewer need to be made. The argument is less clear-cut than it appears, however. The depot is busiest at weekends, when many members arrive by car, and a trip of several miles may cancel out some of the benefit. Desmond accepts the point, and has begun lending from two village halls so that more members can walk."),
    (None, "The model is spreading. Tool libraries now operate in more than 30 towns, each one set up independently, and a national network offers advice to newcomers on matters such as insurance, which remains the most common obstacle. Insurers were at first reluctant, because they had no experience of such schemes, but most now offer policies at reasonable prices. A few libraries have extended their collections to include camping equipment, sewing machines and party decorations. Desmond is wary of this; he thinks that a library which tries to lend everything may end up doing nothing well."),
    (None, "I left Ashby Fenn with a borrowed ladder on the roof of my car, which I returned the next day. I had no real need of it; I simply wanted to know what it felt like. What I found was that borrowing something creates a small obligation that owning does not, and that the obligation is rather pleasant. Whether tool libraries will ever be more than a pleasant local habit is hard to say. But at a time when so many of us own things we scarcely use, I suspect they are an idea whose time has come, and I would not bet against the queue outside the depot getting longer."),
]
S3_MC = choice_group("reading_multiple_choice", [
    M(28, "What was the writer's first impression of the idea of a tool library?",
      {"A": "That it would be too costly for most households", "B": "That many towns had already tried it",
       "C": "That it was a device meant to attract attention", "D": "That it would be useful only to skilled workers"}, "C",
      "When I first heard of the idea I assumed it was a gimmick.", ["I assumed it was a gimmick", "attract attention"],
      "The writer first assumed the idea was a gimmick, meaning something done to attract attention.",
      {"A": ("unsupported", "The writer never says that the cost of membership put him off, and the fee is described neutrally."),
       "B": ("unsupported", "The writer does not say that he thought other towns had tried the idea before he visited."),
       "D": ("unsupported", "Skilled workers are not mentioned in connection with the writer's first impression.")}),
    M(29, "How did the tool library begin?",
      {"A": "The council gave a group of residents a free building", "B": "A retired carpenter started by loaning some of his own tools",
       "C": "A newspaper article persuaded a neighbour to donate tools", "D": "Neighbours bought one pressure washer to share between them"}, "B",
      "He started by lending out his own equipment from a shed, with a notebook to record who had what.", ["lending out his own equipment", "loaning some of his own tools"],
      "Desmond Okafor started by lending his own equipment from a shed, and the library grew from that.",
      {"A": ("contradicted", "The building was offered at a low rent by the bus company, not given free by the council.",
             "The depot itself was offered by the bus company at a low rent"),
       "C": ("unsupported", "The newspaper article appeared after the experiment had started, and no donation by a neighbour is mentioned."),
       "D": ("unsupported", "A neighbour owned a pressure washer, but the text does not say that neighbours bought one together.")}),
    M(30, "Why does the tool library not ask members for deposits?",
      {"A": "Desmond thinks they make people less willing to borrow", "B": "Experience showed that damage to tools was rare",
       "C": "The council does not allow the library to charge them", "D": "Insurance companies refuse to cover them"}, "A",
      "The library responded not with deposits, which Desmond believes put people off", ["put people off", "less willing to borrow"],
      "Desmond believes deposits put people off, so the library chose training sessions instead.",
      {"B": ("contradicted", "The text says some tools came back damaged and a few did not return, so damage was not rare.",
             "some tools came back damaged, and a few did not come back at all"),
       "C": ("unsupported", "The text gives no sign that the council has any rule about deposits."),
       "D": ("unsupported", "Insurance is discussed only as an obstacle for new libraries, with no link to deposits.")}),
    M(31, "What does the writer say about the environmental argument for tool libraries?",
      {"A": "It is stronger than the economic argument", "B": "It applies only to expensive tools",
       "C": "Travel to the depot may reduce its benefits", "D": "It has persuaded the council to fund more branches"}, "C",
      "a trip of several miles may cancel out some of the benefit", ["cancel out some of the benefit", "reduce its benefits"],
      "Members who drive several miles to the depot may cancel out some of the environmental benefit.",
      {"A": ("unsupported", "The writer does not compare the strength of the environmental argument with that of the economic one."),
       "B": ("unsupported", "The argument is illustrated with a drill, but the text never limits it to expensive tools."),
       "D": ("unsupported", "No funding decision by the council is linked to the environmental argument.")}),
], instruction="Choose the correct letter, A, B, C or D.")
S3_YN = tf_group("ynng", [
    TF(32, "The writer's opinion of the tool library improved after he watched the people who use it.", "yes",
       "After a morning watching the queue I changed my mind.",
       link=["I changed my mind", "opinion of the tool library improved"]),
    TF(33, "The writer agrees with those who say that the running costs outweigh the savings.", "no",
       "My own view is that this misses the point.",
       flip=["agrees with those who say", "misses the point"]),
    TF(34, "The writer is planning to start a tool library of his own.", "not_given",
       "Whether tool libraries will ever be more than a pleasant local habit is hard to say.",
       topic=["Whether tool libraries will ever be more than a pleasant local habit is hard to say."], absent=["start a tool library"]),
    TF(35, "The writer considers the sense of community created by the library hard to measure.", "yes",
       "a town where neighbours know one another's names, and that is not easily measured",
       link=["that is not easily measured", "hard to measure"]),
    TF(36, "The writer is certain that tool libraries will become more than a pleasant local habit.", "no",
       "Whether tool libraries will ever be more than a pleasant local habit is hard to say.",
       flip=["is certain that", "is hard to say"]),
])
S3_SUM_LAYOUT = ("Desmond Okafor began by lending his own {37} from a shed, using a {38} to record who had borrowed what. "
                 "To protect the library's tools, anyone who wishes to borrow a {39}, for instance, must first attend a short demonstration. "
                 "As tool libraries have spread, a national network has offered advice to new ones, and the most common obstacle is {40}.")
S3_SUM = completion("summary_completion", S3_SUM_LAYOUT, [
    I(37, "equipment", "He started by lending out his own equipment from a shed, with a notebook to record who had what.",
      traps=[T("pressure washer", "wrong_detail", "The pressure washer belonged to a neighbour and gave Desmond the idea, but it is not what he began by lending.")]),
    I(38, "notebook", "He started by lending out his own equipment from a shed, with a notebook to record who had what.",
      traps=[T("computer system", "wrong_detail", "A computer system replaced the first record-keeping method within a year, so it is not what he used at the start.")]),
    I(39, "power saw", "anyone wishing to borrow a power saw, for instance, must first attend a 40-minute demonstration",
      traps=[T("steam cleaner", "wrong_detail", "The steam cleaner is named as the most popular item to borrow, and no demonstration is linked to it.")]),
    I(40, "insurance", "a national network offers advice to newcomers on matters such as insurance, which remains the most common obstacle",
      traps=[T("camping equipment", "wrong_detail", "Camping equipment is something a few libraries have added to their collections, and it is not described as an obstacle.")]),
], words=2, number_ok=False, instruction="Complete the summary below. Use words from the text.", source="passage")
SECTION_3 = {"part": 3, "title": "General Training Reading, Section 3: Lend me a ladder", "paragraphs": S3_PARAS,
             "groups": [S3_MC, S3_YN, S3_SUM]}

TEST = {"id": "ielts-rdg-gt-t01", "module": "reading_gt", "title": "IELTS General Training Reading practice test 1",
        "variant": "General Training", "parts": [SECTION_1, SECTION_2, SECTION_3]}
