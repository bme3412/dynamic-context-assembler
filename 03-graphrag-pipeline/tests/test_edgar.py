"""EDGAR client logic that needs no network: index parsing, Form 4 paths, user agent, caching, rate limit."""

import time
from datetime import date
from pathlib import Path

import pytest

from graphrag import edgar
from graphrag.edgar import EdgarClient, EdgarError, Filing, RateLimiter, _rows, parse_index

INDEX_HTML = """
<table class="tableFile" summary="Document Format Files">
  <tr><th scope="col">Seq</th><th scope="col">Description</th><th scope="col">Document</th>
      <th scope="col">Type</th><th scope="col">Size</th></tr>
  <tr class="blueRow"><td scope="row">1</td><td scope="row">10-K</td>
      <td scope="row"><a href="/ix?doc=/Archives/edgar/data/1045810/000104581026000021/nvda-20260125.htm">
      nvda-20260125.htm</a> &nbsp;&nbsp;<span class="small">iXBRL</span></td>
      <td scope="row">10-K</td><td scope="row">2345678</td></tr>
  <tr><td scope="row">3</td><td scope="row">EX-21.1</td>
      <td scope="row"><a href="/Archives/edgar/data/1045810/000104581026000021/subsidiaries.htm">subsidiaries.htm</a></td>
      <td scope="row">EX-21.1</td><td scope="row">4567</td></tr>
</table>
<table class="tableFile" summary="Data Files">
  <tr><td>7</td><td>XBRL SCHEMA</td><td><a href="/x/nvda.xsd">nvda.xsd</a></td><td>EX-101.SCH</td><td>1</td></tr>
</table>
"""


def test_parse_index_reads_document_names_and_types():
    docs = parse_index(INDEX_HTML)
    assert docs[0] == {"seq": "1", "description": "10-K", "document": "nvda-20260125.htm", "type": "10-K"}
    assert docs[1]["document"] == "subsidiaries.htm" and docs[1]["type"] == "EX-21.1"
    assert [d["type"] for d in docs if d["type"].startswith("EX-21")] == ["EX-21.1"]


def test_form4_raw_xml_drops_the_stylesheet_folder():
    f = Filing(1045810, "0001045810-26-000101", "4", date(2026, 12, 14), "xslF345X06/wk-form4_1.xml")
    assert f.raw_primary_document == "wk-form4_1.xml"
    assert f.doc_url("wk-form4_1.xml") == (
        "https://www.sec.gov/Archives/edgar/data/1045810/000104581026000101/wk-form4_1.xml")
    assert f.index_url.endswith("/000104581026000101/0001045810-26-000101-index.htm")


def test_rows_zip_the_column_arrays():
    block = {"accessionNumber": ["a-1", "a-2"], "form": ["10-K", "4"], "filingDate": ["2026-02-25", "2026-03-01"],
             "primaryDocument": ["k.htm", "f4.xml"]}
    rows = _rows(7, block)
    assert rows[1] == Filing(7, "a-2", "4", date(2026, 3, 1), "f4.xml", "")


@pytest.mark.parametrize("value", ["", "Some Name", '"Jane Doe you@example.com"'])
def test_user_agent_must_name_a_contact(monkeypatch, value):
    monkeypatch.setenv("SEC_USER_AGENT", value)
    with pytest.raises(EdgarError):
        edgar.user_agent()


def test_cached_documents_are_not_fetched_again(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("SEC_USER_AGENT", "Test Client test@example.org")
    client = EdgarClient(cache_dir=tmp_path)
    calls = []
    monkeypatch.setattr(client, "_fetch", lambda url: calls.append(url) or b"<html>filing</html>")
    url = "https://www.sec.gov/Archives/edgar/data/1/0001/doc.htm"
    assert client.get_bytes(url) == b"<html>filing</html>"
    assert client.get_bytes(url) == b"<html>filing</html>"
    assert calls == [url]
    assert (tmp_path / "www.sec.gov/Archives/edgar/data/1/0001/doc.htm").exists()


def test_rate_limiter_spaces_requests():
    limiter = RateLimiter(per_second=50)
    start = time.monotonic()
    for _ in range(6):
        limiter.wait()
    assert time.monotonic() - start >= 5 / 50 * 0.9
