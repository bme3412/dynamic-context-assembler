"""Settings from the environment; .env here and the shared ../.env are loaded first."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
load_dotenv(ROOT.parent / ".env")

DATABASE_URL = os.environ.get("ROUTER_DATABASE_URL", "postgresql://router_ro:router_ro@localhost:5435/applied_ai")
EVAL = ROOT / "eval"
GOLD = ROOT / "gold"
REFERENCE = ROOT / "reference"
RESULTS = ROOT / "results"
VOCAB_FILE = ROOT / "src" / "router" / "vocab.json"   # committed; data/ is git-ignored for caches
SETS = {"dev": "supply_questions.jsonl", "heldout": "supply_questions_heldout.jsonl"}
MODEL = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
# gpt-4.1-mini list prices, USD per million tokens (input, cached input, output), for the cost column.
PRICE = {"gpt-4.1-mini": (0.40, 0.10, 1.60)}
