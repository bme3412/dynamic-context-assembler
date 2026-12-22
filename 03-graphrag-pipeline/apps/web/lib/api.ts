// Requests go to /api on this site; next.config.ts proxies them to the Python API.
export const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export type ModeKey = "rag" | "graph" | "sql";

export interface QuestionRef {
  id: string;
  text: string;
  type: string;
  hops: number;
  label: string;
  f1: Record<ModeKey, number>;
}

export interface Meta {
  questions: QuestionRef[];
  types: { id: string; label: string; hops: number }[];
  companies: { ticker: string; name: string; key: string }[];
  stats: { chunks: number; companies: number; people: number; edges: number; by_relation: Record<string, number> };
  model: string;
  default: string;
}

export interface Node {
  key: string;
  name: string;
  kind: "person" | "company";
  corpus: boolean;
  ticker: string | null;
}

export interface Step {
  from: Node;
  rel: string;
  to: Node;
  title: string | null;
  jurisdiction: string | null;
  evidence: string;
  chunk: string;
}

export interface Path {
  answer: string;
  node: Node | null;
  path: Step[];
  context: Step[];
}

export interface Answer {
  name: string;
  correct: boolean | null; // null for a question typed in: there is no answer key
}

export interface Passage {
  id: string;
  ticker: string;
  form: string;
  section: string;
  header: string;
  text: string;
}

export interface ModeResult {
  answers: Answer[];
  missed: string[];
  f1: number | null;
  precision: number | null;
  recall: number | null;
  tokens: number;
  ms: number;
  // rag
  passages?: Passage[];
  reasoning?: string;
  // graph
  n_facts?: number;
  paths?: Path[];
  note?: string;
  // sql
  sql?: string;
  attempts?: number;
  error?: string | null;
  n_rows?: number;
}

export interface QuestionResult {
  id: string | null;
  text: string;
  type: string | null;
  label: string;
  hops: number | null;
  gold: { answers: string[]; path: string; source: string } | null;
  seeds: Node[];
  modes: Record<ModeKey, ModeResult>;
  ceiling: { answers: (Answer & { key: string })[]; paths: Path[]; f1: number; missed: string[]; applies: boolean } | null;
  cached?: boolean;
}

export interface Edge {
  rel: string;
  direction: "in" | "out";
  other: Node;
  title: string | null;
  jurisdiction: string | null;
  evidence: { text: string; chunk: string; filer: string; form: string }[];
}

export interface Entity extends Node {
  aliases: string[];
  edges: Edge[];
  n_edges: number;
}

export interface Chunk extends Passage {
  company: string;
  accession: string;
  filed: string | null;
  url: string | null;
  start: number;
  end: number;
}

export interface ModeRow {
  mode: ModeKey | "ceiling";
  label: string;
  runs: number;
  hop1: number;
  lookups: number;
  hop2: number;
  hop3: number;
  all: number;
  range?: [number, number];
  tokens?: number;
  p50_ms?: number;
  by_type: Record<string, number>;
}

export interface Comparison {
  modes: ModeRow[];
  routing: number; // mean F1 if 1-hop questions went to RAG and the rest to SQL (an oracle on hop count)
  types: { id: string; label: string; n: number; hops: number }[];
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

export const api = {
  meta: () => call<Meta>("/api/meta"),
  comparison: () => call<Comparison>("/api/comparison"),
  question: (id: string, signal?: AbortSignal) => call<QuestionResult>(`/api/question/${id}`, undefined, signal),
  ask: (text: string, signal?: AbortSignal) => call<QuestionResult>("/api/ask", { text }, signal),
  entity: (key: string) => call<Entity>(`/api/entity?key=${encodeURIComponent(key)}`),
  chunk: (id: string) => call<Chunk>(`/api/chunk/${id}`),
};

export const MODES: { key: ModeKey; label: string; short: string; blurb: string }[] = [
  {
    key: "rag",
    label: "Hybrid RAG",
    short: "RAG",
    blurb: "BM25 and dense search over 8,716 filing passages, fused; the model reads the top 10.",
  },
  {
    key: "graph",
    label: "Graph search",
    short: "Graph",
    blurb: "Finds the companies the question names, walks the graph up to 3 hops, and gives the model the facts it found.",
  },
  {
    key: "sql",
    label: "Text-to-SQL",
    short: "SQL",
    blurb: "The model writes one SQL query over the graph's entities and edges; Postgres runs it.",
  },
];

export const REL_LABEL: Record<string, string> = {
  DIRECTOR_OF: "director of",
  OFFICER_OF: "officer of",
  SUBSIDIARY_OF: "subsidiary of",
  COMPETES_WITH: "names as competitor",
  CUSTOMER_OF: "customer of",
  SUPPLIER_OF: "supplier to",
  AUDITED_BY: "audited by",
};
