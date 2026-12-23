"""Freeze the closed lists the typed state draws from -> src/swarm/vocab.json.

Companies: the 26 tickers and every other company the supply labels name. Jurisdictions: the normalised
jurisdictions of the Exhibit 21 labels. Supply kinds: the labels' kinds in snake case, without "customer", which
records that a link was found because the supplier named its customer, not what the supplier provides.

    uv run python scripts/build_vocab.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from swarm.config import GOLD

OUT = Path(__file__).resolve().parents[1] / "src" / "swarm" / "vocab.json"


def kind_id(kind: str) -> str | None:
    return None if kind == "customer" else kind.replace(" and ", "_").replace(" ", "_")


def main() -> None:
    tickers = sorted(r["ticker"] for r in csv.DictReader((GOLD / "companies.csv").open()))
    supply = list(csv.DictReader((GOLD / "supply.csv").open()))
    others = sorted({x for r in supply for x in (r["supplier"], r["customer"])} - set(tickers), key=str.lower)
    subs = csv.DictReader((GOLD / "subsidiaries.csv").open())
    vocab = {"tickers": tickers, "companies": tickers + others,
             "jurisdictions": sorted({r["jurisdiction"] for r in subs if r["jurisdiction"]}),
             "supply_kinds": sorted({k for r in supply if (k := kind_id(r["kind"]))})}
    OUT.write_text(json.dumps(vocab, indent=1) + "\n")
    print({k: len(v) for k, v in vocab.items()}, vocab["supply_kinds"])


if __name__ == "__main__":
    main()
