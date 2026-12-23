# Applied AI Projects

Working through the list in [`../tweets/12-applied-AI-projects.md`](../tweets/12-applied-AI-projects.md).
Each folder is self-contained: its own README, dependencies and tests, no imports between projects.

| # | Project | Shows | Status |
|---|---------|-------|--------|
| 01 | [Dynamic Context Assembler](01-context-assembler/) | Budgeting the context window instead of stuffing it | scaffolded |
| 02 | [Hybrid Reranking Search Stack](02-hybrid-rerank-search/) | Retrieval that finds things in production | built, with front end: evaluated on FiQA (finance) and SciFact |
| 03 | [GraphRAG Knowledge Pipeline](03-graphrag-pipeline/) | Multi-hop reasoning across connected enterprise data (SEC filings → a graph in Postgres) | built, with front end (run locally; no public demo): text-to-SQL over the graph 0.72 F1 vs hybrid RAG 0.67; at 3 hops 0.76 vs 0.15; see [README](03-graphrag-pipeline/README.md) |
| 04 | [Grammar-Constrained Tool Router](04-tool-router/) | Typed tool calls that can't name what doesn't exist, and what that does and doesn't fix | built (API levels): on held-out questions, typed plans with semantic checks 0.89 F1 vs free SQL 0.68; strict decoding alone 0.77; see [README](04-tool-router/README.md) |
| 08 | [Raw MCP Server & Client](08-raw-mcp-server/) | Tooling at the protocol level, not the wrapper level | scaffolded |

## Shared infrastructure

Projects 02, 03 and 08 use Postgres with pgvector, either in Docker or built into a local Postgres
(see [02's README](02-hybrid-rerank-search/README.md#postgres-with-pgvector)):

```bash
docker compose up -d        # Postgres 16 + pgvector on localhost:5435
```

Connection string: `postgresql://postgres:postgres@localhost:5435/applied_ai`

## Running a project

```bash
cd 01-context-assembler
uv sync --extra dev
uv run pytest
```
