## Doubt solver cache (Pinecone cache index), copied from utils/cache_utils.py
import re
import hashlib
import json
import asyncio
from typing import Any, Dict, Optional, List
from langchain_openai import OpenAIEmbeddings
from .vector_store import get_pinecone_cache_index

embedding_model = OpenAIEmbeddings(model="text-embedding-3-small")
cache_index = get_pinecone_cache_index()


async def _embed_query_async(text: str) -> List[float]:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, embedding_model.embed_query, text)


def _fetch_response_to_dict(result: Any) -> Dict[str, Any]:
    if result is None:
        return {}
    vectors = {}
    for vec_id, vec in (getattr(result, "vectors", None) or {}).items():
        vec_dict = vec.to_dict() if hasattr(vec, "to_dict") else dict(vec)
        vec_dict["metadata"] = vec_dict.get("metadata") or {}
        vectors[vec_id] = vec_dict
    return {"namespace": getattr(result, "namespace", None), "vectors": vectors}


async def _pinecone_fetch_async(ids: List[str], namespace: Optional[str] = None) -> Dict[str, Any]:
    loop = asyncio.get_event_loop()

    def _fetch():
        return _fetch_response_to_dict(cache_index.fetch(ids=ids, namespace=namespace))

    return await loop.run_in_executor(None, _fetch)


async def _pinecone_query_async(vector: List[float], top_k: int = 1, namespace: Optional[str] = None, include_metadata: bool = True) -> Dict[str, Any]:
    loop = asyncio.get_event_loop()

    def _query():
        return cache_index.query(vector=vector, top_k=top_k, include_metadata=include_metadata, namespace=namespace)

    return await loop.run_in_executor(None, _query)


async def _pinecone_upsert_async(vectors: List[Dict[str, Any]], namespace: Optional[str] = None) -> Any:
    loop = asyncio.get_event_loop()

    def _upsert():
        return cache_index.upsert(vectors=vectors, namespace=namespace)

    return await loop.run_in_executor(None, _upsert)


### Doubt Solver Cache

def doubt_solver_query_hash(query: str, sub_name: str, class_name: str) -> str:
    return hashlib.sha256(
        f"{query.lower()}|{sub_name.lower()}|{class_name.lower()}".encode()
    ).hexdigest()

def has_numerical_content(text: str) -> bool:
    return bool(re.search(r'\d', text))

async def get_doubt_solver_cache(
    query_text: str,
    sub_name: str,
    class_name: str,
    threshold: float = 0.97,
) -> Optional[Dict]:
    namespace = f"{sub_name.replace(' ', '_')}_{class_name.replace(' ', '')}"
    q_hash = doubt_solver_query_hash(query_text, sub_name, class_name)
    numerical = has_numerical_content(query_text)  # ← check once, use below

    try:
        fetch_task = asyncio.create_task(_pinecone_fetch_async([q_hash], namespace=namespace))
        embed_task = asyncio.create_task(_embed_query_async(query_text))

        # Stage 1: exact hash lookup — always runs
        fetch_result = await fetch_task
        if fetch_result and fetch_result.get("vectors"):
            try:
                meta = list(fetch_result["vectors"].values())[0]["metadata"]
                if (
                    meta.get("sub_name") == sub_name
                    and meta.get("class_name") == class_name
                    and meta.get("chatbot") == "doubt_solver"
                ):
                    print("Direct Pinecone doubt_solver cache hit")
                    embed_task.cancel()
                    return {
                        "sources":         json.loads(meta["sources"]),
                        "images_metadata": json.loads(meta["images_metadata"]),
                        "solution":        json.loads(meta["solution"]),
                        "concept_cards":   json.loads(meta["concept_cards"]),
                    }
            except Exception as e:
                print(f"Error reading doubt_solver fetch metadata: {e}")

        # Stage 2: semantic search — SKIPPED for numerical queries
        if numerical:
            print("Numerical query detected — skipping semantic cache lookup")
            embed_task.cancel()
            return None

        vector = await embed_task
        query_result = await _pinecone_query_async(vector, top_k=1, namespace=namespace, include_metadata=True)
        if query_result and query_result.get("matches"):
            match = query_result["matches"][0]
            meta  = match.get("metadata", {})
            score = match.get("score", 0)
            if (
                score >= threshold
                and meta.get("sub_name") == sub_name
                and meta.get("class_name") == class_name
                and meta.get("chatbot") == "doubt_solver"
            ):
                print(f"Semantic Pinecone doubt_solver cache hit (score={score:.4f})")
                return {
                    "sources":         json.loads(meta["sources"]),
                    "images_metadata": json.loads(meta["images_metadata"]),
                    "solution":        json.loads(meta["solution"]),
                    "concept_cards":   json.loads(meta["concept_cards"]),
                }
    except Exception as e:
        print(f"get_doubt_solver_cache error: {e}")

    return None

async def set_doubt_solver_cache(
    query_text: str,
    sub_name: str,
    class_name: str,
    sources: Dict,
    images_metadata: List,
    solution: List[Dict],
    concept_cards: List[Dict],
) -> None:
    namespace = f"{sub_name.replace(' ', '_')}_{class_name.replace(' ', '')}"
    try:
        vector = await _embed_query_async(query_text)
        payload = [
            {
                "id": doubt_solver_query_hash(query_text, sub_name, class_name),
                "values": vector,
                "metadata": {
                    "query":query_text,
                    "sub_name":sub_name,
                    "class_name":class_name,
                    "chatbot":"doubt_solver",
                    "sources":json.dumps(sources),
                    "images_metadata":json.dumps(images_metadata),
                    "solution":json.dumps(solution),
                    "concept_cards":json.dumps(concept_cards),
                },
            }
        ]
        await _pinecone_upsert_async(payload, namespace=namespace)
        print(f"set_doubt_solver_cache: upsert completed → namespace={namespace}")
    except Exception as e:
        print(f"set_doubt_solver_cache failed: {e}")
