"""Cached query rewrites for the eval questions.

Rewrites come from an LLM, so they vary between calls. Caching them (keyed by the
rewrite prompt and the question) keeps eval runs repeatable and free after the first run.
Changing REWRITE_PROMPT changes the key, so the rewrites are regenerated.
"""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from tenant_ai.rewrite import REWRITE_MODEL, REWRITE_PROMPT, rewrite_query

CACHE = Path(__file__).resolve().parent / "cache" / "rewrites.json"


def _key(question: str) -> str:
    return hashlib.sha256(json.dumps([REWRITE_MODEL, REWRITE_PROMPT, question]).encode()).hexdigest()[:16]


def cached_rewrites(questions: list[dict]) -> dict[str, list[str]]:
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    missing = [q for q in questions if _key(q["question"]) not in cache]
    if missing:
        client = anthropic.Anthropic()
        with ThreadPoolExecutor(4) as pool:
            for q, rw in zip(missing, pool.map(lambda q: rewrite_query(q["question"], client), missing)):
                cache[_key(q["question"])] = rw
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_text(json.dumps(cache, indent=1), encoding="utf-8")
    return {q["id"]: cache[_key(q["question"])] for q in questions}
