"""Turn the downloaded CRAG pages into cleaned text, passages and token counts.

Reads   data/crag/picked.json and data/crag/pages/<interaction_id>.json
Writes  data/derived/docs.json

Run from the project folder:
    uv run --with tiktoken --with beautifulsoup4 --with lxml python scripts/extract_pages.py
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import tiktoken
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ENC = tiktoken.get_encoding("o200k_base")

# Tags whose contents are never article text.
DROP = ["script", "style", "noscript", "svg", "nav", "footer", "header", "aside",
        "form", "iframe", "button", "template", "select", "figure"]
# Inline tags are unwrapped so a paragraph stays on one line.
INLINE = ["a", "span", "b", "i", "em", "strong", "u", "small", "sup", "sub", "abbr",
          "cite", "code", "mark", "time", "font", "label", "q", "s", "var", "bdi", "wbr"]

PASSAGE_TARGET = 220   # tokens; a passage closes once it reaches this
PASSAGE_MAX = 320      # tokens; a single line longer than this is split by sentence
ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def count(text: str) -> int:
    return len(ENC.encode(text, disallowed_special=()))


def clean_html(html: str) -> list[str]:
    """Return the page's readable lines, in document order."""
    if not html.strip():
        return []
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(DROP):
        tag.decompose()
    for tag in soup(INLINE):
        tag.unwrap()
    for br in soup("br"):
        br.replace_with("\n")
    # Table cells on one row read better joined than one per line.
    for cell in soup(["td", "th"]):
        cell.insert_after(" | ")
        cell.unwrap()
    soup.smooth()
    lines = []
    for raw in soup.get_text("\n").split("\n"):
        line = re.sub(r"\s+", " ", raw).strip(" |")
        line = re.sub(r"(\s*\|\s*){2,}", " | ", line)
        if len(line) >= 2:
            lines.append(line)
    return lines


def split_long(line: str) -> list[str]:
    """Split one oversized line at sentence ends so each piece fits a passage."""
    pieces, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+|(?<=\|)\s", line):
        candidate = (current + " " + sentence).strip()
        if current and count(candidate) > PASSAGE_TARGET:
            pieces.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        pieces.append(current)
    # A piece with no sentence breaks can still be too long: cut it by tokens.
    out = []
    for piece in pieces:
        tokens = ENC.encode(piece, disallowed_special=())
        if len(tokens) <= PASSAGE_MAX:
            out.append(piece)
        else:
            for i in range(0, len(tokens), PASSAGE_TARGET):
                out.append(ENC.decode(tokens[i:i + PASSAGE_TARGET]).strip())
    return [p for p in out if p]


def passages(lines: list[str]) -> list[str]:
    units = []
    for line in lines:
        units.extend(split_long(line) if count(line) > PASSAGE_MAX else [line])
    out, current, size = [], [], 0
    for unit in units:
        n = count(unit)
        if current and size + n > PASSAGE_MAX:
            out.append("\n".join(current))
            current, size = [], 0
        current.append(unit)
        size += n
        if size >= PASSAGE_TARGET:
            out.append("\n".join(current))
            current, size = [], 0
    if current:
        out.append("\n".join(current))
    return out


def token_lengths(text: str) -> str:
    """Character length of each token, one symbol per token, for drawing boundaries."""
    tokens = ENC.encode(text, disallowed_special=())
    _, offsets = ENC.decode_with_offsets(tokens)
    offsets = list(offsets) + [len(text)]
    out = []
    for a, b in zip(offsets, offsets[1:]):
        length = max(b - a, 0)
        out.append(ALPHABET[length] if length < len(ALPHABET) else f"_{length}_")
    return "".join(out)


def main() -> None:
    picked = json.loads((DATA / "crag" / "picked.json").read_text())
    docs: dict[str, dict] = {}
    questions = []
    for row in picked:
        record = json.loads((DATA / "crag" / "pages" / f"{row['interaction_id']}.json").read_text())
        doc_ids = []
        for result in record["search_results"]:
            html = result.get("page_result") or ""
            lines = clean_html(html)
            text = "\n".join(lines)
            # Identical extracted text is stored once; an empty page keys on its URL.
            key = hashlib.sha1((text or result["page_url"]).encode()).hexdigest()[:10]
            if key not in docs:
                parts = passages(lines)
                docs[key] = {
                    "id": key,
                    "title": result.get("page_name", "").strip(),
                    "url": result.get("page_url", ""),
                    "snippet": BeautifulSoup(result.get("page_snippet") or "", "lxml").get_text(" ").strip(),
                    "modified": result.get("page_last_modified") or "",
                    "html_tokens": count(html) if html else 0,
                    "html_chars": len(html),
                    "tokens": count(text) if text else 0,
                    "passages": [{"text": p, "n": count(p), "tok": token_lengths(p)} for p in parts],
                }
            doc_ids.append(key)
        questions.append({**row, "docs": doc_ids})
        print(row["question_type"].ljust(14), row["query"][:70])
        for key in doc_ids:
            d = docs[key]
            print(f"    {key}  html {d['html_tokens']:>7,}  text {d['tokens']:>6,}  "
                  f"passages {len(d['passages']):>3}  {d['title'][:50]}")
    out = DATA / "derived"
    out.mkdir(exist_ok=True)
    (out / "docs.json").write_text(json.dumps({"questions": questions, "docs": docs}))
    print(f"\n{len(questions)} questions, {len(docs)} unique documents, "
          f"{sum(d['tokens'] for d in docs.values()):,} text tokens")


if __name__ == "__main__":
    main()
