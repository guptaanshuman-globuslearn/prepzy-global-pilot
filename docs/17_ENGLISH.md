# 17 · English (IELTS and TOEFL)

> Historical record (v0.6, 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

English is now a real assessment subsystem, not a placeholder. The implementation covers IELTS Academic/General and the current TOEFL iBT task taxonomy, with a strict distinction between deterministic objective scoring and calibrated productive-language scoring.

The current TOEFL format implemented here is the post-21-Jan-2026 taxonomy: Reading (Complete the Words, Read in Daily Life, Read an Academic Passage), Listening (Listen and Choose a Response, Conversation, Announcement, Academic Talk), Writing (Build a Sentence, Write an Email, Academic Discussion), and Speaking (Listen and Repeat, Take an Interview). ETS states the updated TOEFL uses a 1–6 scale and is adaptive.

IELTS Writing implements Academic Task 1/2 and General Training Task 1/2 with the official four-criterion structure. Task 2 receives twice the weighting of Task 1, and the IELTS overall band is calculated from the four section scores and rounded to the nearest half band.

No code path in this release should imply that Prepzy's AI score is an official test result. Calibration, licensing, representative gold data and independent validation remain release prerequisites.
