// Requests go to /api on this site; next.config.ts proxies them to the Python API.
export const API = process.env.NEXT_PUBLIC_API_URL ?? "";

/** The stored-answers demo: built with NEXT_PUBLIC_STATIC=1, it reads the JSON that
 * scripts/export_static.py wrote to public/data instead of calling the API, and can't answer new questions. */
export const STATIC = process.env.NEXT_PUBLIC_STATIC === "1";

/** File name of an entity in the static export: the first 16 hex digits of SHA-1 of its key (as in Python). */
async function entityFile(key: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-1", new TextEncoder().encode(key));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("").slice(0, 16);
}

async function fromStatic<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(path, { signal });
  if (!response.ok) throw new Error(`This item isn’t in the stored demo (${response.status}).`);
  return response.json();
}

export type ModeKey = "rag" | "graph" | "sql";

export interface QuestionRef {
  id: string;
  text: string;
  type: string;
  hops: number;
  label: string;
  /** "boards": the first 71 questions; "supply": supply chain and geography (dev, or held out). */
  set: QuestionSet;
  heldout: boolean;
  f1: Record<ModeKey, number>;
}

export type QuestionSet = "boards" | "supply";
export const SETS: { key: QuestionSet; label: string }[] = [
  { key: "boards", label: "Boards and subsidiaries" },
  { key: "supply", label: "Supply chain and geography" },
];

export interface Meta {
  questions: QuestionRef[];
  types: { id: string; label: string; hops: number; set: QuestionSet }[];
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
  /** Every column the query returned; the first is the graded answer. Absent from runs saved before columns were kept. */
  columns?: string[];
  rows?: (string | number | boolean | null)[][];
}

export interface ChainLink {
  rel: string;
  dir: "forward" | "back";
  evidence: string;
  chunk: string;
  title: string | null;
  jurisdiction: string | null;
}

export type Segment = { node: Node } | { link: ChainLink } | { gap: true };

export interface QuestionResult {
  id: string | null;
  text: string;
  type: string | null;
  label: string;
  hops: number | null;
  set?: QuestionSet;
  heldout?: boolean;
  gold: { answers: string[]; path: string; source: string } | null;
  seeds: Node[];
  modes: Record<ModeKey, ModeResult>;
  ceiling: { answers: (Answer & { key: string })[]; paths: Path[]; f1: number; missed: string[]; applies: boolean } | null;
  chains: { answer: string; correct: boolean; segments: Segment[] }[];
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
  supply: SupplyComparison;
}

/** The supply and geography questions: dev and held out, each the mean over the stored runs. */
export interface SupplyRow {
  mode: ModeKey | "ceiling";
  label: string;
  runs: number;
  dev: number;
  heldout: number;
  hop1: number;
  hop2: number;
  heldout_range?: [number, number];
  by_type: Record<string, number>;
}

export interface SupplyComparison {
  modes: SupplyRow[];
  types: { id: string; label: string; n: number; hops: number }[];
  n_dev: number;
  n_heldout: number;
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

export const api = STATIC
  ? {
      meta: () => fromStatic<Meta>("/data/meta.json"),
      comparison: () => fromStatic<Comparison>("/data/comparison.json"),
      question: (id: string, signal?: AbortSignal) => fromStatic<QuestionResult>(`/data/question/${id}.json`, signal),
      ask: (): Promise<QuestionResult> => Promise.reject(new Error("Live questions need the API, which this demo doesn’t run.")),
      entity: async (key: string) => fromStatic<Entity>(`/data/entity/${await entityFile(key)}.json`),
      chunk: (id: string) => fromStatic<Chunk>(`/data/chunk/${id}.json`),
    }
  : {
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
    label: "Search the filings",
    short: "Text",
    blurb: "Finds the 10 passages of the filings that best match the question (by words and by meaning); the model answers from them alone.",
  },
  {
    key: "graph",
    label: "Walk the graph",
    short: "Graph",
    blurb: "Starts at the companies the question names, collects every fact within 3 links, and gives the model those facts.",
  },
  {
    key: "sql",
    label: "Query the graph (SQL)",
    short: "SQL",
    blurb: "The model writes one database query over the graph’s people, companies and relations; Postgres runs it.",
  },
];

export const PERFECT = "Perfect query";

export const REL_LABEL: Record<string, string> = {
  DIRECTOR_OF: "director of",
  OFFICER_OF: "officer of",
  SUBSIDIARY_OF: "subsidiary of",
  COMPETES_WITH: "names as competitor",
  CUSTOMER_OF: "customer of",
  SUPPLIER_OF: "supplier to",
  AUDITED_BY: "audited by",
};
