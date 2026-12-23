"""Freeze the closed vocabularies a plan's arguments are drawn from -> src/router/vocab.json.

Companies are every id in the entity table (the 26 dataset companies and every supplier or customer the answer
key names). Jurisdictions are the graph's own values, unnormalised, so a plan means exactly what 03's ceiling
computes ('China' and 'People Republic of China' are different values in the graph). Supply kinds are the
supplier kinds the extraction pass records; 'customer' marks how a link was found, not a kind of supplier.

    uv run python scripts/build_vocab.py
"""

from __future__ import annotations

import json

from router.config import VOCAB_FILE
from router.entities import DATASET, ENTITIES
from router.graph import load

NOT_A_KIND = {"", "customer"}


def main() -> None:
    g = load()
    kinds = sorted({k for v in g.customers.values() for _, k in v} - NOT_A_KIND)
    vocab = {"companies": sorted(ENTITIES, key=lambda k: (k not in DATASET, k.lower())),
             "jurisdictions": g.jurisdictions, "supply_kinds": kinds}
    VOCAB_FILE.write_text(json.dumps(vocab, indent=1) + "\n")
    print({k: len(v) for k, v in vocab.items()})


if __name__ == "__main__":
    main()
