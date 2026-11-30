"""Load the eval questions, skipping city-law-only questions when city law is off.

A question is city-only when every section that answers it is NYC Administrative Code.
Questions that state law can also answer (q24 mold, q27 lockouts, q33 gas shut-off) stay in.
"""

import json
from pathlib import Path

from tenant_ai.config import INCLUDE_CITY_LAW

QUESTIONS_FILE = Path(__file__).resolve().parent / "questions.jsonl"


def is_city_only(q: dict) -> bool:
    return bool(q["expected_sections"]) and all(s.startswith("NYC:") for s in q["expected_sections"])


def load_questions(include_city: bool = INCLUDE_CITY_LAW) -> list[dict]:
    rows = [json.loads(line) for line in QUESTIONS_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    return rows if include_city else [q for q in rows if not is_city_only(q)]
