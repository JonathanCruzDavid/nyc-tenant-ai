"""HTTP API for the web app.

    uvicorn tenant_ai.api:app --reload            # local dev on http://127.0.0.1:8000

POST /ask {"question": "..."} streams Server-Sent Events:
    sources  the statute sections found ([{title, url}])
    delta    answer text as it is written ({"text": "..."})
    final    the finished answer with [n] citation markers, the cited sources with the
             exact quoted statute text, and the cost ({text, citations, cost_usd, refused})
    error    something went wrong ({"message": "..."})

Guards for a public demo: a per-visitor rate limit and a daily spend cap, both in
memory (fine for a single server instance; they reset if the server restarts).
"""

import json
import os
import threading
import time
from collections import defaultdict, deque
from collections.abc import Iterator
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import date

import anthropic
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .answer import FALLBACK_MODELS, build_params, parse_response
from .config import get_settings
from .db import connect
from .embeddings import embed_query
from .retrieve import Passage, retrieve_sections
from .rewrite import rewrite_query

RATE_LIMIT = int(os.getenv("RATE_LIMIT_PER_HOUR", "10"))
DAILY_BUDGET_USD = float(os.getenv("DAILY_BUDGET_USD", "2.00"))
EST_COST_PER_QUESTION = 0.08  # reserve before answering; settle to the real cost afterwards
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",") if o.strip()]


class RateLimiter:
    """At most `limit` requests per key in any rolling `window` seconds."""

    def __init__(self, limit: int, window: float = 3600.0):
        self.limit, self.window = limit, window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True


class SpendGuard:
    """Daily spending cap. A request reserves an estimate up front, then settles to the real cost."""

    def __init__(self, budget_usd: float):
        self.budget = budget_usd
        self._day, self._spent = date.today(), 0.0
        self._lock = threading.Lock()

    def _roll(self) -> None:
        if date.today() != self._day:
            self._day, self._spent = date.today(), 0.0

    def reserve(self, amount: float) -> bool:
        with self._lock:
            self._roll()
            if self._spent + amount > self.budget:
                return False
            self._spent += amount
            return True

    def settle(self, reserved: float, actual: float) -> None:
        with self._lock:
            self._roll()
            self._spent += actual - reserved

    @property
    def spent(self) -> float:
        with self._lock:
            self._roll()
            return self._spent


rate_limiter = RateLimiter(RATE_LIMIT)
spend_guard = SpendGuard(DAILY_BUDGET_USD)
client = anthropic.Anthropic()

@asynccontextmanager
async def lifespan(_: FastAPI):
    embed_query("warm up")  # load the embedding model at startup, not on the first visitor's question
    yield


app = FastAPI(title="NYC Tenant AI", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type"])


class AskRequest(BaseModel):
    question: str = Field(min_length=5, max_length=500)


def _client_key(request: Request) -> str:
    # Behind a host's proxy the visitor's address is the first X-Forwarded-For entry.
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown")


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def stream_answer(question: str) -> Iterator[tuple[str, dict]]:
    """Yields (event, data) pairs. Returns the cost of the request when exhausted (via StopIteration)."""
    model = get_settings().claude_model
    rewrites = rewrite_query(question, client)
    with connect() as conn:
        passages: list[Passage] = retrieve_sections(conn, question, rewrites=rewrites)
    yield "sources", {"sources": [{"title": f"{p.law_id} § {p.location_id}: {p.section_title}", "url": p.url}
                                  for p in passages]}
    fallback = ({"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
                if model in FALLBACK_MODELS else {})
    with client.beta.messages.stream(**build_params(question, passages, model), **fallback) as stream:
        for text in stream.text_stream:
            yield "delta", {"text": text}
        final = parse_response(stream.get_final_message(), model)
    result = asdict(final)
    yield "final", {"text": result["text"], "citations": result["citations"],
                    "cost_usd": round(final.cost_usd, 5), "refused": final.refused}
    return final.cost_usd


@app.get("/health")
def health() -> dict:
    return {"ok": True, "spent_today_usd": round(spend_guard.spent, 4), "daily_budget_usd": DAILY_BUDGET_USD}


@app.post("/ask")
def ask(body: AskRequest, request: Request) -> StreamingResponse:
    if not rate_limiter.allow(_client_key(request)):
        raise HTTPException(429, f"Limit of {RATE_LIMIT} questions per hour reached. Please try again later.")
    if not spend_guard.reserve(EST_COST_PER_QUESTION):
        raise HTTPException(503, "The demo's daily question budget is used up. Please try again tomorrow.")

    def events() -> Iterator[str]:
        cost = 0.0
        try:
            gen = stream_answer(body.question.strip())
            while True:
                try:
                    event, data = next(gen)
                except StopIteration as done:
                    cost = done.value or 0.0
                    break
                yield _sse(event, data)
        except Exception:  # don't leak internals (or keys in URLs) to the browser
            yield _sse("error", {"message": "Something went wrong answering that question. Please try again."})
        finally:
            spend_guard.settle(EST_COST_PER_QUESTION, cost)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
