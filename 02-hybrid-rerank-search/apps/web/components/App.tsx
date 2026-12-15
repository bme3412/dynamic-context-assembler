"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type Meta, type Mode, type QueryRef, type SearchResult } from "@/lib/api";
import { fmt } from "@/lib/text";
import AskBox from "./AskBox";
import Reader from "./Reader";
import Results from "./Results";
import StageColumns from "./StageColumns";
import Timing from "./Timing";

const MODE_HELP: Record<Mode, string> = {
  bm25: "Matches the words of the query, weighted by how rare each word is across all abstracts.",
  dense: "Embeds the query as a vector and finds the nearest abstracts in pgvector, so it matches meaning rather than words.",
  hybrid: "Runs BM25 and dense search, then merges the two ranked lists with reciprocal rank fusion.",
  pg_fts: "Postgres's built-in full-text search, ranked by ts_rank_cd. It is not BM25: every word counts the same however common it is.",
};

function Step({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <section className="step">
      <div className="steph">
        <span className="stepn">{n}</span>
        <h2>{title}</h2>
      </div>
      {children}
    </section>
  );
}

function Pipeline({ mode, depth }: { mode: Mode; depth: number }) {
  const first = mode === "hybrid" ? (["bm25", "dense"] as const) : ([mode] as const);
  const label = { bm25: "BM25", dense: "Dense", pg_fts: "Postgres FTS" } as const;
  return (
    <div className="pipe" aria-label="The stages this search runs">
      {first.map((k) => (
        <span key={k}>
          <i className={"c-" + k} />
          {label[k]}
        </span>
      ))}
      <b>→</b>
      <span className={mode === "hybrid" ? "" : "off"}>
        <i className="c-fusion" />
        RRF
      </span>
      <b>→</b>
      <span className={depth ? "" : "off"}>
        <i className="c-rerank" />
        Cross-encoder{depth ? ` top ${depth}` : ""}
      </span>
      <b>→</b>
      <span>Top 10</span>
    </div>
  );
}

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [down, setDown] = useState(false);
  const [query, setQuery] = useState<QueryRef | null>(null);
  const [mode, setMode] = useState<Mode>("hybrid");
  const [depth, setDepth] = useState(50);
  const [result, setResult] = useState<SearchResult | null>(null);
  const [doneKey, setDoneKey] = useState(""); // the search the shown result or error belongs to
  const [error, setError] = useState("");
  const [reading, setReading] = useState<string | null>(null);

  useEffect(() => {
    api.meta().then(
      (m) => {
        // A link such as /?q=1&mode=bm25&depth=0 opens a specific search.
        const p = new URLSearchParams(window.location.search);
        const q = p.get("q");
        const t = p.get("text");
        const md = p.get("mode");
        const d = Number(p.get("depth"));
        setMeta(m);
        setMode(m.modes.some((x) => x.id === md) ? (md as Mode) : m.defaults.mode);
        setDepth(p.has("depth") && m.depths.includes(d) ? d : m.defaults.depth);
        setQuery(t ? { text: t } : q && m.queries.some((x) => x.id === q) ? { id: q } : { id: m.defaults.query });
      },
      () => setDown(true),
    );
  }, []);

  // Search again whenever the query or a setting changes, and keep the URL in step.
  useEffect(() => {
    if (!query) return;
    const abort = new AbortController();
    const k = JSON.stringify([query, mode, depth]);
    api.search(query, mode, depth, abort.signal).then(
      (r) => {
        setResult(r);
        setError("");
        setDoneKey(k);
      },
      (e) => {
        if (e.name === "AbortError") return;
        setError(e.message);
        setDoneKey(k);
      },
    );
    const p = new URLSearchParams();
    if ("id" in query) p.set("q", query.id);
    else p.set("text", query.text);
    p.set("mode", mode);
    p.set("depth", String(depth));
    window.history.replaceState(null, "", window.location.pathname + "?" + p.toString());
    return () => abort.abort();
  }, [query, mode, depth]);

  if (down)
    return (
      <div className="page">
        <h1 className="title">Hybrid Reranking Search</h1>
        <p className="notice err">
          The API is not reachable at localhost:8002. Start it with <span className="mono">uv run uvicorn apps.api.main:app --port 8002</span> and reload.
        </p>
      </div>
    );
  if (!meta || !query) return <div className="page" />;

  const loading = doneKey !== JSON.stringify([query, mode, depth]);
  const current = "text" in query ? query.text : (meta.queries.find((q) => q.id === query.id)?.text ?? "");
  const sample = "id" in query ? meta.queries.find((q) => q.id === query.id) : undefined;

  return (
    <div className="page wide">
      <header>
        <div className="spread">
          <h1 className="title">Hybrid Reranking Search</h1>
          <span className="toplinks">
            <Link className="link" href="/benchmark">
              Benchmark
            </Link>
          </span>
        </div>
        <p className="lede">
          A search over {fmt(meta.documents)} scientific abstracts, built in stages. Lexical search (BM25) matches the words you typed. Dense search matches meaning. Fusion merges the two lists, and a cross-encoder rereads the
          shortlist and reorders it. Every stage&apos;s list and its cost are shown.
        </p>
        <p className="lede">
          The sample queries are the {meta.queries.length} test claims from SciFact, a public benchmark. Each one is labelled with the abstracts that support or contradict it, so you can see which stage found the right ones.
        </p>
      </header>

      <div className="split">
        <aside className="controls" aria-label="Settings">
          <Step n={1} title="Query">
            <AskBox meta={meta} current={current} onAsk={(q) => (setQuery(q), setReading(null))} />
            <p className="caption">
              {sample
                ? `Sample claim ${sample.id}: ${sample.relevant} labelled ${sample.relevant === 1 ? "abstract" : "abstracts"}. Select the box to pick another or type your own.`
                : "Your own query. It has no labels, so results are shown without a score."}
            </p>
          </Step>

          <Step n={2} title="Pipeline">
            <div className="advin" style={{ padding: 0 }}>
              <div className="field">
                <span className="lab">First-stage retrieval</span>
                <div className="seg" role="group" aria-label="First-stage retrieval">
                  {meta.modes.map((m) => (
                    <button key={m.id} aria-pressed={mode === m.id} onClick={() => setMode(m.id)}>
                      {m.label}
                    </button>
                  ))}
                </div>
                <p className="help">{MODE_HELP[mode]}</p>
              </div>
              <div className="field">
                <span className="lab">Cross-encoder rerank</span>
                <div className="seg" role="group" aria-label="Rerank depth">
                  {meta.depths.map((d) => (
                    <button key={d} aria-pressed={depth === d} onClick={() => setDepth(d)}>
                      {d ? `Top ${d}` : "Off"}
                    </button>
                  ))}
                </div>
                <p className="help">
                  {depth
                    ? `Reads the query together with each of the top ${depth} candidates and scores the pair. More accurate per pair than either retriever, and far slower: one model run per candidate.`
                    : "Off: the top 10 come straight from the first stage."}
                </p>
              </div>
              <Pipeline mode={mode} depth={depth} />
              <details className="why">
                <summary>Which setting scores best?</summary>
                <p>
                  Over all 300 claims, Hybrid with the reranker off scores highest (nDCG@10 0.720). This reranker was trained on web search questions, and on scientific claims it lowers the score. See the{" "}
                  <Link className="link" href="/benchmark">
                    benchmark
                  </Link>
                  .
                </p>
              </details>
            </div>
          </Step>
        </aside>

        <div className="results" aria-live="polite">
          {error && <p className="notice err">{error}</p>}
          {loading && (
            <div className="pending top">
              <span className="spin" /> Searching{depth ? `: the cross-encoder takes a couple of seconds on a CPU` : ""}…
            </div>
          )}
          {result && (
            <div style={{ opacity: loading ? 0.5 : 1, transition: "opacity 0.2s" }}>
              <Step n={3} title="Top 10 results">
                <Results r={result} onRead={setReading} />
              </Step>
              <Step n={4} title="What each stage found">
                <StageColumns r={result} rrfK={meta.rrfK} onRead={setReading} />
              </Step>
              <Step n={5} title="Where the time goes">
                <Timing r={result} />
              </Step>
              <Reader r={result} id={reading} onClose={() => setReading(null)} />
            </div>
          )}
        </div>
      </div>

      <footer className="foot">
        <span>
          <Link className="link" href="/benchmark">
            Benchmark
          </Link>
        </span>
        <span>
          Claims and abstracts from SciFact (Wadden et al., 2020) via BEIR. Embeddings {meta.models.embed}, reranker {meta.models.rerank}, on {meta.device.toUpperCase()}.
        </span>
      </footer>
    </div>
  );
}
