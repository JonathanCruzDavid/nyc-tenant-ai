"""NYC Administrative Code (local law): heat, repairs, rent stabilization, broker fees.

The state API doesn't carry city law, and codelibrary.amlegal.com refuses automated
downloads, so the source is a PDF export of the whole Administrative Code downloaded
by hand from amlegal (~3,600 pages). This module:

1. extracts the PDF's text once into data/raw/nyc-admin-code.txt (slow, cached), and
2. splits it into sections at "§ <number> <title>" headings, tracking the
   Title / Chapter / Subchapter headings above each section.

    python -m tenant_ai.nyc_code path/to/newyorkcity-ny.pdf   # extract (one time)
"""

import re
import sys
from dataclasses import dataclass
from pathlib import Path

from .config import RAW_DIR

TEXT_FILE = RAW_DIR / "nyc-admin-code.txt"

# "§ 27-2029 Minimum temperature to be maintained." Some headings carry a trailing period
# after the number ("§ 27-2017.3. Violation for visible mold.").
_SECTION = re.compile(r"^§\s*(\d+-\d+(?:\.\d+)?)\.?\s+(.*)$")
# A heading the PDF put at the end of another line (after an editor's note). The code
# writes cross-references as "section 27-2004", so a "§ <number> <Capital>" mid-line is a heading.
_MIDLINE_SECTION = re.compile(r"\s(?=§\s*\d+-\d+(?:\.\d+)?\.?\s+[A-Z])")
_LEVELS = {  # heading line -> its level in the hierarchy
    "Title": re.compile(r"^Title (\d+[A-Z]?): (.+)$"),
    "Chapter": re.compile(r"^Chapter (\d+[A-Z.\d]*): (.+)$"),
    "Subchapter": re.compile(r"^Subchapter (\d+[A-Z]?): (.+)$"),
}
_ORDER = ["Title", "Chapter", "Subchapter"]


@dataclass
class CitySection:
    number: str          # "27-2029"
    title: str           # "Heat; to be supplied."
    ancestors: list[str]  # ["Title 27: Construction and Maintenance", "Chapter 2: Housing Maintenance Code", ...]
    text: str


def extract_pdf_text(pdf_path: Path) -> None:
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with TEXT_FILE.open("w", encoding="utf-8") as out:
        for i, page in enumerate(reader.pages, 1):
            out.write((page.extract_text() or "") + "\n")
            if i % 250 == 0:
                print(f"  {i}/{len(reader.pages)} pages")
    print(f"Wrote {TEXT_FILE} ({TEXT_FILE.stat().st_size // 1_000_000} MB)")


def clean_city_text(text: str) -> str:
    """Undo the PDF's line wrapping.

    Subdivisions are indented ("   a.", "      (1)"), while a line that wrapped at the
    page edge starts at the left margin. So an unindented line continues the previous
    one, except history notes like "(Am. L.L. 2017/086 ...)", which stay separate.
    """
    out: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        starts_new = line[:1].isspace() or line.startswith(("(Am. L.L.", "(L.L.", "Editor's note")) or not out
        if starts_new:
            out.append(" ".join(line.split()))
        else:
            out[-1] += " " + " ".join(line.split())
    return "\n".join(out)


def iter_city_sections() -> list[CitySection]:
    if not TEXT_FILE.exists():
        raise SystemExit("No NYC code text yet. Run: python -m tenant_ai.nyc_code path/to/newyorkcity-ny.pdf")
    path: dict[str, str] = {}
    sections: list[CitySection] = []
    current: CitySection | None = None
    lines: list[str] = []
    for raw in TEXT_FILE.read_text(encoding="utf-8").splitlines():
        lines += _MIDLINE_SECTION.split(raw)
    for raw in lines:
        line = raw.rstrip()
        level = next((name for name, rx in _LEVELS.items() if rx.match(line.strip())), None)
        if level:
            path[level] = line.strip()
            for lower in _ORDER[_ORDER.index(level) + 1:]:
                path.pop(lower, None)
            current = None  # a heading ends the previous section
            continue
        m = _SECTION.match(line.strip())
        if m:
            current = CitySection(m.group(1), m.group(2).strip(), [path[k] for k in _ORDER if k in path], "")
            sections.append(current)
        elif current is not None:
            current.text += line + "\n"
    return sections


if __name__ == "__main__":
    extract_pdf_text(Path(sys.argv[1]))
