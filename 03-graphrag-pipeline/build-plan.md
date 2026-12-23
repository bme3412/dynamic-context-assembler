# Build Plan: GraphRAG Knowledge Pipeline

- **Brief:** a system that parses unstructured documents into Neo4j entities and relationships for multi-hop reasoning.
- **Deviation from the brief:** the graph lives in **Postgres** (the shared pgvector instance), not Neo4j. At this size (a few thousand nodes) an edge table is enough, and it saves running a JVM next to Postgres and the embedding model on an 8 GB laptop. The comparison becomes text-to-SQL vs. graph search. A Neo4j port is the first stretch goal (§8), where it becomes an experiment: does Cypher make the model better at writing multi-hop queries than SQL?
- **Corpus:** SEC filings (10-K, proxy statements, Exhibit 21) for about 25 US companies in one sector.
- **Question this project answers:** when does a knowledge graph beat plain hybrid retrieval on questions that need several hops, and what does building it cost?
- **Estimated build time:** about 2 weeks, 20–25 hours, for the basic version (phases 0–7). The front end and the stretch goals come after that.

## 1. Why SEC filings work for this

Facts about companies are scattered across separate documents. The CFO's name is in the 10-K, a director's other board seats are in the proxy statement, subsidiaries are in Exhibit 21 and the named customers and competitors are in the risk factors. Questions like "which directors of NVIDIA also sit on the board of a company that NVIDIA names as a competitor?" require joining facts from several filings. Top-k chunk retrieval handles that kind of question badly.

The usual problem with C is that filings come with no answer labels. EDGAR solves most of that itself, because the same facts are also filed in **structured** form:

| Fact | Unstructured source (what we extract from) | Structured source (what we grade against) |
|---|---|---|
| Person is a director / officer of company | Proxy statement director bios, 10-K Item 10 | **Form 3/4 XML:** `isDirector`, `isOfficer`, `officerTitle` |
| Who a person is (identity) | Names as written ("Lisa T. Su", "Dr. Su") | **Reporting-owner CIK** on Form 3/4, a unique ID per person |
| Subsidiary of company | Exhibit 21 (HTML table / text list) | Exhibit 21 parsed by hand-checked rules |
| Company identity | Names as written ("Advanced Micro Devices", "AMD") | **EDGAR company tickers file** (CIK, ticker, name) |
| Competitors, customers, suppliers, auditor | 10-K Items 1, 1A, 9 | Not available: a hand-labelled sample only |

The reporting-owner CIK is especially useful: it gives **gold entity resolution for people**, so we can measure how often the pipeline merges two different people or splits one person into two. Most GraphRAG write-ups never measure this.

## 2. Scope

### In the basic version

- One sector, about 25 companies, latest 10-K and latest DEF 14A for each, plus two years of Form 3/4 filings.
- A fixed schema (below), not open-ended extraction.
- A baseline (hybrid RAG) and two graph query modes (local graph search, text-to-SQL).
- An eval set of about 60 questions with entity-list answers that can be graded deterministically.
- A results table and README in the style of project 02.

### Deliberately left out of v1

- LangChain / LlamaIndex graph abstractions (the extraction and the SQL are written by hand, as in 01 and 08).
- Microsoft-style community summaries and "global" questions.
- Agentic multi-step querying, and the iterative-retrieval baseline.
- The front end.
- Financial numbers (XBRL already has them as structured data, so a graph adds nothing there).

These are listed as stretch goals in §8.

## 3. Stack

Matches the earlier projects so the effort goes into the graph.

| Layer | Choice |
|---|---|
| Language / packaging | Python 3.11+, `uv`, pytest, ruff |
| Graph store | Postgres 16 in the shared `docker-compose.yml` (already running for 02 and 08), own schema `graphrag` |
| Vectors | pgvector HNSW index on the `chunks` table, so everything is in one store |
| Graph traversal | Recursive CTEs for k-hop expansion; a small Python BFS where SQL gets awkward |
| Embeddings | `bge-small-en-v1.5` locally, as in 02 |
| LLM | OpenAI `gpt-4.1-mini` with structured outputs, as in 01 (model configurable by env var) |
| HTML → text | `selectolax` or BeautifulSoup, plus section splitting on "Item 1A." headings |
| Baseline retrieval | BM25 + dense with RRF, a small copy of 02's retriever (no imports between projects) |

**EDGAR access:** EDGAR requires a `User-Agent` header with a contact address and allows at most 10 requests per second. Set `SEC_USER_AGENT="Your Name you@example.com"` in `.env` yourself. The code reads it and refuses to run without it.

## 4. Graph schema (v1)

A property graph as two core tables plus provenance, in a `graphrag` schema:

```sql
entities  (id, type, name, cik, ticker)                -- type: company | person
edges     (id, src_id, rel, dst_id, props jsonb,       -- rel: DIRECTOR_OF, OFFICER_OF, SUBSIDIARY_OF,
           evidence, source_chunk_id)                  --      COMPETES_WITH, CUSTOMER_OF, SUPPLIER_OF, AUDITED_BY
filings   (accession, form, filed, company_id)
chunks    (id, accession, section, start_char, end_char, text, embedding vector(384))
mentions  (chunk_id, entity_id, mention_text)
aliases   (entity_id, alias)                           -- every surface form resolution merged
```

The full DDL is in [`sql/schema.sql`](sql/schema.sql).

Indexes on `edges (src_id, rel)` and `edges (dst_id, rel)` make one hop an index lookup in both directions, which is all a "graph database" does at this scale.

`props` holds edge attributes (officer `title`, subsidiary `jurisdiction`). `source_chunk_id` on every edge means every answer can cite the sentence it came from. A unique constraint on `(src_id, rel, dst_id, source_chunk_id)` makes loading idempotent.

Companies named in filings that are outside the 25 (for example a customer that files elsewhere) still become company entities, with a CIK when the tickers file resolves them and none otherwise.

A 3-hop question in this schema, for reference: "directors of NVIDIA who sit on the board of a company NVIDIA names as a competitor":

```sql
SELECT p.name, c.name
FROM edges d1
JOIN edges comp ON comp.src_id = d1.dst_id AND comp.rel = 'COMPETES_WITH'
JOIN edges d2   ON d2.dst_id = comp.dst_id AND d2.rel = 'DIRECTOR_OF' AND d2.src_id = d1.src_id
JOIN entities p ON p.id = d1.src_id
JOIN entities c ON c.id = comp.dst_id
WHERE d1.rel = 'DIRECTOR_OF' AND d1.dst_id = (SELECT id FROM entities WHERE ticker = 'NVDA');
```

## 5. Evaluation design

### Answers are entity lists

Every question's answer is a set of entities (people or companies), for example `{"Lisa Su", "Jean Hu"}`. Predictions are mapped to canonical IDs (CIK) and scored with **set precision / recall / F1**. That keeps grading deterministic, with no LLM judge in v1.

### About 60 questions, by hop count

| Type | Example | Gold from | Count |
|---|---|---|---|
| 1-hop | Who are the directors of Micron? | Form 3/4 | 15 |
| 2-hop | Which companies share a director with Intel? | Form 3/4 joined on owner CIK | 15 |
| 2-hop | Which subsidiaries of Broadcom are incorporated in Singapore? | Exhibit 21 | 10 |
| 3-hop | Which directors of NVIDIA sit on the board of a company NVIDIA names as a competitor? | Form 3/4 + hand-labelled competitor edges | 10 |
| Not a graph question | What does AMD say is its biggest supply-chain risk? | Hand-written | 10 |

Most of the 1- and 2-hop questions are **generated from the gold graph** with templates and then spot-checked. The 3-hop and non-graph questions are written by hand. The last row tests where the graph should *lose*.

### Extraction is graded on its own

The QA score combines extraction errors, resolution errors and query errors, so each stage also gets its own score:

1. **Edge precision/recall** for `DIRECTOR_OF`, `OFFICER_OF` and `SUBSIDIARY_OF` against the structured sources.
2. **Person resolution:** pairwise precision/recall of merged person entities against owner CIKs. That covers wrong merges and missed merges separately.
3. **Hand-labelled sample** of 50 competitor/customer/supplier edges, for the relations with no structured source.

## 6. The build, in phases

### Phase 0: Setup (1 hour)

- `03-graphrag-pipeline/` with `pyproject.toml`, `src/graphrag/`, `tests/`, `scripts/`.
- `sql/schema.sql` creating the `graphrag` schema and tables from §4 in the existing `applied_ai` database (no new service).
- `DATABASE_URL`, `SEC_USER_AGENT`, `OPENAI_API_KEY` in `.env`.
- **Done when:** `uv run pytest` passes a test that applies the schema and inserts and reads back one edge.

### Phase 1: Fetch the filings (2–3 hours)

- Pick the sector and the company list. Start with semiconductors (NVDA, AMD, INTC, AVGO, QCOM, MU, TXN, AMAT, LRCX, KLAC, ADI, MRVL, ON, MCHP, NXPI, …). Leave out foreign filers that file 20-F (TSMC, ASML).
- A small EDGAR client: rate limiter, retries, an on-disk cache under `data/raw/` so nothing is downloaded twice.
- For each company: latest 10-K with Exhibit 21, latest DEF 14A, Form 3/4 for the last 24 months.
- **Done when:** `scripts/fetch.py` fills `data/raw/` and a summary prints document counts and sizes per company.

### Phase 2: Gold data and the interlock check (3 hours)

- Parse Form 3/4 XML into `gold/roles.csv` (owner CIK, name, issuer CIK, director/officer, title).
- Parse Exhibit 21 into `gold/subsidiaries.csv`.
- **Check before going further:** count shared directors between companies in the set. If there are fewer than about 10 interlocks, the 2-hop director questions will be too thin. Then switch to a broader set (the 25 largest S&P 500 companies have many more board interlocks) before any extraction money is spent.
- Generate the templated questions, write the hand-written ones, save `eval/questions.jsonl`.
- **Done when:** about 60 questions with gold answer sets, and the interlock count is noted in the README.
- **Outcome (2026-12-22):** 14 interlocks linking 15 company pairs, so the semiconductor set stays. Gold is defined
  "as of the documents" (a role counts only if held when the proxy or 10-K was filed), because 16 directors were
  appointed after their company's proxy and the text never names them. 51 templated questions written. The
  hand-written non-graph and competitor questions move to the end of phase 3, when the text can be read.

### Phase 3: Parse and chunk (2 hours)

- HTML → clean text, split by section (10-K Items 1, 1A, 9A, 10; proxy "Election of Directors" / director bios; Exhibit 21).
- Chunk about 400 tokens within section boundaries, keeping filing, section and character offsets.
- **Done when:** chunks look right when read at random, and their offsets point back to the right text.
- **Outcome (2026-12-22):** 8,716 chunks, 2.85M tokens; every offset asserted against the saved text. 10-Ks split on
  Item headings except Intel's. Item 4 kept for the executive officer list. Section labels on proxies are
  approximate. Also done here: 33 hand-labelled competitor edges and 10 lookup questions, each with its quote,
  bringing the eval to 71 questions. Names need accent folding in phase 6 (Sundström / Sundstrom).

### Phase 4: Baseline first (2–3 hours)

- Embed chunks, write them to `chunks` with an HNSW index.
- Hybrid BM25 + dense → top 10 chunks → LLM answers with a JSON entity list.
- Run the eval. **This is the bar the graph has to beat**, broken down by hop count.
- **Done when:** `results/baseline.md` has F1 per question type.
- **Outcome (2026-12-22):** F1 0.97 / 0.78 / 0.16 at 1 / 2 / 3 hops, 0.67 overall (`results/baseline_k10.md`).
  Three-hop questions fail at retrieval: the answers are in the top 10 for 0–8% of competitor questions. Reviewing
  the first run's errors turned up 19 board-membership errors in the gold (Form 3/4 timing); every company was
  then screened the same way and the corrections recorded with proxy quotes in `gold/role_overrides.csv`.

### Phase 5: Extraction (4–5 hours)

- One structured-output call per chunk with the fixed schema: entities (name, type, mention text) and relations (type, head, tail, evidence span).
- Prompt rules that matter: extract only facts stated in the chunk, include a quoted evidence span, use `null` instead of guessing.
- Cache raw responses in `data/extractions/` keyed by chunk hash and prompt version, so re-runs are free and prompt changes are explicit.
- Log input/output tokens per chunk.
- Grade edges against `gold/` (§5).
- **Done when:** per-relation precision/recall table, plus total extraction tokens and cost.
- **Outcome (2026-12-22):** 8,716 chunks, $4.55 (plus $1.03 of pilots); directors P 0.92 / R 0.97, officers
  0.86 / 0.88, subsidiaries 0.95 / 0.83, competitors 1.00 / 0.97. Four prompt versions on a two-company pilot.
  Two rules applied in code: COMPETES_WITH only from 10-Ks, and a fact must be supported by the chunk's own
  text (the approximate section labels misled one extraction). The run paused once when the OpenAI account ran
  out of credits; the cache made resuming free.

### Phase 6: Entity resolution and load (3–4 hours)

- **Companies:** exact and fuzzy match against the EDGAR tickers file (name, ticker, common suffixes like "Inc." and "Corporation"). Unresolved names become CIK-less nodes.
- **People:** normalize names (titles, middle initials, "Dr."), block on last name, merge when first names are compatible and the person is linked to the same company. Measure against owner CIKs.
- Write with `INSERT … ON CONFLICT` against the unique constraints, so the load can be run again safely. Record every merged surface form in `aliases`.
- **Ablation:** run the QA eval with no resolution (exact string match only) and with resolution. That shows how much multi-hop accuracy depends on resolution.
- **Outcome (2026-12-22):** 1,599 companies, 400 people, 3,348 edges; after the supplier-name fix the same day, 1,578 companies and 3,347 edges. Person resolution pair P 1.000 / R 0.998
  against Form 4 owner CIKs (exact strings: 1.000 / 0.611). All 14 gold interlocks recovered from the text, plus 4
  wrong ones (three bio-boundary misattributions, one former seat). The QA ablation with and without resolution
  moves to phase 7, where the query modes exist.
- **Done when:** the graph is loaded, the resolution precision/recall is measured, and a few hand-written SQL queries (one interlock, one subsidiary lookup, the 3-hop example in §4) return what you'd expect. A `scripts/show.py PERSON_OR_TICKER` that prints an entity's aliases and edges does the job the Neo4j browser would.

### Phase 7: Graph query modes and the comparison (4 hours)

- **Local graph search:** the LLM extracts the question's entities → link them to nodes → expand 1–3 hops along schema relations → collect the facts and their source chunks → answer, with each fact cited.
- **Text-to-SQL:** the `entities`/`edges` schema, the list of relation names and a few examples in the prompt → generate one `SELECT` → run it as a read-only role with a statement timeout → on error, retry once with the error message. Record the generated query for every question.
- Run all three modes (baseline, local, SQL) on the full eval.
- **Done when:** `results/comparison.md` and the project README have the main table:

| Mode | 1-hop F1 | 2-hop F1 | 3-hop F1 | Non-graph F1 | Tokens / query | p50 ms |
|---|---:|---:|---:|---:|---:|---:|
| Hybrid RAG (baseline) | | | | | | |
| Local graph search | | | | | | |
| Text-to-SQL | | | | | | |

plus the one-time build cost (extraction tokens, minutes), so the README can say at roughly what query volume the graph pays for itself.
- **Outcome (2026-12-22):** three runs per mode. Text-to-SQL 0.72 (range 0.70–0.74), hybrid RAG 0.67 (0.66–0.68),
  graph search 0.55 (0.53–0.57). At 3 hops: 0.76 / 0.15 / 0.43. Added an exact-traversal ceiling with no model
  (0.95 at 2 hops, 0.90 at 3), which shows the graph holds the answers and the query mode decides the score.
  Text-to-SQL's failures are silent: subsidiary direction (fixed with one example) and AND/OR precedence
  (left as found). Resolution ablation: ceiling 0.80 with it, 0.76 without. Routing 1-hop to RAG and the rest
  to SQL would score 0.89 with an oracle on hop count.

## 7. Findings to look for

Hypotheses, not results. The README should report what happens, including if a hypothesis fails, as 02 did with the reranker.

1. Graph modes beat the baseline on 2- and 3-hop questions and roughly tie on 1-hop.
2. The baseline wins on the non-graph questions. A router would be the obvious next step.
3. Text-to-SQL scores highest when its query runs, but fails outright more often than local search, mostly on 3-hop questions where the self-joins pile up.
4. Person resolution matters more than extraction quality for multi-hop accuracy.
5. Director and subsidiary edges extract cleanly. Competitor and customer edges are noisier, because filings hedge ("we compete with companies such as…").

## 8. After the basic version

In rough order of value:

1. **Neo4j port and text-to-Cypher:** load the same entities and edges into Neo4j and run the same questions as text-to-Cypher. Same graph, same model, different query language: does Cypher's path syntax cut the failure rate on 3-hop questions? This is the original brief, and the comparison makes it a finding rather than a checkbox.
2. **Front end** in the style of 01 and 02: ask a question, see the three answers side by side, and the graph path for each, highlighted, with each edge linked to its source sentence.
3. **Iterative-retrieval baseline** (the LLM searches, reads, searches again). This is the stronger, fairer baseline: does it match the graph without building one?
4. **Agent mode** with `neighbors()`, `sql()` and `search_chunks()` as tools.
5. **Time:** officer and director edges with start/end dates from Form 3/4 history ("who was CFO before the current one?").
6. **Scale:** a second sector, to see whether the results hold.

## 9. Folder layout

```
03-graphrag-pipeline/
  README.md
  build-plan.md
  pyproject.toml
  src/graphrag/
    edgar.py        # rate-limited, cached EDGAR client
    parse.py        # HTML → sections → chunks
    gold.py         # Form 3/4 XML and Exhibit 21 → gold tables
    extract.py      # LLM extraction with structured output
    resolve.py      # company and person resolution
    load.py         # idempotent upserts into Postgres
    baseline.py     # hybrid RAG
    graph_search.py # local graph search
    text2sql.py     # text-to-SQL
    evaluate.py     # set F1 by question type, extraction and resolution scores
  sql/schema.sql
  scripts/          # fetch, build, evaluate, inspect
  eval/questions.jsonl
  gold/             # committed: small and derived from public filings
  results/
  tests/
  data/             # git-ignored: raw filings, chunks, extraction cache
```
