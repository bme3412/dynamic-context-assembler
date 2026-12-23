# Build Plan: Typed Multi-Agent Swarm

- **Brief (from the 12-projects list):** a 3-agent topology (Researcher, Coder, Reviewer) passing strictly typed
  Pydantic state objects, never raw text. *Shows: you can orchestrate swarms without losing context to text drift.*
- **The angle:** "without losing context" is a measurable claim, so the project measures it. The same three agents
  do the same task twice: once handing on typed state, once handing on prose. Drift is counted at every handoff,
  not only in the final output.
- **The task:** a short supply-chain brief on one chip company, researched from its SEC filings.
- **Question this project answers:** how much does each handoff lose or bend when agents pass prose, how much of
  that does typed state prevent, and what drift survives typing?
- **Standalone:** nothing from another project runs here. 06 fetches its own documents, builds its own search and
  runs its own agents. It uses the same SEC filings as project 03, and copies 03's hand-labelled answer key as
  static data files (§3).
- **Status (2026-12-23):** phases 0–2 done (phase 2: handoff checks, silent on every gold case file): documents, passages, search and labels; the typed state, 30 tasks and their gold case files (all score 1.0 against their keys). Two changes from this plan, below: the shared-suppliers template, and a 21/9 split.
- **Estimated build time:** about 2 weeks, 20–25 hours, for phases 0–7. The film and the stretch goals come after.

## 1. Documents

The latest 10-K and its Exhibit 21 for 26 US semiconductor and chip-equipment companies: the same filings as
project 03, identified by the accession numbers in `gold/companies.csv`. `fetch.py` downloads them from EDGAR
(at most 10 requests a second, with a `User-Agent` naming a contact, read from `SEC_USER_AGENT` in `.env`; the
code refuses to run without it), strips the HTML to text, and splits each 10-K into its Items and then into
passages of a few hundred tokens. Passages keep their filing, Item and character offsets, so every quote can be
checked against its source.

Storage is local: the passages in a JSON-lines file, and an SQLite file per run for the agents' data (§2.3).
No Postgres, no graph.

## 2. The swarm

Three agents, run by a small explicit orchestrator: a Python loop, not a framework (durable workflows are project
5's subject).

| Agent | Reads | Does | Returns (typed arm) |
|---|---|---|---|
| **Researcher** | The task; passages found by `search` | States the facts the brief needs, each with its source | `Claim`s |
| **Coder** | The task; the claims, loaded as a table | Writes SQL that computes the brief's answers from the claims | `Computation`s |
| **Reviewer** | Everything so far, plus `search` | Checks every claim and number; sends fixes back, then writes the findings | `Verdict`s, then `Finding`s |

Order: Researcher → Coder → Reviewer → (fixes, at most two rounds) → Reviewer writes the findings.

### 2.1 Tools
- `search(query, company?, item?)`: BM25 over the passages, filterable by company and 10-K Item, top 8. Dense
  embeddings are added only if BM25 measurably misses the labelled sentences (phase 0 checks recall).
- `read(passage_id)`: one passage in full.
- `sql(query)`: one read-only SELECT over the run's SQLite file, with a timeout (§2.3).

### 2.2 The typed state

One shared `CaseFile`. Agents never edit it: each returns a typed **delta**, and the orchestrator validates it,
runs the handoff checks (§4) and appends it. Nothing is overwritten, so the state after every hop is kept and
drift can be scored per hop.

```python
class Task(Strict):
    company: Ticker                        # one of the 26
    brief: Literal["dependence", "shared_suppliers", "rival_geography"]
    constraints: list[Constraint]          # e.g. only_dataset, exclude_joint_ventures, kinds=["foundry"]

class Claim(Strict):
    id: str                                # c1, c2, ...
    relation: Literal["supplier_of", "competes_with", "subsidiary_in"]
    subject: CompanyId | NotFound          # a closed list, with an honest way out
    object: CompanyId | Jurisdiction | NotFound
    kind: SupplyKind | None
    passage_id: str
    quote: str                             # must appear verbatim in that passage

class Computation(Strict):
    id: str
    sql: str
    uses_claims: list[str]
    result: list[dict]                     # filled by running the query, never by the model

class Verdict(Strict):
    target: str                            # a claim or computation id
    status: Literal["ok", "wrong", "unsupported"]
    reason: str
    fix: str | None                        # what the owning agent should change

class Finding(Strict):
    statement: str
    companies: list[CompanyId]
    count: int | None
    supported_by: list[str]                # claim and computation ids; must be non-empty

class CaseFile(Strict):
    task: Task
    claims: list[Claim]; computations: list[Computation]
    verdicts: list[Verdict]; findings: list[Finding]
    history: list[Delta]                   # every hop, in order
```

`CompanyId`, `Jurisdiction` and `SupplyKind` are closed lists, frozen from the documents and the labels. Each
field that names something also accepts `NotFound`: a closed list with no way out swaps an unknown name for the
nearest known one. This is a draft; phase 1 checks it against the gold case files (§3) before any model runs.

### 2.3 Where the Coder's data comes from
- **Typed arm:** the orchestrator loads the claims into a `claims` table in the run's SQLite file. The Coder
  queries it; it never retypes a fact.
- **Text arm:** the Coder gets the Researcher's prose and an empty database. To compute anything it must write the
  facts into its query itself (`WITH facts(supplier, customer) AS (VALUES ...)`). This transcription is where prose
  drift is expected to show up, and it is the realistic case: a coding agent handed a paragraph.

Queries run in a separate process on a read-only connection, with a time limit and no network.

### 2.4 The two arms

| | Typed arm | Text arm |
|---|---|---|
| Handoff | `CaseFile` deltas, strict structured outputs | Prose in a fixed template: "Facts found, with sources", "Computations and results", "Review" |
| Same | Agents, prompts apart from the output format, model, tools, task, rounds | |
| Graded | By id | The final brief and each hop's prose, by name matching against the key (aliases from the label files) |

The text arm gets a template and the same information, so the comparison isn't rigged against it.

## 3. The answer key: copied labels

Copied from project 03's `gold/` folder as static data files, with a `PROVENANCE.md` (source, commit, date,
checksums). Nothing from 03 runs; these are labelled facts about the same filings.

| File | What it holds | Rows |
|---|---|---|
| `gold/supply.csv` | Supply links stated in the 10-Ks: supplier, customer, kind, filer, and the sentence they rest on | 71 |
| `gold/competitors.csv` | Competitor links named in the 10-Ks, with the sentence and accession | 33 |
| `gold/subsidiaries.csv` | Exhibit 21 subsidiaries and their jurisdictions | 1,118 |
| `gold/companies.csv` | The 26 companies, CIKs and the accession numbers of the filings | 26 |

Labels are matched to 06's passages **by sentence**, not by 03's chunk ids, since 06 chunks differently. Phase 0
checks that every labelled sentence is found in exactly one passage. The key has known limits, carried into this
project: competitor links were labelled from only some companies' 10-Ks, and the supply key is only as complete as
the keyword search used to build it. So tasks are drawn only where the key covers every fact the brief needs.

**Tasks:** 30 briefs from three templates, written before any run:
- **dependence:** "Which suppliers does X name, by kind, and which other dataset companies name the same
  foundries?"
- **shared_suppliers:** "Which suppliers do X and Y both buy from?" *(Changed in phase 1: the first version,
  "which of X's competitors share a supplier with X", needs a company whose competitors are labelled and that
  names its suppliers; only NVIDIA is both. Nine companies name their suppliers, so pairs of them work.)*
- **rival_geography:** "Which of X's named competitors have subsidiaries in China or Taiwan, and how many each?"

Each carries one or two constraints from a fixed list: only dataset companies; exclude joint ventures (NXP's
fab with TSMC is a joint venture, not a supply link); one kind of supplier. A script builds each task's gold
`CaseFile` (claims with their labelled sentences, and the findings) from the label files alone. **20 dev tasks, 10
held out** as planned; the fixed rule (every third task within each template is held out) gave **21 dev and
9 held out**, kept as is rather than adjusted after seeing the tasks. Split before the first run and scored once
with frozen code.

## 4. Handoff checks

Each runs when a delta is merged and returns a message for the agent that wrote it, saying what is wrong and how
to fix it:
- the quote appears verbatim in the cited passage;
- the passage comes from the filing of a company the claim names (no citing NVIDIA's 10-K for an AMD fact);
- every id a later agent uses exists in the case file;
- a computation's stored result equals a fresh run of its query;
- every finding is supported by at least one claim or computation, and its count equals the length of its list;
- every task constraint holds in every computation and finding.

The checks are tested on the gold case files first, where none may fire, and on hand-broken copies, where each
must. The text arm has no checks, because there is nothing typed to check. That asymmetry is part of what the
brief claims, and the write-up says so.

## 5. Measurement

### 5.1 Drift, per hop
| Measure | Counted when |
|---|---|
| **Dropped** | A gold fact present at hop *n* is absent at hop *n+1* |
| **Mutated** | A value changes between hops: a company becomes another, a count changes, a kind is lost |
| **Orphaned** | A statement whose citation is missing, or whose quote isn't in its passage |
| **Constraint lost** | A task constraint honoured at hop *n* and broken later |

### 5.2 The result
- Brief F1 against the key (companies per finding), and count accuracy.
- Research recall: the share of the key's facts the Researcher found at all, so search misses aren't counted as
  drift.
- Tokens, cost and latency per task and arm; handoff-check firings and retries.

### 5.3 Planted errors (the Reviewer's test)
In a third of runs the orchestrator replaces one Coder output with a known bug before the Reviewer sees it: a
reversed direction, a dropped constraint, an extra kind filter, a wrong count. The Reviewer's **catch rate**, per
arm, is reported apart from the main result.

### 5.4 Telephone rounds
The same task for 1, 2 and 4 rounds of Researcher → Coder → Reviewer, each round refining the last. The chart this
project is built for: **facts surviving per round, typed against text.**

Three runs per configuration; mean and range.

## 6. Stack

| Layer | Choice |
|---|---|
| Language / packaging | Python 3.11+, `uv`, pytest, ruff |
| Types | Pydantic v2, the single source of truth for every handoff and for the structured-output schemas |
| Documents | EDGAR over HTTPS; BeautifulSoup to text; passages in JSON lines |
| Search | BM25 (`rank-bm25`); embeddings only if phase 0 shows BM25 misses labelled sentences |
| Agents' data | SQLite, one file per run, read-only to the Coder |
| Model | OpenAI `gpt-4.1-mini`, temperature 0, strict structured outputs in the typed arm; configurable by env var |

## 7. Phases

| # | Phase | Output | Exit check |
|---|---|---|---|
| 0 | Documents and search | `fetch.py`, `passages.py`, `search.py`; the label files copied with provenance | Every labelled sentence found in exactly one passage; BM25 recall of labelled sentences measured |
| 1 | Types and gold case files | `state.py`, `merge.py`; `make_tasks.py` builds 30 tasks and their gold `CaseFile`s | Every gold case file validates and scores F1 1.0 against its own key |
| 2 | Handoff checks | `checks.py` | None fires on a gold case file; each fires on a hand-broken copy |
| 3 | Typed arm | `agents.py`, `orchestrate.py`, `sandbox.py` | Runs end to end on the 20 dev tasks; every hop's state saved |
| 4 | Text arm | The same agents with prose handoffs and the template | One dev run, graded by name matching |
| 5 | Drift scoring | `drift.py`: per-hop measures for both arms | Three runs per arm on dev; tables |
| 6 | Planted errors and telephone rounds | `plant.py`; 1/2/4-round runs | Catch rates; the survival-per-round chart |
| 7 | Held out and write-up | One frozen run on the 10 held-out tasks; README | Every number read from results files |

**Cost:** about 30 tasks × 2 arms × 3 runs × 4–6 calls, plus the telephone and planted runs: around 1,500 calls on
`gpt-4.1-mini`, roughly $1–3. Fetching the filings is free.

## 8. Predictions (written before running, to check against)

- The typed arm has near-zero **mutated** and **orphaned** facts, because ids are closed and quotes are checked.
- **Dropped** facts persist in both arms: typing doesn't make an agent pass on everything it was given.
- The text arm's Coder makes transcription errors when it writes facts into SQL; the typed arm's can't, since it
  queries the claims directly.
- The text arm's losses grow with rounds; the typed arm's stay flat.
- The Reviewer catches more planted bugs when it can re-run a query than when it reads a prose account of one.
- A company the Researcher reads about that isn't on the closed list gets swapped for the nearest one unless
  `NotFound` is used.

## 9. Decisions taken, and open

- **Taken:** standalone build on the same filings; 03's labels copied as static data; the Coder writes SQL over
  the claims; the Reviewer may send work back at most twice; one model (`gpt-4.1-mini`).
- **Open: a second task domain.** Bug fixes replayed from real commits (Diagnosis → Patch → Review, graded by the
  tests) would show the result isn't specific to SEC briefs. Stretch goal.
- **Open: a second model,** to separate what typing buys from what one model happens to do. Stretch goal.

## 10. Stretch goals
1. **The film:** one fact, "7 companies buy from TSMC", followed hop by hop through both arms, ending at the hop
   where the prose version drops or bends it. Made with the trace-film skill from a captured run.
2. The bug-fix domain (§9).
3. A second model (§9).
