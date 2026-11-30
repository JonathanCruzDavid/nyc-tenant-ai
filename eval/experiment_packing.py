"""Retrieval experiment: section packing and rewrite prompt variants (2026-11-30).

    python -m eval.experiment_packing

Compares answer coverage (did the exact answering text reach Claude?) and characters
sent, for the current setup vs packing by a character budget vs a rewrite prompt that
also names the governing law. Only uncached rewrites cost anything (Haiku, ~$0.0003 each).
"""

import json

from eval.rewrites import cached_rewrites
from eval.run_retrieval import QUESTIONS, has_evidence
from tenant_ai.db import connect
from tenant_ai.retrieve import retrieve_sections
from tenant_ai.rewrite import REWRITE_PROMPT

# v2 adds one generic sentence. No examples from the eval questions.
REWRITE_PROMPT_V2 = REWRITE_PROMPT + (
    " If a well-known New York State or New York City law, program or legal doctrine likely "
    "governs the question, name it in one of the queries."
)

SETUPS = {  # name: (rewrite prompt, retrieve_sections kwargs)
    "current: 3 sections":            (REWRITE_PROMPT, dict(max_sections=3)),
    "budget 20K, long>6K, max 6":     (REWRITE_PROMPT, dict(max_sections=6, char_budget=20_000, long_chars=6_000)),
    "budget 20K, long>8K, max 6":     (REWRITE_PROMPT, dict(max_sections=6, char_budget=20_000, long_chars=8_000)),
    "budget 24K, long>6K, max 6":     (REWRITE_PROMPT, dict(max_sections=6, char_budget=24_000, long_chars=6_000)),
    "v2 rewrites: 3 sections":        (REWRITE_PROMPT_V2, dict(max_sections=3)),
    "v2 + budget 20K, long>6K":       (REWRITE_PROMPT_V2, dict(max_sections=6, char_budget=20_000, long_chars=6_000)),
}


def main() -> None:
    qs = [q for q in map(json.loads, QUESTIONS.read_text(encoding="utf-8").splitlines()) if q["answerable"]]
    rewrites = {p: cached_rewrites(qs, p) for p in {p for p, _ in SETUPS.values()}}
    print(f"{'setup':<30}{'answer':>8}{'chars':>9}{'sections':>10}  misses")
    with connect() as conn:
        for name, (prompt, kwargs) in SETUPS.items():
            hits, chars, n_sections, misses = 0, 0, 0, []
            for q in qs:
                ps = retrieve_sections(conn, q["question"], rewrites=rewrites[prompt][q["id"]], **kwargs)
                ok = has_evidence([(p.id, p.text) for p in ps], q["evidence"])
                hits += ok
                chars += sum(len(p.text) for p in ps)
                n_sections += len(ps)
                if not ok:
                    misses.append(q["id"])
            print(f"{name:<30}{hits / len(qs):>8.0%}{chars / len(qs):>9,.0f}{n_sections / len(qs):>10.1f}  {misses}")


if __name__ == "__main__":
    main()
