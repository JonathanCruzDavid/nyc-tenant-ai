"""Which laws and sections we index. v1 scope: security deposits.

Each source names a law (by its Open Legislation law ID) and a regex for the
section numbers ("locationId") we keep from it. Widening the scope later means
adding lines here, not changing code.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    law_id: str
    sections: re.Pattern[str]
    why: str


V1_SOURCES = [
    Source(
        law_id="GOB",  # General Obligations Law
        sections=re.compile(r"^7-1\d\d$"),  # §§ 7-101 .. 7-109: rent security deposits
        why="Security deposits: amount cap, trust/interest rules, return deadline, itemization",
    ),
    Source(
        law_id="RPP",  # Real Property Law
        sections=re.compile(r"^(235-b|238-a)$", re.IGNORECASE),  # API uses "235-B"
        why="235-b warranty of habitability; 238-a limits on application and late fees",
    ),
]


def public_url(law_id: str, location_id: str) -> str:
    """Human-readable page for a section, used as the citation link."""
    return f"https://www.nysenate.gov/legislation/laws/{law_id}/{location_id}"
