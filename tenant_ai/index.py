"""Step 2: embed data/chunks.jsonl and load it into Postgres.

    python -m tenant_ai.index

Re-running replaces the table contents, so the index always matches the chunks file.
"""

import json
import time

from .config import CHUNKS_FILE, SECTIONS_FILE
from .db import connect, create_schema
from .embeddings import embed_documents

COLUMNS = ["id", "law_id", "law_name", "location_id", "section_title",
           "active_date", "chunk_index", "url", "text"]
SECTION_COLUMNS = ["id", "law_id", "location_id", "section_title", "url", "text"]


def main() -> None:
    if not CHUNKS_FILE.exists():
        raise SystemExit("No chunks yet. Run: python -m tenant_ai.ingest")
    chunks = [json.loads(line) for line in CHUNKS_FILE.read_text(encoding="utf-8").splitlines()]
    sections = [json.loads(line) for line in SECTIONS_FILE.read_text(encoding="utf-8").splitlines()]

    started = time.perf_counter()
    vectors = embed_documents([c["text"] for c in chunks])
    print(f"Embedded {len(chunks)} chunks in {time.perf_counter() - started:.1f}s")

    with connect() as conn:
        # Rebuild from scratch: a different embedding model can change the vector size.
        conn.execute("DROP TABLE IF EXISTS chunks")
        create_schema(conn)
        with conn.transaction():
            conn.execute("DELETE FROM chunks")
            with conn.cursor() as cur:
                cur.executemany(
                    f"INSERT INTO chunks ({', '.join(COLUMNS)}, embedding) "
                    f"VALUES ({', '.join(['%s'] * (len(COLUMNS) + 1))})",
                    [[c[col] for col in COLUMNS] + [vec] for c, vec in zip(chunks, vectors)],
                )
            conn.execute("DELETE FROM sections")
            with conn.cursor() as cur:
                cur.executemany(
                    f"INSERT INTO sections ({', '.join(SECTION_COLUMNS)}) "
                    f"VALUES ({', '.join(['%s'] * len(SECTION_COLUMNS))})",
                    [[s[col] for col in SECTION_COLUMNS] for s in sections],
                )
        count = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
        section_count = conn.execute("SELECT count(*) FROM sections").fetchone()[0]
    print(f"Indexed {count} chunks and {section_count} sections.")


if __name__ == "__main__":
    main()
