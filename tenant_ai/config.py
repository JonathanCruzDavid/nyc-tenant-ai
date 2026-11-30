"""Settings loaded from environment variables (.env in development)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
CHUNKS_FILE = DATA_DIR / "chunks.jsonl"
SECTIONS_FILE = DATA_DIR / "sections.jsonl"  # whole sections, sent to Claude after chunk search

# NYC local law comes from American Legal Publishing, whose terms restrict republishing without
# permission (see PLAN.md, 2026-11-30 sources review). Off until reuse is cleared; when off, the
# city code isn't ingested or indexed at all.
INCLUDE_CITY_LAW = os.getenv("INCLUDE_CITY_LAW", "false").strip().lower() in ("1", "true", "yes")
MODELS_DIR = ROOT / ".models"  # local model cache (kept out of Temp so Windows cleanup doesn't wipe it)

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

load_dotenv(ROOT / ".env")

# Local models (downloaded once on first use, then cached).
# Embedding models compared in eval/run_retrieval.py (see PLAN.md > Results log).
# Some models were trained with a fixed instruction in front of search queries (not documents).
EMBED_MODELS = {
    "BAAI/bge-small-en-v1.5": {"dim": 384, "query_prefix": ""},
    "BAAI/bge-base-en-v1.5": {"dim": 768, "query_prefix": ""},
    "snowflake/snowflake-arctic-embed-m": {
        "dim": 768, "query_prefix": "Represent this sentence for searching relevant passages: "},
    "mixedbread-ai/mxbai-embed-large-v1": {
        "dim": 1024, "query_prefix": "Represent this sentence for searching relevant passages: "},
}
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
EMBED_DIM = EMBED_MODELS[EMBED_MODEL]["dim"]
QUERY_PREFIX = EMBED_MODELS[EMBED_MODEL]["query_prefix"]
RERANK_MODEL = os.getenv("RERANK_MODEL", "Xenova/ms-marco-MiniLM-L-6-v2")


@dataclass(frozen=True)
class Settings:
    nysenate_api_key: str | None
    database_url: str | None
    claude_model: str


def get_settings() -> Settings:
    return Settings(
        nysenate_api_key=os.getenv("NYSENATE_API_KEY"),
        database_url=os.getenv("DATABASE_URL"),
        claude_model=os.getenv("CLAUDE_MODEL", "claude-opus-5-5"),
    )


def require(value: str | None, name: str) -> str:
    """Fail with a clear message instead of a confusing error deep in a library."""
    if not value:
        raise SystemExit(f"Missing {name}. Copy .env.example to .env and fill it in.")
    return value
