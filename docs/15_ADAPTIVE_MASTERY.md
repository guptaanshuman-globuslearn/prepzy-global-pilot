# Adaptive mastery loop

> Historical record (v0.5, 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Prepzy now has a deterministic closed-loop practice selector at `GET /v1/next-question`.

The selector uses the student's BKT skill state, recurring misconception history, question
difficulty and recent question history. It never creates or alters question content.

The intended loop is:

`diagnostic -> check -> verified mistake -> BKT update -> misconception history -> next question -> mastery check`

This is a product differentiator, not a claim of psychometric equivalence to an official adaptive
exam. The recommendation engine is deterministic and can therefore be regression-tested.

## API

`GET /v1/next-question?cartridge_id=sat_math&limit=5`

Requires `X-Student-Id` and `X-Student-Token`, just like the profile endpoint.

Optional `skill=` pins practice to one validated cartridge skill.

The response contains only student-safe fields: question, choices, skill, difficulty, reason and
current target mastery. Answer keys, solutions and traps are never returned.
