"""API and abuse-guard tests with the model and database stubbed out: no keys, network or money."""

import os
from types import SimpleNamespace

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-not-used")

import anthropic  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from tenant_ai import api, guards, monitor  # noqa: E402
from tenant_ai.answer import parse_response, require_price  # noqa: E402
from tenant_ai.rewrite import rewrite_query  # noqa: E402

Q = {"question": "Can my landlord keep my deposit?"}
calls = {"n": 0}


def fake_stream(question):
    calls["n"] += 1
    yield "sources", {"sources": [{"title": "GOB § 7-108: Deposits", "url": "https://example.test/7-108"}]}
    yield "delta", {"text": "No. "}
    yield "final", {"text": "No.[1]", "citations": [], "cost_usd": 0.05, "refused": False}
    return api.Usage(0.05, 9000, 400)


def make_client(monkeypatch, limit=10, global_limit=100, budget=2.0, concurrent=4, turnstile=""):
    calls["n"] = 0
    monkeypatch.setattr(api, "stream_answer", fake_stream)
    monkeypatch.setattr(api, "per_visitor", guards.RateLimiter(limit))
    monkeypatch.setattr(api, "global_limit", guards.RateLimiter(global_limit))
    monkeypatch.setattr(api, "spend_guard", guards.MemorySpendGuard(budget))
    monkeypatch.setattr(api, "concurrency", guards.ConcurrencyLimit(concurrent))
    monkeypatch.setattr(api, "cache", guards.AnswerCache())
    monkeypatch.setattr(api, "TURNSTILE_SECRET", turnstile)
    monkeypatch.setattr(api, "request_log", monitor.MemoryRequestLog())
    monkeypatch.setattr(api, "notifier", monitor.Notifier(""))  # alerts off
    # Not used as a context manager, so the app's startup (DB pool, model warm-up) doesn't run.
    return TestClient(api.app)


def slots_free(n: int) -> bool:
    """True if exactly n more answers could start right now (then gives the slots back)."""
    got = 0
    while api.concurrency.try_acquire():
        got += 1
    for _ in range(got):
        api.concurrency.release()
    return got == n


# ---------------------------------------------------------------- normal flow

def test_ask_streams_sources_delta_final_and_settles_cost(monkeypatch):
    r = make_client(monkeypatch).post("/ask", json=Q)
    assert r.status_code == 200
    assert r.text.index("event: sources") < r.text.index("event: delta") < r.text.index("event: final")
    assert abs(api.spend_guard.spent() - 0.05) < 1e-9  # reserved estimate settled to the real cost
    assert slots_free(4)
    assert r.headers["x-content-type-options"] == "nosniff"


def test_validation_and_body_size(monkeypatch):
    c = make_client(monkeypatch)
    assert c.post("/ask", json={"question": "hi"}).status_code == 422
    assert c.post("/ask", json={"question": "x" * 501}).status_code == 422
    big = '{"question": "' + "x" * 5000 + '"}'
    assert c.post("/ask", content=big, headers={"Content-Type": "application/json"}).status_code == 413


def test_health_hides_spend(monkeypatch):
    assert make_client(monkeypatch).get("/health").json() == {"ok": True}


# ---------------------------------------------------------------- rate limits and bot check

def test_spoofed_forwarded_for_does_not_bypass_rate_limit(monkeypatch):
    monkeypatch.setattr(api, "client_ip", lambda xff, peer: guards.client_ip(xff, peer, hops=1))
    c = make_client(monkeypatch, limit=2)
    codes = []
    for fake in ["1.1.1.1", "2.2.2.2", "3.3.3.3"]:  # attacker forges a new leftmost IP each time
        # the trusted proxy appends the real address (203.0.113.7) on the right
        codes.append(c.post("/ask", json={"question": f"Deposit question from {fake}?"},
                            headers={"x-forwarded-for": f"{fake}, 203.0.113.7"}).status_code)
    assert codes == [200, 200, 429]


def test_client_ip_rules():
    assert guards.client_ip("6.6.6.6, 203.0.113.7", "10.0.0.1", hops=1) == "203.0.113.7"
    assert guards.client_ip("6.6.6.6, 203.0.113.7", "10.0.0.1", hops=0) == "10.0.0.1"  # no proxy: ignore header
    assert guards.client_ip(None, "10.0.0.1", hops=1) == "10.0.0.1"


def test_global_limit_counts_only_paid_answers(monkeypatch):
    c = make_client(monkeypatch, global_limit=2)
    ask = lambda i: c.post("/ask", json={"question": f"Deposit question number {i}?"},  # noqa: E731
                           headers={"x-forwarded-for": f"9.9.9.{i}"}).status_code
    assert [ask(0), ask(1)] == [200, 200]
    assert c.post("/ask", json={"question": "Deposit question number 0?"}).status_code == 200  # cached: free
    assert ask(2) == 429


def test_turnstile_checked_before_quota(monkeypatch):
    c = make_client(monkeypatch, limit=1, turnstile="secret")
    monkeypatch.setattr(guards, "verify_turnstile", lambda secret, token, ip, hosts: token == "good-token")
    # Junk tokens are rejected without using up the visitor's one question.
    for _ in range(5):
        assert c.post("/ask", json={**Q, "turnstile_token": "forged"}).status_code == 403
    assert c.post("/ask", json=Q).status_code == 403  # no token
    assert c.post("/ask", json={**Q, "turnstile_token": "good-token"}).status_code == 200


def test_turnstile_hostname_and_action(monkeypatch):
    def fake_post(url, timeout, data):
        return SimpleNamespace(json=lambda: response)
    monkeypatch.setattr(guards.requests, "post", fake_post)
    hosts = frozenset({"tenant.example"})
    response = {"success": True, "hostname": "tenant.example", "action": "ask"}
    assert guards.verify_turnstile("s", "tok", "1.2.3.4", hosts)
    response = {"success": True, "hostname": "evil.example", "action": "ask"}
    assert not guards.verify_turnstile("s", "tok", "1.2.3.4", hosts)
    response = {"success": True, "hostname": "tenant.example", "action": "login"}
    assert not guards.verify_turnstile("s", "tok", "1.2.3.4", hosts)
    response = {"success": False}
    assert not guards.verify_turnstile("s", "tok", "1.2.3.4", hosts)


def test_rate_limiter_window_expires_and_prunes():
    rl = guards.RateLimiter(limit=1, window=60)
    assert rl.allow("a", now=0) and not rl.allow("a", now=30) and rl.allow("a", now=61)
    rl = guards.RateLimiter(limit=5, window=60)
    for i in range(guards.RateLimiter.PRUNE_EVERY - 1):
        rl.allow(f"ip-{i}", now=0)
    rl.allow("late", now=1000)  # triggers a sweep: every key idle for > 60s is dropped
    assert set(rl._hits) == {"late"}


# ---------------------------------------------------------------- spend cap and cleanup

def test_daily_budget_stops_answering(monkeypatch):
    c = make_client(monkeypatch, budget=0.15)  # reserves 0.12, settles to 0.05
    assert c.post("/ask", json=Q).status_code == 200
    assert c.post("/ask", json={"question": "A different deposit question?"}).status_code == 503


def test_settle_after_midnight_does_not_refund_new_day(monkeypatch):
    g = guards.MemorySpendGuard(1.0)
    day = g.reserve(0.12)
    monkeypatch.setattr(guards, "_today", lambda: "2999-01-01")  # midnight passes mid-answer
    g.reserve(0.12)
    g.settle(day, 0.12, 0.0)  # yesterday's refund must not reduce today's spend
    assert abs(g.spent() - 0.12) < 1e-9


def test_disconnect_before_streaming_keeps_worst_case_cost_and_frees_slot(monkeypatch):
    make_client(monkeypatch)
    req = SimpleNamespace(headers={}, client=SimpleNamespace(host="5.5.5.5"))
    response = api.ask(api.AskRequest(question="Can my landlord keep my deposit?"), req)
    assert slots_free(3)  # one slot held by the in-flight answer
    response.background.func()  # what Starlette runs after a disconnect; the stream never started
    response.background.func()  # idempotent: settling twice must not double-count
    assert slots_free(4)
    assert abs(api.spend_guard.spent() - api.EST_COST_PER_QUESTION) < 1e-9  # no refund


def test_reserve_failure_does_not_leak_a_slot(monkeypatch):
    c = make_client(monkeypatch)

    class Broken(guards.MemorySpendGuard):
        def reserve(self, amount):
            raise ConnectionError("database unavailable")
    monkeypatch.setattr(api, "spend_guard", Broken(2.0))
    for i in range(6):  # more failures than there are slots
        assert c.post("/ask", json={"question": f"Deposit question {i}?"}).status_code == 503
    assert slots_free(4)


def test_errors_are_generic_and_counted(monkeypatch):
    def broken(question):
        raise RuntimeError("secret internal detail")
        yield  # pragma: no cover
    c = make_client(monkeypatch)
    monkeypatch.setattr(api, "stream_answer", broken)
    r = c.post("/ask", json=Q)
    assert "event: error" in r.text and "secret internal detail" not in r.text
    assert abs(api.spend_guard.spent() - api.EST_COST_PER_QUESTION) < 1e-9  # worst case counted
    assert slots_free(4)


def test_concurrency_limit(monkeypatch):
    c = make_client(monkeypatch, concurrent=1)
    assert api.concurrency.try_acquire()  # one answer already in progress
    assert c.post("/ask", json=Q).status_code == 503
    api.concurrency.release()
    assert c.post("/ask", json=Q).status_code == 200


# ---------------------------------------------------------------- cache

def test_repeat_question_is_served_from_cache_for_free(monkeypatch):
    c = make_client(monkeypatch)
    first = c.post("/ask", json=Q)
    second = c.post("/ask", json={"question": "  can my LANDLORD keep my deposit?  "})  # same, normalized
    assert first.status_code == second.status_code == 200
    assert calls["n"] == 1  # the model pipeline ran once
    assert '"cost_usd": 0.0' in second.text
    assert "Can my landlord" not in str(api.cache._items)  # only a hash of the question is kept


def test_answer_cache_bounds():
    cache = guards.AnswerCache(max_entries=2)
    for q in ["one", "two", "three"]:
        cache.put(q, [("final", {"text": q})])
    assert cache.get("one") is None and cache.get("three") is not None


# ---------------------------------------------------------------- config and model plumbing

def test_production_config_refuses_unsafe_settings(monkeypatch):
    monkeypatch.setattr(api, "TURNSTILE_SECRET", "1x0000000000000000000000000000000AA")  # test secret
    monkeypatch.setattr(api, "TURNSTILE_HOSTNAMES", frozenset())
    monkeypatch.setattr(guards, "TRUSTED_PROXY_HOPS", 0)
    with pytest.raises(SystemExit) as exc:
        api.check_production_config()
    msg = str(exc.value)
    assert "test secrets" in msg and "TURNSTILE_HOSTNAMES" in msg and "TRUSTED_PROXY_HOPS" in msg


def test_unknown_model_price_fails_fast():
    require_price("claude-opus-5-5")
    with pytest.raises(SystemExit):
        require_price("claude-opus-5-5-typo")


def test_rewrite_falls_back_to_no_rewrites_on_api_error():
    class Boom(anthropic.APIError):
        def __init__(self):
            pass
    failing = SimpleNamespace(messages=SimpleNamespace(parse=lambda **kw: (_ for _ in ()).throw(Boom())))
    assert rewrite_query("Can my landlord keep my deposit?", failing) == []


def _block(text, sources=()):
    cites = [SimpleNamespace(type="search_result_location", source=s, title=f"T {s}", cited_text=f" quote {s} ")
             for s in sources]
    return SimpleNamespace(type="text", text=text, citations=cites)


def test_parse_response_numbers_citations_and_flags_truncation():
    response = SimpleNamespace(
        usage=SimpleNamespace(input_tokens=1000, output_tokens=100), stop_reason="max_tokens",
        content=[_block("No.", ["u1"]), _block(" Also", ["u2", "u1"]), _block(" done.")],
    )
    a = parse_response(response, "claude-opus-5-5")
    assert a.text.startswith("No.[1] Also[2][1] done.")
    assert [c.url for c in a.citations] == ["u1", "u2"] and a.citations[0].quote == "quote u1"
    assert a.truncated and "cut off" in a.text
    assert abs(a.cost_usd - (1000 * 4 + 100 * 20) / 1e6) < 1e-12


def test_parse_response_refusal():
    response = SimpleNamespace(usage=SimpleNamespace(input_tokens=10, output_tokens=0),
                               stop_reason="refusal", content=[])
    assert parse_response(response, "claude-opus-5-5").refused


# ---------------------------------------------------------------- request log and alerts

def outcomes():
    return [r.outcome for r in api.request_log.records]


def test_request_log_records_outcomes_and_tokens_never_the_question(monkeypatch):
    c = make_client(monkeypatch, limit=2)
    c.post("/ask", json=Q)
    c.post("/ask", json=Q)  # repeat: cached
    c.post("/ask", json=Q)  # over the per-visitor limit
    assert outcomes() == ["answered", "cached", "rate_limited"]
    first = api.request_log.records[0]
    assert (first.input_tokens, first.output_tokens, first.cost_usd) == (9000, 400, 0.05)
    assert len({r.visitor for r in api.request_log.records}) == 1  # same visitor, same code
    assert "deposit" not in str(list(api.request_log.records)).lower()


def test_failed_bot_check_is_not_recorded(monkeypatch):
    c = make_client(monkeypatch, turnstile="secret")
    monkeypatch.setattr(guards, "verify_turnstile", lambda secret, token, ip, hosts: False)
    assert c.post("/ask", json=Q).status_code == 403
    assert outcomes() == []


def test_budget_used_up_and_disconnect_are_recorded(monkeypatch):
    make_client(monkeypatch, budget=0.15)
    req = SimpleNamespace(headers={}, client=SimpleNamespace(host="5.5.5.5"))
    api.ask(api.AskRequest(question="Can my landlord keep my deposit?"), req).background.func()
    with pytest.raises(api.HTTPException):
        api.ask(api.AskRequest(question="A different deposit question?"), req)
    assert outcomes() == ["disconnected", "budget_used_up"]
    assert api.request_log.records[0].cost_usd == api.EST_COST_PER_QUESTION


def test_request_log_failure_does_not_break_answering(monkeypatch):
    c = make_client(monkeypatch)

    class Broken(monitor.MemoryRequestLog):
        def add(self, record):
            raise ConnectionError("database unavailable")
    monkeypatch.setattr(api, "request_log", Broken())
    r = c.post("/ask", json=Q)
    assert r.status_code == 200 and "event: final" in r.text


def test_visitor_code_is_stable_per_day_and_not_the_ip():
    a = monitor.visitor_code("203.0.113.7", day="2026-12-01", secret=b"k")
    assert a == monitor.visitor_code("203.0.113.7", day="2026-12-01", secret=b"k")
    assert a != monitor.visitor_code("203.0.113.8", day="2026-12-01", secret=b"k")
    assert a != monitor.visitor_code("203.0.113.7", day="2026-12-02", secret=b"k")  # unlinkable across days
    assert a != monitor.visitor_code("203.0.113.7", day="2026-12-01", secret=b"other")
    assert "203" not in a and len(a) == 16


def test_alerts_are_capped_per_day_and_budget_alert_sent_once(monkeypatch):
    sent = []
    monkeypatch.setattr(monitor.requests, "post",
                        lambda url, data, timeout, headers: sent.append((url, headers["Title"], data.decode()))
                        or SimpleNamespace(status_code=200, text=""))
    n = monitor.Notifier("my-topic", daily_cap=2)
    results = [n.question("answered", 0.065, lambda: 0.3, 0.5, "abcdef123") for _ in range(3)]
    assert results == [True, True, False]
    assert n.budget_used_up(0.5) and not n.budget_used_up(0.5)
    n._pool.shutdown(wait=True)
    assert len(sent) == 3 and all(url == "https://ntfy.sh/my-topic" for url, _, _ in sent)
    assert "6.5¢" in sent[0][2] and "$0.30 of $0.50" in sent[0][2] and "abcdef" in sent[0][2]
    assert "limit reached" in sent[1][2]
    assert monitor.Notifier("").question("answered", 0.1, lambda: 0, 0.5, "x") is False  # off without a topic


def test_rejected_alert_is_logged(monkeypatch, caplog):
    monkeypatch.setattr(monitor.requests, "post",
                        lambda url, data, timeout, headers: SimpleNamespace(status_code=429, text="limit"))
    n = monitor.Notifier("my-topic")
    n.budget_used_up(0.5)
    n._pool.shutdown(wait=True)
    assert "HTTP 429" in caplog.text


def test_alerts_send_the_ntfy_token_when_set(monkeypatch):
    seen = []
    monkeypatch.setattr(monitor.requests, "post", lambda url, data, timeout, headers:
                        seen.append(headers.get("Authorization")) or SimpleNamespace(status_code=200, text=""))
    for token in ("tk_example", ""):
        n = monitor.Notifier("my-topic", token=token)
        n.budget_used_up(0.5)
        n._pool.shutdown(wait=True)
    assert seen == ["Bearer tk_example", None]
