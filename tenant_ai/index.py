"""Step 2: embed data/chunks.jsonl and load it into Postgres.

    python -m tenant_ai.index

Re-running replaces the table contents, so the index always matches the chunks file.
"""

import json
import time

from .config import CHUNKS_FILE
from .db import connect, create_schema
from .embeddings import embed_documents

COLUMNS = ["id", "law_id", "law_name", "location_id", "section_title",
           "active_date", "chunk_index", "url", "text"]


def main() -> None:
    if not CHUNKS_FILE.exists():
        raise SystemExit("No chunks yet. Run: python -m tenant_ai.ingest")
    chunks = [json.loads(line) for line in CHUNKS_FILE.read_text(encoding="utf-8").splitlines()]

    started = time.perf_counter()
    vectors = embed_documents([c["text"] for c in chunks])
    print(f"Embedded {len(chunks)} chunks in {time.perf_counter() - started:.1f}s")

    with connect() as conn:
        create_schema(conn)
        with conn.transaction():
            conn.execute("DELETE FROM chunks")
            with conn.cursor() as cur:
                cur.executemany(
                    f"INSERT INTO chunks ({', '.join(COLUMNS)}, embedding) "
                    f"VALUES ({', '.join(['%s'] * (len(COLUMNS) + 1))})",
                    [[c[col] for col in COLUMNS] + [vec] for c, vec in zip(chunks, vectors)],
                )
        count = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    print(f"Indexed {count} chunks.")


if __name__ == "__main__":
    main()
