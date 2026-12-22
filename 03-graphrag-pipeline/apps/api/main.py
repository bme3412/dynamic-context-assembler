"""HTTP API for the GraphRAG front end.

Run from the project folder:
    uv run uvicorn apps.api.main:app --port 8003

Needs the pipeline's outputs (data/, results/, gold/, eval/) and, for questions typed in, Postgres with the
graph loaded and OPENAI_API_KEY.
"""

from __future__ import annotations

import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from graphrag.service import Service

service: Service | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global service
    service = Service()  # builds the in-memory graph from the cached extractions (a few seconds)
    # Build the RAG index (BM25 over every chunk, and the embedding model) in the background, so the eval
    # questions are served at once and the first live question doesn't wait ~40 s for it.
    threading.Thread(target=service.warm_up, daemon=True).start()
    yield


app = FastAPI(title="GraphRAG API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
                   allow_methods=["*"], allow_headers=["*"])


class Ask(BaseModel):
    text: str = Field(min_length=8, max_length=400)


def _get(fn, key):
    try:
        return fn(key)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Not found: {key}") from exc


@app.get("/api/meta")
def meta():
    return service.meta()


@app.get("/api/comparison")
def comparison():
    return service.comparison()


@app.get("/api/question/{qid}")
def question(qid: str):
    return _get(service.question, qid)


@app.get("/api/entity")
def entity(key: str):
    return _get(service.entity, key)


@app.get("/api/chunk/{cid}")
def chunk(cid: str):
    return _get(service.chunk, cid)


@app.post("/api/ask")
def ask(body: Ask):
    try:
        return service.ask(body.text)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"{type(exc).__name__}: {str(exc)[:200]}") from exc
