import json
from ..llm import get_llm
from ..vector_store import get_pinecone_index
from ..config import PINECONE_INDEX,PINECONE_NEET
from ..prompts.librarian import librarian_prompt

## Librarian: finds the textbook context (and image metadata) for the problem
llm = get_llm("gpt-4.1-mini")
cbse_vector_db = get_pinecone_index(PINECONE_INDEX)
neet_vector_db = get_pinecone_index(PINECONE_NEET)

async def fetch_concepts(user_query:str,class_name:str)->str:
    """Maths only: rewrite the problem as an NCERT-style search query."""
    chain = librarian_prompt|llm
    response = await chain.ainvoke({
        "user_query": user_query,
        "class_name": class_name
    })
    return response.content

def _parse_images(raw) -> list:
    """Image metadata is stored as a JSON string on each chunk -> [{url, description}]."""
    if not raw:
        return []

    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (json.JSONDecodeError, TypeError, ValueError) as e:
            print(f"Image metadata parse error: {e}")
            return []

    if isinstance(raw, dict):
        raw = [raw]

    if not isinstance(raw, list):
        return []

    images = []
    for item in raw:
        if isinstance(item, dict) and item.get("url"):
            images.append({
                "url": item.get("url"),
                "description": item.get("description", "") or ""
            })
    return images

async def librarian_agent(user_query: str, class_name: str, sub_name: str, include_math_images: bool = False):

    if class_name == "NEET-UG":
        namespace = sub_name
        query = user_query
        vector_db = neet_vector_db

    else:
        namespace = f"{sub_name.replace(' ', '_')}_{class_name.replace(' ', '')}"
        print(f"Target Problem : {user_query}")

        if sub_name in ['MATHEMATICS']:
            query = await fetch_concepts(user_query, class_name)
            print(f"DB Query : {query}")
        else:
            query = user_query

        vector_db = cbse_vector_db

    print(f"Searched namespace : {namespace}")

    db_filter = {
        "class_name": class_name,
        "sub_name": sub_name
    }

    try:
        retriever = vector_db.as_retriever(
            search_type="similarity",
            search_kwargs={
                "k": 2,
                "filter": db_filter,
                "namespace": namespace,
            },
        )
        docs = await retriever.ainvoke(query)
    except Exception as e:
        print(f"Retriever error for namespace '{namespace}': {e}")
        return {"context": "", "sources": "", "images_metadata": []}

    if not docs:
        return {"context": "", "sources": "", "images_metadata": []}

    context_text = " ".join(doc.page_content for doc in docs)
    meta = docs[0].metadata or {}

    images = []
    seen_urls = set()
    if sub_name != "MATHEMATICS" or include_math_images:
        for doc in docs:
            try:
                for img in _parse_images((doc.metadata or {}).get("images")):
                    if img["url"] not in seen_urls:
                        seen_urls.add(img["url"])
                        images.append(img)
            except Exception as e:
                print(f"Image extraction error for doc: {e}")

    sources = {
        "Class": meta.get("class_name", ""),
        "Subject": meta.get("sub_name", ""),
        "Book": meta.get("course_name", ""),
        "Chapter": meta.get("module_name", ""),
        "Lecture": meta.get("lecture_name", ""),
    }

    return {
        "context": context_text,
        "sources": sources,
        "images_metadata": images
    }
