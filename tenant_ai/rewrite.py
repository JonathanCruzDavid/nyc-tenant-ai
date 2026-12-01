"""Query rewriting: turn a renter's question into searches phrased like the statutes.

Renters and statutes use different words ("the state" vs "the attorney general",
"apartment" vs "dwelling unit"). Embedding and keyword search both miss when no
words or close meanings overlap. A small, cheap model rewrites the question into a
few statute-style searches; retrieval runs the original question *and* the rewrites,
then merges everything with RRF. Keeping the original guards against a bad rewrite.

The prompt is deliberately generic. It must not contain mappings taken from the
eval questions, or the eval would measure memorization instead of rewriting.
"""

import anthropic
from pydantic import BaseModel

REWRITE_MODEL = "claude-haiku-5-5"  # ~$0.0003 per question
MAX_REWRITES = 3

REWRITE_PROMPT = f"""\
You write search queries for a database of New York statutes about renting \
(security deposits, landlord-tenant fees, habitability).

Given a renter's question, write up to {MAX_REWRITES} short search queries that use the vocabulary \
a statute would use for the same idea: formal legal terms for the people, money, actions and \
government bodies involved, and the obligations, rights, deadlines or penalties at issue. \
Each query should cover a different angle of the question. Don't answer the question."""


class Rewrites(BaseModel):
    queries: list[str]


def rewrite_query(question: str, client: anthropic.Anthropic | None = None, prompt: str | None = None) -> list[str]:
    client = client or anthropic.Anthropic()
    try:
        response = client.messages.parse(
            model=REWRITE_MODEL,
            max_tokens=2000,
            system=prompt or REWRITE_PROMPT,
            messages=[{"role": "user", "content": question}],
            output_format=Rewrites,
        )
    except anthropic.APIError:
        return []  # rewriting only helps recall: on failure, search with the question alone
    if response.parsed_output is None:  # refusal or truncation: fall back to the original question only
        return []
    return [q.strip() for q in response.parsed_output.queries if q.strip()][:MAX_REWRITES]
