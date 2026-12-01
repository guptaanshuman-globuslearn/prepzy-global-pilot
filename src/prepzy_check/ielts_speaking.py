"""IELTS Speaking practice: Part 1 questions, Part 2 cue cards and Part 3 discussion questions.

Format (content/exam_specs.json, ielts.speaking, ielts.org pages checked 2026-11-09): Part 1 introduction
and interview, Part 2 a long turn on a task card (1 minute of preparation, up to 2 minutes of talk), Part 3
an abstract discussion linked to the Part 2 topic.

Everything here is ON-DEVICE practice, mirroring toefl_speaking.py. Prepzy never receives audio and never
scores speech: there is no band, no score and no automatic feedback on what the student says. The page
shows the prompts, runs the two timers (60 s preparation, 120 s speaking) and, only if the student asks,
records the answer in the browser so they can play it back. That recording stays in the page and is
discarded when they leave. After the last part the student ticks a self-check list for themselves.

All prompts are original Prepzy writing. They are not taken or adapted from real IELTS material, and Prepzy
is not affiliated with or endorsed by the makers of the IELTS test.
"""
from __future__ import annotations

from typing import Any

LABEL = "Practice only: no score and no band. This is not an IELTS result."
PREP_SECONDS = 60
SPEAKING_SECONDS = 120
PRIVACY = ("Prepzy never receives, uploads or stores your audio and does not score your speaking. Recording "
           "yourself is optional: if you choose it, the recording stays in this browser tab on your device "
           "and is deleted when you leave the page.")
SELF_CHECK = [
    "I spoke for most of the two minutes without long silences.",
    "I mentioned every point on the card.",
    "I explained why, not only what.",
    "I gave at least one example or a short story.",
    "I fixed myself when I made a slip, and carried on.",
]


def _set(sid: str, title: str, p1: list[tuple[str, list[str]]], topic: str, prompt: str, bullets: list[str],
         explain: str, p3: list[str], theme: list[str]) -> dict[str, Any]:
    return {"id": f"ielts-speaking-set-{sid}", "title": title,
            "part1": [{"topic": t, "questions": q} for t, q in p1],
            "part2": {"topic": topic, "prompt": prompt, "bullets": bullets, "explain": explain},
            "part3": {"questions": p3}, "theme_words": theme}


SETS: list[dict[str, Any]] = [
    _set("01", "Set 1: a favourite shop",
         [("Daily routine", ["Which part of the day do you like best?", "Do you plan your day or just see what happens?",
                             "What do you usually do first when you get up?", "Has your routine changed in the last few years?"]),
          ("Your home", ["Do you live in a house or a flat?", "Which room do you spend most time in?",
                         "Would you like to change anything about your home?"])],
         "A small shop or market stall",
         "Describe a small shop or market stall that you like to visit.",
         ["where it is and what it sells", "how often you go there", "what the person who runs it is like"],
         "and explain why you prefer it to larger places",
         ["Why do some people choose to buy from small local businesses?",
          "How have the ways people shop changed in your country?",
          "Do you think big shopping centres harm the shops in a neighbourhood?",
          "What are the advantages of shopping online compared with going to a shop?",
          "How might shopping be different in twenty years?"],
         ["shop", "buy", "business", "market"]),
    _set("02", "Set 2: a memorable journey",
         [("Getting around", ["How do you usually travel to work or school?", "Is public transport good where you live?",
                              "Do you prefer to walk or to take a bus?", "What makes a journey enjoyable for you?"]),
          ("Studies or work", ["Do you work or are you a student?", "What do you like most about it?",
                               "Is there anything you would like to change about it?"])],
         "A journey by public transport",
         "Describe a journey you made by bus, train, tram or boat that you remember well.",
         ["where you were going and who you were with", "what you could see or hear on the way", "what happened during the journey"],
         "and explain why you still remember it",
         ["Why do many people prefer to travel by car even when public transport is available?",
          "What could a city do to persuade more people to use buses and trains?",
          "How does the cost of transport affect the places people choose to live?",
          "Is it better for governments to spend money on roads or on public transport?",
          "How do you think people will travel in the future?"],
         ["transport", "travel", "train", "bus", "road", "car"]),
    _set("03", "Set 3: cooking for others",
         [("Food", ["What food do you eat most often?", "Do you enjoy cooking?",
                    "Is there a food you disliked as a child but like now?", "Do you prefer eating at home or in restaurants?"]),
          ("Weather", ["What is the weather usually like where you live?", "Which season do you like best?",
                       "Does the weather change what you do at weekends?"])],
         "A meal you prepared for other people",
         "Describe a meal that you cooked, or helped to prepare, for other people.",
         ["who the meal was for and what the occasion was", "what you made and how you prepared it", "how the people reacted"],
         "and explain how you felt about the result",
         ["Do you think cooking skills should be taught in schools?",
          "How have eating habits changed in your country over the last generation?",
          "Why do people often feel that a home-cooked meal is special?",
          "Is it a good idea for busy people to rely on ready-made food?",
          "What can a shared meal tell us about a culture?"],
         ["cook", "meal", "food", "eat"]),
    _set("04", "Set 4: someone who taught you",
         [("Friends", ["Do you have many friends or a few close ones?", "How do you usually keep in touch with friends?",
                       "What do you enjoy doing together?", "Do you make friends easily?"]),
          ("Free time", ["What do you like to do in your free time?", "Is there a hobby you would like to try?",
                         "Do you prefer spending free time alone or with others?"])],
         "A person who helped you learn",
         "Describe a person who helped you to learn something new.",
         ["who the person is and how you know them", "what they taught you", "how they explained or showed it"],
         "and explain why their help made a difference",
         ["What qualities make someone a good teacher?",
          "Do young people learn better from teachers or from friends and family?",
          "How has the role of teachers changed because of the internet?",
          "Should students be allowed to choose what they learn at school?",
          "Why do some people find it hard to ask for help when they are learning?"],
         ["teach", "learn", "teacher", "student", "school"]),
    _set("05", "Set 5: a place in nature",
         [("Music", ["What kind of music do you listen to?", "Do you play an instrument?",
                     "When do you listen to music?", "Has your taste in music changed over time?"]),
          ("Mornings", ["Are you a morning person?", "What is your favourite way to start the day?",
                        "Do you eat breakfast every day?"])],
         "A place in nature you would visit again",
         "Describe a natural place, such as a forest, a lake or a beach, that you would like to visit again.",
         ["where it is and when you went there", "what you did and saw there", "who you were with"],
         "and explain why you would like to go back",
         ["Why do people feel calmer when they spend time in nature?",
          "What problems can large numbers of tourists cause in natural places?",
          "Who should be responsible for protecting wild places, governments or individuals?",
          "Do children today spend enough time outdoors?",
          "How might natural places change in the next fifty years?"],
         ["nature", "natural", "outdoor", "wild", "tourist", "environment"]),
    _set("06", "Set 6: a useful everyday object",
         [("Phones", ["How often do you use your phone?", "What do you mostly use it for?",
                      "Could you manage a day without it?", "Do you prefer to call or to send messages?"]),
          ("Weekends", ["What do you usually do at weekends?", "Do you like to plan your weekends in advance?",
                        "Is a weekend long enough for you to rest?"])],
         "An object or app you use every day",
         "Describe an object or an app on your phone that you use almost every day.",
         ["what it is and where you got it", "what you use it for", "how long you have used it"],
         "and explain why you find it so useful",
         ["How has technology changed the way people spend their free time?",
          "Do you think people depend too much on their devices?",
          "Is it a good idea for young children to have their own phones?",
          "How can technology help older people to stay independent?",
          "What new technology do you think will matter most in the future?"],
         ["technolog", "device", "phone", "digital", "app"]),
    _set("07", "Set 7: a local event",
         [("Your area", ["What is the area where you live like?", "Is it a good place for young people?",
                         "Do you know your neighbours?", "What would you improve in your area?"]),
          ("Clothes", ["What kind of clothes do you usually wear?", "Do you like to follow fashion?",
                       "Do you wear different clothes for special occasions?"])],
         "A local event or festival",
         "Describe a festival or public event in your area that you have attended.",
         ["what the event was and when it took place", "what people did there", "who you went with"],
         "and explain what you liked or disliked about it",
         ["Why are festivals important for a community?",
          "Do you think traditional celebrations are losing their meaning?",
          "Should local councils spend public money on festivals and events?",
          "How do big events change the life of a town while they are happening?",
          "What can visitors learn about a place by taking part in its celebrations?"],
         ["festival", "celebrat", "event", "tradition", "communit"]),
    _set("08", "Set 8: something that taught you something",
         [("Reading", ["Do you like reading?", "What do you usually read, and where?",
                       "Do you prefer paper books or screens?", "Did you read more when you were younger?"]),
          ("Sleep", ["How many hours do you usually sleep?", "Do you ever take naps?",
                     "What helps you sleep well?"])],
         "A book, film or programme that taught you something",
         "Describe a book, a film or a programme that taught you something new.",
         ["what it was and when you came across it", "what it was about", "what you learned from it"],
         "and explain why you would recommend it to others",
         ["Do people learn more from books or from films and videos?",
          "Why do some people prefer factual programmes to stories?",
          "How much should young people be trusted to choose what they read and watch?",
          "Is it harder to tell true information from false information than it used to be?",
          "What role should the media play in educating the public?"],
         ["book", "film", "programme", "media", "read", "learn", "information"]),
    _set("09", "Set 9: being part of a team",
         [("Exercise", ["Do you do any sport or exercise?", "Do you prefer exercising alone or with others?",
                        "What sports are popular in your country?", "Did you play sport at school?"]),
          ("Birthdays", ["How do you usually spend your birthday?", "Do you like giving surprises?",
                         "Which birthday do you remember best?"])],
         "A time you were part of a team",
         "Describe a time when you were part of a team that worked towards a shared goal.",
         ["what the team was and who was in it", "what you were trying to achieve", "what your own part was"],
         "and explain what you learned from working with the others",
         ["Why do some people work better in a team than on their own?",
          "Is competition between teams good for children?",
          "What can go wrong when a team has no clear leader?",
          "Do you think team sports teach skills that are useful at work?",
          "How has working in teams changed because of online communication?"],
         ["team", "compet", "group", "leader", "together", "work"]),
    _set("10", "Set 10: a skill you would like to learn",
         [("Work or study place", ["Where do you usually work or study?", "Is it a quiet place?",
                                   "What do you keep on your desk?", "Would you like to work or study somewhere different?"]),
          ("Colours", ["What is your favourite colour?", "Do colours affect your mood?",
                       "Did you like different colours when you were a child?"])],
         "A skill you would like to learn",
         "Describe a skill that you would like to learn in the future.",
         ["what the skill is", "how you would go about learning it", "how long you think it would take"],
         "and explain why you want to learn it",
         ["Do people learn practical skills more easily as children or as adults?",
          "Should schools spend more time on practical skills than on exams?",
          "How can adults find time to learn something new?",
          "Why do some skills become less useful as technology develops?",
          "What is the best way to stay motivated when learning something difficult?"],
         ["skill", "learn", "practical", "adult", "school"]),
    _set("11", "Set 11: an interesting building",
         [("Holidays", ["Do you like going on holiday?", "Do you prefer holidays at home or abroad?",
                        "What is the best holiday you have had?", "Who do you usually travel with?"]),
          ("Photographs", ["Do you take many photographs?", "What do you usually take photographs of?",
                           "Do you print your photographs or keep them on a device?"])],
         "A building you find interesting",
         "Describe a building, old or new, that you find interesting.",
         ["where it is and what it looks like", "what it is used for", "when you first saw it"],
         "and explain why it interests you",
         ["Is it more important to protect old buildings or to build new ones?",
          "How do the buildings in a city affect the way people feel?",
          "Why do some cities have mostly tall modern buildings?",
          "Should famous buildings be open to tourists, even if this causes damage?",
          "What would you want to see in the homes of the future?"],
         ["building", "architect", "city", "home", "old", "modern"]),
    _set("12", "Set 12: waiting for something",
         [("Gifts", ["Do you like giving gifts?", "What was the last gift you gave?",
                     "Do you prefer to receive something useful or something surprising?", "Is it better to make a gift or to buy one?"]),
          ("Time", ["Are you usually on time?", "Do you wear a watch?",
                    "Do you think you manage your time well?"])],
         "A time you had to wait",
         "Describe a time when you had to wait a long time for something.",
         ["what you were waiting for and where you were", "how long you waited", "what you did while you waited"],
         "and explain how you felt when it finally happened",
         ["Why do many people find waiting difficult?",
          "Do you think modern life makes people less patient?",
          "In which jobs is patience especially important?",
          "How do shops and services try to reduce waiting times?",
          "Is it good for children to learn to wait for things they want?"],
         ["wait", "patien", "time", "quick", "fast", "speed"]),
    _set("13", "Set 13: a piece of good advice",
         [("Languages", ["Which languages do you speak?", "Why did you start learning English?",
                         "Do you ever mix languages in everyday speech?", "Which language would you like to learn next?"]),
          ("Seasons", ["Which season do you enjoy most?", "Is there a season you dislike?",
                       "Do people in your country celebrate anything in a particular season?"])],
         "A piece of advice you were given",
         "Describe a piece of advice that someone gave you and that turned out to be useful.",
         ["who gave you the advice and when", "what the advice was", "what you did because of it"],
         "and explain why it was good advice",
         ["Who is better at giving advice, older people or people of your own age?",
          "Why do people sometimes ignore good advice?",
          "Is it better to learn from your own mistakes or from other people's experience?",
          "How do you think the advice parents give has changed over the generations?",
          "Can advice found online be trusted as much as advice from a friend?"],
         ["advice", "advise", "experience", "mistake", "older", "generation"]),
    _set("14", "Set 14: something old that you keep",
         [("Memory", ["Do you have a good memory?", "What do you find hard to remember?",
                      "Do you write things down to remember them?", "What is your earliest memory?"]),
          ("Pets", ["Have you ever had a pet?", "Are pets popular where you live?",
                    "Would you like to have a pet in the future?"])],
         "An old object you have kept",
         "Describe an old object that you have kept for a long time.",
         ["what it is and how you got it", "where you keep it now", "how often you look at it or use it"],
         "and explain why you have never thrown it away",
         ["Why do people become attached to objects that have little value?",
          "Do you think people today keep fewer things than people in the past?",
          "Is it better to repair old things or to replace them with new ones?",
          "How do advertisements make people want to buy new things?",
          "What do the objects people keep tell us about their lives?"],
         ["object", "thing", "keep", "buy", "possession", "old", "new"]),
]


def validate_sets(sets: list[dict[str, Any]] | None = None) -> list[str]:
    """Every structural problem in the practice sets ([] means fine). Run by the tests."""
    problems: list[str] = []
    sets = SETS if sets is None else sets
    seen_ids: set[str] = set()
    seen_text: set[str] = set()
    for s in sets:
        sid = s.get("id", "?")
        if sid in seen_ids:
            problems.append(f"{sid}: duplicate id")
        seen_ids.add(sid)
        p1 = s.get("part1") or []
        if len(p1) < 2:
            problems.append(f"{sid}: Part 1 needs at least two familiar topics")
        for g in p1:
            if len(g.get("questions", [])) < 3:
                problems.append(f"{sid}: Part 1 topic {g.get('topic')!r} needs at least three questions")
            for q in g.get("questions", []):
                if len(q.split()) > 14 or not q.endswith("?"):
                    problems.append(f"{sid}: Part 1 question should be short and end with ?: {q!r}")
        c = s.get("part2") or {}
        if not 3 <= len(c.get("bullets", [])) <= 4:
            problems.append(f"{sid}: a cue card has three or four bullet prompts")
        if not c.get("prompt", "").startswith("Describe") or not c.get("prompt", "").endswith("."):
            problems.append(f"{sid}: the cue card prompt should start with Describe")
        if not c.get("explain", "").startswith("and explain"):
            problems.append(f"{sid}: the last line of the card must ask the student to explain why")
        q3 = (s.get("part3") or {}).get("questions", [])
        if not 4 <= len(q3) <= 6:
            problems.append(f"{sid}: Part 3 needs four to six questions")
        words = [w.casefold() for w in s.get("theme_words", [])]
        if not words:
            problems.append(f"{sid}: no theme words linking Part 3 to the Part 2 topic")
        for q in q3:
            if not any(w in q.casefold() for w in words):
                problems.append(f"{sid}: Part 3 question is not linked to the Part 2 topic: {q!r}")
        every = [q for g in p1 for q in g["questions"]] + q3 + [c.get("prompt", "")] + list(c.get("bullets", []))
        for text in every:
            if text in seen_text:
                problems.append(f"{sid}: text used twice in the bank: {text!r}")
            seen_text.add(text)
    return problems


def public_ielts_speaking() -> dict[str, Any]:
    """What the page needs: prompts and the two timer lengths. No audio, no scores, no student data."""
    return {"label": LABEL, "prep_seconds": PREP_SECONDS, "speaking_seconds": SPEAKING_SECONDS,
            "privacy": PRIVACY, "self_check": SELF_CHECK, "sets": SETS}
