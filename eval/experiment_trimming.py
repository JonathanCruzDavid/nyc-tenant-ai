"""Retrieval experiment: how to trim long sections (2026-11-30). Free (cached rewrites).

    python -m eval.experiment_trimming

Scores the strict "complete" metric (every needed piece of statute text reached Claude),
which matched the Opus answer eval question-for-question on the previous run.
"""

import json

from eval.rewrites import cached_rewrites
from eval.run_retrieval import QUESTIONS, has_all_evidence
from tenant_ai.db import connect
from tenant_ai.retrieve import retrieve_sections

SETUPS = {  # name: retrieve_sections kwargs (all use rewriting and packing)
    "current: 4 ranked parts":            dict(),
    "6 ranked parts":                     dict(max_parts=6),
    "4 ranked + 2 local":                 dict(local_parts=2),
    "4 ranked + 3 local":                 dict(local_parts=3),
    "3 ranked + 3 local":                 dict(max_parts=3, local_parts=3),
    "trim >8K, 4 ranked + 2 local":       dict(long_chars=8_000, local_parts=2),
    "budget 24K, 4 ranked + 2 local":     dict(char_budget=24_000, local_parts=2),
    "trim >12K (keep 7-108 whole), 24K":  dict(long_chars=12_000, char_budget=24_000),
}


def main() -> None:
    qs = [q for q in map(json.loads, QUESTIONS.read_text(encoding="utf-8").splitlines()) if q["answerable"]]
    rewrites = cached_rewrites(qs)
    print(f"{'setup':<36}{'complete':>9}{'chars':>9}  misses")
    with connect() as conn:
        for name, kwargs in SETUPS.items():
            hits, chars, misses = 0, 0, []
            for q in qs:
                ps = retrieve_sections(conn, q["question"], rewrites=rewrites[q["id"]], **kwargs)
                ok = has_all_evidence([(p.id, p.text) for p in ps], q)
                hits += ok
                chars += sum(len(p.text) for p in ps)
                if not ok:
                    misses.append(q["id"])
            print(f"{name:<36}{hits / len(qs):>9.0%}{chars / len(qs):>9,.0f}  {misses}")


if __name__ == "__main__":
    main()
