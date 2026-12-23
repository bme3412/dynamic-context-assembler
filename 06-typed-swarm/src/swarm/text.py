"""Filing HTML to plain text, and text to passages.

A passage is a run of whole paragraphs of about PASSAGE_WORDS words; a paragraph longer than that is split at
sentence ends. Passages never overlap, so a labelled sentence should sit in exactly one of them. Each passage keeps
its filing, its 10-K Item (the last "Item 1A." style heading above it) and its character offsets in the text.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

PASSAGE_WORDS = 220
ITEM = re.compile(r"^\s*item\s+(\d{1,2}[a-c]?)\s*[.:\-–—]?\s*(.{0,80})$", re.IGNORECASE)
SENT_END = re.compile(r"([.!?][\"”’)]?)\s+(?=[A-Z“\"(])")
BLOCKS = {"p", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "br"}


def html_to_text(raw: bytes) -> str:
    soup = BeautifulSoup(raw, "lxml")      # Exhibit 21 files are sometimes XHTML; lxml reads them as HTML
    for tag in soup(["script", "style", "ix:header"]):
        tag.decompose()
    for tag in soup.find_all(style=re.compile(r"display:\s*none", re.IGNORECASE)):
        tag.decompose()
    for tag in soup.find_all(BLOCKS):
        tag.insert_after("\n")
    for td in soup.find_all(["td", "th"]):
        td.insert_after(" ")
    text = soup.get_text()
    lines = [" ".join(ln.split()) for ln in text.replace("\xa0", " ").splitlines()]
    out, blank = [], False
    for ln in lines:
        if ln:
            out.append(ln)
            blank = False
        elif not blank:
            out.append("")
            blank = True
    return "\n".join(out).strip()


def norm(s: str) -> str:
    """For matching quotes: unify quote marks, dashes and spaces, ignore case."""
    s = unicodedata.normalize("NFKC", s)
    s = s.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "\xa0": " "}))
    return " ".join(s.split()).lower()


def _paragraphs(text: str):
    """(start, end) of each non-empty line, which html_to_text makes one paragraph or table row."""
    pos = 0
    for ln in text.split("\n"):
        if ln.strip():
            yield pos, pos + len(ln)
        pos += len(ln) + 1


def _pieces(text: str, start: int, end: int):
    """A paragraph, or its sentence-sized pieces if it is longer than a passage."""
    para = text[start:end]
    if len(para.split()) <= PASSAGE_WORDS:
        yield start, end
        return
    cut, words = start, 0
    last = start
    for m in SENT_END.finditer(para):
        seg_end = start + m.end(1)
        words += len(text[last:seg_end].split())
        last = start + m.end()
        if words >= PASSAGE_WORDS:
            yield cut, seg_end
            cut, words = last, 0
    yield cut, end


def passages(text: str, ticker: str, form: str, accession: str) -> list[dict]:
    out, item = [], None
    buf: list[tuple[int, int]] = []

    def flush():
        if buf:
            s, e = buf[0][0], buf[-1][1]
            pid = hashlib.sha1(f"{accession}:{form}:{s}:{e}".encode()).hexdigest()[:16]
            out.append({"id": pid, "ticker": ticker, "form": form, "accession": accession, "item": item,
                        "start": s, "end": e, "text": text[s:e]})
            buf.clear()

    for ps, pe in _paragraphs(text):
        m = ITEM.match(text[ps:pe]) if form == "10-K" else None
        if m and len(text[ps:pe]) < 120:
            flush()
            item = m.group(1).upper()
        for s, e in _pieces(text, ps, pe):
            if buf and sum(len(text[a:b].split()) for a, b in buf) + len(text[s:e].split()) > PASSAGE_WORDS:
                flush()
            buf.append((s, e))
    flush()
    return out
