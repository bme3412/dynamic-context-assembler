// Requests go to /api on this site; next.config.ts proxies them to the Python API.
export const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export type StrategyId = "order" | "bm25" | "density" | "knap";

export interface Settings {
  budget: number;
  reserve: number;
  strategy: StrategyId;
  unit: "page" | "passage";
  tools: "all" | "routed" | "none";
  dedupe: boolean;
  style: boolean;
  off: string[];
  pin: string[];
}

export type QuestionRef = { index: number } | { text: string };

export interface Meta {
  questions: { index: number; q: string; kind: string }[];
  strategies: { id: StrategyId; name: string; desc: string }[];
  budgets: number[];
  stats: { movieQuestions: number; oscarQuestions: number; awardRows: number };
  llm: { available: boolean; model: string };
  defaults: Settings;
}

export interface Entry {
  id: string;
  cat: "prompt" | "reply" | "tool" | "doc";
  name: string;
  sub: string;
  n: number;
  score: number;
  keep: boolean;
  reason: string;
  fixed: boolean;
  meta: {
    text?: string;
    schema?: { name: string; description: string; parameters: unknown };
    why?: string;
    di?: number;
    pi?: number;
    key?: string;
    title?: string;
    site?: string;
    dup?: boolean;
    empty?: boolean;
    label?: number;
  };
}

export interface Hit {
  id: string;
  di: number;
  pi: number;
  title: string;
  site: string;
  excerpt: string;
}

export interface ToolCall {
  tool: string;
  args: Record<string, unknown>;
  result: unknown;
  n: number;
}

export interface Evaluation {
  verdict: "docs" | "tool" | "none" | "fail";
  facts: { label: string; tool: string | null; re: string | null; hit: Hit | null; available: boolean; how: "docs" | "tool" | "none" }[];
  risks: { label: string; answer: string; re: string; hit: Hit }[];
  recall: number | null;
  calls: ToolCall[];
  callTokens: number;
  callsFit: boolean;
}

export interface CompareRow {
  id: StrategyId;
  name: string;
  docTokens: number;
  kept: number;
  total: number;
  recall: number | null;
  verdict: Evaluation["verdict"] | null;
  risk: boolean;
}

export interface Assembled {
  question: {
    index: number | null;
    text: string;
    kind: string;
    reference: string | null;
    cragType: string | null;
    cragAnswer: string | null;
    queryTime: string | null;
    terms: string[];
    docs: string[];
    calls: ToolCall[];
    facts: { re: string | null }[];
    distractors: { re: string }[];
  };
  entries: Entry[];
  budget: number;
  used: number;
  free: number;
  failed: boolean;
  requiredTotal: number;
  counts: { prompt: number; tool: number; doc: number; reply: number };
  serialized: { counted: number; recount: number; fits: boolean };
  evaluation: Evaluation | null;
  lesson: string;
  compare: CompareRow[];
}

export interface ModelStep {
  estimated_input: number;
  input_tokens: number;
  output_tokens: number;
  ms: number;
  finish: string;
  calls: { tool: string; args: Record<string, unknown>; tokens: number; fits: boolean; result: unknown }[];
}

export interface ModelAnswer {
  answer?: string;
  error?: string;
  steps?: ModelStep[];
  model?: string;
  ms?: number;
  input_tokens?: number;
  output_tokens?: number;
  truncated?: boolean;
  cached?: boolean;
}

export interface Doc {
  key: string;
  title: string;
  url: string;
  site: string;
  htmlTokens: number;
  n: number;
  passages: [string, number, string][];
}

export interface Sweep {
  budgets: number[];
  series: { id: StrategyId; name: string; points: { budget: number; recall: number; answerable: number }[] }[];
  scored: number;
  questions: number;
}

export interface TableInfo {
  name: string;
  rows: number;
  scoped: boolean;
  note: string;
}

export type Cell = string | number | boolean | null;

export interface Table {
  name: string;
  note: string;
  scoped: boolean;
  cols: string[];
  dtypes: string[];
  total: number;
  index: number[];
  rows: Cell[][];
}

export interface Explainer {
  window: { budget: number; question: string; found: { index: number; q: string; tokens: number }[] };
  token: { sentence: string; pieces: string[]; words: number; site: string };
  cleaning: {
    page: { title: string; site: string; html: number; text: number; passages: number };
    all: { pages: number; html: number; text: number; empty: number };
  };
  anatomy: { budget: number; reply: number; fixed: number; tools: number; room: number; docs: number; free: number; segments: { cat: Entry["cat"]; n: number; name: string }[] };
  scores: { question: string; terms: string[]; pages: { title: string; site: string; score: number; n: number; keep: boolean; snippet: string; misleading: boolean }[] };
  methods: {
    question: string;
    budget: number;
    room: number;
    methods: { id: StrategyId; name: string; desc: string; docTokens: number; docs: { title: string; site: string; n: number; keep: boolean; dup: boolean; reason: string }[] }[];
  };
  passages: { title: string; site: string; whole: number; wholeKept: boolean; room: number; parts: { n: number; keep: boolean; score: number }[]; total: number; median: number };
  tools: {
    question: string;
    reference: string;
    noPageAnswers: number;
    needsTool: number;
    questions: number;
    schemaTokens: number;
    facts: { label: string; how: "docs" | "tool" | "none" }[];
    request1: number;
    call: ToolCall;
  };
  outcome: { sweep: Sweep; results: number; duplicates: number; empty: number; misleading: { question: string; reference: string; answer: string; excerpt: string; title: string; re: string } };
}

export interface AgentItem {
  cat: "prompt" | "tool" | "doc" | "turn" | "result";
  label: string;
  n: number;
  state: "kept" | "new" | "cleared";
  was?: number;
}

export interface AgentStep {
  step: number;
  items: AgentItem[];
  estimated: number;
  input_tokens: number;
  cached_tokens: number;
  output_tokens: number;
  ms: number;
  calls: { tool: string; args: Record<string, unknown>; tokens: number; summary: string }[];
}

export interface AgentRun {
  question: number;
  policy: string;
  model: string;
  steps: AgentStep[];
  input_tokens: number;
  cached_tokens: number;
  output_tokens: number;
  peak: number;
  ms: number;
  answer?: string;
  error?: string;
  matches?: boolean;
  right?: number[];
  of?: number;
  note?: string;
}

export interface AgentRuns {
  recorded: string;
  graded: string;
  budget: number;
  reserve: number;
  policies: { id: string; name: string; blurb: string }[];
  corpus: { pages: number; tokens: number };
  questions: { index: number; q: string; kind: string; reference: string; found: { pages: number; tokens: number } }[];
  runs: AgentRun[];
}

async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(API + path, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  if (!response.ok) {
    const detail = await response.json().then((d) => d.detail).catch(() => null);
    throw new Error(typeof detail === "string" ? detail : `The API returned ${response.status}.`);
  }
  return response.json();
}

const docCache = new Map<string, Promise<Doc>>();

export const api = {
  meta: () => call<Meta>("/api/meta"),
  assemble: (question: QuestionRef, settings: Settings, signal?: AbortSignal) =>
    call<Assembled>("/api/assemble", { question, settings }, signal),
  request: (question: QuestionRef, settings: Settings, full: boolean) =>
    call<{ request: unknown; counted: number; recount: number }>("/api/request", { question, settings, full }),
  answer: (question: QuestionRef, settings: Settings, signal?: AbortSignal) =>
    call<ModelAnswer>("/api/answer", { question, settings }, signal),
  sweep: (settings: Settings) => call<Sweep>("/api/sweep", settings),
  doc: (key: string) => {
    if (!docCache.has(key)) docCache.set(key, call<Doc>("/api/docs/" + key));
    return docCache.get(key)!;
  },
  explainer: () => call<Explainer>("/api/explainer"),
  agent: () => call<AgentRuns>("/api/agent"),
  tables: () => call<TableInfo[]>("/api/tables"),
  table: (name: string, question: number | null) =>
    call<Table>("/api/tables/" + name + (question === null ? "" : "?question=" + question)),
};
