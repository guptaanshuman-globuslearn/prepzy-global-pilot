from typing import Dict,Optional
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI
from .config import OPENAI_API_KEY,GROQ_API_KEY

## models used by the doubt solver
## gpt-4.1-mini : librarian query rewrite, teacher
## gpt-6-luna   : solver (solution + concept cards), empathy fallback (only takes temperature 1)
## openai/gpt-oss-20b (Groq) : history summary
GROQ_MODELS = {"openai/gpt-oss-20b"}
DEFAULT_TEMPERATURE_ONLY_MODELS = {"gpt-6-luna"}

_LLM_CACHE: Dict[tuple, object] = {}

def get_llm(
    model_name: str,
    temperature: float = 0,
    timeout: Optional[float] = None,
    max_retries: int = 2,
    reasoning_effort: Optional[str] = None,
):
    if model_name in DEFAULT_TEMPERATURE_ONLY_MODELS:
        temperature = 1

    cache_key = (model_name, temperature, timeout, max_retries, reasoning_effort)
    if cache_key in _LLM_CACHE:
        return _LLM_CACHE[cache_key]

    if model_name in GROQ_MODELS:
        llm = ChatGroq(model=model_name, temperature=temperature, api_key=GROQ_API_KEY,
                       timeout=timeout, max_retries=max_retries)
    else:
        kwargs = {"reasoning_effort": reasoning_effort} if reasoning_effort else {}
        llm = ChatOpenAI(model=model_name, temperature=temperature, api_key=OPENAI_API_KEY,
                         timeout=timeout, max_retries=max_retries, **kwargs)

    _LLM_CACHE[cache_key] = llm
    return llm
