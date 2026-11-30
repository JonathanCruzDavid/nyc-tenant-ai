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
        "SELECT id FROM chunks ORDER BY embedding <=> %s, id LIMIT %s",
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
        ORDER BY ts_rank_cd(tsv, q.q) DESC, id  -- id breaks exact ties so results are repeatable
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


def hybrid_ranking(conn: psycopg.Connection, query: str, rewrites: list[str] = ()) -> list[str]:
    """Chunk IDs, best first: vector + keyword search for the question and for each
    rewrite (see rewrite.py), all merged with RRF."""
    lists = []
    for q in [query, *rewrites]:
        lists += [vector_search(conn, q), keyword_search(conn, q)]
    return [doc_id for doc_id, _ in reciprocal_rank_fusion(lists)]


# Packing, chosen with eval/experiment_packing.py (PLAN.md > Results log): send sections in rank
# order up to ~20K characters, trimming any section over 6K to its matching chunks. That fits
# ~5-6 sections instead of 3 long ones for the same cost (answer coverage 85% -> 92%).
MAX_SECTIONS = 6
CHAR_BUDGET = 20_000


def retrieve_sections(conn: psycopg.Connection, query: str, max_sections: int = MAX_SECTIONS,
                      rewrites: list[str] = (), char_budget: int | None = CHAR_BUDGET,
                      long_chars: int | None = None) -> list[Passage]:
    """Parent-document retrieval: rank chunks, then return the whole sections the top
    chunks belong to (best section first, no duplicates).

    Chunks are small, so they match a question precisely. But the paragraph that
    answers it is often a neighbor of the best-matching chunk in the same section,
    so Claude gets the whole section.

    Sections longer than `long_chars` are cut down to their matching chunks. With a
    `char_budget`, sections are added in rank order while they fit in the budget
    (up to `max_sections`), so several short sections can replace one long one.
    """
    long_chars = long_chars or MAX_SECTION_CHARS
    ranking = hybrid_ranking(conn, query, rewrites)
    section_ids: list[str] = []
    for chunk_id in ranking:
        section_id = chunk_id.rsplit(":", 1)[0]
        if section_id not in section_ids:
            section_ids.append(section_id)
    candidates = section_ids if char_budget else section_ids[:max_sections]
    rows = conn.execute(
        "SELECT id, law_id, location_id, section_title, url, text FROM sections WHERE id = ANY(%s)",
        (candidates,),
    ).fetchall()
    by_id = {r[0]: Passage(*r) for r in rows}
    passages, used = [], 0
    for section_id in candidates:
        p = by_id.get(section_id)
        if p is None:
            continue
        if len(p.text) > long_chars:
            p.text = _matching_parts(conn, p, ranking)
        if char_budget and passages and used + len(p.text) > char_budget:
            continue  # doesn't fit; a shorter, lower-ranked section still might
        passages.append(p)
        used += len(p.text)
        if len(passages) == max_sections:
            break
    return passages


# Long sections (rent stabilization § 26-511 is ~40K characters, about 10K tokens) are cut to the
# section header plus only the chunks that matched, in document order.
MAX_SECTION_CHARS = 6_000
MAX_PARTS = 4


def _matching_parts(conn: psycopg.Connection, section: Passage, ranking: list[str]) -> str:
    prefix = section.id + ":"
    matched = [cid for cid in ranking if cid.startswith(prefix)][:MAX_PARTS]
    rows = conn.execute(
        "SELECT chunk_index, text FROM chunks WHERE id = ANY(%s) ORDER BY chunk_index", (matched,)
    ).fetchall()
    header = section.text.split("\n\n", 1)[0]
    parts, last = [], None
    for index, text in rows:
        if last is not None and index != last + 1:
            parts.append("[...]")  # mark skipped text so Claude doesn't assume it saw everything
        parts.append(text.split("\n\n", 1)[1])
        last = index
    return header + "\n\n" + "\n".join(parts) + "\n[... rest of section omitted ...]"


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
