from typing import List,Dict,Tuple,Optional
from ..llm import get_llm
from ..prompts.history_summary import summary_prompt

## History summariser: keeps the chat history short for the teacher (Groq)
groq_llm = get_llm("openai/gpt-oss-20b")
summary_chain = summary_prompt|groq_llm

def format_history_for_summary(history: List[Dict]) -> str:
    lines = []
    for turn in history:
        lines.append(f"student: {turn.get('student', '')}")
        lines.append(f"tutor: {turn.get('tutor', '')}")
    return "\n".join(lines)

async def history_summarising_agent(
    conversation_history: List[Dict],
    existing_summary: Optional[str],
    max_turns: int = 6,
    keep_last: int = 2
) -> Tuple[Optional[str], List[Dict]]:

    if len(conversation_history) <= max_turns:
        return existing_summary, conversation_history

    to_summarize = conversation_history[:-keep_last]
    remaining = conversation_history[-keep_last:]

    result = await summary_chain.ainvoke({
        "existing_summary": existing_summary or "",
        "new_conversation": format_history_for_summary(to_summarize)
    })
    return result.content, remaining
