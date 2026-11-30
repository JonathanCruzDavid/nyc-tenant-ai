"""Minimal client for the NY Senate Open Legislation API (laws endpoints).

Docs: https://legislation.nysenate.gov/static/docs/html/laws.html
The API key goes in the `key` query parameter, so never log full request URLs.
"""

import time
from collections.abc import Iterator
from typing import Any

import requests

BASE_URL = "https://legislation.nysenate.gov/api/3"


class OpenLegError(RuntimeError):
    pass


class OpenLegClient:
    def __init__(self, api_key: str, max_retries: int = 5):
        self.api_key = api_key
        self.max_retries = max_retries
        self.session = requests.Session()

    def _get(self, path: str, **params: Any) -> dict:
        params["key"] = self.api_key
        for attempt in range(self.max_retries):
            resp = self.session.get(f"{BASE_URL}{path}", params=params, timeout=60)
            if resp.status_code == 429:  # rate limited: wait as long as the server asks
                time.sleep(float(resp.headers.get("Retry-After", 2 ** attempt)))
                continue
            if resp.status_code == 401:
                raise OpenLegError("Open Legislation rejected the API key (401).")
            body = resp.json()
            if not body.get("success", False):
                raise OpenLegError(f"{path}: {body.get('message', resp.status_code)}")
            return body["result"]
        raise OpenLegError(f"{path}: still rate limited after {self.max_retries} tries")

    def list_laws(self) -> list[dict]:
        return self._get("/laws", limit=1000)["items"]

    def law_tree(self, law_id: str) -> dict:
        """The whole law as a nested tree, with section text included (full=true)."""
        return self._get(f"/laws/{law_id}", full="true")


def iter_sections(tree: dict) -> Iterator[tuple[dict, list[dict]]]:
    """Walk the nested law tree and yield (section, ancestors) for every SECTION node,
    depth-first and in order. Ancestors are the ARTICLE/TITLE/PART nodes above it,
    outermost first (the law's root CHAPTER node is left out)."""

    def walk(node: dict, ancestors: list[dict]) -> Iterator[tuple[dict, list[dict]]]:
        if node.get("docType") == "SECTION":
            yield node, ancestors
            return
        below = ancestors if node.get("docType") == "CHAPTER" else ancestors + [node]
        for child in (node.get("documents") or {}).get("items", []):
            yield from walk(child, below)

    yield from walk(tree["documents"], [])
