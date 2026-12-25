# 03 · GraphRAG Knowledge Pipeline

> A system that parses unstructured documents into entities and relationships for multi-hop reasoning.

**Shows:** you can make AI reason across connected, complex enterprise data.

SEC filings (10-K, proxy statements, Exhibit 21) for about 25 companies are turned into a graph of people and
companies, and three ways of answering multi-hop questions are compared: hybrid RAG, local graph search and
text-to-SQL. Structured EDGAR filings (Form 3/4, Exhibit 21) serve as the answer key.

The graph lives in Postgres rather than Neo4j; [`build-plan.md`](build-plan.md) explains why and lays out the phases.

**Demo:** [graphrag-sec-filings.vercel.app](https://graphrag-sec-filings.vercel.app), the stored-answers build (below):
every question and its answers as measured, with no model or database behind it.

**Result.** The extracted graph holds the answers to multi-hop questions: an exact traversal of it scores 0.90 F1
on 3-hop questions, where hybrid RAG scores 0.15. How the graph is queried decides most of the score, though.
Text-to-SQL scores 0.76 at 3 hops and is the best mode overall (0.72 against RAG's 0.67). Handing the model the
graph neighbourhood as facts scores 0.43, even though the answers are in its facts. RAG still wins the questions
the schema has no relation for, so the two are complementary.

## Front end

A Next.js site in the same style as projects 01 and 02, over a small FastAPI app. Three pages:

- **`/`, the overview,** is built on the 53 supply-chain and geography questions, the ones an investor would ask. It
  opens with the finding and one chart: how much of the answer each method finds at one link and at two (one *link*
  is one fact joining two things), with the held-out scores beneath. Below that, five example questions from the dev
  set, one for each part of the story:
  1. NVIDIA's and Qualcomm's shared suppliers: one link from each, everyone gets it (s025);
  2. Skyworks' competitors with a subsidiary in China: two links, text search finds none (s028);
  3. who buys from Samsung: Samsung files nothing here, so walking the graph has nowhere to start (s009);
  4. NVIDIA's competitors that use TSMC: the walk never collects competitors' suppliers; SQL's join does (s021);
  5. who buys from Micron: SQL filters out the links of kind *memory* and returns nothing, silently (s014).

  Each example shows the right answer, the chain of facts behind it, read left to right (NVIDIA → names as competitor
  → AMD ← supplier to (foundry) ← TSMC), and a verdict per method in plain terms ("0 of 4 right") with the reason. A
  perfect query over the graph appears as a reference line. A *Try it yourself* box answers your own question with
  all three methods live.
- **`/explore`: all 124 questions,** supply first, then the 71 on boards, each with every method's answer graded,
  the passages, paths and SQL behind it.
- **`/results`: the comparison** by number of links and by question type, for both sets, from `results/*.jsonl`.

The chains are the exact traversal's own witness, so they come from the graph, not from the page:
`src/graphrag/ceiling.py` (`explain`) for the board questions, and `src/graphrag/supply_witness.py` for the supply
ones, which walks the same templates as the perfect query over the in-memory graph and keeps the edges it used. Every person and company opens its aliases and relations, and every link opens the
sentence it was extracted from, with the quote marked and a link to the filing on sec.gov. The example captions and
one-line reasons are written by hand (`apps/web/lib/examples.ts`). Every answer, chain and score beside them comes
from the API.

The 124 questions are served from the stored results (the first run of each mode), so browsing costs nothing. A
question you type is answered live with the OpenAI API (10–30 seconds) and has no answer key. Typed questions may
name a company by its short name ("Micron", "onsemi").

```bash
uv run uvicorn apps.api.main:app --port 8003     # from the project folder; needs data/ and, for live questions,
                                                 # Postgres with the graph loaded and OPENAI_API_KEY
(cd apps/web && npm install && npm run dev)      # http://localhost:3003
```

The site can also be built as static files, with no API, model or database behind it: every API response it needs
(all 124 questions, every person and company, and the passages they link to) is exported to `apps/web/public/data`,
and `NEXT_PUBLIC_STATIC=1` makes the front end read those files instead of calling the API. This is the build
deployed to Vercel (project graphrag-sec-filings).

```bash
uv run python scripts/export_static.py                 # -> apps/web/public/data (git-ignored, ~10 MB)
```

## Status

| Phase | | |
|---|---|---|
| 0 | Setup: schema, connection, tests | done |
| 1 | Fetch filings from EDGAR | done |
| 2 | Gold data, interlock check, questions | done |
| 3 | Parse and chunk; hand-labelled competitors and lookups | done: 8,716 chunks, 2.85M tokens; 71 questions |
| 4 | Hybrid RAG baseline | done: F1 0.97 / 0.78 / 0.16 at 1 / 2 / 3 hops |
| 5 | LLM extraction | done: 8,716 chunks, $4.55; directors P 0.92 / R 0.97 |
| 6 | Entity resolution and load | done: person pairs P 1.000 / R 0.998; all 14 interlocks recovered |
| 7 | Graph search, text-to-SQL, comparison | done: text-to-SQL 0.72, RAG 0.67, graph search 0.55; graph ceiling 0.90 at 3 hops |

## Running

Needs Postgres with pgvector and Python 3.11+ with [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env          # DATABASE_URL, and SEC_USER_AGENT from phase 1
uv sync --extra dev
uv run pytest                 # applies sql/schema.sql and checks an edge round trip

uv run python scripts/fetch.py               # phase 1: filings for companies.txt → data/raw/, data/manifest.jsonl
uv run python scripts/fetch.py NVDA AMD      # a subset
uv run python scripts/build_gold.py          # phase 2: gold/*.csv and the interlock report
uv run python scripts/chunk.py               # phase 3: data/text/*.txt and data/chunks.jsonl
uv run python scripts/make_questions.py      # eval/questions.jsonl from gold/ and eval/handwritten.jsonl
uv run python scripts/load_chunks.py         # phase 4: embed chunks (bge-small, ~10 min on CPU) into Postgres
uv run python scripts/run_baseline.py        # phase 4: hybrid RAG on all questions -> results/baseline_k10.*
uv run python scripts/extract.py             # phase 5: LLM extraction, cached in data/extractions/v4/ (~$4.50)
uv run python scripts/grade_extraction.py    # phase 5: precision / recall per relation against the answer key
uv run python scripts/build_graph.py         # phase 6: resolve entities, load the graph, score resolution
uv run python scripts/show.py Wallace        # one entity: aliases and edges with their evidence
uv run python scripts/run_graph.py graph     # phase 7: local graph search      -> results/graph.*
uv run python scripts/run_graph.py sql       # phase 7: text-to-SQL             -> results/sql.*
uv run python scripts/run_graph.py graph-noresolve   # the resolution ablation
uv run python scripts/graph_ceiling.py       # exact traversals, no model       -> results/graph_ceiling.md
uv run python scripts/compare.py             # all modes and repeats            -> results/comparison.md
uv run python scripts/extract_supply.py                  # second pass: supply links with a kind (~$0.40, cached)
uv run python scripts/make_supply_questions.py           # supply questions: eval/supply_questions.jsonl (dev)
                                                         #   and eval/supply_questions_heldout.jsonl
uv run python scripts/run_baseline.py --questions supply_questions.jsonl --tag _supply
uv run python scripts/run_graph.py sql --questions supply_questions.jsonl --tag _supply   # also: graph
uv run python scripts/supply_ceiling.py [heldout]        # exact traversal, no model -> results/supply_ceiling*.md
uv run python scripts/regrade.py results/x.jsonl --questions supply_questions.jsonl   # after a key correction
```

`fetch.py` downloads, for each company in [`companies.txt`](companies.txt), the latest 10-K with its Exhibit 21,
the latest DEF 14A proxy statement and the raw XML of every Form 3 and 4 filed in the last 24 months. Requests
identify themselves with `SEC_USER_AGENT` and stay under EDGAR's limit of 10 per second. Everything is cached
under `data/raw/` (git-ignored), so a second run only refreshes the submissions lists.

The tests apply the schema (safe to re-run) and roll back everything they insert. They are skipped if
`DATABASE_URL` is unreachable.

## The corpus

26 companies ([`companies.txt`](companies.txt)): 3,600 documents, 151 MB, fetched in 3,529 requests. For each,
the latest 10-K with Exhibit 21, the latest proxy statement and 3,522 Form 3/4 filings in all (57–274 per
company) from the last 24 months.

## The answer key

Structured filings say the same things the text says, so they grade the pipeline without hand labelling.
They are never shown to it.

| File | From | Rows |
|---|---|---:|
| [`gold/roles.csv`](gold/roles.csv) | Form 3/4 XML: one row per person and company, with director / officer flags, title and filing dates | 465 |
| [`gold/subsidiaries.csv`](gold/subsidiaries.csv) | Exhibit 21: subsidiary, jurisdiction as filed and normalized | 1,118 |
| [`gold/companies.csv`](gold/companies.csv) | Which 10-K and proxy each company's answers are based on | 26 |

**The key is "as of the documents".** Form 3/4 keeps arriving after the proxy is filed, so the raw filings
know about directors the text never mentions. Of 284 seats held in the last year, 16 belonged to directors
appointed after their company's proxy. Three of them sat on Skyworks' board from October to December 2026,
against a proxy from April. A director counts only if they filed as one on or before the proxy's date, and
within the year before it. Officers are counted against the 10-K's date in the same way. That leaves 266
director seats and 180 officer roles.

**Board membership was checked by hand at the edges.** Form 3/4 timing misreads some cases: directors who left
before the proxy (resigned, retired, died), nominees whose first Form 3 came after it, and CEOs whose filings
never tick the director box (KLA's Wallace, Lam's Archer). Every company was screened for these patterns, not just
the ones a model got wrong, and the 19 corrections are in [`gold/role_overrides.csv`](gold/role_overrides.csv),
each with the proxy sentence it rests on. A director counts if they were serving on the day the proxy was filed,
including those retiring at the coming meeting. That leaves 257 director seats.

**Interlocks:** 14 people hold roles at two or more companies in the set, linking 15 company pairs. That's
enough for 2- and 3-hop questions, so the corpus stays in one sector. Mercedes Johnson sits on three boards
(ADI, Synopsys, Teradyne). Two CEOs sit on another company's board in the set: KLA's on Marvell's, and
Coherent's on Applied Materials'.

**Exhibit 21 comes in many formats.** Most are tables, but NXP files page images with hidden text, Monolithic
Power lists names with no jurisdictions, and AMD has footnote rows under its table. Wolfspeed reports no
significant subsidiaries. Jurisdictions are normalized, so `Delaware, U.S.`, `{Delaware}`, `USA (Delaware)`
and `Delaware (U.S.A.)` compare equal.

## The text

`scripts/chunk.py` turns each 10-K, proxy and Exhibit 21 into clean text (one line per block, table cells joined
with ` | `, hidden inline-XBRL dropped) and chunks of about 400 tokens. Each chunk records `[start_char,
end_char)` into the saved text, so a citation can always be shown in context.

- **10-Ks are split on their Item headings.** Each heading appears twice, in the table of contents and in the
  body. The body starts at the first "Item 1" followed by real text, and each later Item is the first match after
  the previous one, in order. Items 8 (financial statements), 15 (exhibit list), 5 and 6 are dropped. Item 4
  stays, because the list of executive officers often sits right after it. Intel's 10-K has no Item headings in
  the body, so it is chunked whole.
- **Proxies and Exhibit 21 are chunked whole.** Each chunk is labelled with the nearest heading-like line above
  it, skipping lines that repeat through the document (running page headers). The labels are a hint, not a
  structure: about 630 proxy chunks have none, and a bio chunk can carry the previous director's name.

| | Chunks | Tokens |
|---|---:|---:|
| 10-K | 3,486 | 1,066,110 |
| Proxy statements | 5,176 | 1,773,025 |
| Exhibit 21 | 54 | 15,709 |
| **All** | **8,716** | **2,854,844** |

Chunk sizes p10/p50/p90/max: 227/354/391/554 tokens. Proxies are over half the corpus, and much of that is
compensation tables. Phase 5 will decide whether extraction skips them; retrieval keeps everything.

Every person in the 14 interlocks is named in the other company's filings (9–14 chunks each), so all interlock
questions can be answered from the text. All 211 person and subsidiary answers appear somewhere in the corpus
once accents are ignored. Karl-Henrik Sundström is "Sundstrom" in Form 4, so phase 6 has to match names
without accents.

## The questions

[`eval/questions.jsonl`](eval/questions.jsonl): 71 questions, built by `make_questions.py` with a fixed seed.
Every answer is a set of entities, graded by set F1.

| Hops | Type | Example | From | n |
|---|---|---|---|---:|
| 1 | board | Who serves on the board of directors of Entegris Inc? | Form 3/4 | 10 |
| 1 | officer | Who is the chief executive officer of NVIDIA Corp? | Form 3/4 | 5 |
| 1 | lookup (not a graph question) | Which firm does Texas Instruments' compensation committee use as its independent compensation consultant? | hand-labelled | 10 |
| 2 | shared director | Which other companies in the corpus share a board member with Wolfspeed? | Form 3/4 | 10 |
| 2 | officer on board | Which other companies in the corpus have an executive officer of KLA Corp on their board? | Form 3/4 | 6 |
| 2 | subsidiary | Which subsidiaries of ON Semiconductor Corp are incorporated or organized in Japan? | Exhibit 21 | 10 |
| 3 | director elsewhere + subsidiary | Which directors of Microchip also sit on the board of another company in the corpus that has a subsidiary in Costa Rica? | Form 3/4 + Exhibit 21 | 10 |
| 3 | competitor's directors elsewhere | Which board members of the companies that KLA names as competitors in its 10-K also sit on the board of another company in the corpus? | competitors + Form 3/4 | 6 |
| 3 | competitor's interlocks | Which other companies in the corpus share a board member with a company that NVIDIA names as a competitor in its 10-K? | competitors + Form 3/4 | 4 |

The hand-labelled parts keep the quote they rest on:

- [`gold/competitors.csv`](gold/competitors.csv) has 33 competitor edges from eight 10-Ks, limited to corpus
  companies. NVIDIA's list runs over two chunks: Marvell is only in the second.
- [`eval/handwritten.jsonl`](eval/handwritten.jsonl) has 10 lookups: compensation consultants and proxy
  solicitors. Each is one company's choice, stated in one sentence, with no relation in the schema. Hybrid RAG
  should beat the graph here.

## Baseline: hybrid RAG

BM25 and bge-small dense search (top 100 each), fused by reciprocal rank, top 10 chunks to `gpt-4.1-mini`, which
answers with a list of entities and cites the passages. Each chunk is indexed with a header naming its company,
form and section, because filings say "we" and a question about one company's board would otherwise match every
company's director bios. The prompt lists the 26 corpus companies. Full results:
[`results/baseline_k10.md`](results/baseline_k10.md), per question in `results/baseline_k10.jsonl`.

| Hops | Type | n | F1 | In context |
|---:|---|---:|---:|---:|
| 1 | board | 10 | 0.92 | 0.94 |
| 1 | officer | 5 | 1.00 | 1.00 |
| 1 | lookup (consultant, solicitor) | 10 | 1.00 | 1.00 |
| 2 | shared director | 10 | 0.54 | 0.62 |
| 2 | officer on board | 6 | 0.89 | 1.00 |
| 2 | subsidiary | 10 | 0.95 | 1.00 |
| 3 | director elsewhere + subsidiary | 10 | 0.27 | 0.70 |
| 3 | competitor's directors elsewhere | 6 | 0.00 | 0.00 |
| 3 | competitor's interlocks | 4 | 0.12 | 0.08 |
| | **1-hop / 2-hop / 3-hop** | 25 / 26 / 20 | **0.97 / 0.78 / 0.16** | 0.97 / 0.85 / 0.37 |
| | **all** | 71 | **0.67** | 0.76 |

**In context** is the share of gold answers named anywhere in the 10 retrieved chunks, an upper bound on what the
model could find. It separates the two ways to fail.

What the numbers say:

1. **One hop is solved.** Boards, officers and single-sentence lookups score 0.92–1.00. Retrieval finds the
   passage and the model reads it. That's the bar the graph has to match, not beat.
2. **Two hops work when the facts sit in one document.** Subsidiaries by jurisdiction (0.95) and executives on
   other boards (0.89) are answered by one filing: an Exhibit 21, or a bio that lists other boards. Shared
   directors need a bio from one company's proxy and a match against another company's board, and fall to 0.54.
   Only 62% of the answers were even in context.
3. **Three hops fail at retrieval.** The competitor questions need a 10-K competition section, then the boards
   of each named competitor. One query embeds one question and can't fetch passages from four filings, so the
   answer is in context 0–8% of the time. No model could answer from those chunks.
4. **The model's own errors are about scope, not names.** It counts past board seats ("previously served on the
   board of Marvell"), names companies outside the corpus despite the list in the prompt, and once took
   a subsidiary from the wrong company's exhibit. A first run with the corpus unnamed scored 0.62. Naming it fixed
   most out-of-corpus answers, but not all.
5. **Cost:** 4,500 input and 190 output tokens per question; p50 latency 133 ms for retrieval and 3.6 s for the
   model.

## Extraction

`gpt-4.1-mini` reads every chunk once, with the filer's name in the header, and returns relations in a fixed
schema (`src/graphrag/extract.py`): head, relation, tail, an officer title or subsidiary jurisdiction, and the
words of the passage that state it. Responses are cached by prompt version and chunk id.

| | |
|---|---|
| Chunks | 8,716 (871 with any relation) |
| Relations kept | 3,399 |
| Tokens | 10.4M in, 0.25M out (1,188 / 29 per chunk) |
| Cost | $4.55 for the full run, plus $1.03 for three pilot versions on two companies |
| Time | about 12 minutes at 16 parallel requests |

Graded against the answer key (`scripts/grade_extraction.py`), with the same name matching as QA:

| Relation | Precision | Recall | Gold |
|---|---:|---:|---:|
| DIRECTOR_OF | 0.92 | 0.97 | 258 |
| OFFICER_OF | 0.86 | 0.88 | 180 |
| SUBSIDIARY_OF | 0.95 | 0.83 | 1,118 |
| COMPETES_WITH | 1.00 | 0.97 | 33 |

Subsidiary jurisdictions are right for 83% of matched subsidiaries. 112 director and 121 officer names matched
only on a surname ("Mr. Wallace"); turning those into people is entity resolution, phase 6.

**What it took to get there.** The pilot (Lam Research and KLA, 667 chunks) went through four prompt versions:

1. v1 took "directorships in the last five years" lists as current boards. v2 asks for current boards only and
   the fullest name the passage gives.
2. v2 read KLA's compensation peer group as a competitor list. v3 says a peer group isn't one.
3. v3 sometimes wrote subsidiaries backwards ("KLA CORP → subsidiary"). v4 fixes head and tail for every relation.
4. The peer-group error came back on a later run anyway. So a rule in code keeps COMPETES_WITH from 10-Ks only:
   proxies list compensation peers, and 10-Ks are where companies name competitors.

**Facts must come from the chunk's own text.** The phase 3 section labels are taken from a line above the chunk.
In one ADI proxy chunk that line was the next director's name, and the model gave Mercedes Johnson's other
boards (Teradyne, Synopsys) to Karen Golz, who is never named in the chunk. A relation is kept only if its quote
is in the chunk text and, for directors and officers, the person's surname is too. That drops 59 of 3,457
relations, costs no recall, and lifts director precision from 0.91 to 0.92.

**The extraction also found errors in the answer key.** Coherent's board chair is "Digirolomo" in Form 4 and
"DiGirolamo" in the proxy. An earlier text search for the Form 4 spelling found nothing, so I had wrongly marked
him as not on the board. The grader now accepts a one-letter surname difference when the given name also
matches.

**Remaining errors:**

- Directors from compensation tables that cover people who've since left (four former Wolfspeed directors).
- Former roles read as current (Templeton at TI, Lip-Bu Tan at Cadence).
- Companies and groups in the person slot ("Emerson Electric → TI", "Messrs. Deitrich, El-Khoury, …").
- Footnote markers as subsidiary names ("(10)").
- One chunk whose output looped to the token limit twice. It's recorded as empty, with the error.

Officer precision understates extraction quality. 10-Ks list some executive officers (ADI's Chief Legal Officer
and Chief People Officer) who filed no Form 3/4 in the window, so the answer key doesn't have them.

## The graph

`scripts/build_graph.py` keeps the relations that pass both rules (COMPETES_WITH only from 10-Ks; facts
supported by the chunk's own text) and drops five where a company or group sits in the person slot ("Emerson
Electric Co. → TI"). It then resolves names into entities (`src/graphrag/resolve.py`) and replaces the graph in
Postgres: `entities` are the nodes, `edges` the typed relations, and every edge keeps its evidence and source
chunk. One hop in either direction is an index lookup on `edges (src_id, rel)` or `edges (dst_id, rel)`. See
[`sql/schema.sql`](sql/schema.sql).

| | |
|---|---:|
| Companies | 1,581 (26 corpus filers, other listed companies with a CIK, subsidiaries by name) |
| People | 400 |
| Edges | 3,372: SUBSIDIARY_OF 1,195, DIRECTOR_OF 999, OFFICER_OF 628, AUDITED_BY 225, COMPETES_WITH 223, SUPPLIER_OF 102 |

**Companies** match a corpus filer first, then EDGAR's list of about 10,000 listed companies. The match uses the
name with one spelling for every word of its trailing legal suffix ('Corp' = 'Corporation', 'Co., Ltd.' =
'Company Limited'), then the ticker, then a short list of brand names ('onsemi', 'TI', 'TSMC'). A mention with a
short form in brackets ('Taiwan Semiconductor Manufacturing Company (TSMC)') is tried without it, then as it. A mention that is the start of exactly one corpus name also matches ('MACOM Technology
Solutions'). A subsidiary with its own legal suffix stays its own company: Broadcom Corporation is a subsidiary of
Broadcom Inc. Subsidiaries are keyed by name and not scoped to their parent. Exhibit 21 nests them, so
'Applied Materials Netherlands B.V.' is both a subsidiary and a parent, and both roles must land on one entity.

**Suppliers and customers.** Until 2026-12-22 only the last word of a suffix was normalized, so EDGAR's
'TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD' never met the 10-Ks' 'Company Limited', and TSMC was four unlisted
companies with 1–5 edges each. It is now one listed company that 7 corpus companies name as a supplier. Unlisted
companies outside Exhibit 21 merge by name without their suffix, plus a short alias list (Samsung Semiconductor
→ Samsung Electronics, Foxconn → Hon Hai, ASE, SPIL): 38 supplier and customer entities became 27. Exhibit 21
entities keep their strict keys. The rebuild left people, the 3-hop graph and the ceiling unchanged. A bare
ticker resolves to a corpus company, or to another EDGAR listing only when it is that company's first word
('ASML'): 'GF' for GlobalFoundries is the New Germany Fund's ticker, so 'GF' is a brand alias instead.

**People** are blocked by surname, after folding accents and dropping honorifics, suffixes and degrees
('Henry Samueli, Ph.D.'). Full names merge when the given names fit: equal, an initial, a prefix, or a
nickname ('Bill' / 'William'). Two groups merge only if every pair of names across them fits, so 'Gregory D.
Smith' and 'Gregory S. Smith' can't meet through 'Gregory Smith'. A mention with no given name ('Mr. Wallace',
'Ms. Miller Boise') joins a group only when exactly one group in the same filer's documents fits.

Scored against Form 4 owner CIKs, which give every reporting person a unique ID. 1,284 of 1,664 person mentions
could be labelled, covering 368 people:

| | Pair precision | Pair recall | People split | Wrong merges |
|---|---:|---:|---:|---:|
| Exact string (no resolution) | 1.000 | 0.611 | 138 | 0 |
| Resolved | 1.000 | 0.998 | 2 | 0 |

The first version scored 0.997 / 0.955, with 12 splits and 1 wrong merge. Degrees, nicknames, compound surnames
and the pairwise merge check closed most of the gap. The two people still split are surname-only mentions of
unusual surnames ('Sangiovanni-Vincentelli', 'Van den hove').

**The graph against the answer key.** People on two or more corpus boards, from extracted edges alone: all 14
in the gold interlocks are there, plus 4 that aren't:

- three biographies credited to the wrong person, at chunk boundaries:
  - Gregory D. Smith → Microchip;
  - Mitch Little → KLA (Victor Peng's line);
  - Karen Golz, caught by the grounding rule;
- one former seat from a compensation table (Ford Tamer → Teradyne);
- one former role from a sentence about a past board change (Lip-Bu Tan → Cadence);
- Ford Tamer → Marvell: Teradyne's proxy says it, but Marvell's later proxy doesn't name him.

Bio boundaries are the main source of wrong graph edges. Splitting proxies at each director's bio, instead of
every ~400 tokens, is the obvious next step.

The plan's 3-hop example query (§4) runs against the extracted graph and returns no rows, which is what the
answer key says too. `scripts/show.py` shows one entity's aliases and edges with their evidence. For example,
Richard Wallace is one person with three aliases and exactly the facts Form 4 missed: director at KLA, director
at Marvell, CEO of KLA.

## Comparison

Three query modes on the same 71 questions, each run three times (even at temperature 0 the model's output
varies). Mean F1, then the mean over runs. Full tables: [`results/comparison.md`](results/comparison.md),
[`results/graph_ceiling.md`](results/graph_ceiling.md).

- **Hybrid RAG**: the phase 4 baseline. Top 10 chunks to the model.
- **Local graph search** (`src/graphrag/graph_search.py`): link the question to corpus companies by name, expand up
  to 3 hops, and hand the model the neighbourhood as numbered facts (median 3,600 tokens). Each fact is
  traceable to its source chunks. The hops:
  1. the seed's directors, officers, subsidiaries (nested ones too) and named competitors;
  2. those people's other boards, and the competitors' directors;
  3. the competitors' directors' other boards, plus the countries each company reached has subsidiaries in.
- **Text-to-SQL** (`src/graphrag/text2sql.py`): the model sees the schema, the relation meanings, the 26 tickers
  and four example queries. It writes one SELECT, which runs in a read-only transaction with a 5-second
  timeout, with one retry on error. The query's first column is the answer. *Since these runs the prompt
  changed for the supply questions (see [Supply chain and geography](#supply-chain-and-geography)): it describes
  the aliases table, the supply kinds and two views, allows extra columns, and has a fifth example. One run of
  the new prompt on these 71 questions scored 0.76 (2-hop 0.97, 3-hop 0.86), against 0.70–0.74 here, so the
  change cost nothing on them.*
- **Ceiling** (`scripts/graph_ceiling.py`): a hand-written exact traversal per question type, run on the graph
  with no model. It's what a perfect query over this graph would return.

| Mode | 1-hop | Lookups | 2-hop | 3-hop | **All** | Range | Tokens / q | p50 latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hybrid RAG (baseline) | 0.93 | **1.00** | 0.79 | 0.15 | 0.67 | 0.66–0.68 | 4,688 | 3.7 s |
| Local graph search | 0.88 | 0.00 | 0.66 | 0.43 | 0.55 | 0.53–0.57 | 5,496 | 3.4 s |
| Text-to-SQL | 0.77 | 0.00 | **0.94** | **0.76** | **0.72** | 0.70–0.74 | 1,640 | 3.5 s |
| *Ceiling: exact traversal, no model* | *0.96* | *0.00* | *0.95* | *0.90* | *0.80* | – | – | – |

*1-hop* leaves out the 10 lookups (compensation consultant, proxy solicitor), which are shown on their own.

| Hops | Type | RAG | Graph search | Text-to-SQL | Ceiling |
|---:|---|---:|---:|---:|---:|
| 1 | board | 0.89 | 0.92 | 0.97 | 0.97 |
| 1 | officer | 1.00 | 0.80 | 0.37 | 0.93 |
| 1 | lookups | 1.00 | 0.00 | 0.00 | 0.00 |
| 2 | shared director | 0.57 | 0.54 | 0.91 | 0.91 |
| 2 | officer on board | 0.86 | 0.50 | 0.89 | 1.00 |
| 2 | subsidiary | 0.96 | 0.87 | 1.00 | 0.97 |
| 3 | director elsewhere + subsidiary | 0.26 | 0.58 | 0.77 | 0.90 |
| 3 | competitor's directors elsewhere | 0.00 | 0.38 | 0.91 | 0.91 |
| 3 | competitor's interlocks | 0.12 | 0.14 | 0.50 | 0.89 |

What the numbers say:

1. **The graph holds the multi-hop answers.** The ceiling is 0.95 at 2 hops and 0.90 at 3, against RAG's 0.79
   and 0.15. Every ceiling error traces back to an extraction error from phase 5 or 6: bios credited to the
   wrong person at chunk boundaries, and former seats read as current. None comes from the query.
2. **How you query the graph matters more than having it.** Text-to-SQL gets most of the way to the ceiling at 2
   and 3 hops, because Postgres does the joins exactly. Graph search hands the model the same facts and
   asks it to join them. It fails even with the answers in front of it: gold answers are in its facts 85% of
   the time. It returns people when asked for companies, counts a company's directors as its officers, and
   lists the Belgian subsidiaries next to the Dutch ones it was asked for.
3. **Text-to-SQL fails silently.** In its first run every subsidiary query ran backwards (company → subsidiary,
   though the schema says subsidiary → parent) and scored 0.00. One example query with `SUBSIDIARY_OF` fixed
   that (1.00), and that run is kept as [`results/sql_v1.md`](results/sql_v1.md). Officer questions score 0.37
   because of operator precedence: `ticker = 'LRCX' AND title ILIKE '%chief executive%' OR title ILIKE '%ceo%'`
   returns every CEO in the corpus. The query runs, so the retry never fires. It happened on 1 of 5 officer
   questions in one run and 4 of 5 in another, with no prompt change. I didn't tune the prompt further against
   the eval questions. Errors that Postgres does raise are retried: 9 questions per run needed the retry, and
   0–1 per run still failed.
4. **RAG and the graph are complementary.** RAG answers the lookups (1.00), which no relation in the schema
   covers, and the graph modes can't (0.00). Sending 1-hop questions to RAG and the rest to text-to-SQL would
   score 0.89. That assumes a router that knows the hop count, so it's an upper bound and the obvious next
   experiment. Picking the better of the two per question scores 0.92.
5. **Entity resolution matters most where names repeat.** On the exact traversal it lifts everything from 0.76 to
   0.80, board lists from 0.81 to 0.97, and 3-hop from 0.84 to 0.90. At 2 hops it's a wash, because merging
   aliases also spreads a wrong edge to every alias of that person. Through graph search the difference is
   small (0.55 against 0.53, one run without resolution), because the model's own errors are larger.
6. **Cost.** Text-to-SQL uses about a third of RAG's tokens per question (1,640 against 4,688). All three take
   about 3.5 seconds. The graph has a one-time cost: $4.55 and about 12 minutes of extraction, on top of the
   10-minute embedding both approaches need. At `gpt-4.1-mini` prices the saving per question repays the
   extraction after about 3,700 questions, before counting the accuracy gain at 2 and 3 hops. All of phase 7's
   runs cost $1.45.

## Supply chain and geography

A second question set, for the questions an investor asks of this graph: who depends on TSMC, which rivals share
a supplier, which competitors have subsidiaries in China. 31 development questions and 22 held-out ones, with a
hand-labelled answer key. Over one day the text-to-SQL score on the held-out set went from 0.41 to 0.68 (mean of
three runs, 0.65–0.74), and the graph's ceiling from 0.73 to 0.94. The held-out set was frozen and scored before
any of the changes below, and only scored, never tuned on, after.

### The answer key and the questions

[`gold/supply.csv`](gold/supply.csv) has 70 supply links from 15 companies' 10-Ks, each with the sentence that
states it: foundries, memory, assembly and test, contract manufacturers, one equipment supplier (ASML to Intel),
and the customers and distributors a filing names. Anonymous customers ("Customer A") are left out. 67 were
labelled from a keyword search of the 10-Ks; 3 were added after the supply extraction pass found them and each
was checked against its sentence (KYEC tests Lattice's wafers; Samsung and Xiaomi are Qualcomm customers). The
key is never read from the graph. Subsidiaries come from Exhibit 21 and competitors from `gold/competitors.csv`.

`scripts/make_supply_questions.py` fills the same templates twice with different companies and countries:
[`eval/supply_questions.jsonl`](eval/supply_questions.jsonl) (dev, used while fixing) and
[`eval/supply_questions_heldout.jsonl`](eval/supply_questions_heldout.jsonl) (held out). Every answer is a set
of companies with aliases ('TSMC', 'TSM'), graded by set F1.

| Hops | Type | Example | Dev | Held out |
|---:|---|---|---:|---:|
| 1 | suppliers of | Which suppliers, foundries, memory makers, contract manufacturers or assembly and test providers does NVIDIA name in its 10-K? | 7 | 2 |
| 1 | customers of a supplier | According to their filings, which companies in the corpus buy wafers, chips or services from TSMC? | 7 | 3 |
| 1 | named customers | Which customers or distributors does Lam Research name in its 10-K? | 3 | 3 |
| 1 | sells to | Which companies in the corpus name TSMC as a customer? | 3 | 3 |
| 1 | shared supplier, two countries | Which suppliers are named by both NVIDIA and Qualcomm? | 2 | 3 |
| 2 | competitors that use a supplier | Which of the companies NVIDIA names as competitors in its 10-K use TSMC? | 3 | 3 |
| 2 | competitors with a subsidiary in a country | Which of the companies Skyworks names as competitors in its 10-K have a subsidiary in China? | 3 | 3 |
| 2 | other supply + geography | Which companies in the corpus name one of NVIDIA's foundries as a customer? | 3 | 2 |

### What changed

1. **Supplier names resolve** (see [The graph](#the-graph)). TSMC was four unlisted companies; it is one listed
   company now.
2. **Supply links point one way.** The general pass writes "KLA's customer TSMC" as CUSTOMER_OF and "NVIDIA's
   foundry TSMC" as SUPPLIER_OF; both are stored as SUPPLIER_OF (supplier → customer).
3. **A second extraction pass for supply links** (`src/graphrag/extract_supply.py`, $0.39). It reads the 858
   10-K chunks that use supply words (chosen without company names) and returns links with a kind: foundry,
   memory, assembly_test, contract_manufacturer, equipment, materials, components, customer, distributor. In those
   chunks it replaces the general pass's supply links. Two rules in code: a description is not a name ("one
   direct customer", "a limited number of large customers": the prompt forbids them and the model still wrote
   them), and the company on the other side of the filer must be named in the evidence (dropped 'Customer A'
   for AMD and Broadcom, which the sentences never say). A supply link of two kinds from one passage (Samsung is
   Qualcomm's foundry and memory supplier) is two edges: the kind is part of the edge's unique key.
4. **Text-to-SQL.** The prompt describes the aliases table, the supply kinds ("suppliers" means every kind;
   never filter names on 'foundry') and two views, `supply(supplier_id, customer_id, kind)` and
   `subsidiaries(parent_id, subsidiary_id, jurisdiction)` with nesting flattened, so a query neither reads
   SUPPLIER_OF backwards nor needs a recursive CTE. It returns every column, and a query cut off at the output
   limit counts as a failed attempt instead of crashing the run.

**The graph's supply links against the key:** precision 1.00 and recall 0.99 for named companies (before the
second pass: 0.91 and 0.87). The one miss is SMIC, which makes some of Microchip's products. Six links name no
company the key can check: Intel's and Marvell's "Customer A"-style placeholders.

### Results

Mean F1. "After" is the mean of three runs, with the range of single runs; "before" is one run, regraded
against the corrected key (`scripts/regrade.py`, no model calls). RAG neither reads the graph nor changed, so its
three runs serve as both.

| Mode | Dev before | Dev after | **Held out before** | **Held out after** |
|---|---:|---:|---:|---:|
| Hybrid RAG | 0.50 (0.48–0.52) | = | 0.40 (0.40–0.40) | = |
| Local graph search | 0.52 | 0.56 (0.54–0.58) | 0.33 | 0.44 (0.42–0.44) |
| Text-to-SQL | 0.41 | 0.82 (0.78–0.87) | **0.41** | **0.68 (0.65–0.74)** |
| *Ceiling: exact traversal, no model* | *0.90* | *0.99* | *0.73* | *0.94* |

Files: `results/{baseline_k10,graph,sql}_supply.*` (dev before; RAG with `_r2`, `_r3`),
`results/graph_supply_v2*` and `results/sql_supply_v3*` (dev after), `results/*_heldout_before*` and
`results/*_heldout_after*`, `results/supply_ceiling*`. `results/sql_supply_v2.*` is the run between: kinds
described, no views (0.71). The grader accepts a name with a ticker in brackets ('NVIDIA CORP (NVDA)', graph
search's habit); it changed one graph-search question per dev run and no grade on the first 71 questions.

What the numbers say:

1. **Text-to-SQL is now the best method here, as on the 3-hop board questions**, and on the held-out set by a
   wide margin (0.68 against RAG's 0.40). Most of the gain came from the schema, not the model: describing the
   kinds took one dev run from 0.41 to 0.71, and two views with plain column names to 0.87 with no failed
   queries (0.82 over three runs).
2. **The extraction pass mattered as much as the query.** It lifted the ceiling from 0.73 to 0.94 on held-out
   questions, mostly by reading customer lists the general pass skipped (Lam Research's four significant
   customers).
3. **Held-out lags dev (0.68 against 0.82)** after the prompt was developed on dev. In the first run two
   held-out misses were the graph's (SMIC; Marvell's subsidiaries in Taiwan) and five were query errors, such as
   missing NVIDIA as an SK hynix customer, that were left untuned.
4. **Graph search gains less** (0.33 to 0.44): it hands the model the right facts (97% of 2-hop answers are in
   them) and the model still fumbles the join, as on the first question set.

Caveats: the "before" columns are single runs. The held-out questions use the same
templates as dev with different companies, so they test new instances, not new kinds of question. I knew which
links the general pass had missed when I picked held-out parameters, so the held-out ceiling's rise is less
blind than the method scores.

### The same questions with Claude Opus 5.5

The 53 supply questions rerun with `claude-opus-5-5` answering, three runs per mode, on the same graph, retrieved
passages, prompts and grader. Nothing was tuned for Claude. Mean F1, gpt-4.1-mini in brackets:

| Mode | 1 hop (36) | 2 hops (17) | Held out (22) |
|---|---:|---:|---:|
| Hybrid RAG | 0.62 (0.58) | 0.16 (0.19) | 0.43 (0.40) |
| Local graph search | 0.53 (0.59) | 0.38 (0.35) | 0.44 (0.44) |
| Text-to-SQL | **0.96** (0.75) | **0.97** (0.79) | **0.94** (0.68) |
| *Ceiling: exact traversal, no model* | *0.97* | *0.97* | *0.94* |

Not matched: Claude Opus 5.5 takes no temperature and always thinks first (effort `medium`, set in
`src/graphrag/claude.py`). gpt-4.1-mini still built the graph. All 477 answers cost about $15 at list prices.
Files: `results/*_opus55_supply*` (dev) and `results/*_opus55_heldout*`. To reproduce, with `ANTHROPIC_API_KEY` set:

```bash
OPENAI_MODEL=claude-opus-5-5 uv run python scripts/run_graph.py sql --questions supply_questions.jsonl --tag _opus55_supply
```

and the same for `graph`, for `scripts/run_baseline.py`, and for `supply_questions_heldout.jsonl`.
