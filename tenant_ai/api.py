"""HTTP API for the web app.

    uvicorn tenant_ai.api:app --reload            # local dev on http://127.0.0.1:8000

POST /ask {"question": "...", "turnstile_token": "..."} streams Server-Sent Events:
    sources  the statute sections found ([{title, url}])
    delta    answer text as it is written ({"text": "..."})
    final    the finished answer with [n] citation markers, the cited sources with the
             exact quoted statute text, and the cost ({text, citations, cost_usd, refused})
    error    something went wrong ({"message": "..."})

Abuse protections (tenant_ai/guards.py; threat model in PLAN.md), applied in this order:
    1. request size limit                 4. answer cache (repeats are free)
    2. per-visitor + global rate limits   5. concurrency limit
    3. Cloudflare Turnstile bot check     6. daily spend cap (stored in Postgres)
    then, while answering: off-topic check before the expensive model, output-token cap.
The last line of defense is a spend limit set on the Anthropic account itself.
"""

import json
import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import asdict

import anthropic
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from .answer import FALLBACK_MODELS, build_params, parse_response
from .config import get_settings
from .db import connect
from .embeddings import embed_query
from .guards import (
    AnswerCache,
    ConcurrencyLimit,
    DbSpendGuard,
    MemorySpendGuard,
    RateLimiter,
    client_ip,
    verify_turnstile,
)
from .retrieve import Passage, retrieve_sections
from .rewrite import rewrite_query
from .topic import OFF_TOPIC_REPLY, is_on_topic

RATE_LIMIT = int(os.getenv("RATE_LIMIT_PER_HOUR", "10"))           # per visitor
GLOBAL_LIMIT = int(os.getenv("GLOBAL_LIMIT_PER_HOUR", "60"))        # all visitors combined
DAILY_BUDGET_USD = float(os.getenv("DAILY_BUDGET_USD", "2.00"))
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT_ANSWERS", "4"))
MAX_BODY_BYTES = int(os.getenv("MAX_BODY_BYTES", "4096"))
TURNSTILE_SECRET = os.getenv("TURNSTILE_SECRET_KEY", "")            # unset = bot check off (local dev)
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",") if o.strip()]

# Reserved before answering, settled to the real cost afterwards. Near the worst case with the
# 3,000-token output cap: ~7K input tokens ($0.03) + 3K output ($0.06) + Haiku checks.
EST_COST_PER_QUESTION = 0.09
HAIKU_OVERHEAD_USD = 0.001  # query rewriting + topic check (Haiku 5.5), approximate

per_visitor = RateLimiter(RATE_LIMIT)
global_limit = RateLimiter(GLOBAL_LIMIT)
concurrency = ConcurrencyLimit(MAX_CONCURRENT)
cache = AnswerCache()
spend_guard: DbSpendGuard | MemorySpendGuard = MemorySpendGuard(DAILY_BUDGET_USD)
client = anthropic.Anthropic()


@asynccontextmanager
async def lifespan(_: FastAPI):
    global spend_guard
    if get_settings().database_url:
        spend_guard = DbSpendGuard(DAILY_BUDGET_USD, connect)  # survives restarts
    embed_query("warm up")  # load the embedding model at startup, not on the first visitor's question
    yield


app = FastAPI(title="NYC Tenant AI", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type"])


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    """Reject oversized bodies before they're read (the question itself is at most 500 characters)."""
    if request.method == "POST":
        length = request.headers.get("content-length")
        if length is None:
            return JSONResponse({"detail": "Content-Length required."}, status_code=411)
        if not length.isdigit() or int(length) > MAX_BODY_BYTES:
            return JSONResponse({"detail": "Request too large."}, status_code=413)
    return await call_next(request)


class AskRequest(BaseModel):
    question: str = Field(min_length=5, max_length=500)
    turnstile_token: str | None = Field(default=None, max_length=2048)


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def stream_answer(question: str) -> Iterator[tuple[str, dict]]:
    """Yields (event, data) pairs. Returns the cost of the request when exhausted (via StopIteration)."""
    model = get_settings().claude_model
    with ThreadPoolExecutor(2) as pool:  # topic check runs alongside rewriting: no added wait
        on_topic_future = pool.submit(is_on_topic, question, client)
        rewrites_future = pool.submit(rewrite_query, question, client)
        if not on_topic_future.result():
            yield "sources", {"sources": []}
            yield "final", {"text": OFF_TOPIC_REPLY, "citations": [], "cost_usd": HAIKU_OVERHEAD_USD,
                            "refused": False, "off_topic": True}
            return HAIKU_OVERHEAD_USD
        rewrites = rewrites_future.result()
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
    cost = final.cost_usd + HAIKU_OVERHEAD_USD
    result = asdict(final)
    yield "final", {"text": result["text"], "citations": result["citations"], "cost_usd": round(cost, 5),
                    "refused": final.refused, "truncated": final.truncated}
    return cost


@app.get("/health")
def health() -> dict:
    return {"ok": True}  # deliberately no spend figures: they'd tell an attacker how close the cap is


@app.post("/ask")
def ask(body: AskRequest, request: Request) -> StreamingResponse:
    ip = client_ip(request.headers.get("x-forwarded-for"), request.client.host if request.client else None)
    if not per_visitor.allow(ip):
        raise HTTPException(429, f"Limit of {RATE_LIMIT} questions per hour reached. Please try again later.")
    if not global_limit.allow("all"):
        raise HTTPException(429, "The demo is getting a lot of questions right now. Please try again later.")
    if TURNSTILE_SECRET and not verify_turnstile(TURNSTILE_SECRET, body.turnstile_token, ip):
        raise HTTPException(403, "The automated-traffic check failed. Please reload the page and try again.")

    question = body.question.strip()
    cached = cache.get(question)
    if cached is not None:  # a repeat question costs nothing
        return StreamingResponse((_sse(e, {**d, "cost_usd": 0.0} if e == "final" else d) for e, d in cached),
                                 media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    if not concurrency.try_acquire():
        raise HTTPException(503, "Too many questions are being answered right now. Please try again in a minute.")
    if not spend_guard.reserve(EST_COST_PER_QUESTION):
        concurrency.release()
        raise HTTPException(503, "The demo's daily question budget is used up. Please try again tomorrow.")

    def events() -> Iterator[str]:
        cost, kept = 0.0, []
        try:
            gen = stream_answer(question)
            while True:
                try:
                    event, data = next(gen)
                except StopIteration as done:
                    cost = done.value or 0.0
                    break
                if event != "delta":
                    kept.append((event, data))
                yield _sse(event, data)
            final = next((d for e, d in kept if e == "final"), None)
            if final and not (final.get("refused") or final.get("truncated") or final.get("off_topic")):
                cache.put(question, kept)
        except Exception:  # don't leak internals (or keys in URLs) to the browser
            cost = EST_COST_PER_QUESTION  # the model may have billed before failing: count the worst case
            yield _sse("error", {"message": "Something went wrong answering that question. Please try again."})
        finally:
            spend_guard.settle(EST_COST_PER_QUESTION, cost)
            concurrency.release()

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
