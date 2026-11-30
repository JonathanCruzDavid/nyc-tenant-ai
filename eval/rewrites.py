"""Cached query rewrites for the eval questions.

Rewrites come from an LLM, so they vary between calls. Caching them (keyed by the
rewrite prompt and the question) keeps eval runs repeatable and free after the first run.
Changing the prompt changes the key, so the rewrites are regenerated.
"""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from tenant_ai.rewrite import REWRITE_MODEL, REWRITE_PROMPT, rewrite_query

CACHE = Path(__file__).resolve().parent / "cache" / "rewrites.json"


def _key(question: str, prompt: str) -> str:
    return hashlib.sha256(json.dumps([REWRITE_MODEL, prompt, question]).encode()).hexdigest()[:16]


def cached_rewrites(questions: list[dict], prompt: str = REWRITE_PROMPT) -> dict[str, list[str]]:
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    missing = [q for q in questions if _key(q["question"], prompt) not in cache]
    if missing:
        client = anthropic.Anthropic()
        with ThreadPoolExecutor(4) as pool:
            results = pool.map(lambda q: rewrite_query(q["question"], client, prompt), missing)
            for q, rw in zip(missing, results):
                cache[_key(q["question"], prompt)] = rw
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_text(json.dumps(cache, indent=1), encoding="utf-8")
    return {q["id"]: cache[_key(q["question"], prompt)] for q in questions}
