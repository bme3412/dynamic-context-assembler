"""HTTP API for the Hybrid Reranking Search front end.

Run from the project folder:
    uv run uvicorn apps.api.main:app --port 8002
"""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

# On a host that runs this file without installing the project, make src/ importable.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from hybrid_search.components import Components
from hybrid_search.config import SETTINGS
from hybrid_search.data import load
from hybrid_search.service import SearchService

service: SearchService | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Load both models and the BM25 index once, and run one search so the first visitor
    # does not pay for model load and cold caches.
    global service
    service = SearchService(Components.open(), load(SETTINGS.dataset, SETTINGS.data_dir))
    service.warm_up()
    yield


app = FastAPI(title="Hybrid Search API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
                   allow_methods=["*"], allow_headers=["*"])


class Search(BaseModel):
    query: dict[str, str]  # {"id": "1"} for a labelled sample, {"text": "..."} for your own
    mode: Literal["bm25", "dense", "hybrid", "pg_fts"] = "hybrid"
    depth: int = 50  # 0 turns the reranker off


@app.get("/api/meta")
def meta():
    return service.meta()


@app.post("/api/search")
def search(body: Search):
    try:
        return service.search(body.query, body.mode, body.depth)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/benchmark")
def benchmark():
    result = service.benchmark()
    if result is None:
        raise HTTPException(status_code=404, detail="No benchmark yet. Run `uv run hybrid-search eval`.")
    return result
