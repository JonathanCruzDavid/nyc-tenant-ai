"""Measure retrieval quality on eval/questions.jsonl. Free: no Claude calls.

    python -m eval.run_retrieval

The main metric is **answer@k: did the exact statute text that answers the question
reach Claude?** Each question lists evidence phrases (verified against the statute), and a
question counts only if a passage sent to Claude contains one of them.
An older, looser metric counted any chunk of the right section, even the wrong
paragraph, and overstated quality.

Setups compared:
    chunks: vector / keyword / hybrid / hybrid+rerank    top 5 chunks sent to Claude
    sections (k=1..4)                                    hybrid chunk ranking, expanded to
                                                         the top k whole sections (parent-document retrieval)

Also reported:
    section@1   the top passage is from a correct section
    chars       average characters sent to Claude (a proxy for cost)
"""

import json
from datetime import date
from pathlib import Path

from eval.rewrites import cached_rewrites
from tenant_ai.db import connect
from tenant_ai.retrieve import (
    CANDIDATES_PER_SEARCH,
    hybrid_ranking,
    keyword_search,
    retrieve,
    retrieve_sections,
    vector_search,
)

EVAL_DIR = Path(__file__).resolve().parent
QUESTIONS = EVAL_DIR / "questions.jsonl"
RESULTS_DIR = EVAL_DIR / "results"
TOP_CHUNKS = 5


def section_of(passage_id: str) -> str:
    return passage_id if passage_id.count(":") == 1 else passage_id.rsplit(":", 1)[0]


def has_evidence(passages: list[tuple[str, str]], evidence: list[list[str]]) -> bool:
    """passages: (id, text). True if any passage from section S contains a phrase labeled for S."""
    return any(section_of(pid) == sec and phrase in text
               for pid, text in passages for sec, phrase in evidence)


def has_all_evidence(passages: list[tuple[str, str]], q: dict) -> bool:
    """Strict: the main evidence AND every extra group (facts from other sections or other
    parts of a long section) reached Claude. Added after the lenient metric scored
    two-section questions as hits when only one section arrived."""
    return has_evidence(passages, q["evidence"]) and all(
        has_evidence(passages, group) for group in q.get("evidence_groups", []))


def main() -> None:
    questions = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    answerable = [q for q in questions if q["answerable"]]

    rewrites = cached_rewrites(answerable)  # LLM calls only for uncached questions

    per_question = []
    with connect() as conn:
        chunk_text = dict(conn.execute("SELECT id, text FROM chunks").fetchall())
        for q in answerable:
            vec = vector_search(conn, q["question"], CANDIDATES_PER_SEARCH)
            kw = keyword_search(conn, q["question"], CANDIDATES_PER_SEARCH)
            runs = {
                "vector": vec[:TOP_CHUNKS],
                "keyword": kw[:TOP_CHUNKS],
                "hybrid": hybrid_ranking(conn, q["question"])[:TOP_CHUNKS],
                "hybrid+rerank": [p.id for p in retrieve(conn, q["question"], top_k=TOP_CHUNKS, rerank=True)],
            }
            sent = {name: [(i, chunk_text[i]) for i in ids] for name, ids in runs.items()}
            for k in (1, 2, 3, 4):
                sent[f"sections k={k}"] = [(p.id, p.text) for p in retrieve_sections(  # earlier setup: whole sections
                    conn, q["question"], k, char_budget=None, long_chars=12_000)]
            sent["hybrid +rewrite"] = [(i, chunk_text[i]) for i in
                                       hybrid_ranking(conn, q["question"], rewrites[q["id"]])[:TOP_CHUNKS]]
            sent["sections k=3 +rw"] = [(p.id, p.text) for p in retrieve_sections(
                conn, q["question"], 3, rewrites[q["id"]], char_budget=None, long_chars=12_000)]
            sent["production"] = [(p.id, p.text) for p in  # packed by budget + rewriting
                                  retrieve_sections(conn, q["question"], rewrites=rewrites[q["id"]])]

            row = {"id": q["id"], "question": q["question"], "rewrites": rewrites[q["id"]], "setups": {}}
            for name, passages in sent.items():
                row["setups"][name] = {
                    "answer": has_evidence(passages, q["evidence"]),
                    "complete": has_all_evidence(passages, q),
                    "section@1": bool(passages) and section_of(passages[0][0]) in q["expected_sections"],
                    "chars": sum(len(t) for _, t in passages),
                    "sent": [pid for pid, _ in passages],
                }
            per_question.append(row)

    setups = list(per_question[0]["setups"])
    summary = {}
    for name in setups:
        cells = [row["setups"][name] for row in per_question]
        summary[name] = {
            "answer": sum(c["answer"] for c in cells) / len(cells),
            "complete": sum(c["complete"] for c in cells) / len(cells),
            "section@1": sum(c["section@1"] for c in cells) / len(cells),
            "chars": sum(c["chars"] for c in cells) / len(cells),
        }

    print(f"\nRetrieval on {len(answerable)} answerable questions "
          f"(answer = the exact answering text reached Claude)\n")
    print(f"{'setup':<17}{'answer':>8}{'complete':>10}{'section@1':>11}{'chars':>8}")
    for name, m in summary.items():
        print(f"{name:<17}{m['answer']:>8.0%}{m['complete']:>10.0%}{m['section@1']:>11.0%}{m['chars']:>8,.0f}")

    production = "production"
    misses = [row for row in per_question if not row["setups"][production]["complete"]]
    if misses:
        print(f"\nNot all needed text sent to Claude with {production}:")
        for row in misses:
            print(f"  {row['id']}  sent {row['setups'][production]['sent']}  {row['question']}")

    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"retrieval-{date.today().isoformat()}.json"
    out.write_text(json.dumps({"summary": summary, "questions": per_question}, indent=2), encoding="utf-8")
    print(f"\nSaved {out.relative_to(EVAL_DIR.parent)}")


if __name__ == "__main__":
    main()
