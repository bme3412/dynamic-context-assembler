"""Gold tables from EDGAR's structured filings, used to grade extraction and to write questions.

- Form 3/4 XML: who is a director or officer of which company, with a unique ID (owner CIK) per person.
- Exhibit 21: subsidiaries and their jurisdictions.

Neither is ever shown to the extraction or answering pipeline.
"""

from __future__ import annotations

import html
import itertools
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from bs4 import BeautifulSoup

# --- Form 3/4 ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class RoleFiling:
    """One reporting owner's relationship to the issuer, as stated in one Form 3/4."""

    owner_cik: str
    owner_name_raw: str          # as filed: LAST FIRST MIDDLE
    issuer_cik: str
    issuer_ticker: str
    is_director: bool
    is_officer: bool
    officer_title: str
    period: str                  # periodOfReport: the transaction date
    accession: str
    form: str


def _flag(el: ET.Element | None, tag: str) -> bool:
    v = (el.findtext(tag) or "").strip().lower() if el is not None else ""
    return v in ("1", "true")


ORGANIZATION = re.compile(
    r"\b(INC|LLC|L\.?L\.?C|CORP|CORPORATION|L\.?P|TRUST|FUND|PARTNERS|HOLDINGS|LTD|LIMITED|CAPITAL|"
    r"MANAGEMENT|N\.?V|PLC)\.?$", re.IGNORECASE)


def parse_ownership_xml(xml: bytes | str, accession: str = "", form: str = "") -> list[RoleFiling]:
    """Every reporting owner on the filing who is a person and a director or an officer. Owners that
    are only 10% holders or 'other' (trusts, funds) are dropped: they are not board or management
    roles. So are organizations flagged as directors (Entegris once filed with itself as owner)."""
    root = ET.fromstring(xml)
    issuer = root.find("issuer")
    issuer_cik = (issuer.findtext("issuerCik") or "").strip().lstrip("0")
    ticker = (issuer.findtext("issuerTradingSymbol") or "").strip().upper()
    period = (root.findtext("periodOfReport") or "").strip()
    out = []
    for owner in root.findall("reportingOwner"):
        oid = owner.find("reportingOwnerId")
        rel = owner.find("reportingOwnerRelationship")
        is_dir, is_off = _flag(rel, "isDirector"), _flag(rel, "isOfficer")
        owner_cik = (oid.findtext("rptOwnerCik") or "").strip().lstrip("0")
        name = " ".join((oid.findtext("rptOwnerName") or "").split())
        if not (is_dir or is_off) or owner_cik == issuer_cik or ORGANIZATION.search(name):
            continue
        out.append(RoleFiling(
            owner_cik=owner_cik,
            owner_name_raw=name,
            issuer_cik=issuer_cik,
            issuer_ticker=ticker,
            is_director=is_dir,
            is_officer=is_off,
            officer_title=html.unescape((rel.findtext("officerTitle") or "").strip()) if is_off else "",
            period=period,
            accession=accession,
            form=form,
        ))
    return out


SUFFIXES = {"JR", "JR.", "SR", "SR.", "II", "III", "IV", "PHD", "PH.D.", "M.D.", "MD"}
PARTICLES = {"DE", "VAN", "VON", "DA", "DI", "DEL", "DER", "LA", "LE", "DOS", "DU"}


def display_name(raw: str) -> str:
    """'HUANG JEN HSUN' -> 'Jen Hsun Huang'; 'Su Lisa T' -> 'Lisa T Su'. Form 3/4 names are
    LAST FIRST MIDDLE. Multi-word surnames ('DE LA CRUZ MARIA') come out wrong: this is for display,
    grading matches on owner CIK and aliases, never on this string."""
    parts = raw.replace(",", " ").split()
    if len(parts) < 2:
        return raw.title()
    n = 1
    while n < len(parts) - 1 and parts[n - 1].upper() in PARTICLES:  # 'VAN ISSUM GREGOR', 'DE GEUS AART'
        n += 1
    surname, given = parts[:n], parts[n:]
    suffix = [p for p in given if p.upper().strip(",") in SUFFIXES]
    given = [p for p in given if p not in suffix]

    def case(w: str, particle: bool = False) -> str:
        if any(c.islower() for c in w):
            return w
        if w.upper() in {"II", "III", "IV"}:
            return w.upper()
        return w.lower() if particle else "-".join(x.capitalize() for x in w.split("-"))

    sur = [case(w, particle=i < len(surname) - 1) for i, w in enumerate(surname)]
    return " ".join([case(w) for w in given] + sur + [case(w) for w in suffix])


# Officer titles that answer "who is the CEO / CFO" questions.
TITLE_PATTERNS = {
    "CEO": re.compile(r"\bCEO\b|chief executive", re.IGNORECASE),
    "CFO": re.compile(r"\bCFO\b|chief financial", re.IGNORECASE),
}


def title_roles(title: str) -> set[str]:
    return {k for k, rx in TITLE_PATTERNS.items() if rx.search(title)}


# --- Exhibit 21 --------------------------------------------------------------------------------

HEADER = re.compile(
    r"^(name|subsidiar|jurisdiction|state or|country|where (incorporated|organized)|place of|"
    r"entity|legal name|organized under|percent|ownership)", re.IGNORECASE)
FOOTNOTE = re.compile(r"\s*\((?:\d{1,2}|[a-z]|\*+)\)\s*|\s*\*+\s*$")
PERCENT = re.compile(r"^\(?\d{1,3}(\.\d+)?\s*%\)?\*?$")
NUMBERING = re.compile(r"^\(?\d{1,3}[.)]?$")
# Footnote rows under the table ('(1) 100% owned by Xilinx, Inc.'), not subsidiaries.
NOTE_ROW = re.compile(r"^\d[\d.]*\s*%|\bowned by\b|^subsidiary of\b|in the process of|\bdissolved\b|^as of\b", re.IGNORECASE)
ENTITY_SUFFIX = re.compile(
    r"\b(inc|llc|ltd|limited|corp|corporation|company|co|gmbh|ag|b\.?v|n\.?v|s\.?a|sas|sarl|s\.à\.?r\.?l|srl|"
    r"s\.r\.l|pte|pty|plc|kk|k\.k|g\.k|lp|l\.p|kft|oy|ab|as|a/s|spa|s\.p\.a|sdn bhd|bhd|ulc|s\.l)\.?\)?$", re.IGNORECASE)

# Countries and US states seen in this corpus, for the plain-text fallback below.
PLACES = {
    "Australia", "Austria", "Belgium", "Bermuda", "Bosnia", "Brazil", "British Virgin Islands", "Canada",
    "Cayman Islands", "China", "Costa Rica", "Croatia", "Czech Republic", "Denmark", "Egypt", "Finland",
    "France", "Germany", "Hong Kong", "Hungary", "India", "Ireland", "Israel", "Italy", "Japan", "Korea",
    "Luxembourg", "Malaysia", "Mauritius", "Mexico", "Morocco", "Netherlands", "New Zealand", "Norway",
    "Philippines", "Poland", "Portugal", "Romania", "Russia", "Serbia", "Singapore", "Slovakia", "South Africa",
    "South Korea", "Spain", "Sweden", "Switzerland", "Taiwan", "Thailand", "Turkey", "United Kingdom",
    "United States", "USA", "Vietnam", "Delaware", "California", "Massachusetts", "Texas", "New York",
}


def _clean(text: str) -> str:
    text = html.unescape(text).replace("\xa0", " ")
    text = FOOTNOTE.sub(" ", text)
    return " ".join(text.split()).strip(" .;:,")


def _table_pairs(soup: BeautifulSoup) -> list[tuple[str, str]]:
    """Most filers: a table with the name in the first cell and the jurisdiction in the next one
    that is not an ownership percentage. Numbering cells ('1.') are dropped. A row with only a name
    that looks like a legal entity is kept with no jurisdiction (MPWR lists names only)."""
    pairs = []
    for tr in soup.find_all("tr"):
        cells = [_clean(td.get_text(" ")) for td in tr.find_all(["td", "th"])]
        cells = [c for c in cells if c and c not in ("(", ")") and not NUMBERING.match(c)]
        if not cells or HEADER.match(cells[0]) or NOTE_ROW.search(cells[0]) or not 3 <= len(cells[0]) <= 160:
            continue
        name = cells[0]
        jurisdiction = next((c for c in cells[1:] if not PERCENT.match(c)), "")
        if jurisdiction and HEADER.match(jurisdiction):
            continue
        if not jurisdiction and not ENTITY_SUFFIX.search(name):
            continue  # a section label such as 'Domestic Subsidiaries'
        pairs.append((name, jurisdiction))
    return pairs


def _spaced_text_pairs(soup: BeautifulSoup) -> list[tuple[str, str]]:
    """Fallback for exhibits filed as page images with hidden text (NXPI): columns are separated by
    runs of spaces, as 'Country   Name   Country   Name'. A token that is a known place starts a pair."""
    tokens = [_clean(t) for t in re.split(r"\s{2,}", soup.get_text().replace("\xa0", " "))]
    tokens = [t for t in tokens if t]
    pairs = []
    for place, name in itertools.pairwise(tokens):
        if place in PLACES and name not in PLACES and ENTITY_SUFFIX.search(name.split(" (")[0]):
            pairs.append((re.sub(r"\s*\(\d+(\.\d+)?%\)$", "", name), place))
    return pairs


LEGAL_SUFFIX = re.compile(r"[,.]?\s+(inc|incorporated|corp|corporation|co|company|ltd|limited|llc|plc|n\.?v|"
                          r"b\.?v)\.?$", re.IGNORECASE)


def company_key(name: str) -> str:
    """'ON SEMICONDUCTOR CORPORATION' and 'ON Semiconductor Corp' -> 'on semiconductor'."""
    k = html.unescape(name).lower().replace("&", " and ")
    k = re.sub(r"\s*/[a-z]{2}/?$", "", k)          # EDGAR state tags: 'QUALCOMM INC/DE'
    for _ in range(2):
        k = LEGAL_SUFFIX.sub("", k.strip())
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", k).split())


def _registrant_key(name: str) -> str:
    """Stricter than company_key: spellings of the same suffix match ('CORP' = 'Corporation'), different
    suffixes do not, so 'Broadcom Corporation' (a subsidiary) stays distinct from 'Broadcom Inc.'."""
    k = re.sub(r"\s*/[a-z]{2}/?$", "", name.lower())
    k = " ".join(re.sub(r"[^a-z0-9 ]", " ", k).split())
    return re.sub(r" (corp|incorporated)$", lambda m: {"corp": " corporation", "incorporated": " inc"}[m.group(1)], k)


def parse_exhibit21(document: str, registrant: str = "") -> list[tuple[str, str]]:
    """(subsidiary, jurisdiction) pairs from an Exhibit 21 HTML document; jurisdiction may be ''.
    A row naming the registrant itself (ON lists its own name as a heading) is dropped."""
    soup = BeautifulSoup(document, "lxml")
    pairs = _table_pairs(soup)
    if len(pairs) < 3:
        pairs = _spaced_text_pairs(soup) or pairs
    if registrant:
        pairs = [p for p in pairs if _registrant_key(p[0]) != _registrant_key(registrant)]
    return list(dict.fromkeys(pairs))


_US = r"U\.?\s?S\.?\s?A?\.?|United States(?: of America)?"
JURISDICTION_ALIASES = {
    "people's republic of china": "China", "peoples republic of china": "China", "people’s republic of china": "China",
    "p.r. china": "China", "prc": "China", "china (prc)": "China", "the netherlands": "Netherlands",
    "uk": "United Kingdom", "u.k": "United Kingdom", "england": "United Kingdom",
    "england and wales": "United Kingdom", "scotland": "United Kingdom",
    "republic of korea": "South Korea", "korea": "South Korea", "korea, republic of": "South Korea",
    "usa": "United States", "u.s": "United States", "u.s.a": "United States", "us": "United States",
}


def normalize_jurisdiction(j: str) -> str:
    """One spelling per place: 'Delaware, U.S.', '{Delaware}', 'Delaware (U.S.A.)' and 'USA (Delaware)'
    all become 'Delaware'; 'P.R. China' becomes 'China'. US states stay states."""
    j = j.strip().strip("{}").strip()
    j = re.sub(rf"^(?:{_US})\s*\((.+)\)$", r"\1", j, flags=re.IGNORECASE)         # USA (Delaware)
    j = re.sub(rf"\s*\((?:{_US})\)$", "", j, flags=re.IGNORECASE)                 # Delaware (U.S.A.)
    j = re.sub(rf",\s*(?:{_US})$", "", j, flags=re.IGNORECASE)                    # Delaware, U.S.
    j = re.sub(r",\s*(?:Canada)$", "", j) if j.lower().startswith(("nova scotia", "british columbia", "ontario")) else j
    j = " ".join(j.split()).strip(" .")
    return JURISDICTION_ALIASES.get(j.lower(), j)
