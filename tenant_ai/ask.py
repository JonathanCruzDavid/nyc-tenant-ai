"""Ask a question from the command line.

    python -m tenant_ai.ask "Can my landlord keep my deposit for normal wear and tear?"
    python -m tenant_ai.ask "..." --show-passages   # also print what retrieval found
    python -m tenant_ai.ask "..." --retrieve-only   # skip Claude (free; for debugging search)
"""

import argparse
import textwrap
import time

from .db import connect
from .retrieve import retrieve, retrieve_sections
from .rewrite import rewrite_query


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("question")
    parser.add_argument("--chunks", action="store_true", help="send top 5 chunks instead of whole sections (old mode)")
    parser.add_argument("--show-passages", action="store_true")
    parser.add_argument("--retrieve-only", action="store_true")
    args = parser.parse_args()

    t0 = time.perf_counter()
    with connect() as conn:
        rewrites = [] if args.chunks else rewrite_query(args.question)
        passages = (retrieve(conn, args.question) if args.chunks
                    else retrieve_sections(conn, args.question, rewrites=rewrites))
    t_retrieve = time.perf_counter() - t0

    if args.show_passages or args.retrieve_only:
        if rewrites:
            print("\n── Searched for ──")
            for text in [args.question, *rewrites]:
                print(f"- {text}")
        print("\n── Retrieved passages ──")
        for i, p in enumerate(passages, 1):
            snippet = textwrap.shorten(p.text.split("\n\n", 1)[-1], 160)
            print(f"{i}. {p.law_id} § {p.location_id} ({len(p.text):,} chars)  {snippet}")
        if args.retrieve_only:
            print(f"\nretrieval {t_retrieve:.2f}s")
            return

    from .answer import answer  # imported here so --retrieve-only works without an Anthropic key

    t1 = time.perf_counter()
    result = answer(args.question, passages)
    t_answer = time.perf_counter() - t1

    print("\n── Answer ──\n")
    print(result.text)
    if result.citations:
        print("\n── Sources ──")
        for i, c in enumerate(result.citations, 1):
            print(f"[{i}] {c.title}\n    {c.url}\n    \"{textwrap.shorten(c.quote, 200)}\"")
    print("\nLegal information, not legal advice.")
    print(f"\nretrieval {t_retrieve:.2f}s · answer {t_answer:.2f}s · "
          f"{result.input_tokens} in / {result.output_tokens} out tokens · ${result.cost_usd:.4f}")


if __name__ == "__main__":
    main()
