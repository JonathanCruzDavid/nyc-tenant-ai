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

# NYC local law: the Administrative Code isn't in the state API, and codelibrary.amlegal.com
# refuses automated downloads, so it comes from a PDF export downloaded by hand
# (see tenant_ai/nyc_code.py). Sections kept, by number:
NYC_LAW_ID = "NYC"
NYC_LAW_NAME = "New York City Administrative Code"
NYC_SECTIONS = re.compile(
    r"^(27-200[5-8]|27-2009\.1|27-2013"            # HMC: owner/tenant duties, access, pets, painting
    r"|27-2017(\.1|\.2|\.3|\.5)?|27-2018\.[12]"      # HMC: mold and pests (indoor allergens, visible mold), bedbugs
    r"|27-202[4-9]|27-203[01]"                       # HMC: water, heat (required, minimum temperatures), cooling, hot water
    r"|27-2041|27-2043(\.1)?|27-2045"                # HMC: peepholes, locks, window guards, smoke and CO detectors
    r"|26-50[1-4]|26-51[0-7]|26-511\.1"              # Rent Stabilization Law
    r"|26-52[1-3]"                                   # NYC unlawful eviction (lockouts)
    r"|20-699\.2[0-4])$"                             # FARE Act: broker fees
)


def public_url(law_id: str, location_id: str) -> str:
    """Human-readable page for a section, used as the citation link (and as a unique source id)."""
    if law_id == NYC_LAW_ID:
        # The PDF export has no per-section links; point to the code with the section as a fragment.
        return f"https://codelibrary.amlegal.com/codes/newyorkcity/latest/NYCadmin/#{location_id}"
    return f"https://www.nysenate.gov/legislation/laws/{law_id}/{location_id}"
