"""Turn statute sections into retrievable chunks.

Design choices (see PLAN.md):
- A section is the natural unit of law, so we only split sections that are long.
- Every chunk starts with its citation header. A sub-paragraph like "(b) within
  fourteen days..." means nothing on its own; with the header it is findable
  and citable.
"""

import re
from dataclasses import asdict, dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from .sources import public_url

CHUNK_CHARS = 1500
CHUNK_OVERLAP = 200

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_CHARS,
    chunk_overlap=CHUNK_OVERLAP,
    # Prefer breaking between paragraphs, then lines, then clauses.
    separators=["\n\n", "\n", "; ", ". ", " "],
)


@dataclass
class Chunk:
    id: str
    law_id: str
    law_name: str
    location_id: str
    section_title: str
    active_date: str | None
    chunk_index: int
    url: str
    text: str  # header + body: what gets embedded, searched and shown to Claude

    def to_dict(self) -> dict:
        return asdict(self)


# A line that starts a new subdivision: "1.", "1-a.", "(a)", "(iv)", "(1)".
_SUBDIVISION = re.compile(r"^(\d+(-[a-z])?\.|\([a-z0-9]{1,4}\))\s", re.IGNORECASE)


def clean_text(raw: str) -> str:
    """Normalize statute text and undo its hard line-wrapping.

    The API wraps lines at ~70 characters, mid-sentence. We rejoin wrapped lines
    and keep a line break only where a new subdivision starts, so the splitter
    breaks text along the statute's own structure.
    """
    text = raw.replace("\\n", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    lines = [line.strip() for line in text.split("\n")]
    out: list[str] = []
    for line in lines:
        if not line:
            continue
        if out and not _SUBDIVISION.match(line):
            out[-1] += " " + line
        else:
            out.append(line)
    return "\n".join(out)


def citation_header(law_name: str, location_id: str, title: str) -> str:
    return f"New York {law_name} § {location_id}. {title}".rstrip(".") + "."


def chunk_section(law_id: str, law_name: str, section: dict) -> list[Chunk]:
    body = clean_text(section.get("text") or "")
    if not body:
        return []
    loc = section["locationId"]
    title = (section.get("title") or "").strip()
    header = citation_header(law_name, loc, title)
    pieces = _splitter.split_text(body)
    return [
        Chunk(
            id=f"{law_id}:{loc}:{i}",
            law_id=law_id,
            law_name=law_name,
            location_id=loc,
            section_title=title,
            active_date=section.get("activeDate"),
            chunk_index=i,
            url=public_url(law_id, loc),
            text=f"{header}\n\n{piece}",
        )
        for i, piece in enumerate(pieces)
    ]
