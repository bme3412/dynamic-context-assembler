# 01 · Dynamic Context Assembler

> Middleware that strictly budgets tokens across system prompts, retrieved docs and tool schemas per request.

**Shows:** you master the context window instead of just stuffing it.

## What this is

The front end is a single page titled "Dynamic Context Assembler" that walks through one request in four steps:

1. **Question:** pick a sample question about the Oscars or type your own.
2. **Context window:** drag the token budget and watch what fits. Strategy, unit, tool and reply settings sit behind one Advanced disclosure, with the strategy comparison, the request as sent, and the evidence check.
3. **Answer:** send the assembled request to a model and see its answer and sources.
4. **Every decision:** each instruction, tool schema and document, kept or left out, with its token cost and the reason.

A link in the footer opens every underlying table as sortable, filterable rows and columns.

**How it works** (`/how-it-works`) is a written explainer in nine sections, each with a diagram drawn from the dataset: the window against the search results, tokens, HTML to text, what shares the window, match scores, the four methods, pages against passages, a tool call, and whether the method matters. Its figures come from `GET /api/explainer` (`src/movies/explainer.py`), so they cannot drift from the data.

The app exists to exercise the middleware. The assembler itself knows nothing about movies.

```
system instructions ─┐
tool schemas        ─┤
retrieved documents ─┼─► assemble(budget, strategy) ─► model request + decision trace
user question       ─┘
```

## Running it

Two processes: the Python API and the Next.js front end.

```bash
# once
cp .env.example .env            # add your OPENAI_API_KEY
uv sync --extra dev
(cd apps/web && npm install)

# every time
uv run uvicorn apps.api.main:app --reload --port 8000
(cd apps/web && npm run dev)    # http://localhost:3000
```

Without a key the app still runs: sample questions show the dataset's reference answer, and Explore mode and the Data view work in full.

The API reads `data/derived/prototype.json`. That file is built from downloaded data and is gitignored, so build it first on a fresh clone (see "Data" below).

## Demo 2: recorded agent runs

Demo 2 replays real agent runs, so it works without a model key. `src/movies/agent.py` runs each curated
question, plus one long task that asks all nine, under three rules for what each request carries. To record
them again (needs `OPENAI_API_KEY`, and reads about 3 million tokens on `gpt-4.1-mini`):

```
uv run python scripts/record_agent_runs.py
```

This writes `data/derived/agent_runs.json`, served at `/api/agent`. Answers are graded by a pattern and were
then checked by hand; re-recording resets them to the pattern's grade, so read the answers again afterwards.

## Deploying

The live site is two Vercel projects, both deployed from a local checkout with the Vercel CLI:

```bash
vercel deploy --prod                    # the API, from this folder
(cd apps/web && vercel deploy --prod)   # the front end, with API_ORIGIN set to the API's URL
```

- The API project uploads `data/derived/prototype.json` and `tiktoken_cache/` with the deploy. Both are gitignored, so a build from GitHub would not have them; `.vercelignore` controls what is uploaded.
- The front end proxies `/api` to the backend (`apps/web/next.config.ts`), so the browser only talks to one domain.
- No `OPENAI_API_KEY` is set on the public deployment, so it shows reference answers instead of calling a model.

## Layout

```
src/context_assembler/   the reusable middleware, no movie knowledge
  assembler.py           required items, then stages; every item gets a decision and a reason
  strategies.py          in order, BM25 rank, score per token, 0/1 knapsack
  retrieval.py           BM25
  tokenization.py        token counting
src/movies/              everything specific to this dataset
  pipeline.py            question -> candidates -> assembled request, evidence check, sweep
  tools.py               five lookup tools over the Oscar table and the pages
  llm.py                 the OpenAI call and its tool loop
  tables.py              the Data view's tables
  data.py                dataset loading and search indexes
apps/api/main.py         FastAPI endpoints
apps/web/                Next.js front end (see apps/web/README.md)
scripts/                 data extraction and the static prototype build
tests/                   assembler guarantees and the movie app end to end
```

## The assembler's guarantees

- **Never over budget.** The serialized request, recounted after it is built, plus the reply reservation, never exceeds the budget. A test checks this across 1,512 combinations of question, strategy, unit, budget and tool mode, and a property test checks the assembler on generated inputs.
- **Required content is never cut.** If the instructions, question and reply reservation do not fit, the request fails explicitly.
- **Source labels are charged.** Each source is sent as `[n] url` above its text, and that label's tokens are part of the item's cost.
- **Tool results are budgeted too.** A result that would not fit in the next request is replaced with a short error the model can react to.
- **Every decision is recorded.** Each item ends up kept or left out, with a reason.

## The model

`src/movies/llm.py` sends the assembled request to an OpenAI chat model (`OPENAI_MODEL`, default `gpt-4.1-mini`), executes any tool calls against the real Oscar table, and loops for up to four rounds. It reports the tokens the assembler counted next to what the API billed.

A question you type yourself is answered from pages retrieved by BM25 across the whole corpus, plus the tools. It has no reference answer, so the evidence check does not apply to it.

## The evidence check

For the nine sample questions, Explore mode also tests whether the selected context contains what the reference answer needs. It runs without a model, using hand-written patterns in `scripts/build_prototype.py` that the strategies never see. The Compare tab uses it to chart evidence recall against budget for all four strategies.

## What the data showed

- For four of the nine questions, no retrieved page states the answer. Only a tool call can supply it.
- BM25 rank, score per token and knapsack give identical evidence recall when selecting passages. Taking pages in order is the one that falls behind.
- Search results repeat: one question has the same 7,068-token page three times.
- Ranking can surface a misleading page: for "What year did The Terminator win an Oscar?", BM25 puts a page about Terminator 2's four Oscars first.
- One CRAG reference answer disagrees with the Oscar table (four Oscars for The Godfather against three), so that question was left out.

## Data

- **[Quivr/CRAG](https://huggingface.co/datasets/Quivr/CRAG):** questions, reference answers and five archived web pages per question. Licensed CC BY-NC 4.0.
- **[Oscar award winners](https://huggingface.co/datasets/ceyyyh/oscar_award_winners):** winners and nominees by ceremony year. CC0.

Downloads live in `data/`, which is gitignored. To rebuild the dataset:

```bash
uv run python scripts/extract_pages.py      # needs data/crag/picked.json and data/crag/pages/*.json
uv run python scripts/build_prototype.py    # needs data/oscars/oscars_1929_2025.csv
```

`build_prototype.py` also writes `Cutaway-v2.html`, the static prototype the app was ported from. It reads the embedded font from `Cutaway.html`, which is not in the repository.

## Tests

```bash
uv run pytest
(cd apps/web && npx tsc --noEmit && npx eslint .)
```

## Not done yet

- **Storage:** the API reads one prepared JSON file. The SQLite schema from the build plan is not built.
- **Answer grading:** model answers are shown next to the reference answer but not scored. The 360-case evaluation matrix is not run.
- **Corpus size:** retrieval for typed questions searches only the 37 pages loaded for the sample questions.
- **Passage labels:** every passage carries its own source label, so a page split into passages pays for its URL many times.

## Documents

- [`build-plan.md`](build-plan.md): the eight-phase plan.
- `Cutaway.html` and `Cutaway-v2.html`: the two static prototypes the app grew out of. They embed third-party images and page text, so they are not in the repository. `scripts/build_prototype.py` regenerates the second one and needs the first for its embedded font.
