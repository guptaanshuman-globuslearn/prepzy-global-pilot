import operator
from typing import List,Dict,TypedDict,Annotated,Optional

class DoubtSolverState(TypedDict):
    class_name:str
    sub_name:str

    user_queries: Annotated[List[str], operator.add]  ## [0] is the target problem, [-1] the latest message
    is_first_query: bool

    db_context:str

    llm_responses: List[str]
    image:str  ## response image url

    solution: List[Dict]       ## private step-by-step solution (from the concept-cards route)
    concept_cards: List[Dict]  ## cards shown to the student

    sources: Dict
    images_metadata: Optional[List]

    intent:str  ## PROGRESSING | STUCK | FINAL_SOLUTION_SEEKING | OFF_TOPIC
    stuck_count: int
    frustration_count:int

    give_final_solution:bool
    reached_final_solution: bool

    conversation_history: List[Dict]
    summary: Optional[str]

    scaffolding_level: int

    cache_hit:bool
    cache_stored:bool
