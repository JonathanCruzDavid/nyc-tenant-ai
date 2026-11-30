"""API tests with the model and database stubbed out: no keys, network or money."""

import os

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-not-used")

from fastapi.testclient import TestClient  # noqa: E402

from tenant_ai import api  # noqa: E402


def fake_stream(question):
    yield "sources", {"sources": [{"title": "GOB § 7-108: Deposits", "url": "https://example.test/7-108"}]}
    yield "delta", {"text": "No. "}
    yield "final", {"text": "No.[1]", "citations": [], "cost_usd": 0.05, "refused": False}
    return 0.05


def make_client(monkeypatch, limit=10, budget=2.0):
    monkeypatch.setattr(api, "stream_answer", fake_stream)
    monkeypatch.setattr(api, "rate_limiter", api.RateLimiter(limit))
    monkeypatch.setattr(api, "spend_guard", api.SpendGuard(budget))
    return TestClient(api.app)


def test_ask_streams_sources_delta_final(monkeypatch):
    r = make_client(monkeypatch).post("/ask", json={"question": "Can my landlord keep my deposit?"})
    assert r.status_code == 200
    body = r.text
    assert body.index("event: sources") < body.index("event: delta") < body.index("event: final")
    assert api.spend_guard.spent == 0.05  # reserved estimate settled to the real cost


def test_rejects_empty_and_huge_questions(monkeypatch):
    c = make_client(monkeypatch)
    assert c.post("/ask", json={"question": "hi"}).status_code == 422
    assert c.post("/ask", json={"question": "x" * 501}).status_code == 422


def test_rate_limit_per_visitor(monkeypatch):
    c = make_client(monkeypatch, limit=2)
    q = {"question": "Can my landlord keep my deposit?"}
    assert [c.post("/ask", json=q).status_code for _ in range(3)] == [200, 200, 429]
    # a different visitor (as seen through the host's proxy) is unaffected
    assert c.post("/ask", json=q, headers={"x-forwarded-for": "203.0.113.9"}).status_code == 200


def test_daily_budget_stops_answering(monkeypatch):
    c = make_client(monkeypatch, budget=0.10)  # one question reserves 0.08, settles to 0.05
    q = {"question": "Can my landlord keep my deposit?"}
    assert c.post("/ask", json=q).status_code == 200   # spent 0.05
    assert c.post("/ask", json=q).status_code == 503   # 0.05 + 0.08 reserve > 0.10


def test_rate_limiter_window_expires():
    rl = api.RateLimiter(limit=1, window=60)
    assert rl.allow("a", now=0) and not rl.allow("a", now=30) and rl.allow("a", now=61)


def test_errors_are_generic(monkeypatch):
    def broken(question):
        raise RuntimeError("secret internal detail")
        yield  # pragma: no cover
    c = make_client(monkeypatch)
    monkeypatch.setattr(api, "stream_answer", broken)
    r = c.post("/ask", json={"question": "Can my landlord keep my deposit?"})
    assert "event: error" in r.text and "secret internal detail" not in r.text
