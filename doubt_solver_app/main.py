## Standalone Doubt Solver API (same behaviour and same routes as the main app's doubt solver)
## Run from src/:  uvicorn tmp.doubt_solver_app.main:app --host 0.0.0.0 --port 8001
##
## Flow for one conversation (one thread_id = one problem of one subject):
##   1. POST /doubt-solver/v2                 first message -> first Socratic reply (fast)
##   2. POST /doubt-solver/v3/concept-cards   same first message -> solution + 2-5 concept cards (with images),
##                                            stored in the thread's state for the teacher
##   3. POST /doubt-solver/v2                 every follow-up message -> intent check -> teacher reply
import asyncio
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, model_validator

from .workflow.graph import graph
from .agents.librarian import librarian_agent
from .agents.solver import solver_agent,MIN_CONCEPT_CARDS,MAX_CONCEPT_CARDS
from .cache import get_doubt_solver_cache,set_doubt_solver_cache
from .handoff_adapter import EXAM_CLASSES, HandoffError, to_state
from .solution_guard import guard

app = FastAPI(title="Doubt Solver")

origins = [
    "http://localhost:8000",
    "https://aitutor.globuslearn.com",
    "https://cmsserver.globuslearn.com",
    "http://cmsserver.globuslearn.com",
    "http://aitutor.globuslearn.com",
    "https://staging-cms-app.prepzy.ai",
    "https://app.cms.prepzy.ai",
    "https://api.cms.prepzy.ai",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["DELETE", "GET", "POST", "PUT"],
    allow_headers=["*"],
    expose_headers=["*"],
)

NEET_CLASS_NAME = "NEET-UG"
NEET_SUBJECTS = ["NEET-BOTANY", "NEET-ZOOLOGY", "NEET-PHYSICS", "NEET-CHEMISTRY"]

class PromptRequest(BaseModel):
    query: str
    class_name: str
    sub_name: Optional[str] = None
    thread_id: str
    answer_key: Optional[str] = None   ## SAT/GRE/GMAT/ACT: lets solution_guard verify the LLM

    ## NEET namespaces in pinecone are the exact sub_name, so wrong format silently returns no context
    @model_validator(mode="after")
    def validate_class_and_subject(self):
        class_name = self.class_name
        sub_name = self.sub_name or ""

        if class_name == NEET_CLASS_NAME:
            if sub_name not in NEET_SUBJECTS:
                raise ValueError(
                    f"sub_name '{self.sub_name}' is not correct for class_name '{NEET_CLASS_NAME}'. "
                    f"sub_name should be one of {NEET_SUBJECTS}"
                )
        elif "NEET" in class_name.upper():
            raise ValueError(
                f"class_name '{class_name}' is not correct. class_name should be '{NEET_CLASS_NAME}'"
            )
        elif sub_name.upper().startswith("NEET"):
            raise ValueError(
                f"sub_name '{sub_name}' is only valid with class_name '{NEET_CLASS_NAME}', got class_name '{class_name}'"
            )
        return self

class HandoffRequest(BaseModel):
    thread_id: str
    payload: dict
    answer_key: Optional[str] = None

def thread_config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}

@app.get("/health")
async def health():
    return {"status": "ok"}

## Prepzy Check handoff (SAT / GRE / GMAT / ACT): start the walkthrough at the student's
## first wrong step with the checker's verified solution. No retrieval, no solver call, no cache.
@app.post("/doubt-solver/v3/from-check")
async def doubt_solver_from_check(body: HandoffRequest):
    try:
        state = to_state(body.payload)
    except HandoffError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await graph.aupdate_state(thread_config(body.thread_id), state)
    return {"thread_id": body.thread_id, "opening": state["llm_responses"][0],
            "solution_steps": len(state["solution"])}

## conversational route: first message and every follow-up
@app.post("/doubt-solver/v2")
async def doubt_solver(payload: PromptRequest):
    initial_input = {
        "user_queries": [payload.query],
        "class_name": payload.class_name,
        "sub_name": payload.sub_name
    }
    return await graph.ainvoke(initial_input, thread_config(payload.thread_id))

## concept cards route: called once with the first message, in the background of the first reply
@app.post("/doubt-solver/v3/concept-cards")
async def doubt_solver_concept_cards(payload: PromptRequest):
    config = thread_config(payload.thread_id)

    cached = await get_doubt_solver_cache(
        query_text=payload.query,
        sub_name=payload.sub_name,
        class_name=payload.class_name,
    )

    ## cached results with fewer than MIN_CONCEPT_CARDS cards are regenerated
    if cached and len(cached.get("concept_cards") or []) >= MIN_CONCEPT_CARDS:
        concept_cards = cached["concept_cards"][:MAX_CONCEPT_CARDS]
        await graph.aupdate_state(config, {
            "sources": cached["sources"],
            "images_metadata": cached["images_metadata"],
            "solution": cached["solution"],
            "concept_cards": concept_cards,
        })
        return {
            "concept_cards": concept_cards,
            "sources": cached["sources"],
        }

    librarian_response = await librarian_agent(
        user_query=payload.query,
        class_name=payload.class_name,
        sub_name=payload.sub_name,
        include_math_images=True
    )
    context = librarian_response.get("context","")
    sources = librarian_response.get("sources",{})
    images_metadata = librarian_response.get("images_metadata",[])

    solver_response = await solver_agent(
        user_query=payload.query,
        class_name=payload.class_name,
        context=context,
        sources=sources,
        images=images_metadata
    )
    solution = [step.model_dump() for step in solver_response.solution]
    concept_cards = [card.model_dump() for card in solver_response.concept_cards]
    verified = True
    if payload.class_name in EXAM_CLASSES:
        ## exam questions: the LLM solution must end on the key, else it is not cached
        solution, verified = guard(solution, payload.answer_key, None)

    ## never cache a result with too few cards, or an unverified exam solution
    if len(concept_cards) >= MIN_CONCEPT_CARDS and verified:
        asyncio.create_task(
            set_doubt_solver_cache(
                query_text=payload.query,
                sub_name=payload.sub_name,
                class_name=payload.class_name,
                sources=sources,
                images_metadata=images_metadata,
                solution=solution,
                concept_cards=concept_cards,
            )
        )
    else:
        print(f"[concept_cards] {len(concept_cards)} concept card(s), not caching")

    await graph.aupdate_state(config, {
        "db_context": context,
        "sources": sources,
        "images_metadata": images_metadata,
        "solution": solution,
        "concept_cards": concept_cards,
    })

    return {
        "concept_cards": concept_cards,
        "sources": sources,
    }
