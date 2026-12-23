"""Download one filing's 10-K document and Exhibit 21 from EDGAR, by accession number.

EDGAR allows at most 10 requests a second and requires a User-Agent naming a contact. Every response is cached
under data/raw, so a second run makes no requests.
"""

from __future__ import annotations

import time
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

from .config import RAW, user_agent

INDEX_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{nodash}/{acc}-index.htm"
DOC_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{nodash}/{name}"


class Edgar:
    def __init__(self, per_second: float = 8.0):
        self.client = httpx.Client(headers={"User-Agent": user_agent(), "Accept-Encoding": "gzip, deflate"},
                                   timeout=60, follow_redirects=True)
        self.gap, self.last = 1.0 / per_second, 0.0

    def get(self, url: str, cache: Path) -> bytes:
        if cache.exists():
            return cache.read_bytes()
        for attempt in range(5):
            time.sleep(max(0.0, self.last + self.gap - time.monotonic()))
            self.last = time.monotonic()
            r = self.client.get(url)
            if r.status_code == 200:
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_bytes(r.content)
                return r.content
            if r.status_code in (429, 503):
                time.sleep(2 ** attempt)
                continue
            r.raise_for_status()
        raise RuntimeError(f"EDGAR kept refusing {url}")

    def documents(self, cik: str, acc: str) -> list[dict]:
        """The filing index: one row per document, with its type (10-K, EX-21.1, ...) and file name."""
        nodash = acc.replace("-", "")
        html = self.get(INDEX_URL.format(cik=cik, nodash=nodash, acc=acc), RAW / acc / "index.htm")
        rows = []
        for tr in BeautifulSoup(html, "lxml").select("table.tableFile tr"):
            tds = tr.find_all("td")
            if len(tds) >= 4 and tds[2].find("a"):
                href = tds[2].find("a")["href"].split("/")[-1].split("?")[0]
                rows.append({"type": tds[3].get_text(strip=True), "name": href.removeprefix("ix?doc=")})
        return rows

    def fetch(self, cik: str, acc: str) -> dict[str, Path]:
        """The 10-K's main document and its Exhibit 21, if filed."""
        nodash, out = acc.replace("-", ""), {}
        for d in self.documents(cik, acc):
            role = "10-K" if d["type"] == "10-K" else "EX-21" if d["type"].startswith("EX-21") else None
            if role and role not in out and d["name"].lower().endswith((".htm", ".html", ".txt")):
                path = RAW / acc / d["name"]
                self.get(DOC_URL.format(cik=cik, nodash=nodash, name=d["name"]), path)
                out[role] = path
        return out
