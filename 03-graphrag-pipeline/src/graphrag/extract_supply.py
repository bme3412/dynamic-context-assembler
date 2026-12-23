"""A second extraction pass for supply links only, with the kind of each link.

The general pass (extract.py, v4) reads every chunk for seven relations at once. It found 87% of the supply links
a hand-labelled key holds, but missed whole customer lists (Lam Research's four significant customers) and records
no kind, so "who are NVIDIA's foundries?" can't be asked of the graph. This pass reads only 10-K chunks that use
supply words (the selection uses no company names) and returns supplier -> customer links with a kind.

In the graph, a chunk this pass read takes its supply links from here; v4's supply links are kept only for chunks
it didn't read. Cached like v4, under data/extractions/supply-v2/.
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

PROMPT_VERSION = "supply-v2"   # v1 returned groups ("OEMs", "one direct customer") and own divisions
CACHE_DIR = PROJECT_ROOT / "data" / "extractions"
# Supply words, no company names: chosen so the selection doesn't depend on which links are already known.
SELECT = re.compile(
    r"foundr|supplier|subcontract|contract manufactur|outsourc|assembly and test|\bOSATs?\b|sole[- ]source|"
    r"single[- ]source|largest customers?|significant customers?|top customers|largest distributors?|"
    r"distribution partners|accounted for .{0,40}% of (our )?(total |net )?(revenue|sales)|supply agreement|"
    r"purchase .{0,30} from", re.IGNORECASE)


def selected(chunk: dict) -> bool:
    return chunk["form"] == "10-K" and bool(SELECT.search(chunk["text"]))


class Kind(str, Enum):
    foundry = "foundry"                              # makes wafers or chips for the customer
    memory = "memory"                                # sells memory chips (DRAM, HBM, NAND)
    assembly_test = "assembly_test"                  # packaging, assembly and test (OSAT)
    contract_manufacturer = "contract_manufacturer"  # builds boards, systems or products (EMS, ODM)
    equipment = "equipment"                          # manufacturing tools and machines
    materials = "materials"                          # chemicals, gases, substrates, wafers as material
    components = "components"                        # other parts and products bought from the supplier
    customer = "customer"                            # the filing names a customer of the filer
    distributor = "distributor"                      # the filing names a distributor that resells the filer's products


class SupplyLink(BaseModel):
    supplier: str = Field(description="full name of the company that supplies")
    customer: str = Field(description="full name of the company it supplies")
    kind: Kind
    evidence: str = Field(description="the exact words from the passage that state this link, copied verbatim")


class SupplyExtraction(BaseModel):
    links: list[SupplyLink]


SYSTEM = """You extract supply relationships from passages of 10-K filings. The passage comes from the 10-K of the \
company named in its header; "we", "our", "us" and "the Company" mean that company.

Return one link per (supplier, customer) pair the passage states, with the supplier first:
- The filer names a company it buys from or relies on: supplier = that company, customer = the filer. Pick the \
kind: foundry (makes the filer's wafers or chips), memory (sells it memory), assembly_test (packaging, \
assembly and test, OSATs), contract_manufacturer (builds its boards, systems or products), equipment \
(manufacturing tools), materials (chemicals, gases, substrates), components (anything else it buys).
- The filer names one of its customers (a significant or largest customer, one that accounted for a share of \
revenue, a customer list): supplier = the filer, customer = that company, kind = customer.
- The filer names one of its distributors: supplier = the filer, customer = the distributor, kind = distributor.
- Both sides must be named companies. A lettered placeholder the filing itself uses ("Customer A", \
"Distributor A") counts as a name and is kept as written.

Not a supply link:
- Groups and descriptions instead of a name: "OEMs", "partners", "distributors", "suppliers in Taiwan", "one \
direct customer", "a limited number of large customers", "hyperscalers".
- The filer's own segments, divisions or factories ("Intel Foundry" making Intel's products).
- A company the filer competes with, even when the passage calls it a "supplier of" something.
- A company named only as able to supply ("only TSMC and Samsung can make these nodes") or as a possible \
future source, unless the passage says the filer uses it.
- A past relationship ("historically", "formerly"), unless the passage says it continues.
- The filer described as "a supplier to the industry", with no named customer.
- Joint ventures, acquisitions, investments and licences, unless the passage says the other company supplies \
the filer or buys from it.

Rules:
- Only what the passage states. No outside knowledge.
- Use the fullest name the passage gives ("Taiwan Semiconductor Manufacturing Company Limited"). Replace \
"we"/"our" with the filer's name.
- `evidence` is one contiguous span copied word for word: a sentence, list item or table row.
- Most passages name no supplier or customer: return an empty list."""


def cache_path(chunk_id: str) -> Path:
    return CACHE_DIR / PROMPT_VERSION / f"{chunk_id}.json"


def extract_supply(chunk: dict, header: str, client, model: str | None = None, max_retries: int = 6) -> dict:
    """Extract one chunk's supply links, from cache if present. Returns the cached record."""
    path = cache_path(chunk["id"])
    if path.exists():
        return json.loads(path.read_text())
    model = model or SETTINGS.llm_model
    for attempt in range(max_retries):
        try:
            t0 = time.perf_counter()
            resp = client.chat.completions.parse(
                model=model, temperature=0, response_format=SupplyExtraction, max_completion_tokens=3000,
                messages=[{"role": "system", "content": SYSTEM},
                          {"role": "user", "content": f"{header}\n\n{chunk['text']}"}])
            break
        except (openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError,
                openai.InternalServerError):
            if attempt == max_retries - 1:
                raise
            time.sleep(min(2 ** attempt, 30))
    parsed: SupplyExtraction = resp.choices[0].message.parsed
    usage = resp.usage
    record = {
        "chunk_id": chunk["id"], "ticker": chunk["ticker"], "form": chunk["form"], "model": model,
        "prompt_version": PROMPT_VERSION, "links": [x.model_dump(mode="json") for x in parsed.links],
        "input_tokens": usage.prompt_tokens, "output_tokens": usage.completion_tokens,
        "ms": round((time.perf_counter() - t0) * 1000),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(record))
    tmp.replace(path)
    return record


GENERIC = re.compile(r"^(a|an|one|two|three|four|another|several|certain|other|our|the|some|many|multiple|"
                     r"various|large|key|major)\b", re.IGNORECASE)


def is_named(name: str) -> bool:
    """A company name, not a description. The prompt asks for names only, but the model still returns 'one direct
    customer' and 'a limited number of large customers' from revenue-concentration sentences, so the rule is in
    code: no leading quantity word, and at least one capital letter or digit ('onsemi' is the exception that
    would fail; it is never a supplier or customer here)."""
    n = name.strip()
    return bool(n) and not GENERIC.match(n) and n != n.lower()


def _first_word(name: str) -> str:
    words = re.findall(r"[a-z0-9]+", fold(name).lower())
    return words[0] if words else ""


def in_evidence(link: dict, filer: str) -> bool:
    """The company on the other side of the filer must be named in the evidence. The model sometimes writes a
    name the sentence doesn't contain ('AIB Data Centers Inc.' for 'AIB manufacturers', 'Customer A' for
    'hyperscale data centers'); the filer itself is 'we' and needn't appear. Checked on the first word of the
    name ('Taiwan', 'TSMC', 'Samsung'), as the general pass checks a director's surname."""
    ev = " " + " ".join(re.findall(r"[a-z0-9]+", fold(link["evidence"]).lower())) + " "
    own = _first_word(filer)
    others = [n for n in (link["supplier"], link["customer"]) if _first_word(n) != own]
    return all(f" {_first_word(n)} " in ev for n in others)


def as_relations(record: dict, filer: str) -> list[dict]:
    """The named links that pass `in_evidence`, in the general pass's relation format, so the graph builder
    treats them alike. `filer` is the filing company's name."""
    return [{"head": x["supplier"], "relation": "SUPPLIER_OF", "tail": x["customer"], "title": None,
             "jurisdiction": None, "evidence": x["evidence"], "kind": x["kind"]}
            for x in record["links"]
            if is_named(x["supplier"]) and is_named(x["customer"]) and in_evidence(x, filer)]
