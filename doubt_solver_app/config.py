import os
from dotenv import load_dotenv

load_dotenv()

## only the env vars the doubt solver needs (TYPESAFE_API_KEY is optional: without it Jev is skipped)
required_env_vars = [
    "OPENAI_API_KEY", "GROQ_API_KEY", "PINECONE_API_KEY",
    "PINECONE_INDEX", "PINECONE_CACHE_INDEX", "PINECONE_NEET",
]
## Student data (minors): every vendor above needs a no-retention, no-training agreement
## before SAT/GRE/GMAT handoffs (which carry the student's own working) are sent here.

missing_vars = [var for var in required_env_vars if not os.getenv(var)]
if missing_vars:
    raise ValueError(f"Missing environment variables: {', '.join(missing_vars)}")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_INDEX = os.getenv("PINECONE_INDEX")
PINECONE_CACHE_INDEX = os.getenv("PINECONE_CACHE_INDEX")
PINECONE_NEET = os.getenv("PINECONE_NEET")
TYPESAFE_API_KEY = os.getenv("TYPESAFE_API_KEY")
TYPESAFE_JEV_MODEL = os.getenv("TYPESAFE_JEV_MODEL", "jev-latest")
