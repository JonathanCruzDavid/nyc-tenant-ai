"""Step 1: download statute text and write chunks to data/chunks.jsonl.

    python -m tenant_ai.ingest              # use cached downloads when present
    python -m tenant_ai.ingest --refresh    # re-download from the API
    python -m tenant_ai.ingest --list-laws  # print every law ID (to find new sources)
"""

import argparse
import json

from .chunking import chunk_section, full_section
from .config import CHUNKS_FILE, RAW_DIR, SECTIONS_FILE, get_settings, require
from .nysenate import OpenLegClient, iter_sections
from .sources import V1_SOURCES


def load_tree(client: OpenLegClient | None, law_id: str, refresh: bool) -> dict:
    cache = RAW_DIR / f"{law_id}.json"
    if cache.exists() and not refresh:
        return json.loads(cache.read_text(encoding="utf-8"))
    if client is None:
        raise SystemExit(f"No cached copy of {law_id} and no NYSENATE_API_KEY set.")
    print(f"Downloading {law_id} ...")
    tree = client.law_tree(law_id)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(tree), encoding="utf-8")
    return tree


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--list-laws", action="store_true")
    args = parser.parse_args()

    key = get_settings().nysenate_api_key
    client = OpenLegClient(key) if key else None

    if args.list_laws:
        for law in OpenLegClient(require(key, "NYSENATE_API_KEY")).list_laws():
            print(f"{law['lawId']:6} {law['name']}")
        return

    chunks, sections = [], []
    for source in V1_SOURCES:
        tree = load_tree(client, source.law_id, args.refresh)
        law_name = tree["info"]["name"]
        kept = [(s, anc) for s, anc in iter_sections(tree) if source.sections.match(s["locationId"])]
        if not kept:
            raise SystemExit(f"{source.law_id}: no sections matched {source.sections.pattern}")
        for section, ancestors in kept:
            if section.get("repealed"):
                continue
            section_chunks = chunk_section(source.law_id, law_name, section, ancestors)
            chunks.extend(section_chunks)
            if section_chunks:
                sections.append(full_section(source.law_id, law_name, section, ancestors))
        print(f"{source.law_id} ({law_name}): {len(kept)} sections -> "
              f"{', '.join(s['locationId'] for s, _ in kept)}")

    CHUNKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with CHUNKS_FILE.open("w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk.to_dict()) + "\n")
    with SECTIONS_FILE.open("w", encoding="utf-8") as f:
        for section in sections:
            f.write(json.dumps(section) + "\n")
    print(f"Wrote {len(chunks)} chunks and {len(sections)} sections to {CHUNKS_FILE.parent.name}/")


if __name__ == "__main__":
    main()
