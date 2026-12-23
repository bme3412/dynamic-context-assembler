"""HTML to text and passages, offline."""

import itertools

from swarm.text import PASSAGE_WORDS, html_to_text, norm, passages

HTML = b"""<html><body><ix:header>hidden facts</ix:header>
<p>Table of contents</p>
<p>Item 1. Business</p>
<p>We utilize foundries, such as Taiwan Semiconductor Manufacturing Company Limited, or TSMC, to produce wafers.</p>
<div style="display:none">invisible</div>
<p>Item 1A. Risk Factors</p>
<p>""" + b"Supply risk is real. " * 200 + b"""</p>
<table><tr><td>Subsidiary A</td><td>Taiwan</td></tr></table>
</body></html>"""


def test_html_to_text_drops_hidden_parts():
    t = html_to_text(HTML)
    assert "hidden facts" not in t and "invisible" not in t
    assert "Subsidiary A Taiwan" in t


def test_passages_cover_text_without_overlap_and_track_items():
    t = html_to_text(HTML)
    ps = passages(t, "NVDA", "10-K", "acc")
    spans = [(p["start"], p["end"]) for p in ps]
    assert all(a[1] <= b[0] for a, b in itertools.pairwise(spans))
    assert all(t[p["start"]:p["end"]] == p["text"] for p in ps)
    assert all(len(p["text"].split()) <= PASSAGE_WORDS + 40 for p in ps)
    tsmc = next(p for p in ps if "TSMC" in p["text"])
    assert tsmc["item"] == "1"
    assert ps[-1]["item"] == "1A"


def test_norm():
    assert norm("NVIDIA’s “foundry”—TSMC") == norm("nvidia's \"foundry\"-tsmc")
