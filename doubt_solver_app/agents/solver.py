from pydantic import BaseModel
from typing import List,Optional
from ..llm import get_llm
from ..prompts.solver import solver_prompt_v3

## Solver: full step-by-step solution (private, used by the teacher) + concept cards (shown to the student)
MIN_CONCEPT_CARDS = 2  ## fewer than this -> retry once
MAX_CONCEPT_CARDS = 5  ## prompt asks for 2-4; up to 5 is tolerated, extra cards are dropped

class SolutionStep(BaseModel):
    step_no: int
    title: str
    explanation: str
    image_url: Optional[str]=None
    image_description: Optional[str]=None

class ConceptCard(BaseModel):
    card_no: int
    title: str
    explanation: str
    image_url: Optional[str]=None
    image_description: Optional[str]=None

class SolverResponse(BaseModel):
    solution:List[SolutionStep]
    concept_cards: List[ConceptCard]

llm = get_llm("gpt-6-luna", timeout=120)
chain = solver_prompt_v3|llm.with_structured_output(SolverResponse)

def _retry_feedback(card_count: Optional[int]) -> str:
    if card_count is None:
        return ""
    return (
        f"\n⚠️ RETRY NOTICE: Your previous response had {card_count} concept card(s), which is INVALID. "
        f"Generate between {MIN_CONCEPT_CARDS} and 4 concept cards this time.\n"
    )

def _limit_cards(res: SolverResponse) -> SolverResponse:
    if len(res.concept_cards) > MAX_CONCEPT_CARDS:
        print(f"[solver] {len(res.concept_cards)} concept cards, keeping first {MAX_CONCEPT_CARDS}")
        res.concept_cards = res.concept_cards[:MAX_CONCEPT_CARDS]
    for i, card in enumerate(res.concept_cards, start=1):
        card.card_no = i
    return res

async def solver_agent(user_query:str,class_name:str,context:str,sources:dict,images:list) -> SolverResponse:
    inputs = {
        "user_query":user_query,
        "context":context,
        "sub_name":(sources or {}).get("Subject",""),
        "class_name":class_name,
        "images":images
    }

    first = None
    try:
        first = await chain.ainvoke({**inputs, "card_feedback": _retry_feedback(None)})
        if len(first.concept_cards) >= MIN_CONCEPT_CARDS:
            return _limit_cards(first)
        print(f"[solver] only {len(first.concept_cards)} concept card(s), retrying once")
    except Exception as e:
        print(f"[solver] first attempt failed, retrying once: {e!r}")

    try:
        second = await chain.ainvoke({
            **inputs,
            "card_feedback": _retry_feedback(len(first.concept_cards) if first else 0)
        })
    except Exception as e:
        if first is None:
            raise
        print(f"[solver] retry failed, using first attempt: {e!r}")
        return _limit_cards(first)

    if first is not None and len(first.concept_cards) > len(second.concept_cards):
        second = first
    if len(second.concept_cards) < MIN_CONCEPT_CARDS:
        print(f"[solver] still {len(second.concept_cards)} concept card(s) after retry")
    return _limit_cards(second)
