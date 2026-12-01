"""The question browser (GET /v1/cartridges/{id}/questions, used by Check my working) returns text and choices only.
A question that says "in the figure shown" is useless without its figure, so the browser never offers one;
Practice, which does show the figure, still serves them."""
from __future__ import annotations

from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store


def test_figure_and_table_questions_are_not_offered_by_the_browser():
    c = TestClient(create_app(store=Store(":memory:")))
    cart = c.app.state.cartridges["sat_math"]
    visual = {q.id for q in cart.questions.values() if isinstance(q.stimulus, dict) and (q.stimulus.get("figure") or q.stimulus.get("table"))}
    assert len(visual) >= 400                                              # the SAT figure items exist and are in the bank
    listed = c.get("/v1/cartridges/sat_math/questions", params={"limit": 200}).json()
    assert len(listed) == 200 and not ({r["id"] for r in listed} & visual)
    found = c.get("/v1/cartridges/sat_math/questions", params={"q": "In the figure shown, what is the value of x?", "limit": 50}).json()
    assert found and not ({r["id"] for r in found} & visual)
    some = next(iter(sorted(visual)))
    assert some in cart.questions                                           # still in the bank, so Practice can serve it
