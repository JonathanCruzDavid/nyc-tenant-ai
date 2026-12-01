"""Per-request records and phone alerts, so a spend alert can be traced to a source.

What is recorded for each request that passes the bot check: time, outcome, Claude Opus tokens,
cost, seconds, and a *visitor code*. The question text is never recorded (the Terms promise this).

Visitor code: an HMAC of the IP address under a server secret, mixed with the date. The same
visitor gets the same code all day, so "one visitor sent 40 requests" is visible, but the
code can't be turned back into the IP (a plain hash could: there are only ~4 billion IPv4
addresses to try), and codes don't link a visitor across days.

Alerts (optional): a push notification through ntfy.sh to the owner's phone. Send them with an
ntfy access token (NTFY_TOKEN): without one, ntfy counts messages per IP address, and on a host with
shared outgoing IPs (Render's free plan) other people's apps use up that quota first. They carry the
outcome, cost and the day's spend, never the question. Capped per day so a bot attack can't
flood the phone; the "daily budget used up" alert is sent once a day regardless of the cap.
"""

import hashlib
import hmac
import logging
import os
import secrets
import threading
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone

import requests

log = logging.getLogger("tenant_ai.monitor")

RETENTION_DAYS = 30


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


# ---------------------------------------------------------------- visitor code

IP_HASH_SECRET_SET = bool(os.getenv("IP_HASH_SECRET"))
# Without a configured secret, a random one per process: still irreversible, but codes change on restart.
IP_HASH_SECRET = (os.getenv("IP_HASH_SECRET") or secrets.token_hex(32)).encode()


def visitor_code(ip: str, day: str | None = None, secret: bytes | None = None) -> str:
    """16 hex characters identifying a visitor for one UTC day. Not reversible to the IP."""
    msg = f"{day or _today()}|{ip}".encode()
    return hmac.new(secret or IP_HASH_SECRET, msg, hashlib.sha256).hexdigest()[:16]


# ---------------------------------------------------------------- request log

@dataclass
class Record:
    visitor: str
    outcome: str  # answered, off_topic, cached, error, disconnected, rate_limited, busy, budget_used_up, ...
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0


class MemoryRequestLog:
    """For tests and local dev without a database."""

    def __init__(self, max_records: int = 1000):
        self.records: deque[Record] = deque(maxlen=max_records)

    def add(self, record: Record) -> None:
        self.records.append(record)


class DbRequestLog:
    """`ask_log` table in Postgres. Rows older than RETENTION_DAYS are deleted at startup."""

    TABLE = """CREATE TABLE IF NOT EXISTS ask_log (
                   id            bigserial PRIMARY KEY,
                   at            timestamptz NOT NULL DEFAULT now(),
                   visitor       text NOT NULL,
                   outcome       text NOT NULL,
                   input_tokens  integer NOT NULL DEFAULT 0,
                   output_tokens integer NOT NULL DEFAULT 0,
                   cost_usd      numeric(10, 6) NOT NULL DEFAULT 0,
                   seconds       real NOT NULL DEFAULT 0
               )"""

    def __init__(self, connect):
        self._connect = connect
        with self._connect() as conn:
            conn.execute(self.TABLE)
            conn.execute("CREATE INDEX IF NOT EXISTS ask_log_at ON ask_log (at)")
            conn.execute("DELETE FROM ask_log WHERE at < now() - make_interval(days => %s)", (RETENTION_DAYS,))

    def add(self, record: Record) -> None:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO ask_log (visitor, outcome, input_tokens, output_tokens, cost_usd, seconds)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (record.visitor, record.outcome, record.input_tokens, record.output_tokens,
                 round(record.cost_usd, 6), round(record.seconds, 2)),
            )


# ---------------------------------------------------------------- phone alerts

class Notifier:
    """Push alerts through ntfy.sh. Off when no topic is set. Sending never blocks or breaks a request."""

    def __init__(self, topic: str = "", daily_cap: int = 20, server: str = "https://ntfy.sh", token: str = ""):
        self.topic, self.daily_cap, self.server = topic, daily_cap, server.rstrip("/")
        self._auth = {"Authorization": f"Bearer {token}"} if token else {}
        self._day, self._sent, self._budget_alerted = _today(), 0, False
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(1) if topic else None  # one sender: alerts can't pile up threads

    def _roll(self) -> None:
        if _today() != self._day:
            self._day, self._sent, self._budget_alerted = _today(), 0, False

    def question(self, outcome: str, cost_usd: float, spent_today, budget: float, visitor: str) -> bool:
        """Alert for one finished question. `spent_today` is a callable, run off the request path."""
        if not self.topic:
            return False
        with self._lock:
            self._roll()
            if self._sent >= self.daily_cap:
                return False
            self._sent += 1
            last = self._sent == self.daily_cap

        def message() -> str:
            text = (f"{outcome.replace('_', ' ')} · {cost_usd * 100:.1f}¢ · "
                    f"today ${spent_today():.2f} of ${budget:.2f} · visitor {visitor[:6]}")
            return text + ("\n(Daily alert limit reached: no more question alerts today.)" if last else "")
        self._send("NYC Tenant AI: question", message, priority="default")
        return True

    def budget_used_up(self, budget: float) -> bool:
        if not self.topic:
            return False
        with self._lock:
            self._roll()
            if self._budget_alerted:
                return False
            self._budget_alerted = True
        self._send("NYC Tenant AI: daily budget used up",
                   lambda: f"The ${budget:.2f} daily budget is used up; the site declines questions until "
                           "midnight UTC. Check Render logs and the ask_log table for the visitor codes.",
                   priority="high")
        return True

    def _send(self, title: str, message, priority: str) -> None:
        def post() -> None:
            try:
                r = requests.post(f"{self.server}/{self.topic}", data=message().encode(), timeout=5,
                                  headers={"Title": title, "Priority": priority, "Tags": "house", **self._auth})
                if r.status_code >= 300:
                    log.warning("alert not sent: ntfy answered HTTP %s %s", r.status_code, r.text[:200])
            except Exception:
                log.warning("alert not sent", exc_info=True)
        self._pool.submit(post)
