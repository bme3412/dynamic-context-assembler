"""HTML to text, 10-K sections, and chunking with exact offsets."""

import itertools

from graphrag.parse import chunk_document, chunk_section, html_to_text, n_tokens, tenk_sections


def test_html_to_text_drops_hidden_xbrl_and_joins_cells():
    html = """<html><body>
      <div style="display:none"><ix:header>dei:EntityCentralIndexKey 0001045810</ix:header></div>
      <p>NVIDIA&nbsp;Corporation</p>
      <table><tr><td>Name</td><td>Age</td></tr><tr><td>Jen-Hsun Huang</td><td>63</td></tr></table>
      <p>12</p><script>var x = 1;</script>
    </body></html>"""
    assert html_to_text(html) == "NVIDIA Corporation\nName | Age\nJen-Hsun Huang | 63"


TOC_AND_BODY = "\n".join([
    "Table of contents", "Item 1. Business", "Item 1A. Risk Factors", "Item 7. MD&A", "Item 10. Directors",
    "Item 1. Business", "We make GPUs. " * 300,
    "Item 1A. Risk Factors", "Demand may fall. " * 300,
    "Item 4. Mine Safety Disclosures", "Not applicable.", "Information About Our Executive Officers",
    "Jane Doe, Chief Financial Officer.",
    "Item 7. MD&A", "Revenue grew. " * 100,
    "Item 8. Financial Statements", "Balance sheet. " * 100,
    "Item 10. Directors", "Incorporated by reference to our proxy statement.",
    "Exhibit 99: see Item 1 of the agreement",
])


def test_tenk_sections_skip_the_table_of_contents():
    secs = tenk_sections(TOC_AND_BODY)
    assert [s.name for s in secs] == ["Item 1. Business", "Item 1A. Risk Factors", "Item 4. Mine Safety Disclosures",
                                      "Item 7. MD&A", "Item 8. Financial Statements", "Item 10. Directors"]
    assert TOC_AND_BODY[secs[0].start:].startswith("Item 1. Business\nWe make GPUs.")
    # The stray 'Item 1' in the exhibits doesn't restart the sequence.
    assert secs[-1].end == len(TOC_AND_BODY)


def test_chunks_keep_executive_officers_and_drop_item_8():
    chunks = chunk_document(TOC_AND_BODY, accession="acc", document="d.htm", ticker="NVDA", form="10-K", kind="10-K")
    assert all(TOC_AND_BODY[c.start_char:c.end_char] == c.text for c in chunks)
    assert any("Jane Doe, Chief Financial Officer" in c.text for c in chunks)
    assert not any("Balance sheet" in c.text for c in chunks)
    assert {c.section.split(" › ")[0] for c in chunks} >= {"Item 1. Business", "Item 4. Mine Safety Disclosures"}


def test_chunk_section_respects_target_and_bounds():
    text = "\n".join(f"Sentence number {i} is here. " * 20 for i in range(30))
    spans = chunk_section(text, 0, len(text), target=200)
    assert spans[0][0] == 0 and spans[-1][1] == len(text)
    assert all(n_tokens(text[s:e]) <= 260 for s, e in spans)
    assert all(a[1] < b[0] for a, b in itertools.pairwise(spans))


def test_one_long_line_is_split_at_sentences():
    text = "This is a sentence about chips. " * 200
    spans = chunk_section(text, 0, len(text), target=100)
    assert len(spans) > 5
    assert all(text[s:e].strip().endswith(".") for s, e in spans[:-1])
