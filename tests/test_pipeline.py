"""Offline tests: no API keys, network or database needed."""

from tenant_ai.chunking import CHUNK_CHARS, chunk_section, clean_text
from tenant_ai.nysenate import iter_sections
from tenant_ai.retrieve import reciprocal_rank_fusion
from tenant_ai.sources import SOURCES


def section(loc: str, text: str, title: str = "Limits on security deposits") -> dict:
    return {"docType": "SECTION", "locationId": loc, "title": title,
            "activeDate": "2019-06-14", "text": text, "documents": {"items": [], "size": 0}}


def test_clean_text_unwraps_lines_but_keeps_subdivisions():
    raw = "  § 7-108. Deposits made by\\nunits.  1. This section shall\napply to all units.\n1-a. No deposit\nshall exceed:\n(a) one month's rent."
    assert clean_text(raw) == (
        "§ 7-108. Deposits made by units. 1. This section shall apply to all units.\n"
        "1-a. No deposit shall exceed:\n"
        "(a) one month's rent."
    )


def test_clean_text_does_not_split_on_cross_references():
    raw = "(c) With respect to subparagraph (i) of paragraph\n(b) of this subdivision, the grantee shall notify."
    assert clean_text(raw) == "(c) With respect to subparagraph (i) of paragraph (b) of this subdivision, the grantee shall notify."


def test_short_section_is_one_chunk_with_citation_header():
    chunks = chunk_section("GOB", "General Obligations", section("7-108", "1. Short rule."))
    assert len(chunks) == 1
    assert chunks[0].text.startswith("New York General Obligations Law\n§ 7-108. Limits on security deposits.")
    assert chunks[0].url == "https://www.nysenate.gov/legislation/laws/GOB/7-108"


def test_long_section_splits_and_every_chunk_keeps_header():
    body = "\n".join(f"({i}) The landlord shall return the deposit within fourteen days." for i in range(200))
    chunks = chunk_section("GOB", "General Obligations", section("7-108", body))
    assert len(chunks) > 1
    assert len({c.id for c in chunks}) == len(chunks)
    for c in chunks:
        assert c.text.startswith("New York General Obligations Law\n§ 7-108.")
        assert len(c.text) < CHUNK_CHARS + 200  # body limit + header


def test_iter_sections_walks_nested_tree_in_order():
    tree = {"documents": {"docType": "CHAPTER", "locationId": "-", "documents": {"items": [
        {"docType": "ARTICLE", "locationId": "A7", "documents": {"items": [
            section("7-101", "a"), section("7-103", "b"),
        ]}},
        section("7-108", "c"),
    ]}}}
    found = [(s["locationId"], [a["locationId"] for a in anc]) for s, anc in iter_sections(tree)]
    assert found == [("7-101", ["A7"]), ("7-103", ["A7"]), ("7-108", [])]


def test_header_includes_article_and_title_breadcrumb():
    ancestors = [
        {"docType": "ARTICLE", "docLevelId": "7", "title": "Obligations Relating to Property Received As Security"},
        {"docType": "TITLE", "docLevelId": "1", "title": "Money Deposited As Security to Be Held In Trust"},
    ]
    chunk = chunk_section("GOB", "General Obligations", section("7-109", "The attorney general may sue.",
                          title="Commencement of a proceeding by the attorney general"), ancestors)[0]
    assert chunk.text.startswith(
        "New York General Obligations Law > Article 7: Obligations Relating to Property Received As Security"
        " > Title 1: Money Deposited As Security to Be Held In Trust\n"
        "§ 7-109. Commencement of a proceeding by the attorney general."
    )


def test_city_text_unwraps_page_width_lines_but_keeps_indented_subdivisions():
    from tenant_ai.nyc_code import clean_city_text
    raw = ("   a.   During the period from October first, heat shall be furnished in every portion used for living\n"
           "purposes:\n"
           "      (1)   between six a.m. and ten p.m., at least sixty-eight degrees; and\n"
           "(Am. L.L. 2017/086, 5/30/2017, eff. 10/1/2017)\n")
    assert clean_city_text(raw) == (
        "a. During the period from October first, heat shall be furnished in every portion used for living purposes:\n"
        "(1) between six a.m. and ten p.m., at least sixty-eight degrees; and\n"
        "(Am. L.L. 2017/086, 5/30/2017, eff. 10/1/2017)"
    )


def test_city_header_and_url():
    from tenant_ai.sources import NYC_SECTIONS, public_url
    chunk = chunk_section("NYC", "New York City Administrative Code",
                          section("27-2029", "a. Heat.", title="Minimum temperature to be maintained."),
                          [{"docType": "Title", "docLevelId": "27", "title": "Construction and Maintenance"}],
                          precleaned=True)[0]
    assert chunk.text.startswith("New York City Administrative Code > Title 27: Construction and Maintenance\n"
                                 "§ 27-2029. Minimum temperature to be maintained.")
    assert public_url("NYC", "27-2029").endswith("#27-2029")
    assert NYC_SECTIONS.match("27-2029") and NYC_SECTIONS.match("20-699.21") and not NYC_SECTIONS.match("27-2004")


def test_source_patterns():
    gob, rpp, rpa = SOURCES
    assert gob.sections.match("7-108") and not gob.sections.match("7-201")
    assert rpp.sections.match("235-b") and rpp.sections.match("216")
    assert not rpp.sections.match("233") and not rpp.sections.match("213")  # mobile homes; outside NYC
    assert rpa.sections.match("768") and not rpa.sections.match("7680")


def test_rrf_rewards_agreement_between_lists():
    fused = dict(reciprocal_rank_fusion([["a", "b", "c"], ["b", "d"]]))
    assert max(fused, key=fused.get) == "b"  # 2nd + 1st beats a lone 1st
    assert set(fused) == {"a", "b", "c", "d"}
