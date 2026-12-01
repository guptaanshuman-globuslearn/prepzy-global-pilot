import html2text
from ..cache import get_doubt_solver_cache
from ..agents.librarian import librarian_agent
from ..agents.empathy import empathy_agent
from ..agents.teacher import first_query_teacher_agent,teacher_agent
from ..agents.history_summary import history_summarising_agent
from .state import DoubtSolverState

async def entry_node(state:DoubtSolverState):
    print("Entry Node")
    if len(state.get("conversation_history", [])) != 0:
        return {"is_first_query": False}

    return {
        "is_first_query": True,
        "conversation_history": [],
        "llm_responses": [],
        "db_context": "",
        "solution": [],
        "concept_cards": [],
        "sources": {},
        "intent": "",
        "stuck_count": 0,
        "frustration_count": 0,
        "give_final_solution": False,
        "reached_final_solution": False,
        "scaffolding_level": 1,
    }

async def cache_check_node(state:DoubtSolverState):
    print("Check Cache Node")
    cached = await get_doubt_solver_cache(
        query_text=state["user_queries"][0],
        sub_name=state["sub_name"],
        class_name=state["class_name"],
    )
    if cached:
        return {
            "cache_hit": True,
            "sources": cached["sources"],
            "images_metadata": cached["images_metadata"],
            "solution": cached["solution"],
            "concept_cards": cached["concept_cards"],
        }
    return {"cache_hit": False}

async def librarian_node(state:DoubtSolverState):
    print("Librarian Node")
    response = await librarian_agent(
        user_query=state['user_queries'][0],
        class_name=state['class_name'],
        sub_name=state['sub_name']
    )
    return {
        "db_context": response.get("context",""),
        "sources": response.get("sources",{}),
        "images_metadata": response.get("images_metadata",[])
    }

async def empathy_node(state:DoubtSolverState):
    print("Empathy Node")
    response = await empathy_agent(
        student_message=state["user_queries"][-1],
        main_problem=state["user_queries"][0],
        recent_context=state['conversation_history'][-1],
        sub_name=state.get("sub_name") or ""
    )

    ## different problem/subject: teacher redirects, stuck_count is not increased
    if response == "OFF_TOPIC":
        return {"intent": response, "give_final_solution": False}

    if response == "STUCK":
        return {
            "intent": response,
            "stuck_count": state.get("stuck_count", 0) + 1,
            "give_final_solution": False
        }

    if response == "FINAL_SOLUTION_SEEKING":
        return {"intent": response, "give_final_solution": True}

    return {"intent": "PROGRESSING", "give_final_solution": False}

async def scaffolding_level_node(state:DoubtSolverState):
    print("Scaffolding level node")
    stuck = state.get("stuck_count", 0)

    if stuck <= 3:
        scaffolding_level = 1
    elif stuck <= 6:
        scaffolding_level = 2
    elif stuck <= 9:
        scaffolding_level = 3
    elif stuck <= 12:
        scaffolding_level = 4
    else:
        scaffolding_level = 5

    return {
        "scaffolding_level": scaffolding_level,
        "give_final_solution": state.get("give_final_solution", False) or scaffolding_level == 5
    }

async def history_summarise_node(state:DoubtSolverState):
    print("Summarising history node")
    new_summary,trimmed_history = await history_summarising_agent(
        conversation_history=state.get("conversation_history",[]),
        existing_summary=state.get("summary",""),
        max_turns=6,
        keep_last=2
    )
    return {"conversation_history": trimmed_history, "summary": new_summary}

async def teacher_node(state:DoubtSolverState):
    print("Teacher Node")

    if state['is_first_query']:
        response = await first_query_teacher_agent(
            target_problem=state['user_queries'][0],
            user_query=state['user_queries'][-1],
            context=state.get('db_context',""),
            solution=state.get('solution')
        )
    else:
        history = []
        if state.get("summary"):
            history.append({"role": "system", "content": f"Previous conversation summary:\n{state['summary']}"})
        for turn in state.get("conversation_history",[]):
            history.append({"role": "student", "content": turn.get("student")})
            history.append({"role": "tutor", "content": turn.get("tutor")})

        response = await teacher_agent(
            target_problem=state['user_queries'][0],
            user_query=state['user_queries'][-1],
            solution=state.get('solution',[]),
            intent=state.get('intent',""),
            give_final_solution=state.get('give_final_solution',False),
            history=history,
            sub_name=state.get("sub_name") or ""
        )

    final_response = response.get("response","")
    message_pair = {
        "student": state['user_queries'][-1],
        "tutor": html2text.html2text(final_response)
    }

    return {
        "llm_responses": state.get("llm_responses",[]) + [final_response],
        "image": response.get("image"),
        "conversation_history": state.get("conversation_history", []) + [message_pair],
        "reached_final_solution": (
            state.get("reached_final_solution", False)
            or state.get("give_final_solution", False)
        )
    }
