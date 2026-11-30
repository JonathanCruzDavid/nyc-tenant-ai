"""Measure retrieval quality on eval/questions.jsonl. Free: no Claude calls.

    python -m eval.run_retrieval

For each answerable question, we check where the first chunk from an expected
section lands in the ranking, under four setups:

    vector          embeddings only
    keyword         Postgres full-text only
    hybrid          both, merged with Reciprocal Rank Fusion
    hybrid+rerank   hybrid, then a cross-encoder re-scores the top 20

Metrics:
    hit@1   the top result is from a correct section
    hit@5   a correct section is in the top 5 (what Claude actually sees)
    MRR     mean of 1/rank of the first correct result (1.0 = always first)
"""

import json
from datetime import date
from pathlib import Path

from tenant_ai.db import connect
from tenant_ai.retrieve import (
    CANDIDATES_PER_SEARCH,
    keyword_search,
    reciprocal_rank_fusion,
    retrieve,
    vector_search,
)

EVAL_DIR = Path(__file__).resolve().parent
QUESTIONS = EVAL_DIR / "questions.jsonl"
RESULTS_DIR = EVAL_DIR / "results"


def section_of(chunk_id: str) -> str:
    return chunk_id.rsplit(":", 1)[0]  # "GOB:7-108:3" -> "GOB:7-108"


def first_hit_rank(ranked_ids: list[str], expected: set[str]) -> int | None:
    for rank, chunk_id in enumerate(ranked_ids, start=1):
        if section_of(chunk_id) in expected:
            return rank
    return None


def run_setups(conn, question: str) -> dict[str, list[str]]:
    vec = vector_search(conn, question, CANDIDATES_PER_SEARCH)
    kw = keyword_search(conn, question, CANDIDATES_PER_SEARCH)
    hybrid = [doc_id for doc_id, _ in reciprocal_rank_fusion([vec, kw])]
    reranked = [p.id for p in retrieve(conn, question, top_k=CANDIDATES_PER_SEARCH, rerank=True)]
    return {"vector": vec, "keyword": kw, "hybrid": hybrid, "hybrid+rerank": reranked}


def main() -> None:
    questions = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    answerable = [q for q in questions if q["answerable"]]

    per_question = []
    with connect() as conn:
        for q in answerable:
            ranks = {name: first_hit_rank(ids, set(q["expected_sections"]))
                     for name, ids in run_setups(conn, q["question"]).items()}
            per_question.append({"id": q["id"], "question": q["question"], "ranks": ranks})

    setups = list(per_question[0]["ranks"])
    summary = {}
    for name in setups:
        ranks = [row["ranks"][name] for row in per_question]
        summary[name] = {
            "hit@1": sum(r == 1 for r in ranks) / len(ranks),
            "hit@5": sum(r is not None and r <= 5 for r in ranks) / len(ranks),
            "MRR": sum(1 / r for r in ranks if r) / len(ranks),
        }

    print(f"\nRetrieval on {len(answerable)} answerable questions\n")
    print(f"{'setup':<15}{'hit@1':>8}{'hit@5':>8}{'MRR':>8}")
    for name, m in summary.items():
        print(f"{name:<15}{m['hit@1']:>8.0%}{m['hit@5']:>8.0%}{m['MRR']:>8.2f}")

    misses = [row for row in per_question if not (row["ranks"]["hybrid"] or 99) <= 5]
    if misses:
        print("\nNot in top 5 with hybrid (the production setup):")
        for row in misses:
            print(f"  {row['id']}  rank={row['ranks']['hybrid']}  {row['question']}")

    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"retrieval-{date.today().isoformat()}.json"
    out.write_text(json.dumps({"summary": summary, "questions": per_question}, indent=2), encoding="utf-8")
    print(f"\nSaved {out.relative_to(EVAL_DIR.parent)}")


if __name__ == "__main__":
    main()
