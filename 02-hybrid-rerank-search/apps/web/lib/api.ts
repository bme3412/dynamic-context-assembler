// Requests go to /api on this site; next.config.ts proxies them to the Python API.
export const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export type Mode = "bm25" | "dense" | "hybrid" | "pg_fts";
export type StageKey = "bm25" | "pg_fts" | "dense" | "fusion" | "rerank";
export type QueryRef = { id: string } | { text: string };

/** How the page talks about the dataset: "answer"/"answers", "question"/"questions", and so on. */
export interface Dataset {
  id: string;
  label: string;
  corpus: string;
  doc: string;
  docs: string;
  query: string;
  queries: string;
  about: string;
  credit: string;
}

export interface Meta {
  dataset: Dataset;
  documents: number;
  queries: { id: string; text: string; relevant: number }[];
  modes: { id: Mode; label: string }[];
  depths: number[];
  defaults: { mode: Mode; depth: number; query: string };
  models: { embed: string; rerank: string };
  candidates: number;
  rrfK: number;
  device: string;
}

export interface Metrics {
  ndcg10: number;
  recall10: number;
  recall100: number;
}

export interface Stage {
  key: StageKey;
  label: string;
  ms: number;
  hits: { id: string; score: number }[];
  metrics: Metrics | null;
}

export interface Doc {
  title: string; // the document's title, or its opening words when it has none
  snip: string; // the text that follows the title
  text: string; // the full text
  titled: boolean;
  match: string[]; // words in the document that share a stem with the query
}

export interface SearchResult {
  query: { id: string | null; text: string; relevant: string[] | null; terms: string[] };
  mode: Mode;
  depth: number;
  pipeline: string;
  stages: Stage[];
  final: { id: string; score: number }[];
  totalMs: number;
  docs: Record<string, Doc>;
  cached: boolean;
}

export interface BenchRow {
  config: string;
  ndcg10: number;
  mrr10: number;
  recall10: number;
  recall100: number;
  p50_ms: number;
  p95_ms: number;
  stage_ms: Partial<Record<StageKey, number>>;
}

export interface Benchmark {
  dataset: string;
  queries: number;
  queries_total?: number; // the full test set, when the eval ran on a subset
  documents: number;
  settings: { embed_model: string; rerank_model: string; candidates_per_retriever: number; rerank_depth: number; rrf_k: number; hnsw_ef_search: number };
  machine: string;
  ablation: BenchRow[];
  rerank_depth_sweep: BenchRow[];
  complementarity_top100: { both: number; only_bm25: number; only_dense: number; neither: number };
  hnsw_recall_at_100: number;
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
  search: (query: QueryRef, mode: Mode, depth: number, signal?: AbortSignal) =>
    call<SearchResult>("/api/search", { query, mode, depth }, signal),
  benchmark: () => call<Benchmark>("/api/benchmark"),
};
