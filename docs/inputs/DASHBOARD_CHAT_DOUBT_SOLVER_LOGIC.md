# Part A — Dashboard Chat (v2)

## 1. Input

> • Student question (required, cannot be blank).
>
> • Class: Class 6 to Class 12.
>
> • Medium: English or Hindi (English if not sent).
>
> • Previous chat messages (optional).

## 2. Understanding the question

Three checks run at the same time:

> • **Subject:** an AI model picks the subject from the class's subject
> list, or labels the question as a **Greeting** or **General** (not
> about a subject). Class 6–10: Social Science, Science, Mathematics,
> English, Hindi. Class 11–12: Physics, Chemistry, Biology, Mathematics,
> History, Geography, Political Science, Economics, Sociology, English,
> Accountancy, Business Studies, Hindi.
>
> • **Language** of the question: Hindi, Hinglish or English.
>
> • **Visual request:** does the student explicitly ask for a mind map
> or a flowchart? Otherwise it is a normal text question.

## 3. Choosing the content to search

> • If the medium is Hindi, the subject becomes its Hindi-medium version
> (e.g. Mathematics → Mathematics – Hindi). Hindi, English, Greeting and
> General do not change.
>
> • **General rescue:** if the question was labelled General, every
> subject of the class (in the chosen medium) is searched once. If the
> best match scores **0.65 or more**, that subject is used instead of
> General.
>
> • Each subject + class + medium has its own section in the textbook
> search index.

## 4. Cache check

> • Before doing any work, a saved answer is looked up using the
> question, subject, class and reply language.
>
> • First an exact match of the same question; otherwise a similar
> question with similarity **≥ 0.85** (greetings: **≥ 0.75**).
>
> • A saved answer is only reused for the same subject, class and reply
> language.
>
> • Greetings are saved by question + language only. **General questions
> are never saved.**
>
> • On a cache miss the answer is created (steps 5–7) and saved in the
> background, so the student does not wait for the save.

## 5. Textbook search

> • Skipped for Greeting and General questions.
>
> • The 2 closest textbook chunks for the subject and class are fetched.
>
> • A chunk is used only if its match score passes the limit: Hindi
> **0.30**, English **0.40**, all other subjects **0.40**.
>
> • Kept chunks are joined into the context. The source (class, subject,
> book, chapter, lecture) and subject id come from the best chunk.
>
> • Textbook images (link + description) attached to the kept chunks are
> collected.

## 6. Writing the answer

**Normal text question (or Greeting / General):**

> • The answer is written in the student's language with a matching
> prompt (Hindi, Hinglish or English).
>
> • The tutor answers only from the textbook context, handles greetings
> and out-of-syllabus questions, and formats the reply as styled HTML
> (blue \#013499, Gilroy, 15px).
>
> • Up to 3 follow-up questions are given, only when the answer came
> from the context.
>
> • If the AI call fails: “Sorry, I couldn't process that right now.
> Please try again.” with no follow-ups.
>
> • **Image check:** when textbook images were found, a second AI step
> decides whether one image (at most) helps the answer. It may only
> remove image markers or add a short image reference — it must not
> rewrite the answer. If this check fails, the answer is kept and the
> first image is shown.

**Mind map / flowchart request (subject questions only):**

> • A short answer (50–60 words) is written strictly from the context.
> If the context does not have enough detail, the reply says the
> syllabus doesn't give enough detail to create it.
>
> • The mind map or flowchart is then drawn as a picture from that
> answer. If the picture is created, it is returned as an image and the
> text becomes “Sure! Here is your requested mindmap/flowchart.” If
> drawing fails, the text answer is returned.
>
> • No textbook image is attached on this path.

## 7. Output

|            |                                                              |
|------------|--------------------------------------------------------------|
| **Field**  | **Meaning**                                                  |
| input      | The student's question                                       |
| output     | HTML answer                                                  |
| followups  | Up to 3 follow-up questions                                  |
| base64     | Mind map / flowchart picture (empty otherwise)               |
| url        | Chosen textbook image (max 1)                                |
| sources    | Class, Subject, Book, Chapter, Lecture (empty if no context) |
| subject_id | Subject id of the best chunk (empty if no context)           |

**Any error** (including an invalid class): the student gets “Oops!
Something went wrong while processing your request. Please try again in
a few moments.” with empty follow-ups, picture and sources.

## 8. AI calls per new question

> • Subject + language + visual check (together), then the answer, then
> the image check when images exist.
>
> • General questions add one search per subject of the class.
>
> • A cache hit skips the textbook search and all answer-writing steps.

# Part B — Doubt Solver (latest: v3 conversation + v4 concept cards)

The doubt solver has two calls that share one session (thread id):

> • **Concept cards call (v4):** creates the full step-by-step solution
> and 2–5 concept cards, returns the cards, and stores the solution in
> the session.
>
> • **Conversation call (v3):** the tutor guides the student turn by
> turn using that stored solution, without giving the answer away
> straight away.

## 1. Input (both calls)

> • Student question.
>
> • Class (Class 6–12, or NEET-UG).
>
> • Subject (required). For NEET-UG it must be NEET-Botany,
> NEET-Zoology, NEET-Physics or NEET-Chemistry; NEET subjects are not
> allowed with other classes and vice versa.
>
> • Session (thread) id.
>
> • Medium: English or Hindi (English if not sent).

## 2. Subject, medium and language

> • **NEET:** the subject is used as sent.
>
> • **CBSE:** Hindi medium is used if the request says Hindi **or** the
> subject is already a Hindi-medium subject; the subject is then mapped
> to its Hindi-medium version (Hindi and English subjects stay the
> same).
>
> • At the same time the question's language is detected: Hindi,
> Hinglish or English (anything else counts as English).
>
> • Every reply is written in that language: Hindi in Devanagari using
> NCERT Hindi-medium terms (English term in brackets the first time),
> Hinglish in Roman script only, English only in English. Maths,
> formulas, numbers, units and image links stay unchanged.

## 3. Concept cards call (v4)

**Step 1 – Cache check**

> • A saved result is looked up by question + subject + class + reply
> language.
>
> • Exact same question first. If not found, a very similar question
> (**≥ 0.97**) is accepted — but **questions containing numbers are only
> reused on an exact match**.
>
> • A saved result is used only if it has at least **2** concept cards
> (otherwise it is regenerated). At most **5** cards are returned.
>
> • On a hit, the saved solution, cards, sources and images are written
> into the session, and the cards + sources are returned.

**Step 2 – Textbook search (on a cache miss)**

> • Searches the subject + class (+ medium) section of the textbook
> index (NEET has its own index).
>
> • **Maths only:** the question is first turned into the underlying
> concepts by an AI step, and those concepts are searched instead of the
> raw question.
>
> • The 2 closest chunks are joined into the context. Source details
> come from the best chunk.
>
> • Images from those chunks are collected (duplicates removed),
> including for Maths.
>
> • If the search fails or finds nothing, context, sources and images
> are empty.

**Step 3 – Solution + concept cards**

> • One AI step writes both, strictly from the context, for the
> student's class and in the student's language:
>
> – a step-by-step solution with the fewest clear steps;
>
> – 2 to 4 concept cards (title + explanation), logically ordered and
> not repeating each other.
>
> • **Image rules:** an image is optional and used only when it really
> helps (diagrams, graphs, figures, apparatus, maps, number lines).
> Never images of formulas or plain text, never pictures of people. At
> most one image per step and per card; the same image is not used on
> two cards; an important image that fits no step goes on the last step.
> Image links must be copied exactly.
>
> • **Card-count retry:** if fewer than 2 cards come back (or the call
> fails), it is tried once more with a note saying the previous answer
> had too few cards. The result with more cards is kept. More than 5
> cards → only the first 5 are kept, and cards are renumbered 1, 2, 3…

**Step 4 – Save and return**

> • The result is saved to the cache in the background **only if it has
> at least 2 cards**.
>
> • Context, sources, images, solution and cards are written into the
> session so the conversation can use them.
>
> • Returns: **concept cards** (number, title, explanation, image link,
> image note) and **sources** (class, subject, book, chapter, lecture).

## 4. Conversation call (v3)

**First message of a session**

> • The session is reset (empty history, no solution, stuck count 0,
> help level 1).
>
> • A saved solution is looked up for the question (older cache: exact
> match, or ≥ 0.97 similarity unless the question has numbers; not
> language-aware). Hit → the saved solution is loaded. Miss → the
> textbook is searched for context (Maths images are not collected
> here).
>
> • **Tutor reply:** if a solution is already in the session (from the
> cache or from the concept cards call), the tutor opens the problem
> using it. If not, the tutor opens from the textbook context only.

**Every later message**

> • **Intent check:** the student's message is classed as Progressing,
> Stuck, Asking for the final solution, or Off-topic (Hindi/Hinglish
> replies and wrong attempts still count as Progressing).
>
> • **Help level:** every “Stuck” adds 1 to the stuck count. Level 1 up
> to 3 stuck, level 2 up to 6, level 3 up to 9, level 4 up to 12, level
> 5 after that. Level 5 means the full solution is given.
>
> • **History:** after 6 turns, older turns are summarised and only the
> last 2 are kept in full.
>
> • **Tutor reply** (in the student's language):
>
> – Off-topic → the tutor brings the student back to the problem
> (checked first, so even a level-5 student who goes off-topic is
> redirected, not given the solution).
>
> – Asked for the final solution, or level 5 → the full worked solution.
>
> – Otherwise → a guiding hint matched to the intent and the solution
> steps, without giving the answer.
>
> • Each reply is added to the history and may include an image. Once
> the final solution has been given, the session remembers it.

## 5. How the two calls work together

> • Both calls use the same session id, so the solution created by the
> concept cards call is what the tutor uses in the conversation.
>
> • The concept cards call writes into the session as if it were the
> tutor's last step, so it can be called more than once on the same
> session and the next chat message continues normally.
>
> • Sessions are kept in server memory, so they are lost when the server
> restarts.
