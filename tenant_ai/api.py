"""HTTP API for the web app.

    uvicorn tenant_ai.api:app --reload            # local dev on http://127.0.0.1:8000

POST /ask {"question": "...", "turnstile_token": "..."} streams Server-Sent Events:
    sources  the statute sections found ([{title, url}])
    delta    answer text as it is written ({"text": "..."})
    final    the finished answer with [n] citation markers, the cited sources with the
             exact quoted statute text, and the cost ({text, citations, cost_usd, refused})
    error    something went wrong ({"message": "..."})

Abuse protections (tenant_ai/guards.py; threat model in PLAN.md), applied in this order:
    1. request size limit                 5. global hourly limit (paid answers only)
    2. Cloudflare Turnstile bot check     6. concurrency limit
    3. per-visitor rate limit             7. daily spend cap (stored in Postgres)
    4. answer cache (repeats are free)
then, while answering: off-topic check before the expensive model, output-token cap.
The last line of defense is a spend limit set on the Anthropic account itself.

Every request that passes the bot check gets a row in `ask_log` (outcome, tokens, cost and a
daily visitor code that can't be turned back into the IP; never the question), and optionally a
phone alert through ntfy.sh. See tenant_ai/monitor.py.

Run with ONE worker process (render.yaml): rate limits, concurrency and the cache are in memory.
"""

import json
import logging
import os
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, nullcontext
from dataclasses import asdict, dataclass

import anthropic
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from . import guards, monitor
from .answer import FALLBACK_MODELS, build_params, parse_response, require_price
from .config import get_settings
from .db import connect, make_pool
from .embeddings import embed_query
from .guards import AnswerCache, ConcurrencyLimit, DbSpendGuard, MemorySpendGuard, RateLimiter, client_ip
from .monitor import DbRequestLog, MemoryRequestLog, Notifier, Record, visitor_code
from .retrieve import Passage, retrieve_sections
from .rewrite import rewrite_query
from .topic import OFF_TOPIC_REPLY, is_on_topic

log = logging.getLogger("tenant_ai.api")

PRODUCTION = os.getenv("APP_ENV", "").lower() == "production"
RATE_LIMIT = int(os.getenv("RATE_LIMIT_PER_HOUR", "10"))           # per visitor
GLOBAL_LIMIT = int(os.getenv("GLOBAL_LIMIT_PER_HOUR", "60"))        # paid answers, all visitors combined
DAILY_BUDGET_USD = float(os.getenv("DAILY_BUDGET_USD", "2.00"))
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT_ANSWERS", "4"))
MAX_BODY_BYTES = int(os.getenv("MAX_BODY_BYTES", "4096"))
TURNSTILE_SECRET = os.getenv("TURNSTILE_SECRET_KEY", "")            # unset = bot check off (local dev only)
TURNSTILE_HOSTNAMES = frozenset(h.strip() for h in os.getenv("TURNSTILE_HOSTNAMES", "").split(",") if h.strip())
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "")                            # unset = no phone alerts
NTFY_TOKEN = os.getenv("NTFY_TOKEN", "")                            # ntfy account token: own quota, not the shared IP's
ALERTS_PER_DAY = int(os.getenv("ALERTS_PER_DAY", "20"))

# Reserved before answering and kept as the cost unless the answer completes normally, so a
# client that disconnects mid-answer can't get the reservation refunded. Worst case with the
# 3,000-token cap: ~9K input tokens ($0.036) + 3K output ($0.06) + Haiku checks, with margin.
EST_COST_PER_QUESTION = 0.12
HAIKU_OVERHEAD_USD = 0.001  # query rewriting + topic check (Haiku 5.5), approximate

per_visitor = RateLimiter(RATE_LIMIT)
global_limit = RateLimiter(GLOBAL_LIMIT)
concurrency = ConcurrencyLimit(MAX_CONCURRENT)
cache = AnswerCache()
spend_guard: DbSpendGuard | MemorySpendGuard = MemorySpendGuard(DAILY_BUDGET_USD)
request_log: DbRequestLog | MemoryRequestLog = MemoryRequestLog()
notifier = Notifier(NTFY_TOPIC, ALERTS_PER_DAY, token=NTFY_TOKEN)
db_pool = None
client = anthropic.Anthropic(timeout=120.0, max_retries=2)


def check_production_config() -> None:
    """Refuse to start a public deployment with protections silently off."""
    problems = []
    if not TURNSTILE_SECRET:
        problems.append("TURNSTILE_SECRET_KEY is not set (bot check would be off)")
    elif TURNSTILE_SECRET[:2] in ("1x", "2x", "3x") and set(TURNSTILE_SECRET[2:-2]) == {"0"}:
        problems.append("TURNSTILE_SECRET_KEY is one of Cloudflare's test secrets")
    if not TURNSTILE_HOSTNAMES:
        problems.append("TURNSTILE_HOSTNAMES is not set (tokens from any site would be accepted)")
    if guards.TRUSTED_PROXY_HOPS < 1:
        problems.append("TRUSTED_PROXY_HOPS must be >= 1 behind the host's proxy (else every visitor shares one limit)")
    if not get_settings().database_url:
        problems.append("DATABASE_URL is not set (the daily spend cap would reset on restart)")
    if problems:
        raise SystemExit("Refusing to start in production:\n- " + "\n- ".join(problems))


@asynccontextmanager
async def lifespan(_: FastAPI):
    global spend_guard, request_log, db_pool
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    require_price(get_settings().claude_model)
    if PRODUCTION:
        check_production_config()
    if get_settings().database_url:
        db_pool = make_pool()
        spend_guard = DbSpendGuard(DAILY_BUDGET_USD, db_pool.connection)  # survives restarts
        request_log = DbRequestLog(db_pool.connection)
    log.info("phone alerts: %s", (f"on, up to {ALERTS_PER_DAY}/day, " + ("with" if NTFY_TOKEN else "WITHOUT")
                                  + " an ntfy token") if NTFY_TOPIC else "off (NTFY_TOPIC not set)")
    if not monitor.IP_HASH_SECRET_SET:
        log.warning("IP_HASH_SECRET is not set: visitor codes in ask_log change whenever the server restarts")
    embed_query("warm up")  # load the embedding model at startup, not on the first visitor's question
    yield
    if db_pool is not None:
        db_pool.close()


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
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


class AskRequest(BaseModel):
    question: str = Field(min_length=5, max_length=500)
    turnstile_token: str | None = Field(default=None, max_length=2048)


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _db():
    """A pooled connection in the server; a fresh one otherwise (scripts, tests)."""
    return db_pool.connection() if db_pool is not None else connect()


@dataclass
class Usage:
    cost_usd: float
    input_tokens: int = 0   # Claude Opus only (the Haiku checks are in HAIKU_OVERHEAD_USD)
    output_tokens: int = 0


def stream_answer(question: str) -> Iterator[tuple[str, dict]]:
    """Yields (event, data) pairs. Returns the request's Usage when exhausted (via StopIteration)."""
    model = get_settings().claude_model
    with ThreadPoolExecutor(2) as pool:  # topic check runs alongside rewriting: no added wait
        on_topic_future = pool.submit(is_on_topic, question, client)
        rewrites_future = pool.submit(rewrite_query, question, client)
        if not on_topic_future.result():
            yield "sources", {"sources": []}
            yield "final", {"text": OFF_TOPIC_REPLY, "citations": [], "cost_usd": HAIKU_OVERHEAD_USD,
                            "refused": False, "off_topic": True}
            return Usage(HAIKU_OVERHEAD_USD)
        rewrites = rewrites_future.result()
    with _db() as conn:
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
    return Usage(cost, final.input_tokens, final.output_tokens)


def record(visitor: str, outcome: str, started: float, usage: Usage | None = None) -> None:
    """Write one ask_log row. Never raises: a logging failure must not break or block answering."""
    usage = usage or Usage(0.0)
    try:
        request_log.add(Record(visitor, outcome, usage.input_tokens, usage.output_tokens, usage.cost_usd,
                               time.perf_counter() - started))
    except Exception:
        log.exception("ask_log write failed")


def alert_question(visitor: str, outcome: str, cost: float) -> None:
    guard = spend_guard
    notifier.question(outcome, cost, guard.spent, DAILY_BUDGET_USD, visitor)


class Settlement:
    """Releases the concurrency slot and settles the reserved spend exactly once, from whichever runs
    first: the response generator's `finally` or the response's background task. Starlette runs the
    background task after the stream ends, including on client disconnect, which also covers a
    generator that never started (closing an unstarted generator skips its `finally`)."""

    def __init__(self, day: str, started: float, visitor: str):
        self.day, self.started, self.visitor = day, started, visitor
        self.cost = EST_COST_PER_QUESTION  # worst case unless the answer completes normally
        self.usage: Usage | None = None
        self.outcome = "disconnected"
        self._done = False
        self._lock = threading.Lock()

    def finish(self) -> None:
        with self._lock:
            if self._done:
                return
            self._done = True
        try:
            concurrency.release()
        finally:
            try:
                spend_guard.settle(self.day, EST_COST_PER_QUESTION, self.cost)
            except Exception:
                log.exception("settle failed; the reservation stays counted (fails safe)")
            log.info("ask outcome=%s cost_usd=%.4f seconds=%.1f visitor=%s",
                     self.outcome, self.cost, time.perf_counter() - self.started, self.visitor)
            usage = self.usage or Usage(0.0)
            record(self.visitor, self.outcome, self.started, Usage(self.cost, usage.input_tokens, usage.output_tokens))
            alert_question(self.visitor, self.outcome, self.cost)


@app.get("/health")
def health() -> dict:
    return {"ok": True}  # deliberately no spend figures: they'd tell an attacker how close the cap is


@app.post("/ask")
def ask(body: AskRequest, request: Request) -> StreamingResponse:
    started = time.perf_counter()
    ip = client_ip(request.headers.get("x-forwarded-for"), request.client.host if request.client else None)
    # Bot check first: requests that fail it must not use up anyone's quota.
    if TURNSTILE_SECRET and not guards.verify_turnstile(TURNSTILE_SECRET, body.turnstile_token, ip,
                                                        TURNSTILE_HOSTNAMES):
        raise HTTPException(403, "The automated-traffic check failed. Please reload the page and try again.")
    # Recorded only past the bot check, so junk requests can't fill the table.
    visitor = visitor_code(ip)
    if not per_visitor.allow(ip):
        record(visitor, "rate_limited", started)
        raise HTTPException(429, f"Limit of {RATE_LIMIT} questions per hour reached. Please try again later.")

    question = body.question.strip()
    cached = cache.get(question)
    if cached is not None:  # a repeat question costs nothing (and doesn't count toward the global limit)
        log.info("ask outcome=cached cost_usd=0 visitor=%s", visitor)
        record(visitor, "cached", started)
        alert_question(visitor, "cached", 0.0)
        return StreamingResponse((_sse(e, {**d, "cost_usd": 0.0} if e == "final" else d) for e, d in cached),
                                 media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    if not global_limit.allow("all"):
        record(visitor, "global_limited", started)
        raise HTTPException(429, "The demo is getting a lot of questions right now. Please try again later.")
    if not concurrency.try_acquire():
        record(visitor, "busy", started)
        raise HTTPException(503, "Too many questions are being answered right now. Please try again in a minute.")
    try:
        day = spend_guard.reserve(EST_COST_PER_QUESTION)
    except Exception:
        concurrency.release()
        log.exception("spend reservation failed")
        record(visitor, "unavailable", started)
        raise HTTPException(503, "The service is temporarily unavailable. Please try again in a minute.")
    if day is None:
        concurrency.release()
        record(visitor, "budget_used_up", started)
        notifier.budget_used_up(DAILY_BUDGET_USD)
        raise HTTPException(503, "The demo's daily question budget is used up. Please try again tomorrow.")

    settlement = Settlement(day, started, visitor)

    def events() -> Iterator[str]:
        kept: list[tuple[str, dict]] = []
        gen = stream_answer(question)
        try:
            yield ": stream open\n\n"  # SSE comment: gets bytes to the client (and proxies) right away
            while True:
                try:
                    event, data = next(gen)
                except StopIteration as done:
                    settlement.usage = done.value
                    settlement.cost = done.value.cost_usd if done.value is not None else EST_COST_PER_QUESTION
                    settlement.outcome = "answered"
                    break
                if event != "delta":
                    kept.append((event, data))
                yield _sse(event, data)
            final = next((d for e, d in kept if e == "final"), None)
            if final and final.get("off_topic"):
                settlement.outcome = "off_topic"
            if final and not (final.get("refused") or final.get("truncated") or final.get("off_topic")):
                cache.put(question, kept)
        except Exception:  # don't leak internals (or keys in URLs) to the browser
            settlement.outcome = "error"
            log.exception("answer failed")
            yield _sse("error", {"message": "Something went wrong answering that question. Please try again."})
        finally:
            gen.close()  # on disconnect: stop the model stream promptly
            settlement.finish()

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
                             background=BackgroundTask(settlement.finish))
