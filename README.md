# Applied AI Projects

Working through the list in [`../tweets/12-applied-AI-projects.md`](../tweets/12-applied-AI-projects.md).
Each folder is self-contained: its own README, dependencies and tests, no imports between projects.

| # | Project | Shows | Status |
|---|---------|-------|--------|
| 01 | [Dynamic Context Assembler](01-context-assembler/) | Budgeting the context window instead of stuffing it | scaffolded |
| 02 | [Hybrid Reranking Search Stack](02-hybrid-rerank-search/) | Retrieval that finds things in production | built, with front end: evaluated on FiQA (finance) and SciFact |
| 08 | [Raw MCP Server & Client](08-raw-mcp-server/) | Tooling at the protocol level, not the wrapper level | scaffolded |

## Shared infrastructure

Projects 02 and 08 use Postgres with pgvector, either in Docker or built into a local Postgres
(see [02's README](02-hybrid-rerank-search/README.md#postgres-with-pgvector)):

```bash
docker compose up -d        # Postgres 16 + pgvector on localhost:5433
```

Connection string: `postgresql://postgres:postgres@localhost:5433/applied_ai`

## Running a project

```bash
cd 01-context-assembler
uv sync --extra dev
uv run pytest
```
