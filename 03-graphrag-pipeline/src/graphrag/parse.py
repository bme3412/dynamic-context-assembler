"""Filings as text: HTML -> clean lines -> sections -> chunks with character offsets.

The cleaned text of each document is saved, and every chunk records [start_char, end_char) into it, so a
citation can always be shown in context.
"""

from __future__ import annotations

import hashlib
import re
import warnings
from collections import Counter
from dataclasses import asdict, dataclass

import tiktoken
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

_ENC = tiktoken.get_encoding("o200k_base")


def n_tokens(text: str) -> int:
    return len(_ENC.encode(text, disallowed_special=()))


# --- HTML -> text ------------------------------------------------------------------------------

BLOCK_TAGS = ["p", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "table", "section", "ul", "ol"]


def html_to_text(html: str) -> str:
    """One line per block element; table cells joined with ' | '. Hidden inline-XBRL headers, scripts
    and styles are dropped. Page-number lines and '| |' runs from layout tables are removed."""
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "head"]):
        t.decompose()
    for t in soup.find_all(style=re.compile(r"display:\s*none", re.IGNORECASE)):
        t.decompose()
    for t in soup.find_all(["ix:header"]):
        t.decompose()
    for t in soup.find_all(["td", "th"]):
        t.append(" | ")
    for t in soup.find_all(BLOCK_TAGS):
        t.insert_before("\n")
    raw = soup.get_text().replace("\xa0", " ").replace("\u200b", "")
    lines = []
    for line in raw.split("\n"):
        line = re.sub(r"(\s*\|\s*)+", " | ", " ".join(line.split())).strip(" |")
        if not line or re.fullmatch(r"(page )?\d{1,3}|[ivx]{1,5}|table of contents", line, re.IGNORECASE):
            continue
        lines.append(line)
    return "\n".join(lines)


# --- sections ----------------------------------------------------------------------------------

ITEM = re.compile(r"(?im)^item\s*(\d{1,2}[a-c]?)\s*[.:]?\s*(?:\|\s*)?([^\n]{0,240})$")

# 10-K items kept for the corpus. Item 8 (financial statements) and 15 (exhibit list) are dropped: long,
# numeric and with few entity relations; 5 and 6 are market data. Item 4 stays: the list of executive
# officers often sits right after it.
KEEP_ITEMS = {"1", "1A", "1B", "1C", "2", "3", "4", "7", "7A", "9A", "9B", "10", "11", "12", "13", "14"}


@dataclass(frozen=True)
class Section:
    name: str
    start: int
    end: int


ITEM_ORDER = ["1", "1A", "1B", "1C", "2", "3", "4", "5", "6", "7", "7A", "8", "9", "9A", "9B", "9C",
              "10", "11", "12", "13", "14", "15", "16"]


def tenk_sections(text: str) -> list[Section] | None:
    """Split a 10-K on its Item headings.

    Each heading appears twice: in the table of contents, where headings sit a few lines apart, and in
    the body. The body starts at the first 'Item 1' with more than 2,000 characters before the next
    heading. From there each later item is the first match after the previous one, in item order, so a
    stray 'Item 1' in the exhibits can't jump the sequence. Returns None when fewer than six items are
    found in order."""
    matches = [(m, m.group(1).upper()) for m in ITEM.finditer(text)]
    matches = [(m, i) for m, i in matches if i in ITEM_ORDER]
    start = next((k for k, (m, i) in enumerate(matches) if i == "1" and
                  (matches[k + 1][0].start() if k + 1 < len(matches) else len(text)) - m.start() > 2000), None)
    if start is None:
        return None
    chosen, rank = [], -1
    for m, item in matches[start:]:
        r = ITEM_ORDER.index(item)
        if r > rank:
            chosen.append(m)
            rank = r
    if len(chosen) < 6:
        return None
    out = []
    for k, m in enumerate(chosen):
        end = chosen[k + 1].start() if k + 1 < len(chosen) else len(text)
        title = " ".join(m.group(2).replace("|", " ").split()).strip(" .:")
        out.append(Section(f"Item {m.group(1).upper()}. {title}".strip(), m.start(), end))
    return out


def _is_heading(line: str) -> bool:
    """A short line that reads like a title: no final period, mostly capitalized words, not a table row."""
    if not 4 <= len(line) <= 90 or "|" in line or ":" in line or line.endswith((".", ",", ";")) or line[0].islower():
        return False
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'’&-]*", line)]
    if not words or len(words) > 12:
        return False
    small = {"of", "and", "the", "for", "to", "in", "on", "a", "an", "our", "with", "by", "as", "or", "at", "from"}
    caps = sum(w[0].isupper() for w in words if w.lower() not in small)
    return caps >= max(1, 0.8 * sum(w.lower() not in small for w in words))


def repeated_lines(text: str, times: int = 3) -> set[str]:
    """Lines that recur through a document: running page headers ('2026 Proxy Statement') and table
    furniture ('Total'). They are never section headings."""
    return {line for line, n in Counter(text.split("\n")).items() if n >= times}


def heading_of(text: str, pos: int, lookback: int = 6000, skip: frozenset[str] | set[str] = frozenset()) -> str:
    """The nearest heading-like line at or before pos, ignoring lines in `skip`."""
    start = max(0, pos - lookback)
    window = text[start:pos + 1]
    for line in reversed(window.split("\n")):
        line = line.strip()
        if line not in skip and _is_heading(line):
            return line
    return ""


# --- chunks ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Chunk:
    id: str
    accession: str
    document: str
    ticker: str
    form: str
    section: str
    start_char: int
    end_char: int
    n_tokens: int
    text: str

    def as_dict(self) -> dict:
        return asdict(self)


def chunk_id(accession: str, document: str, start: int, end: int) -> str:
    return hashlib.sha1(f"{accession}/{document}:{start}-{end}".encode()).hexdigest()[:16]


def _pieces(text: str, start: int, end: int, target: int) -> list[tuple[int, int]]:
    """Line spans within [start, end); a line over the target is cut at sentence ends, then at words."""
    spans = []
    pos = start
    for line in text[start:end].split("\n"):
        s, e = pos, pos + len(line)
        pos = e + 1
        if not line.strip():
            continue
        if n_tokens(line) <= target:
            spans.append((s, e))
            continue
        cut = s
        for m in re.finditer(r"(?<=[.!?])\s+(?=[A-Z(])", line):
            if n_tokens(text[cut:s + m.start()]) > target * 0.8:
                spans.append((cut, s + m.start()))
                cut = s + m.end()
        while n_tokens(text[cut:e]) > target:  # no sentence breaks: cut on words
            toks = _ENC.encode(text[cut:e], disallowed_special=())
            piece = _ENC.decode(toks[:target])
            back = piece.rfind(" ")
            stop = cut + (back if back > 0 else len(piece))
            spans.append((cut, stop))
            cut = stop + 1
        spans.append((cut, e))
    return spans


def chunk_section(text: str, start: int, end: int, target: int = 400) -> list[tuple[int, int]]:
    """Group consecutive lines into chunks of about `target` tokens without crossing [start, end)."""
    out, cur_s, cur_e, cur_n = [], None, None, 0
    for s, e in _pieces(text, start, end, target):
        n = n_tokens(text[s:e])
        if cur_s is not None and cur_n + n > target:
            out.append((cur_s, cur_e))
            cur_s, cur_n = None, 0
        if cur_s is None:
            cur_s = s
        cur_e, cur_n = e, cur_n + n + 1
    if cur_s is not None:
        out.append((cur_s, cur_e))
    return out


def chunk_document(text: str, *, accession: str, document: str, ticker: str, form: str, kind: str,
                   target: int = 400) -> list[Chunk]:
    """Chunks for one document. 10-Ks are split by Item and only KEEP_ITEMS are kept; other documents
    (proxies, Exhibit 21, 10-Ks without Item headings) are chunked whole, each chunk labelled with the
    nearest heading above it."""
    skip = repeated_lines(text)
    if kind == "10-K" and (sections := tenk_sections(text)):
        spans = [(sec, s, e) for sec in sections if sec.name.split(".")[0].split()[-1] in KEEP_ITEMS
                 for s, e in chunk_section(text, sec.start, sec.end, target)]
        labelled = [(f"{sec.name} › {h}" if (h := heading_of(text, s, skip=skip)) and not h.lower().startswith("item")
                     else sec.name, s, e) for sec, s, e in spans]
    else:
        prefix = {"EX-21": "Exhibit 21", "DEF 14A": "Proxy", "10-K": "10-K"}.get(kind, kind)
        labelled = [(f"{prefix} › {h}" if (h := heading_of(text, s, skip=skip)) else prefix, s, e)
                    for s, e in chunk_section(text, 0, len(text), target)]
    return [Chunk(chunk_id(accession, document, s, e), accession, document, ticker, form, label, s, e,
                  n_tokens(text[s:e]), text[s:e]) for label, s, e in labelled]
