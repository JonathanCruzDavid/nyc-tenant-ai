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
        # A real subdivision follows a finished sentence or list item. "(b)" right after
        # "...paragraph" is a cross-reference ("paragraph (b) of this subdivision"), not a new one.
        starts_new = _SUBDIVISION.match(line) and out[-1].endswith((".", ":", ";")) if out else True
        if not starts_new:
            out[-1] += " " + line
        else:
            out.append(line)
    return "\n".join(out)


def citation_header(law_name: str, location_id: str, title: str, ancestors: list[dict] = ()) -> str:
    """E.g. "New York General Obligations Law > Article 7: Obligations Relating to
    Property Received As Security > Title 1: Money Deposited As Security ...
    § 7-109. Commencement of a proceeding ... by the attorney general ..."

    The article/title breadcrumb matters: some sections (like 7-109) never say
    "deposit" themselves and are only findable through what they sit under.
    """
    # State laws are named like "General Obligations"; the city code is passed in full.
    label = law_name if law_name.endswith("Code") else f"New York {law_name} Law"
    trail = [label] + [
        f"{a['docType'].title()} {a['docLevelId']}: {a['title'].strip()}" for a in ancestors
    ]
    return " > ".join(trail) + "\n" + f"§ {location_id}. {title}".rstrip(".") + "."


def full_section(law_id: str, law_name: str, section: dict, ancestors: list[dict] = (),
                 precleaned: bool = False) -> dict:
    """The whole section as one record. Search finds chunks; Claude gets the whole section
    the chunk came from, so a rule split across chunks (or just below the cutoff) isn't lost."""
    loc = section["locationId"]
    title = (section.get("title") or "").strip()
    return {
        "id": f"{law_id}:{loc}",
        "law_id": law_id,
        "location_id": loc,
        "section_title": title,
        "url": public_url(law_id, loc),
        "text": citation_header(law_name, loc, title, ancestors) + "\n\n"
                + ((section.get("text") or "").strip() if precleaned else clean_text(section.get("text") or "")),
    }


def chunk_section(law_id: str, law_name: str, section: dict, ancestors: list[dict] = (),
                  precleaned: bool = False) -> list[Chunk]:
    """precleaned=True for text already normalized by its own parser (the NYC code)."""
    body = (section.get("text") or "").strip() if precleaned else clean_text(section.get("text") or "")
    if not body:
        return []
    loc = section["locationId"]
    title = (section.get("title") or "").strip()
    header = citation_header(law_name, loc, title, ancestors)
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
