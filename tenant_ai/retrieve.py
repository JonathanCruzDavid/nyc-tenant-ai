"""Hybrid retrieval: keyword + vector search, fused with RRF, then reranked.

Each stage is a separate function so the v2 evals can compare them:
vector only vs keyword only vs hybrid vs hybrid + rerank.
"""

from dataclasses import dataclass

import psycopg

from .embeddings import embed_query, rerank_scores

CANDIDATES_PER_SEARCH = 20   # how many each search method returns
RERANK_POOL = 20             # how many fused results go to the reranker
RRF_K = 60                   # standard RRF constant; dampens the effect of rank 1 vs 2


@dataclass
class Passage:
    id: str
    law_id: str
    location_id: str
    section_title: str
    url: str
    text: str
    score: float = 0.0  # meaning depends on the stage that produced it


def vector_search(conn: psycopg.Connection, query: str, k: int = CANDIDATES_PER_SEARCH) -> list[str]:
    rows = conn.execute(
        "SELECT id FROM chunks ORDER BY embedding <=> %s LIMIT %s",
        (embed_query(query), k),
    ).fetchall()
    return [r[0] for r in rows]


def keyword_search(conn: psycopg.Connection, query: str, k: int = CANDIDATES_PER_SEARCH) -> list[str]:
    # plainto_tsquery ANDs every word, which almost never matches a full question.
    # Swapping & for | makes it "any of these words", ranked by how well they match.
    rows = conn.execute(
        """
        WITH q AS (
            SELECT to_tsquery('english', replace(plainto_tsquery('english', %s)::text, '&', '|')) AS q
        )
        SELECT id FROM chunks, q
        WHERE tsv @@ q.q
        ORDER BY ts_rank_cd(tsv, q.q) DESC
        LIMIT %s
        """,
        (query, k),
    ).fetchall()
    return [r[0] for r in rows]


def reciprocal_rank_fusion(ranked_lists: list[list[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    """Merge ranked ID lists: each list adds 1 / (k + rank) to an ID's score."""
    scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, doc_id in enumerate(ranked, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)


def fetch_passages(conn: psycopg.Connection, ids: list[str]) -> list[Passage]:
    rows = conn.execute(
        "SELECT id, law_id, location_id, section_title, url, text FROM chunks WHERE id = ANY(%s)",
        (ids,),
    ).fetchall()
    by_id = {r[0]: Passage(*r) for r in rows}
    return [by_id[i] for i in ids if i in by_id]


# Off by default: on the eval set, every cross-encoder we tried (MiniLM-L6, bge-reranker-base,
# jina-turbo) scored *below* plain hybrid search on this legal text. See PLAN.md > Results log.
# Re-test with `python -m eval.run_retrieval` whenever the corpus grows.
RERANK_BY_DEFAULT = False


def retrieve(conn: psycopg.Connection, query: str, top_k: int = 5,
             rerank: bool = RERANK_BY_DEFAULT) -> list[Passage]:
    fused = reciprocal_rank_fusion([vector_search(conn, query), keyword_search(conn, query)])
    pool = fetch_passages(conn, [doc_id for doc_id, _ in fused[:RERANK_POOL]])
    if not rerank:
        for p, (_, s) in zip(pool, fused):
            p.score = s
        return pool[:top_k]
    for p, s in zip(pool, rerank_scores(query, [p.text for p in pool])):
        p.score = s
    return sorted(pool, key=lambda p: p.score, reverse=True)[:top_k]
