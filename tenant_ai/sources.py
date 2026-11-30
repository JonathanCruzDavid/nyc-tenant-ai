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


SOURCES = [
    Source(
        law_id="GOB",  # General Obligations Law
        sections=re.compile(r"^7-1\d\d$"),  # §§ 7-101 .. 7-109: rent security deposits
        why="Security deposits: amount cap, trust/interest rules, return deadline, itemization",
    ),
    Source(
        law_id="RPP",  # Real Property Law (the API writes section letters in uppercase: "235-B")
        sections=re.compile(
            r"^(210|211|212|214|215|216|217|218"           # Art. 6-A Good Cause Eviction (213 = outside NYC only)
            r"|223-B|226-B|226-C|227|227-A|227-C|227-E|230|232-A"
            r"|234|235|235-A|235-B|235-C|235-D|235-E|235-F|235-I|235-J|236|236-A|238-A)$",
            re.IGNORECASE,
        ),
        why="Good Cause Eviction; retaliation; subletting; rent-increase and non-renewal notice; "
            "lease termination (seniors, domestic violence); duty to mitigate; tenant groups; "
            "month-to-month notice; attorney fees; utilities; habitability; unconscionable leases; "
            "harassment; rent receipts; roommates; key fees; bed bugs; deceased tenant; fee limits",
    ),
    Source(
        law_id="RPA",  # Real Property Actions and Proceedings Law
        sections=re.compile(r"^(711|749|753|768|853)$"),
        why="Eviction grounds and rent demand; warrant; stay in NYC; unlawful eviction (lockouts); treble damages",
    ),
]

# NOT YET INDEXED: NYC local law (Housing Maintenance Code: heat, repairs; FARE Act: broker fees;
# NYC Rent Stabilization Law). It isn't in the state API, and codelibrary.amlegal.com refuses
# automated downloads (HTTP 403). Its bulk XML can be downloaded in a browser and ingested from file.


def public_url(law_id: str, location_id: str) -> str:
    """Human-readable page for a section, used as the citation link."""
    return f"https://www.nysenate.gov/legislation/laws/{law_id}/{location_id}"
