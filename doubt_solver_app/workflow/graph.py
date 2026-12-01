from langgraph.graph import START, END, StateGraph
from langgraph.checkpoint.memory import MemorySaver
from .state import DoubtSolverState
from .nodes import (
    entry_node,
    cache_check_node,
    librarian_node,
    empathy_node,
    scaffolding_level_node,
    history_summarise_node,
    teacher_node
)

## first message : entry -> cache_check -> (hit) teacher / (miss) librarian -> teacher
## follow-ups    : entry -> empathy -> scaffolding -> history_update -> teacher
## state is kept per thread_id in memory (MemorySaver)

## MemorySaver loses every conversation on restart and cannot be shared across workers.
## Set DOUBT_SOLVER_CHECKPOINT_DB to a SQLite path (pip install langgraph-checkpoint-sqlite)
## or swap in the Postgres saver for production.
import os
memory = MemorySaver()
_db = os.getenv("DOUBT_SOLVER_CHECKPOINT_DB")
if _db:
    try:
        import sqlite3
        from langgraph.checkpoint.sqlite import SqliteSaver
        memory = SqliteSaver(sqlite3.connect(_db, check_same_thread=False))
    except ImportError:
        print("[graph] langgraph-checkpoint-sqlite not installed; using MemorySaver")
workflow = StateGraph(DoubtSolverState)

workflow.add_node("entry", entry_node)
workflow.add_node("cache_check", cache_check_node)
workflow.add_node("librarian", librarian_node)
workflow.add_node("empathy", empathy_node)
workflow.add_node("scaffolding", scaffolding_level_node)
workflow.add_node("history_update", history_summarise_node)
workflow.add_node("teacher", teacher_node)

def route_entry(state:DoubtSolverState):
    return "first" if state["is_first_query"] else "not_first"

def route_cache(state:DoubtSolverState):
    return "hit" if state.get("cache_hit") else "miss"

workflow.add_edge(START, "entry")
workflow.add_conditional_edges("entry", route_entry, {"first": "cache_check", "not_first": "empathy"})
workflow.add_conditional_edges("cache_check", route_cache, {"hit": "teacher", "miss": "librarian"})
workflow.add_edge("librarian", "teacher")
workflow.add_edge("empathy", "scaffolding")
workflow.add_edge("scaffolding", "history_update")
workflow.add_edge("history_update", "teacher")
workflow.add_edge("teacher", END)

graph = workflow.compile(checkpointer=memory)
