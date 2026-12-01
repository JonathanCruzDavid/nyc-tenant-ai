"""API and abuse-guard tests with the model and database stubbed out: no keys, network or money."""

import os

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-not-used")

from fastapi.testclient import TestClient  # noqa: E402

from tenant_ai import api, guards  # noqa: E402

Q = {"question": "Can my landlord keep my deposit?"}
calls = {"n": 0}


def fake_stream(question):
    calls["n"] += 1
    yield "sources", {"sources": [{"title": "GOB § 7-108: Deposits", "url": "https://example.test/7-108"}]}
    yield "delta", {"text": "No. "}
    yield "final", {"text": "No.[1]", "citations": [], "cost_usd": 0.05, "refused": False}
    return 0.05


def make_client(monkeypatch, limit=10, global_limit=100, budget=2.0, concurrent=4, turnstile=""):
    calls["n"] = 0
    monkeypatch.setattr(api, "stream_answer", fake_stream)
    monkeypatch.setattr(api, "per_visitor", guards.RateLimiter(limit))
    monkeypatch.setattr(api, "global_limit", guards.RateLimiter(global_limit))
    monkeypatch.setattr(api, "spend_guard", guards.MemorySpendGuard(budget))
    monkeypatch.setattr(api, "concurrency", guards.ConcurrencyLimit(concurrent))
    monkeypatch.setattr(api, "cache", guards.AnswerCache())
    monkeypatch.setattr(api, "TURNSTILE_SECRET", turnstile)
    # Not used as a context manager, so the app's startup (DB spend guard, model warm-up) doesn't run.
    return TestClient(api.app)


def test_ask_streams_sources_delta_final_and_settles_cost(monkeypatch):
    r = make_client(monkeypatch).post("/ask", json=Q)
    assert r.status_code == 200
    assert r.text.index("event: sources") < r.text.index("event: delta") < r.text.index("event: final")
    assert abs(api.spend_guard.spent() - 0.05) < 1e-9  # reserved estimate settled to the real cost


def test_validation_and_body_size(monkeypatch):
    c = make_client(monkeypatch)
    assert c.post("/ask", json={"question": "hi"}).status_code == 422
    assert c.post("/ask", json={"question": "x" * 501}).status_code == 422
    big = '{"question": "' + "x" * 5000 + '"}'
    assert c.post("/ask", content=big, headers={"Content-Type": "application/json"}).status_code == 413


def test_spoofed_forwarded_for_does_not_bypass_rate_limit(monkeypatch):
    monkeypatch.setattr(guards, "TRUSTED_PROXY_HOPS", 1)
    monkeypatch.setattr(api, "client_ip", lambda xff, peer: guards.client_ip(xff, peer, hops=1))
    c = make_client(monkeypatch, limit=2)
    codes = []
    for fake in ["1.1.1.1", "2.2.2.2", "3.3.3.3"]:  # attacker forges a new leftmost IP each time
        # the trusted proxy appends the real address (203.0.113.7) on the right
        codes.append(c.post("/ask", json=Q, headers={"x-forwarded-for": f"{fake}, 203.0.113.7"}).status_code)
    assert codes == [200, 200, 429]


def test_client_ip_rules():
    assert guards.client_ip("6.6.6.6, 203.0.113.7", "10.0.0.1", hops=1) == "203.0.113.7"
    assert guards.client_ip("6.6.6.6, 203.0.113.7", "10.0.0.1", hops=0) == "10.0.0.1"  # no proxy: ignore header
    assert guards.client_ip(None, "10.0.0.1", hops=1) == "10.0.0.1"


def test_global_limit(monkeypatch):
    c = make_client(monkeypatch, global_limit=2)
    codes = [c.post("/ask", json={"question": f"Deposit question number {i}?"},
                    headers={"x-forwarded-for": f"9.9.9.{i}"}).status_code for i in range(3)]
    assert codes == [200, 200, 429]


def test_daily_budget_stops_answering(monkeypatch):
    c = make_client(monkeypatch, budget=0.12)  # one question reserves 0.09, settles to 0.05
    assert c.post("/ask", json=Q).status_code == 200
    assert c.post("/ask", json={"question": "A different deposit question?"}).status_code == 503


def test_repeat_question_is_served_from_cache_for_free(monkeypatch):
    c = make_client(monkeypatch)
    first = c.post("/ask", json=Q)
    second = c.post("/ask", json={"question": "  can my LANDLORD keep my deposit?  "})  # same, normalized
    assert first.status_code == second.status_code == 200
    assert calls["n"] == 1  # the model pipeline ran once
    assert '"cost_usd": 0.0' in second.text
    assert "Can my landlord" not in str(api.cache._items)  # only a hash of the question is kept


def test_turnstile_required_when_configured(monkeypatch):
    c = make_client(monkeypatch, turnstile="secret")
    monkeypatch.setattr(api, "verify_turnstile", lambda secret, token, ip: token == "good-token")
    assert c.post("/ask", json=Q).status_code == 403
    assert c.post("/ask", json={**Q, "turnstile_token": "forged"}).status_code == 403
    assert c.post("/ask", json={**Q, "turnstile_token": "good-token"}).status_code == 200


def test_concurrency_limit(monkeypatch):
    c = make_client(monkeypatch, concurrent=1)
    assert api.concurrency.try_acquire()  # one answer already in progress
    assert c.post("/ask", json=Q).status_code == 503
    api.concurrency.release()
    assert c.post("/ask", json=Q).status_code == 200


def test_errors_are_generic_and_counted(monkeypatch):
    def broken(question):
        raise RuntimeError("secret internal detail")
        yield  # pragma: no cover
    c = make_client(monkeypatch)
    monkeypatch.setattr(api, "stream_answer", broken)
    r = c.post("/ask", json=Q)
    assert "event: error" in r.text and "secret internal detail" not in r.text
    assert abs(api.spend_guard.spent() - api.EST_COST_PER_QUESTION) < 1e-9  # worst case counted


def test_health_hides_spend(monkeypatch):
    assert make_client(monkeypatch).get("/health").json() == {"ok": True}


def test_rate_limiter_window_expires():
    rl = guards.RateLimiter(limit=1, window=60)
    assert rl.allow("a", now=0) and not rl.allow("a", now=30) and rl.allow("a", now=61)


def test_answer_cache_bounds():
    cache = guards.AnswerCache(max_entries=2)
    for q in ["one", "two", "three"]:
        cache.put(q, [("final", {"text": q})])
    assert cache.get("one") is None and cache.get("three") is not None
