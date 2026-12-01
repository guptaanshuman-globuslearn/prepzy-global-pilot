import time
import httpx
from ..llm import get_llm
from ..config import TYPESAFE_API_KEY,TYPESAFE_JEV_MODEL
from ..prompts.empathy import intent_prompt

## Empathy / intent classifier for follow-up messages: Jev first, gpt-6-luna fallback
JEV_URL = "https://api.typesafe.ai/v1/systemone"
JEV_TIMEOUT_SECS = 1.5

_client = httpx.AsyncClient(timeout=JEV_TIMEOUT_SECS)

INTENTS = ("PROGRESSING", "STUCK", "FINAL_SOLUTION_SEEKING", "OFF_TOPIC")

INTENT_CRITERIA = {
    "PROGRESSING": (
        "The student is actively engaged: attempting steps or calculations, giving an answer (even a wrong "
        "or unsure one), asking to verify, thinking aloud, asking what to do next, or asking to continue with "
        "a specific step/part of the problem during the guided flow."
    ),
    "STUCK": (
        "The student cannot proceed: expresses confusion ('I don't understand', 'samajh nahi aaya'), asks for "
        "a formula, rule or method, or asks what to do without attempting anything."
    ),
    "FINAL_SOLUTION_SEEKING": (
        "The student explicitly asks for the final answer or the complete solution, or explicitly gives up "
        "('just tell me the answer', 'bas answer bata do') for the main problem."
    ),
    "OFF_TOPIC": (
        "The student asks about something NOT needed to solve the main problem: a question from a different "
        "subject (e.g. a maths integral during a chemistry problem), a different problem or question of the same "
        "subject, or a short follow-up continuing such a request ('I meant that', 'please just solve it'). "
        "NEVER off-topic: a concept, formula or rule needed to solve the main problem (e.g. 'what is oxidation?' "
        "in a redox problem), greetings, thanks, 'ok', 'explain again'."
    ),
}

## gpt-6-luna only takes temperature 1; no reasoning keeps the label fast
fallback_llm = get_llm("gpt-6-luna", timeout=30, reasoning_effort="none")
chain = intent_prompt|fallback_llm


async def _ask_jev(student_message:str,main_problem:str,recent_context:dict,sub_name:str="") -> str:
    if not TYPESAFE_API_KEY:
        raise RuntimeError("TYPESAFE_API_KEY is not set")
    recent_context = recent_context or {}
    body = {
        "model": TYPESAFE_JEV_MODEL,
        "state": {
            "student_message": student_message,
            "subject": sub_name,
            "main_problem": main_problem,
            "previous_student_turn": recent_context.get("student", ""),
            "previous_tutor_turn": recent_context.get("tutor", ""),
        },
        "questions": {
            "intent": {
                "type": "choice",
                "instructions": (
                    "You are the intent classifier of a Socratic tutoring system. Classify `student_message` "
                    "using `main_problem` and the previous tutor/student turn. The message may be in English, "
                    "Hindi or Hinglish. Incorrect or uncertain reasoning still counts as PROGRESSING. Asking to "
                    "solve a specific part/step the tutor asked them to attempt is PROGRESSING unless the student "
                    "explicitly asks for the final answer. One conversation is for ONE problem of ONE subject "
                    "(`main_problem` in `subject`): anything not needed to solve it is OFF_TOPIC, and OFF_TOPIC "
                    "takes priority over every other label."
                ),
                "criteria": INTENT_CRITERIA,
            },
        },
    }
    response = await _client.post(JEV_URL, json=body, headers={"Authorization": f"Bearer {TYPESAFE_API_KEY}"})
    response.raise_for_status()
    answer = response.json()["answers"]["intent"]
    print(f"[empathy] Jev confidence: {answer.get('confidence')}")
    return answer["choice"]


async def _ask_fallback(student_message:str,main_problem:str,recent_context:dict,sub_name:str="") -> str:
    result = await chain.ainvoke({
        "student_message":student_message,
        "main_problem":main_problem,
        "recent_context":recent_context,
        "subject":sub_name
    })
    return result.content.strip().replace('"', '').replace("'", "").upper()


async def empathy_agent(student_message:str,main_problem:str,recent_context:dict,sub_name:str="") -> str:
    start = time.perf_counter()
    try:
        intent = await _ask_jev(student_message, main_problem, recent_context, sub_name)
        source = "jev"
    except Exception as e:
        print(f"[empathy] Jev failed, using gpt-6-luna classifier: {e!r}")
        intent = await _ask_fallback(student_message, main_problem, recent_context, sub_name)
        source = "gpt-6-luna"
    if intent not in INTENTS:
        intent = "PROGRESSING"
    print(f"Empathy : {intent} ({source} {time.perf_counter() - start:.2f}s)")
    return intent
