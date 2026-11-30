"""Ask a question from the command line.

    python -m tenant_ai.ask "Can my landlord keep my deposit for normal wear and tear?"
    python -m tenant_ai.ask "..." --show-passages   # also print what retrieval found
    python -m tenant_ai.ask "..." --retrieve-only   # skip Claude (free; for debugging search)
"""

import argparse
import textwrap
import time

from .db import connect
from .retrieve import retrieve


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("question")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--show-passages", action="store_true")
    parser.add_argument("--retrieve-only", action="store_true")
    args = parser.parse_args()

    t0 = time.perf_counter()
    with connect() as conn:
        passages = retrieve(conn, args.question, top_k=args.top_k)
    t_retrieve = time.perf_counter() - t0

    if args.show_passages or args.retrieve_only:
        print("\n── Retrieved passages ──")
        for i, p in enumerate(passages, 1):
            snippet = textwrap.shorten(p.text.split("\n\n", 1)[-1], 160)
            print(f"{i}. [{p.score:+.2f}] {p.law_id} § {p.location_id}  {snippet}")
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
