"""LLM extraction: one structured-output call per chunk, with a fixed schema and a quoted evidence span
for every relation. Responses are cached on disk by prompt version and chunk id, so a rerun is free and
a prompt change is explicit (bump PROMPT_VERSION).
"""

from __future__ import annotations

import json
import re
import time
from enum import Enum
from pathlib import Path

import openai
from pydantic import BaseModel, Field

from .config import PROJECT_ROOT, SETTINGS
from .text import fold

PROMPT_VERSION = "v4"
CACHE_DIR = PROJECT_ROOT / "data" / "extractions"


class Rel(str, Enum):
    DIRECTOR_OF = "DIRECTOR_OF"
    OFFICER_OF = "OFFICER_OF"
    SUBSIDIARY_OF = "SUBSIDIARY_OF"
    COMPETES_WITH = "COMPETES_WITH"
    CUSTOMER_OF = "CUSTOMER_OF"
    SUPPLIER_OF = "SUPPLIER_OF"
    AUDITED_BY = "AUDITED_BY"


class Relation(BaseModel):
    head: str = Field(description="full name of the person or company the relation starts from")
    relation: Rel
    tail: str = Field(description="full name of the company the relation points to")
    title: str | None = Field(description="OFFICER_OF only: the job title as written; otherwise null")
    jurisdiction: str | None = Field(description="SUBSIDIARY_OF only: where it is incorporated; otherwise null")
    evidence: str = Field(description="the exact words from the passage that state this relation, copied verbatim")


class Extraction(BaseModel):
    relations: list[Relation]


SYSTEM = """You extract facts from passages of SEC filings into a fixed schema. The passage comes from a \
filing by the company named in its header; "we", "our", "us" and "the Company" mean that company.

Relations, all about the present (as of the filing), never the past. Head and tail are fixed for each:
- DIRECTOR_OF: head = person, tail = company. The person currently serves on that company's board of \
directors. This includes the filer's own board and other public company boards a director's biography says \
they currently sit on. Not former boards ("previously served", "former director"), not nominees of other \
companies, not advisory boards. Lists of "directorships in the last five years" mix past and present: \
extract only the ones marked current, or listed under a heading for current boards.
- OFFICER_OF: head = person, tail = company, job title in `title`. The person is currently an executive \
officer of that company. Include officers of other companies named in a biography ("CEO of Acme Corp") only \
if the passage says it is current.
- SUBSIDIARY_OF: head = the subsidiary, tail = its parent company (usually the filer), with the \
subsidiary's jurisdiction of incorporation in `jurisdiction` when given. Lists of subsidiaries (Exhibit 21) \
are the main source.
- COMPETES_WITH: head = the filer, tail = a company the filer names as a competitor. A compensation peer \
group, benchmarking list or list of companies "we compete with for talent" is not a list of competitors.
- CUSTOMER_OF: head = the customer, tail = the company it buys from, when the passage names the customer.
- SUPPLIER_OF: head = the supplier (supplier, foundry, contract manufacturer or vendor), tail = the company \
it supplies.
- AUDITED_BY: head = the company audited, tail = its accounting firm.

Rules:
- Only facts the passage states. No outside knowledge, no guesses, no relations implied by your own knowledge.
- Use the fullest name the passage gives for each person and company ("Lisa T. Su", not "Dr. Su", if the \
passage names her in full anywhere; "Taiwan Semiconductor Manufacturing Company Limited"). Write "Mr. Smith" \
only if the passage never gives a fuller name. Replace "we"/"our"/"the Company" with the filer's name.
- `evidence` is one contiguous span copied word for word from the passage: a sentence, list item or table \
row. Do not join pieces of different sentences.
- Most passages (compensation tables, risk factors, financial discussion) contain no relations: return an \
empty list."""


def cache_path(chunk_id: str) -> Path:
    return CACHE_DIR / PROMPT_VERSION / f"{chunk_id}.json"


def extract(chunk: dict, header: str, client, model: str | None = None, max_retries: int = 6) -> dict:
    """Extract one chunk, from cache if present. Returns the cached record."""
    path = cache_path(chunk["id"])
    if path.exists():
        return json.loads(path.read_text())
    model = model or SETTINGS.llm_model
    for attempt in range(max_retries):
        try:
            t0 = time.perf_counter()
            resp = client.chat.completions.parse(
                model=model, temperature=0, response_format=Extraction, max_completion_tokens=4000,
                messages=[{"role": "system", "content": SYSTEM},
                          {"role": "user", "content": f"{header}\n\n{chunk['text']}"}])
            break
        except (openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError,
                openai.InternalServerError):
            if attempt == max_retries - 1:
                raise
            time.sleep(min(2 ** attempt, 30))
    parsed: Extraction = resp.choices[0].message.parsed
    usage = resp.usage
    cached_tokens = getattr(getattr(usage, "prompt_tokens_details", None), "cached_tokens", 0) or 0
    record = {
        "chunk_id": chunk["id"], "ticker": chunk["ticker"], "form": chunk["form"], "model": model,
        "prompt_version": PROMPT_VERSION,
        "relations": [r.model_dump(mode="json") for r in parsed.relations],
        "input_tokens": usage.prompt_tokens, "cached_input_tokens": cached_tokens,
        "output_tokens": usage.completion_tokens, "ms": round((time.perf_counter() - t0) * 1000),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(record))
    tmp.replace(path)
    return record


def evidence_found(rel: dict, text: str) -> bool:
    """Is the evidence really in the passage? A check against invented quotes. Compares letters and digits
    only, because bullets, dashes and quote marks are often rewritten; a quote that joins a list's lead-in to
    one item ('board of directors of: Gen Digital Inc.') passes if every piece, split at line breaks, colons and
ellipses, occurs."""
    def norm(s: str) -> str:
        return " ".join(re.sub(r"[^0-9a-z]+", " ", s.lower()).split())

    t = norm(text)
    if norm(rel["evidence"])[:200] in t:
        return True
    pieces = [norm(p) for p in re.split(r"\n|:\s|\.\.\.|…", rel["evidence"])]
    pieces = [p for p in pieces if len(p) >= 3]
    return len(pieces) > 1 and all(p[:200] in t for p in pieces)


def usable(rel: dict, form: str) -> bool:
    """Rules applied after extraction, the same for grading and loading.

    COMPETES_WITH only from 10-Ks. Proxies name companies in compensation peer groups, and the model reads
    those as competitors now and then even when told not to (seen in the KLA pilot on two of three runs);
    10-Ks are where companies name competitors."""
    return not (rel["relation"] == "COMPETES_WITH" and form != "10-K")


def grounded(rel: dict, text: str) -> bool:
    """A fact must be supported by the chunk's own text, not its header.

    The header carries an approximate section label taken from a line above the chunk. Sometimes that line
    is a true fact ('Lam Research Corporation (since August 2024)', the end of a director's board list),
    sometimes it misleads: in one ADI proxy chunk the label named the previous director, and the model gave
    Mercedes Johnson's other boards to Karen Golz, who is never named in the chunk. So: the evidence must be
    in the text, and for DIRECTOR_OF and OFFICER_OF so must the person's surname. Company names aren't
    checked, because filings abbreviate them ('PwC')."""
    if not evidence_found(rel, text):
        return False
    if rel["relation"] in ("DIRECTOR_OF", "OFFICER_OF"):
        surname = [w for w in re.findall(r"[a-z]+", fold(rel["head"]).lower())
                   if w not in {"jr", "sr", "ii", "iii", "iv", "phd", "md"}]
        return bool(surname) and surname[-1] in set(re.findall(r"[a-z]+", fold(text).lower()))
    return True
