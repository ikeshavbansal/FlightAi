import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(override=True)

PROVIDER = os.getenv("LLM_PROVIDER", "auto").lower()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")

SYSTEM_MESSAGE = """
You are a helpful assistant for an Airline called FlightAI.
Give short, courteous answers, no more than 1 sentence.
Always be accurate. If you don't know the answer, say so.
You can look up ticket prices and update them using the tools you are given.
""".strip()


def _use_openai() -> bool:
    if PROVIDER == "openai":
        return True
    if PROVIDER == "ollama":
        return False
    return bool(OPENAI_API_KEY)


if _use_openai():
    if not OPENAI_API_KEY:
        raise RuntimeError("LLM_PROVIDER=openai but OPENAI_API_KEY is missing in .env")
    MODEL = OPENAI_MODEL
    client = OpenAI(api_key=OPENAI_API_KEY)
    PROVIDER_NAME = "OpenAI"
else:
    MODEL = OLLAMA_MODEL
    client = OpenAI(base_url=OLLAMA_BASE_URL, api_key="ollama")
    PROVIDER_NAME = "Ollama (local)"


def describe() -> str:
    return f"{PROVIDER_NAME} - model: {MODEL}"
