"""Every company a plan can name, keyed by the answer key's id: the ticker for the 26 companies in the dataset,
otherwise the short name used in gold/supply.csv. The table is copied from project 03 (supply_entities.py);
dataset companies it doesn't list get their EDGAR name from gold/companies.csv, as 03's question builder does."""

from __future__ import annotations

import csv

from .config import GOLD
from .names import name_matches

# Display name and aliases (copied from 03, unchanged).
ENTITIES = {
    "NVDA": ("NVIDIA Corp", ["NVIDIA"]), "AMD": ("Advanced Micro Devices, Inc.", ["AMD"]),
    "QCOM": ("Qualcomm Inc", ["Qualcomm", "QUALCOMM INC/DE"]), "AVGO": ("Broadcom Inc.", ["Broadcom"]),
    "INTC": ("Intel Corp", ["Intel"]), "ADI": ("Analog Devices Inc", ["Analog Devices", "ADI"]),
    "LSCC": ("Lattice Semiconductor Corp", ["Lattice"]), "TER": ("Teradyne, Inc", ["Teradyne"]),
    "MCHP": ("Microchip Technology Inc", ["Microchip"]), "MRVL": ("Marvell Technology, Inc.", ["Marvell"]),
    "MU": ("Micron Technology Inc", ["Micron"]), "AMKR": ("Amkor Technology, Inc.", ["Amkor"]),
    "COHR": ("Coherent Corp.", ["Coherent"]), "KLAC": ("KLA Corp", ["KLA"]), "ENTG": ("Entegris Inc", ["Entegris"]),
    "LRCX": ("Lam Research Corp", ["Lam Research", "Lam"]), "NXPI": ("NXP Semiconductors N.V.", ["NXP"]),
    "SWKS": ("Skyworks Solutions, Inc.", ["Skyworks"]), "MTSI": ("MACOM Technology Solutions Holdings, Inc.", ["MACOM"]),
    "MPWR": ("Monolithic Power Systems Inc", ["Monolithic Power"]), "TXN": ("Texas Instruments Inc", ["Texas Instruments", "TI"]),
    "ON": ("ON Semiconductor Corp", ["onsemi", "ON Semiconductor"]),
    "TSMC": ("Taiwan Semiconductor Manufacturing Company Limited", ["TSMC", "TSM"]),
    "Samsung Electronics": ("Samsung Electronics Co., Ltd.", ["Samsung", "Samsung Semiconductor"]),
    "GlobalFoundries": ("GLOBALFOUNDRIES Inc.", ["GF", "GFS"]),
    "UMC": ("United Microelectronics Corporation", ["UMC"]),
    "USJC": ("United Semiconductor Japan Corporation", ["USJC"]),
    "Seiko Epson": ("Seiko Epson Corporation", ["Epson"]),
    "SMIC": ("Semiconductor Manufacturing International Corporation", ["SMIC"]),
    "SK hynix": ("SK hynix Inc.", ["SK Hynix", "Hynix"]),
    "Hon Hai": ("Hon Hai Precision Industry Co., Ltd.", ["Foxconn", "Foxconn Technology Group", "Hon Hai"]),
    "Wistron": ("Wistron Corporation", []), "Fabrinet": ("Fabrinet", []),
    "ASE": ("Advanced Semiconductor Engineering, Inc.", ["ASE"]),
    "SPIL": ("Siliconware Precision Industries Co., Ltd.", ["SPIL", "Siliconware"]),
    "KYEC": ("King Yuan Electronics Company", ["KYEC", "King Yuan"]),
    "STATS ChipPAC": ("STATS ChipPAC", ["STATS"]), "Sanmina": ("Sanmina Corporation", ["Sanmina"]),
    "ASML": ("ASML Holding N.V.", ["ASML"]), "Flex": ("Flex Ltd.", []), "Plexus": ("Plexus Corp.", []),
    "SAM Meerkat": ("SAM Meerkat", []), "Apple": ("Apple Inc.", ["Apple"]), "Xiaomi": ("Xiaomi Corporation", ["Xiaomi"]),
    "Aptiv": ("Aptiv PLC", ["Aptiv"]),
    "Aumovio": ("Aumovio", []), "Bosch": ("Robert Bosch GmbH", ["Bosch"]), "Denso": ("Denso Corporation", ["Denso"]),
    "Harman Auto": ("Harman Auto", ["Harman"]), "Hyundai": ("Hyundai", []), "LGE Automotive": ("LGE Automotive", []),
    "Visteon": ("Visteon Corporation", ["Visteon"]), "Arrow": ("Arrow Electronics, Inc.", ["Arrow"]),
    "Avnet": ("Avnet, Inc.", ["Avnet"]), "Nexty": ("Nexty", []), "WT Micro": ("WT Microelectronics", ["WT Micro"]),
    "World Peace": ("World Peace Industrial", ["World Peace", "WPG"]),
}


with (GOLD / "companies.csv").open() as _fh:
    _COMPANIES = list(csv.DictReader(_fh))
DATASET: frozenset[str] = frozenset(c["ticker"] for c in _COMPANIES)   # the 26 companies whose filings are in
for _c in _COMPANIES:
    ENTITIES.setdefault(_c["ticker"], (_c["name"], []))


def display(key: str) -> str:
    return ENTITIES[key][0]


def key_of(name: str, ticker: str | None) -> str | None:
    """A graph entity -> its answer-key id, or None ('Customer A' and the like). Same rule as 03's ceiling."""
    if ticker and ticker in ENTITIES:
        return ticker
    return next((k for k, (n, al) in ENTITIES.items() if any(name_matches(name, x) for x in [n, *al])), None)
