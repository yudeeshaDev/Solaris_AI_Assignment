from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = PROJECT_ROOT / "data" / "Solaris Energy Solutions.md"
CHROMA_PERSIST_DIR = PROJECT_ROOT / ".chroma"

# Chat models: use names from https://ai.google.dev/gemini-api/docs/models
ROUTER_MODEL = "gemini-2.5-flash"
AGENT_MODEL = "gemini-2.5-flash"
# Embeddings: text-embedding-004 is not available on current embedContent; use a supported id.
# See https://ai.google.dev/gemini-api/docs/embeddings
EMBEDDING_MODEL = "gemini-embedding-2"
