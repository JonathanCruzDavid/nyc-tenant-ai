"""Offline tests: no API keys, network or database needed."""

from tenant_ai.chunking import CHUNK_CHARS, chunk_section, clean_text
from tenant_ai.nysenate import iter_sections
from tenant_ai.retrieve import reciprocal_rank_fusion
from tenant_ai.sources import V1_SOURCES


def section(loc: str, text: str, title: str = "Limits on security deposits") -> dict:
    return {"docType": "SECTION", "locationId": loc, "title": title,
            "activeDate": "2019-06-14", "text": text, "documents": {"items": [], "size": 0}}


def test_clean_text_unwraps_lines_but_keeps_subdivisions():
    raw = "  § 7-108. Deposits made by\\nunits.  1. This section shall\napply to all units.\n1-a. No deposit\nshall exceed\n(a) one month's rent."
    assert clean_text(raw) == (
        "§ 7-108. Deposits made by units. 1. This section shall apply to all units.\n"
        "1-a. No deposit shall exceed\n"
        "(a) one month's rent."
    )


def test_short_section_is_one_chunk_with_citation_header():
    chunks = chunk_section("GOB", "General Obligations", section("7-108", "1. Short rule."))
    assert len(chunks) == 1
    assert chunks[0].text.startswith("New York General Obligations § 7-108. Limits on security deposits.")
    assert chunks[0].url == "https://www.nysenate.gov/legislation/laws/GOB/7-108"


def test_long_section_splits_and_every_chunk_keeps_header():
    body = "\n".join(f"({i}) The landlord shall return the deposit within fourteen days." for i in range(200))
    chunks = chunk_section("GOB", "General Obligations", section("7-108", body))
    assert len(chunks) > 1
    assert len({c.id for c in chunks}) == len(chunks)
    for c in chunks:
        assert c.text.startswith("New York General Obligations § 7-108.")
        assert len(c.text) < CHUNK_CHARS + 200  # body limit + header


def test_iter_sections_walks_nested_tree_in_order():
    tree = {"documents": {"docType": "CHAPTER", "locationId": "-", "documents": {"items": [
        {"docType": "ARTICLE", "locationId": "A7", "documents": {"items": [
            section("7-101", "a"), section("7-103", "b"),
        ]}},
        section("7-108", "c"),
    ]}}}
    assert [s["locationId"] for s in iter_sections(tree)] == ["7-101", "7-103", "7-108"]


def test_source_patterns():
    gob, rpp = V1_SOURCES
    assert gob.sections.match("7-108") and not gob.sections.match("7-201")
    assert rpp.sections.match("235-b") and not rpp.sections.match("235")


def test_rrf_rewards_agreement_between_lists():
    fused = dict(reciprocal_rank_fusion([["a", "b", "c"], ["b", "d"]]))
    assert max(fused, key=fused.get) == "b"  # 2nd + 1st beats a lone 1st
    assert set(fused) == {"a", "b", "c", "d"}
