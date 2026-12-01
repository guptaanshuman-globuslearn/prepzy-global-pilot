from pinecone import Pinecone
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from .config import PINECONE_API_KEY,PINECONE_CACHE_INDEX

## read-only access to the existing indexes (this app never creates an index)
pc = Pinecone(api_key=PINECONE_API_KEY)
embedding_model = OpenAIEmbeddings(model="text-embedding-3-small")

def get_pinecone_index(index_name: str) -> PineconeVectorStore:
    """Textbook index (CBSE or NEET) as a LangChain vector store for retrieval."""
    return PineconeVectorStore(index=pc.Index(index_name), embedding=embedding_model)

def get_pinecone_cache_index(index_name: str = PINECONE_CACHE_INDEX):
    """Raw Pinecone index used for the doubt solver cache."""
    return pc.Index(index_name)
