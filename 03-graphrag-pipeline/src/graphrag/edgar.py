"""A small EDGAR client: identifies itself, stays under SEC's rate limit, retries, and caches to disk.

SEC's fair-access rules: a User-Agent naming a person or company with a contact address, and at most
10 requests per second. The user agent comes from SEC_USER_AGENT and is never logged.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

import httpx

from .config import PROJECT_ROOT

RAW_DIR = PROJECT_ROOT / "data" / "raw"
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nodash}/{name}"
INDEX_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nodash}/{acc}-index.htm"

DAY = 24 * 3600


class EdgarError(RuntimeError):
    pass


def user_agent() -> str:
    ua = os.environ.get("SEC_USER_AGENT", "").strip().strip('"')
    if not ua or "@" not in ua or "you@example.com" in ua:
        raise EdgarError(
            "Set SEC_USER_AGENT in .env to a name and contact address, e.g. 'Jane Doe jane@example.com'. "
            "EDGAR blocks requests without one."
        )
    return ua


class RateLimiter:
    def __init__(self, per_second: float):
        self.interval = 1.0 / per_second
        self._next = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            if now < self._next:
                time.sleep(self._next - now)
            self._next = max(now, self._next) + self.interval


class EdgarClient:
    def __init__(self, cache_dir: Path = RAW_DIR, per_second: float = 8.0, max_retries: int = 5):
        self.cache_dir = cache_dir
        self.limiter = RateLimiter(per_second)
        self.max_retries = max_retries
        self.http = httpx.Client(
            headers={"User-Agent": user_agent(), "Accept-Encoding": "gzip, deflate"},
            timeout=60,
            follow_redirects=True,
        )
        self.requests_made = 0

    def cache_path(self, url: str) -> Path:
        u = urlparse(url)
        return self.cache_dir / u.netloc / u.path.lstrip("/")

    def get_bytes(self, url: str, max_age: float | None = None) -> bytes:
        """Fetch a URL, from cache when present. max_age=None means the cached copy never expires
        (archived filings never change); submissions and the tickers file pass a max age."""
        path = self.cache_path(url)
        if path.exists() and (max_age is None or time.time() - path.stat().st_mtime < max_age):
            return path.read_bytes()
        body = self._fetch(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".part")
        tmp.write_bytes(body)
        tmp.replace(path)
        return body

    def get_json(self, url: str, max_age: float | None = None) -> dict:
        return json.loads(self.get_bytes(url, max_age))

    def _fetch(self, url: str) -> bytes:
        for attempt in range(self.max_retries + 1):
            self.limiter.wait()
            self.requests_made += 1
            try:
                r = self.http.get(url)
            except httpx.TransportError:
                if attempt == self.max_retries:
                    raise
            else:
                if r.status_code == 200:
                    return r.content
                if r.status_code == 403:
                    raise EdgarError(f"403 from EDGAR for {url}: check SEC_USER_AGENT, or the rate limit")
                if r.status_code == 404:
                    raise EdgarError(f"404: {url}")
                if r.status_code not in (429, 500, 502, 503, 504) or attempt == self.max_retries:
                    raise EdgarError(f"HTTP {r.status_code} for {url}")
            time.sleep(min(2**attempt, 30))
        raise AssertionError("unreachable")

    # --- EDGAR endpoints -------------------------------------------------------------------------

    def tickers(self) -> dict[str, dict]:
        """Ticker (upper case) -> {cik, ticker, title}."""
        data = self.get_json(TICKERS_URL, max_age=7 * DAY)
        return {row["ticker"].upper(): {"cik": int(row["cik_str"]), "ticker": row["ticker"].upper(),
                                        "title": row["title"]} for row in data.values()}

    def filings(self, cik: int, since: date | None = None) -> list[Filing]:
        """Every filing in the submissions feed, newest first, following the older pages if `since`
        reaches back past the recent block."""
        sub = self.get_json(SUBMISSIONS_URL.format(cik=cik), max_age=DAY)
        out = _rows(cik, sub["filings"]["recent"])
        for page in sub["filings"].get("files", []):
            if since is None or date.fromisoformat(page["filingTo"]) >= since:
                more = self.get_json(f"https://data.sec.gov/submissions/{page['name']}", max_age=DAY)
                out.extend(_rows(cik, more))
        out.sort(key=lambda f: f.filed, reverse=True)
        return out

    def filing_documents(self, f: Filing) -> list[dict]:
        """The rows of the filing index page: seq, description, document name, type (EX-21.1, ...)."""
        html = self.get_bytes(f.index_url).decode("utf-8", errors="replace")
        return parse_index(html)

    def document(self, f: Filing, name: str) -> bytes:
        return self.get_bytes(f.doc_url(name))


@dataclass(frozen=True)
class Filing:
    cik: int
    accession: str
    form: str
    filed: date
    primary_document: str
    report_date: str = ""

    @property
    def acc_nodash(self) -> str:
        return self.accession.replace("-", "")

    def doc_url(self, name: str) -> str:
        return ARCHIVE_URL.format(cik=self.cik, acc_nodash=self.acc_nodash, name=name)

    @property
    def index_url(self) -> str:
        return INDEX_URL.format(cik=self.cik, acc_nodash=self.acc_nodash, acc=self.accession)

    @property
    def raw_primary_document(self) -> str:
        """Form 3/4/5 list a rendered copy as primary document ('xslF345X05/form4.xml'); the raw XML
        has the same name without the stylesheet folder."""
        return re.sub(r"^xsl[^/]+/", "", self.primary_document)


def _rows(cik: int, block: dict) -> list[Filing]:
    return [
        Filing(cik, acc, form, date.fromisoformat(filed), doc, rep or "")
        for acc, form, filed, doc, rep in zip(
            block["accessionNumber"], block["form"], block["filingDate"], block["primaryDocument"],
            block.get("reportDate", [""] * len(block["form"])), strict=True,
        )
    ]


class _IndexParser(HTMLParser):
    """Reads the 'Document Format Files' table of a filing index page."""

    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._in_table = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table" and "tableFile" in (a.get("class") or ""):
            self._in_table = True
        elif self._in_table and tag == "tr":
            self._row = []
        elif self._in_table and tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif self._in_table and tag == "a" and self._cell is not None and a.get("href"):
            self._cell.append(f"\x00{a['href']}\x00")

    def handle_endtag(self, tag):
        if tag == "table" and self._in_table:
            self._in_table = False
        elif tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append("".join(self._cell).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def parse_index(html: str) -> list[dict]:
    p = _IndexParser()
    p.feed(html)
    docs = []
    for row in p.rows:
        if len(row) < 4 or row[0].lower() == "seq":
            continue
        cell = row[2]
        href = re.search(r"\x00([^\x00]+)\x00", cell)
        name = re.sub(r"\x00[^\x00]+\x00", "", cell).split()[0] if cell.replace("\x00", "").strip() else ""
        if href:
            name = href.group(1).rsplit("/", 1)[-1]
        docs.append({"seq": row[0], "description": row[1], "document": name, "type": row[3]})
    return docs
