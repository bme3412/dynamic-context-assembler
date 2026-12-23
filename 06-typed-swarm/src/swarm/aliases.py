"""Names in prose -> company ids, for grading the text arm and for scoring drift in prose.

Each id's names: its id, the short name the prompts use, its EDGAR name for dataset companies, and the other
spellings filings use. Matching is on normalised whole words, longest name first, so 'Samsung Electronics' isn't
read as two companies and 'ON' needs to stand alone in capitals.
"""

from __future__ import annotations

import csv
import re

from .config import GOLD
from .prompts import NAMES
from .state import VOCAB
from .text import norm

EXTRA = {
    "TSMC": ["Taiwan Semiconductor Manufacturing", "Taiwan Semiconductor"],
    "Samsung Electronics": ["Samsung"], "SK hynix": ["Hynix"], "Hon Hai": ["Foxconn", "Hon Hai Precision"],
    "ASE": ["Advanced Semiconductor Engineering", "ASE Technology"], "SPIL": ["Siliconware"],
    "KYEC": ["King Yuan"], "STATS ChipPAC": ["STATS"], "GlobalFoundries": ["GLOBALFOUNDRIES", "GF"],
    "UMC": ["United Microelectronics"], "SMIC": ["Semiconductor Manufacturing International"],
    "USJC": ["United Semiconductor Japan"], "Seiko Epson": ["Epson"], "World Peace": ["WPG"],
    "WT Micro": ["WT Microelectronics"], "Arrow": ["Arrow Electronics"], "Avnet": [], "ASML": [],
    "MU": ["Micron Technology"], "AMKR": ["Amkor Technology"], "AVGO": ["Broadcom Inc"], "INTC": ["Intel Corporation"],
    "NVDA": ["NVIDIA Corporation"], "QCOM": ["QUALCOMM"], "ADI": ["Analog Devices"], "LSCC": ["Lattice Semiconductor"],
    "ON": ["ON Semiconductor"], "TXN": ["TI"], "NXPI": ["NXP Semiconductors"], "MTSI": ["MACOM Technology"],
}
SUFFIX = re.compile(r"\b(inc|incorporated|corp|corporation|co|company|ltd|limited|llc|plc|n\.?v|holdings?)\b\.?")


def _key(s: str) -> str:
    return " ".join(SUFFIX.sub(" ", norm(s)).split())


def _names() -> list[tuple[str, str]]:
    edgar = {r["ticker"]: r["name"] for r in csv.DictReader((GOLD / "companies.csv").open())}
    pairs = set()
    for cid in VOCAB["companies"]:
        for n in [cid, NAMES.get(cid, ""), edgar.get(cid, ""), *EXTRA.get(cid, [])]:
            if n and (k := _key(n)):
                pairs.add((k, cid))
    return sorted(pairs, key=lambda p: -len(p[0]))


NAME_TO_ID = _names()
CAPS_ONLY = {"on", "ti", "gf", "stats", "ase", "adi"}        # short names that are also ordinary words


def find_ids(text: str) -> list[str]:
    """Every company id named in the text, in order of first mention."""
    found, taken = [], [False] * len(text)
    low = norm(text)
    for key, cid in NAME_TO_ID:
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(key) + r"(?![a-z0-9])", low):
            if key in CAPS_ONLY and text[m.start():m.end()] != text[m.start():m.end()].upper():
                continue
            if any(taken[m.start():m.end()]):
                continue
            for i in range(m.start(), m.end()):
                taken[i] = True
            found.append((m.start(), cid))
    seen, out = set(), []
    for _, cid in sorted(found):
        if cid not in seen:
            seen.add(cid)
            out.append(cid)
    return out
