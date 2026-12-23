"""Paths and settings. .env here is loaded first, then the shared ../.env (for OPENAI_API_KEY)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
load_dotenv(ROOT.parent / ".env")

GOLD = ROOT / "gold"
DATA = ROOT / "data"                     # git-ignored: downloaded filings and built passages
RAW = DATA / "raw"
PASSAGES = DATA / "passages.jsonl"
RESULTS = ROOT / "results"
MODEL = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")


def user_agent() -> str:
    ua = os.environ.get("SEC_USER_AGENT", "").strip().strip('"')
    if "@" not in ua or "example.com" in ua:
        raise SystemExit("Set SEC_USER_AGENT in .env to your name and contact address (EDGAR requires one).")
    return ua
