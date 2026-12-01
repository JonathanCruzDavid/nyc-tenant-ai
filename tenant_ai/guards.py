"""Abuse protections for the public API (see PLAN.md, 2026-11-30 security review).

Threats, per OWASP LLM10 "Unbounded Consumption" and the research behind it:
- denial of wallet (flooding the endpoint until the AI bill explodes)
- rate-limit bypass by forging X-Forwarded-For
- bots rotating through many IP addresses
- using the app as a free general-purpose AI ("inference theft")
- prompts that force very long, expensive answers
"""

import hashlib
import os
import threading
import time
from collections import OrderedDict, defaultdict, deque
from datetime import datetime, timezone

import requests

# ---------------------------------------------------------------- client IP

# How many proxies in front of the app append to X-Forwarded-For (Render: 1).
# 0 = no proxy (local dev): use the TCP peer address.
TRUSTED_PROXY_HOPS = int(os.getenv("TRUSTED_PROXY_HOPS", "0"))


def client_ip(forwarded_for: str | None, peer: str | None, hops: int = TRUSTED_PROXY_HOPS) -> str:
    """The visitor's IP for rate limiting.

    X-Forwarded-For is a list that every proxy *appends* to, so the leftmost entries are
    whatever the visitor sent and can be forged. Only the entry added by our own trusted
    proxy (counting from the right) is reliable.
    """
    if hops <= 0:
        return peer or "unknown"
    entries = [e.strip() for e in (forwarded_for or "").split(",") if e.strip()]
    if len(entries) >= hops:
        return entries[-hops]
    return peer or "unknown"


# ---------------------------------------------------------------- rate limits

class RateLimiter:
    """At most `limit` requests per key in any rolling `window` seconds (in memory)."""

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


# ---------------------------------------------------------------- daily spend cap

def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


class MemorySpendGuard:
    """Daily cap kept in memory. For tests and local dev only: it resets on restart."""

    def __init__(self, budget_usd: float):
        self.budget = budget_usd
        self._day, self._spent = _today(), 0.0
        self._lock = threading.Lock()

    def _roll(self) -> None:
        if _today() != self._day:
            self._day, self._spent = _today(), 0.0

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

    def spent(self) -> float:
        with self._lock:
            self._roll()
            return self._spent


class DbSpendGuard:
    """Daily cap stored in Postgres, so restarts (Render's free tier sleeps when idle)
    and multiple instances can't reset or split it. Reserve is a single atomic statement."""

    TABLE = """CREATE TABLE IF NOT EXISTS spend_daily (
                   day   date PRIMARY KEY,
                   spent numeric(12, 6) NOT NULL DEFAULT 0
               )"""

    def __init__(self, budget_usd: float, connect):
        self.budget, self._connect = budget_usd, connect
        with self._connect() as conn:
            conn.execute(self.TABLE)

    def reserve(self, amount: float) -> bool:
        if amount > self.budget:
            return False
        with self._connect() as conn:
            row = conn.execute(
                """INSERT INTO spend_daily (day, spent) VALUES (%s, %s)
                   ON CONFLICT (day) DO UPDATE SET spent = spend_daily.spent + EXCLUDED.spent
                   WHERE spend_daily.spent + EXCLUDED.spent <= %s
                   RETURNING spent""",
                (_today(), amount, self.budget),
            ).fetchone()
        return row is not None

    def settle(self, reserved: float, actual: float) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE spend_daily SET spent = spent + %s WHERE day = %s",
                         (actual - reserved, _today()))

    def spent(self) -> float:
        with self._connect() as conn:
            row = conn.execute("SELECT spent FROM spend_daily WHERE day = %s", (_today(),)).fetchone()
        return float(row[0]) if row else 0.0


# ---------------------------------------------------------------- concurrency

class ConcurrencyLimit:
    """At most `limit` answers being generated at once. Excess requests are refused, not queued."""

    def __init__(self, limit: int):
        self._sem = threading.BoundedSemaphore(limit)

    def try_acquire(self) -> bool:
        return self._sem.acquire(blocking=False)

    def release(self) -> None:
        self._sem.release()


# ---------------------------------------------------------------- bot check

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def verify_turnstile(secret: str, token: str | None, ip: str | None) -> bool:
    """Cloudflare Turnstile server-side check. Tokens are single-use and expire after 5 minutes."""
    if not token or len(token) > 2048:
        return False
    try:
        resp = requests.post(TURNSTILE_VERIFY_URL, timeout=10,
                             data={"secret": secret, "response": token, "remoteip": ip or ""})
        return bool(resp.json().get("success"))
    except (requests.RequestException, ValueError):
        return False  # fail closed: if we can't verify, don't spend money


# ---------------------------------------------------------------- answer cache

def normalize(question: str) -> str:
    return " ".join(question.lower().split())


class AnswerCache:
    """Repeated questions are answered from memory for free.

    Keyed by a one-way hash of the normalized question; the question text itself is
    never stored. In memory only, bounded in size and age, so it's gone on restart."""

    def __init__(self, max_entries: int = 500, ttl_seconds: float = 24 * 3600):
        self.max_entries, self.ttl = max_entries, ttl_seconds
        self._items: OrderedDict[str, tuple[float, list]] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def key(question: str) -> str:
        return hashlib.sha256(normalize(question).encode()).hexdigest()

    def get(self, question: str) -> list | None:
        k = self.key(question)
        with self._lock:
            item = self._items.get(k)
            if item is None or time.time() - item[0] > self.ttl:
                self._items.pop(k, None)
                return None
            self._items.move_to_end(k)
            return item[1]

    def put(self, question: str, events: list) -> None:
        k = self.key(question)
        with self._lock:
            self._items[k] = (time.time(), events)
            self._items.move_to_end(k)
            while len(self._items) > self.max_entries:
                self._items.popitem(last=False)
