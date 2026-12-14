# Build Plan: Dynamic Context Assembler

- **Working title:** Cutaway (movie research and context explorer)
- **Estimated build time:** 10–14 days, roughly 20–30 hours
- **Primary objective:** learn context engineering by building an application that makes context engineering visible, interactive and measurable.

The plan is a hands-on curriculum. Each phase introduces a concept, requires implementing it, and produces something you can interact with.

## 1. The finished product

A movie research application built on CRAG data, with two connected modes.

### Application Mode

A user can ask questions such as:

- Which movie won Best Visual Effects in 2021?
- Which films were nominated alongside it?
- Which animated films won consecutive Oscars for the same studio?
- Which Academy Awards did The Color Purple win?

The application responds with structured answers, supporting evidence and citations.

### Explore Mode

A toggle reveals the underlying request lifecycle.

```mermaid
flowchart TD
    Q[User question] --> A[Query analysis]
    A --> R[Document retrieval]
    A --> T[Tool selection]
    S[System instructions] --> C[Dynamic Context Assembler]
    R --> C
    T --> C
    C --> V[Token budget validation]
    V --> M[Assembled model request]
    M --> L[LLM response]
    L --> E[Evaluation and metrics]
```

Each stage is inspectable. Users can modify parameters, replay requests and observe the consequences.

## 2. Technical scope

The technology stays familiar so the learning is concentrated on context engineering.

| Layer | Technology |
|---|---|
| Frontend | Next.js, TypeScript, Tailwind |
| UI components | shadcn/ui |
| Visualizations | D3.js or Recharts |
| Backend | Python, FastAPI |
| Database | SQLite |
| Data processing | Python, pandas |
| Tokenization | tiktoken |
| Initial retrieval | BM25 |
| LLM | One model through the OpenAI API |
| Testing | pytest |
| Evaluation | Custom Python evaluation harness |

### Deliberately excluded from V1

- LangChain
- LlamaIndex
- Vector databases
- Embeddings
- Multi-agent orchestration
- Authentication
- Live web search
- Persistent conversational memory

The context assembly logic is implemented directly in Python. Understanding those mechanics is the purpose of the exercise.

## 3. Dataset strategy

### Primary: Quivr/CRAG

609 movie questions were identified, including 137 that explicitly reference the Academy Awards.

### Secondary: Oscar Award Winners

2,487 records covering 97 ceremony years, with award categories, winners and nominees.

### How the datasets complement each other

| Data | Source | Purpose |
|---|---|---|
| User questions | CRAG | Application inputs |
| Correct answers | CRAG | Evaluation |
| Archived webpages | CRAG | Unstructured retrieval |
| Page titles and URLs | CRAG | Citations |
| Award winners | Oscar dataset | Structured tool calls |
| Award nominees | Oscar dataset | Structured tool calls |
| Tool schemas | Self-authored | Context budgeting |
| System instructions | Self-authored | Context budgeting |

### Initial evaluation dataset

Curate 30 questions.

| Question type | Target count |
|---|---|
| Simple factual lookup | 10 |
| Comparison | 5 |
| Multi-hop | 5 |
| Aggregation | 5 |
| False premise | 5 |
| **Total** | **30** |

These are target allocations, subject to manual validation of the available questions and evidence.

Reserve 10 questions as a held-out evaluation set. Keep reference answers entirely separate from the inference pipeline.

## 4. The eight-phase build plan

### Phase 1: Data ingestion and exploration

**Estimated time:** 2–3 hours

**Learn**

- Dataset schemas
- Structured versus unstructured data
- Document preprocessing
- Data provenance
- Ground-truth evaluation

**Build**

- Download the CRAG question index.
- Filter for movie-related questions.
- Select the initial evaluation subset.
- Download the corresponding archived webpages.
- Extract readable text from HTML.
- Import Oscar records.
- Store everything locally.

**Initial database structure**

| Table | Contents |
|---|---|
| `questions` | Question, category, query timestamp |
| `documents` | URL, title, raw HTML, cleaned text |
| `question_documents` | Relationships between questions and documents |
| `awards` | Ceremony year, category, winner, nominees |
| `evaluation_labels` | Expected answers and supporting evidence |
| `runs` | Execution history and configuration |
| `context_items` | Individual context selection decisions |

**Interactive component**

A simple dataset explorer where you can select a question and inspect its associated documents.

**Completion criteria**

You can select one question and see all five retrieved documents, their contents and their source metadata. No LLM calls yet.

### Phase 2: Tokenization and context measurement

**Estimated time:** 2 hours

This is where the context engineering education begins.

**Learn**

- What tokens represent
- How tokenization differs from word counting
- Context window limits
- Input versus output tokens
- Serialization overhead
- Token efficiency

**Build**

A reusable token-counting module that measures:

- System prompts
- User messages
- Retrieved documents
- Tool schemas
- Tool results
- Complete serialized requests

**Interactive component: Token Inspector**

Select a document and see:

- Character count
- Word count
- Token count
- Percentage of context window consumed
- Individual token boundaries

Include an editable text field so users can experiment with different content.

**Experiment**

Tokenize the same document in different representations.

| Representation | What you investigate |
|---|---|
| Raw HTML | Markup overhead |
| Cleaned text | Preprocessing benefits |
| Markdown | Formatting efficiency |
| JSON | Serialization overhead |
| Extracted paragraphs | Relevant content density |

**Completion criteria**

You understand exactly how much context each input consumes before invoking an LLM.

### Phase 3: Build the naive baseline

**Estimated time:** 2 hours

Before optimizing anything, establish a baseline.

**Learn**

- Prompt construction
- Model request formatting
- Context overflow
- Output token reservations
- Latency measurement

**Build**

A deliberately simple pipeline that:

1. Receives a question.
2. Retrieves all associated documents.
3. Includes the complete system prompt.
4. Assembles the request.
5. Counts tokens.
6. Calls the model if the request fits.
7. Records the result.

**Interactive component: Request Inspector**

Show the complete request being prepared for the model, including the contribution of each component.

**Experiment**

Run one question against four artificial context limits.

| Context limit | Investigation |
|---|---|
| 2,048 | Severe constraints |
| 4,096 | Moderate constraints |
| 8,192 | Increased flexibility |
| 32,768 | Baseline headroom |

The underlying model supports a larger context window. The middleware imposes these experimental limits.

**Completion criteria**

You have a functioning question-answering application and can demonstrate where naive context assembly breaks down.

### Phase 4: Document retrieval and ranking

**Estimated time:** 3–4 hours

**Learn**

- Information retrieval
- BM25
- Document chunking
- Relevance scoring
- Top-K retrieval
- Redundancy
- Relevance per token

**Build**

Introduce increasingly sophisticated document selection strategies.

| Strategy | Selection method |
|---|---|
| First-K | Original document order |
| BM25 | Keyword relevance |
| Shortest-first | Lowest token cost |
| Relevance density | Relevance divided by token cost |
| Diversity-aware | Penalize overlapping content |

Start with the five documents associated with each CRAG question. Later, combine documents into a shared searchable corpus to make retrieval more realistic.

**Interactive component: Retrieval Inspector**

Each candidate document displays its relevance score, token count and selection status.

Illustrative example:

| Document | Relevance | Tokens | Decision |
|---|---|---|---|
| Tenet wins Visual Effects | 0.96 | 1,524 | Included |
| Historical Oscar winners | 0.81 | 4,889 | Too large |
| Oscar predictions | 0.54 | 2,723 | Excluded |
| Dune wins Visual Effects | 0.42 | 1,604 | Wrong year |
| 2022 nominations | 0.31 | 5,982 | Excluded |

The user can change the ranking strategy and immediately see how the selected context changes.

**Completion criteria**

You can explain why the highest-ranked document might be a poor use of a limited token budget.

### Phase 5: Tool schemas and dynamic tool selection

**Estimated time:** 3 hours

**Learn**

- Function calling
- JSON Schema
- Tool descriptions
- Tool routing
- Schema overhead
- Multi-step context consumption

**Build**

Start with five functional tools.

| Tool | Function |
|---|---|
| `get_award_winner` | Retrieve a winner by year and category |
| `get_nominees` | Retrieve nominees by year and category |
| `get_film_awards` | Retrieve awards associated with a film |
| `get_category_history` | Retrieve winners across multiple years |
| `search_documents` | Search archived evidence |

Each tool has:

- A name
- A description
- A parameter schema
- A Python implementation
- A measured token cost

**Interactive component: Tool Registry**

Users can enable or disable tools, expand their schemas and observe their token costs.

**Experiment**

Compare three approaches.

- Include every tool.
- Include tools using deterministic routing rules.
- Include tools ranked by their relevance to the question.

Also demonstrate what happens after a tool executes. Its returned data consumes additional context and requires another assembly decision.

**Completion criteria**

You can dynamically select appropriate tools and measure the token savings without breaking the model's ability to answer.

### Phase 6: The Dynamic Context Assembler

**Estimated time:** 4–5 hours

This is the centerpiece of the project. Everything built previously feeds into this module.

#### 6.1 Define the available budget

The fundamental constraint is:

$$
T_{\text{system}} + T_{\text{user}} + T_{\text{documents}} + T_{\text{tools}} + T_{\text{history}} + T_{\text{overhead}} + T_{\text{output}} \leq T_{\text{window}}
$$

For example:

| Component | Tokens |
|---|---|
| Total context window | 8,192 |
| Reserved output | −1,024 |
| Mandatory system instructions | −600 |
| User query | −100 |
| Estimated formatting overhead | −100 |
| **Available discretionary budget** | **6,368** |

The assembler determines how to allocate the remaining 6,368 tokens.

#### 6.2 Introduce a common context item

Every optional component is represented using a consistent structure.

| Property | Purpose |
|---|---|
| `id` | Unique identifier |
| `type` | Document, instruction, tool or history |
| `content` | Actual payload |
| `token_count` | Measured token cost |
| `relevance_score` | Estimated usefulness |
| `priority` | Relative importance |
| `required` | Whether exclusion is permitted |
| `source` | Provenance |
| `dependencies` | Other required components |

This allows documents, tool schemas and optional instructions to participate in the same allocation process.

#### 6.3 Implement four allocation strategies

Build these sequentially.

| Strategy | Concept | Difficulty |
|---|---|---|
| Fixed allocation | Predetermined budgets per component | Easy |
| Priority allocation | Higher-priority items admitted first | Easy |
| Relevance per token | Maximize estimated usefulness per token | Intermediate |
| Knapsack optimization | Optimize combinations under a capacity constraint | Advanced |

The final strategy is the 0/1 knapsack problem:

$$
\max \sum_{i=1}^{n} v_i x_i \quad \text{subject to} \quad \sum_{i=1}^{n} t_i x_i \leq B
$$

Where:

- $v_i$ is estimated usefulness.
- $t_i$ is token cost.
- $B$ is available capacity.
- $x_i \in \{0, 1\}$ determines whether an item is selected.

The interesting engineering challenge is assigning comparable usefulness scores to fundamentally different context components.

#### 6.4 Build a strict validation layer

The assembler must guarantee that:

- Mandatory instructions are preserved.
- Selected tool schemas remain complete and valid.
- Output capacity is reserved.
- Tool results are accounted for on subsequent requests.
- The complete assembled request is recounted.
- Oversized requests fail explicitly if mandatory content cannot fit.

The token guarantee must be defined against the actual model-specific serialization and counting method. Estimated overhead alone is insufficient for strict enforcement.

#### 6.5 Record every decision

The assembler produces two outputs.

1. The final model request.
2. A structured decision trace explaining its construction.

Example decision trace:

| Context item | Tokens | Status | Reason |
|---|---|---|---|
| Core instructions | 420 | Included | Mandatory |
| Citation instructions | 120 | Included | Required |
| Detailed formatting examples | 350 | Excluded | Low priority |
| Document A | 1,520 | Included | High relevance |
| Document B | 2,100 | Included | Supporting evidence |
| Document C | 3,800 | Excluded | Insufficient capacity |
| Award lookup tool | 180 | Included | Relevant capability |
| Nominee lookup tool | 210 | Excluded | Irrelevant capability |

These are inspectable software decisions. The interface does not require access to the model's private reasoning.

### Phase 7: Interactive educational experience

**Estimated time:** 4–5 hours

This is where the project becomes distinctive. Explore Mode has five interactive views.

| View | Educational purpose |
|---|---|
| Token Inspector | Understand how text becomes tokens |
| Retrieval Inspector | Understand how evidence is ranked |
| Tool Registry | Understand schema costs |
| Context Window | Understand allocation decisions |
| Run Comparison | Understand consequences and trade-offs |

**The most important interaction**

A user should be able to:

1. Ask a question in Application Mode.
2. Toggle Explore Mode.
3. Inspect the original context allocation.
4. Reduce the token budget.
5. Watch documents and tools disappear.
6. Change allocation strategies.
7. Regenerate the answer.
8. Compare the outcome against the original execution.

**Guided learning experiments**

A handful of preconfigured exercises.

| Experiment | Objective |
|---|---|
| The shrinking window | Preserve accuracy while reducing available context |
| The expensive tool | Identify unnecessary schema overhead |
| The misleading document | Remove a highly ranked but incorrect source |
| The missing evidence | Observe the consequence of excluding a necessary passage |
| The impossible budget | Understand failure when mandatory content exceeds capacity |
| The optimal allocation | Compare greedy selection against knapsack optimization |

Each exercise contains a short conceptual explanation, interactive controls and a measurable outcome.

### Phase 8: Evaluation and GitHub presentation

**Estimated time:** 3 hours

**Evaluation matrix**

Run each of the 30 questions against four selection strategies and three budgets: 30 × 4 × 3 = 360 evaluation cases.

Start with offline evaluation of the assembled context. Run model-based evaluation separately to control API costs.

**Metrics**

| Metric | What it measures |
|---|---|
| Answer accuracy | Whether the answer is correct |
| Evidence recall | Whether necessary evidence survived selection |
| Tool recall | Whether required tools remained available |
| Budget compliance | Whether requests stayed within limits |
| Token utilization | Percentage of available capacity consumed |
| Token reduction | Savings relative to baseline |
| Assembly latency | Middleware processing time |
| End-to-end latency | Total request duration |
| Cost per correct answer | Economic efficiency |
| Abstention accuracy | Handling of unanswerable or false-premise questions |

**Desired results visualization**

The headline chart for the README shows answer accuracy as a function of available context budget, with one line per allocation strategy. It answers whether more sophisticated context management produces better answers under tighter constraints.

Do not assume the more sophisticated algorithm wins. Discovering where and why a simpler approach performs better is valuable engineering work.

## 5. Repository structure

```
01-context-assembler/
├── apps/
│   ├── web/                    # Next.js frontend
│   └── api/                    # FastAPI backend
├── src/
│   ├── context_assembler/      # reusable middleware, no movie knowledge
│   │   ├── assembler.py
│   │   ├── budget.py
│   │   ├── policies.py
│   │   ├── strategies.py
│   │   ├── validation.py
│   │   ├── trace.py
│   │   └── tokenization.py
│   └── movies/                 # everything specific to this dataset
│       ├── ingestion/
│       ├── retrieval/
│       ├── tools/
│       └── evaluation/
├── experiments/
├── notebooks/
├── tests/
├── docs/
│   ├── concepts/
│   ├── architecture/
│   └── decisions/
├── scripts/
├── Cutaway.html                # static mockup of the target UI
├── build-plan.md
└── README.md
```

Keep the reusable context middleware independent from the movie-specific application. Replacing the movie dataset should not require rewriting the assembler.

## 6. Suggested 14-day schedule

| Day | Focus | Deliverable |
|---|---|---|
| 1 | CRAG dataset exploration | Data exploration notebook |
| 2 | HTML extraction and normalization | Local database |
| 3 | Tokenization | Token inspector |
| 4 | Model requests | Naive baseline |
| 5 | Application frontend | Working movie Q&A |
| 6 | BM25 and chunking | Ranked retrieval |
| 7 | Tool schemas | Five functional tools |
| 8 | Token budgeting | Fixed allocation strategy |
| 9 | Dynamic selection | Priority and relevance strategies |
| 10 | Optimization | Knapsack implementation |
| 11 | Observability | Complete decision traces |
| 12 | Explore Mode | Interactive educational interface |
| 13 | Evaluation | Benchmark results |
| 14 | Documentation | GitHub-ready project |

## 7. Where to start

Day 1 is entirely dedicated to understanding CRAG. Before implementing any middleware, answer these questions:

- What does an individual CRAG record look like?
- How are questions associated with retrieved documents?
- How much of each document is useful content?
- How many tokens does each webpage contain?
- How frequently is the correct answer present in the retrieved evidence?
- How often do multiple documents contain contradictory information?
- How much content is duplicated across documents?
- Which questions can be answered exclusively through a structured tool?
- Which questions require both structured and unstructured information?

The first deliverable is an exploratory notebook that quantifies the underlying problem.

The guiding principle throughout: encounter the engineering problem before implementing its solution. That builds a deeper understanding of why each component exists, and makes each decision defensible in an Applied AI Engineering interview.
