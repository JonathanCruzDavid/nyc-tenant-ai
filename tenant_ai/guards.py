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

    PRUNE_EVERY = 1000  # calls between sweeps of idle keys

    def __init__(self, limit: int, window: float = 3600.0):
        self.limit, self.window = limit, window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._calls = 0

    def _prune(self, now: float) -> None:
        """Drop keys with no hits inside the window (rotating IPs would otherwise grow memory forever)."""
        for key in [k for k, hits in self._hits.items() if not hits or now - hits[-1] >= self.window]:
            del self._hits[key]

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        with self._lock:
            self._calls += 1
            if self._calls % self.PRUNE_EVERY == 0:
                self._prune(now)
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

    def reserve(self, amount: float) -> str | None:
        """Returns the day the amount was reserved on (pass it to settle), or None if over budget."""
        with self._lock:
            self._roll()
            if self._spent + amount > self.budget:
                return None
            self._spent += amount
            return self._day

    def settle(self, day: str, reserved: float, actual: float) -> None:
        with self._lock:
            self._roll()
            if day == self._day:  # a settle after midnight must not refund the new day's budget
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

    def reserve(self, amount: float) -> str | None:
        """Returns the day the amount was reserved on (pass it to settle), or None if over budget."""
        if amount > self.budget:
            return None
        day = _today()
        with self._connect() as conn:
            row = conn.execute(
                """INSERT INTO spend_daily (day, spent) VALUES (%s, %s)
                   ON CONFLICT (day) DO UPDATE SET spent = spend_daily.spent + EXCLUDED.spent
                   WHERE spend_daily.spent + EXCLUDED.spent <= %s
                   RETURNING spent""",
                (day, amount, self.budget),
            ).fetchone()
        return day if row is not None else None

    def settle(self, day: str, reserved: float, actual: float) -> None:
        # Adjust the row of the day the money was reserved on, even if it's now past midnight.
        with self._connect() as conn:
            conn.execute("UPDATE spend_daily SET spent = spent + %s WHERE day = %s",
                         (actual - reserved, day))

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


TURNSTILE_ACTION = "ask"  # set on the widget in web/app/turnstile.tsx


def verify_turnstile(secret: str, token: str | None, ip: str | None,
                     hostnames: frozenset[str] = frozenset()) -> bool:
    """Cloudflare Turnstile server-side check. Tokens are single-use and expire after 5 minutes.

    Besides `success`, checks that the token was issued on our site (`hostname`, when an
    allowlist is configured) and for our widget (`action`, when Cloudflare reports one;
    its test secrets don't)."""
    if not token or len(token) > 2048:
        return False
    try:
        result = requests.post(TURNSTILE_VERIFY_URL, timeout=5,
                               data={"secret": secret, "response": token, "remoteip": ip or ""}).json()
    except (requests.RequestException, ValueError):
        return False  # fail closed: if we can't verify, don't spend money
    if not result.get("success"):
        return False
    if hostnames and result.get("hostname") not in hostnames:
        return False
    return result.get("action") in (None, TURNSTILE_ACTION)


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
