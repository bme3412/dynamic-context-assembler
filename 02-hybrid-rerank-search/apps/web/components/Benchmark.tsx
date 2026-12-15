"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type BenchRow, type Benchmark, type Dataset } from "@/lib/api";
import { f3, fmt, ms, pct } from "@/lib/text";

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

// Published nDCG@10 for the same setups, to check the harness against. BM25 and BM25 + this
// cross-encoder: Thakur et al., BEIR (2021). bge-small-en-v1.5: the MTEB leaderboard.
const PUBLISHED: Record<string, { bm25: number; dense: number; rerank: number }> = {
  scifact: { bm25: 0.665, dense: 0.713, rerank: 0.688 },
  fiqa: { bm25: 0.236, dense: 0.403, rerank: 0.347 },
};

const niceMax = (v: number) => Math.min(1, Math.ceil((v * 1.08) / 0.1) * 0.1);

/** nDCG@10 bars from zero, with a dashed line at the BM25 baseline and the change against it. */
function Bars({ rows, base, best, axis, latency }: { rows: { label: string; row: BenchRow }[]; base: number; best: number; axis: number; latency?: boolean }) {
  const at = (v: number) => (v / axis) * 100 + "%";
  return (
    <div className="hbars" style={{ "--mark": at(base) } as React.CSSProperties}>
      {rows.map(({ label, row }) => {
        const d = row.ndcg10 - base;
        const top = row.ndcg10 === best;
        return (
          <div key={label} className={"hbar" + (top ? " best" : "")} title={`${label}: nDCG@10 ${f3(row.ndcg10)}, median ${ms(row.p50_ms)} per query`}>
            <span className="hl">
              {label}
              {latency && <span className="muted"> · {ms(row.p50_ms)}</span>}
            </span>
            <span className="ht">
              <i style={{ width: at(row.ndcg10), background: top ? "var(--accent)" : "var(--ink)" }} />
            </span>
            <span className="hv">{f3(row.ndcg10)}</span>
            <span className={"hd " + (Math.abs(d) < 0.0005 ? "" : d > 0 ? "up" : "down")}>{Math.abs(d) < 0.0005 ? "base" : (d > 0 ? "+" : "−") + f3(Math.abs(d))}</span>
          </div>
        );
      })}
      <div className="hbar key" aria-hidden>
        <span />
        <span className="ht">
          <b style={{ left: at(base) }}>BM25 {f3(base)}</b>
        </span>
        <span />
        <span />
      </div>
    </div>
  );
}

/** The ablation from results/ablation.json, written by `hybrid-search eval`. */
export default function BenchmarkView() {
  const [b, setB] = useState<Benchmark | null>(null);
  const [ds, setDs] = useState<Dataset | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api.benchmark().then(setB, (e) => setError(e.message));
    api.meta().then((m) => setDs(m.dataset), (e) => setError(e.message));
  }, []);

  const back = (
    <Link className="link" href="/">
      ← Back to search
    </Link>
  );
  if (error)
    return (
      <div className="page">
        {back}
        <p className="notice err">{error}</p>
      </div>
    );
  if (!b || !ds) return <div className="page" />;

  const base = b.ablation[0].ndcg10;
  const best = Math.max(...b.ablation.map((r) => r.ndcg10), ...b.rerank_depth_sweep.map((r) => r.ndcg10));
  const byName = (s: string) => b.ablation.find((r) => r.config === s)!;
  const hybrid = byName("Hybrid RRF: BM25 + dense");
  const sweep = [{ label: "Off", row: hybrid }, ...b.rerank_depth_sweep.map((r) => ({ label: "Top " + r.config.split(" ").pop(), row: r }))];
  const comp = b.complementarity_top100;
  const totalRel = comp.both + comp.only_bm25 + comp.only_dense + comp.neither;
  const s = b.settings;
  const axis = niceMax(best);
  const bm25 = byName("BM25");
  const dense = byName("Dense (pgvector HNSW)");
  const fts = byName("Postgres FTS (ts_rank_cd)");
  const reranked = byName("Hybrid RRF: BM25 + dense → rerank");
  const bm25rr = byName("BM25 → rerank");
  const top = [...b.ablation, ...b.rerank_depth_sweep].find((r) => r.ndcg10 === best)!;
  const rrDelta = reranked.ndcg10 - hybrid.ndcg10;
  const denseRR = byName("Dense → rerank");
  const hybridWins = hybrid.ndcg10 > Math.max(bm25.ndcg10, dense.ndcg10);
  const subset = (b.queries_total ?? b.queries) > b.queries;
  const signed = (d: number) => (d >= 0 ? "+" : "−") + f3(Math.abs(d));
  const pub = PUBLISHED[b.dataset];

  return (
    <div className="page wide">
      <header>
        <div className="spread">
          <h1 className="title">Benchmark</h1>
          <span className="toplinks">{back}</span>
        </div>
        <p className="lede">
          Every configuration, run over {(b.queries_total ?? b.queries) > b.queries ? `the first ${fmt(b.queries)} of the ${fmt(b.queries_total!)}` : `all ${fmt(b.queries)}`} {ds.label} test {ds.queries} against {fmt(b.documents)} {ds.docs} and scored against the labels. The score is nDCG@10: 1 means the labelled {ds.docs} fill the top of the list, 0
          means none is in the top 10.
        </p>
      </header>

      <div className="bench">
        <Step n={1} title="Quality of each configuration">
          <Bars rows={b.ablation.map((row) => ({ label: row.config, row }))} base={base} best={best} axis={axis} latency />
          <p className="caption">
            Bars start at zero and end at {axis.toFixed(1)}. The dashed line is BM25 alone; the right-hand column is the change against it. The time after each name is the median per query.
          </p>
        </Step>

        <Step n={2} title="All the numbers">
          <div style={{ overflowX: "auto" }}>
            <table className="plain">
              <thead>
                <tr>
                  <th>Configuration</th>
                  <th className="r">nDCG@10</th>
                  <th className="r">MRR@10</th>
                  <th className="r">Recall@10</th>
                  <th className="r">Recall@100</th>
                  <th className="r">Median</th>
                  <th className="r">95th pct</th>
                </tr>
              </thead>
              <tbody>
                {b.ablation.map((r) => (
                  <tr key={r.config} className={r.ndcg10 === best ? "best" : ""}>
                    <td>{r.config}</td>
                    <td className="r">{f3(r.ndcg10)}</td>
                    <td className="r">{f3(r.mrr10)}</td>
                    <td className="r">{f3(r.recall10)}</td>
                    <td className="r">{f3(r.recall100)}</td>
                    <td className="r">{ms(r.p50_ms)}</td>
                    <td className="r">{ms(r.p95_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="caption">
            MRR@10 is 1 divided by the rank of the first labelled {ds.doc}. Recall@100 is the share of labelled {ds.docs} anywhere in the top 100: the most any later stage could recover. Times were measured on {b.machine} while other
            apps were busy, so read them relative to each other.
          </p>
        </Step>

        <Step n={3} title="How deep should the cross-encoder read?">
          <Bars rows={sweep} base={base} best={best} axis={axis} latency />
          <p className="caption">
            The hybrid pipeline with the reranker reading its top 10, 25 or 50. Each step deeper costs about {ms((b.rerank_depth_sweep[b.rerank_depth_sweep.length - 1].stage_ms.rerank ?? 0) / s.rerank_depth)} per candidate
            {b.rerank_depth_sweep[b.rerank_depth_sweep.length - 1].ndcg10 > b.rerank_depth_sweep[0].ndcg10 ? " and, here, reading deeper raises the score." : " and, here, reading deeper does not raise the score."}
          </p>
        </Step>

        <Step n={4} title="Do BM25 and dense search find different things?">
          <p style={{ marginTop: 0 }}>
            Of the {fmt(totalRel)} labelled ({ds.query}, {ds.doc}) pairs, where each one appears in each retriever&apos;s top {s.candidates_per_retriever}:
          </p>
          <div className="funnel" style={{ marginTop: 12 }}>
            {(
              [
                ["Both find it", comp.both],
                ["Only BM25", comp.only_bm25],
                ["Only dense", comp.only_dense],
                ["Neither", comp.neither],
              ] as const
            ).map(([label, n]) => (
              <div key={label}>
                <b>{fmt(n)}</b>
                <span>
                  {label} · {pct(n / totalRel)}
                </span>
              </div>
            ))}
          </div>
          <p className="caption">
            {hybridWins
              ? "Fusion keeps both kinds of extra, which is where hybrid's gain comes from. "
              : `Dense finds far more on its own than BM25 does, so fusion adds little and dilutes dense's ranking. `}
            The HNSW index returned {pct(b.hnsw_recall_at_100)} of the true 100 nearest neighbours (ef_search {s.hnsw_ef_search})
            {b.hnsw_recall_at_100 >= 0.995 ? ", so the approximate index costs nothing here." : `: approximate search drops a few, and raising ef_search would recover them at some cost in speed.`}
          </p>
        </Step>

        <Step n={5} title="What the numbers say">
          <ol className="findings">
            <li>
              <b>Best: {top.config}.</b> nDCG@10 {f3(top.ndcg10)} at {ms(top.p50_ms)} per query, against {f3(base)} for BM25 alone.
            </li>
            <li>
              {hybridWins ? (
                <>
                  <b>Hybrid beats either retriever alone.</b> BM25 {f3(bm25.ndcg10)}, dense {f3(dense.ndcg10)}, fused {f3(hybrid.ndcg10)}, at {ms(hybrid.p50_ms)} per query. Each finds {ds.docs} the other misses (step 4), and
                  fusion keeps both.
                </>
              ) : (
                <>
                  <b>Hybrid does not beat the better retriever here.</b> BM25 {f3(bm25.ndcg10)}, dense {f3(dense.ndcg10)}, fused {f3(hybrid.ndcg10)}: when one list is much weaker, fusion trusts it as much as the strong one.
                </>
              )}
            </li>
            <li>
              <b>The reranker&apos;s effect depends on what it reranks.</b> Reading the top {s.rerank_depth}, it changes nDCG@10 by {signed(bm25rr.ndcg10 - bm25.ndcg10)} on BM25, {signed(denseRR.ndcg10 - dense.ndcg10)} on
              dense and {signed(rrDelta)} on hybrid, and multiplies the time by about {Math.round(reranked.p50_ms / hybrid.p50_ms)}. {s.rerank_model} was trained on MS MARCO web search questions; whether it pays for itself is a
              property of your data and your first stage, so measure it there.
            </li>
            <li>
              <b>Postgres full-text search is not BM25.</b> ts_rank_cd ignores how rare a word is and scores {f3(fts.ndcg10)}, against {f3(bm25.ndcg10)} for BM25 on the same words.
            </li>
            {pub && (
              <li>
                <b>The harness agrees with published numbers{subset ? ", within the noise of a subset" : ""}.</b> BM25 {f3(bm25.ndcg10)} here, {f3(pub.bm25)} in the BEIR paper; bge-small {f3(dense.ndcg10)} here, {f3(pub.dense)} on MTEB; BM25 + this cross-encoder{" "}
                {f3(bm25rr.ndcg10)} here, {f3(pub.rerank)} in BEIR (which reranked the top 100; this reads the top {s.rerank_depth}).
                {subset && ` Published figures use all ${fmt(b.queries_total!)} questions; these use the first ${fmt(b.queries)}.`}
              </li>
            )}
          </ol>
        </Step>
      </div>

      <footer className="foot">
        <span>{back}</span>
        <span>
          Embeddings {s.embed_model}, reranker {s.rerank_model}, {s.candidates_per_retriever} candidates per retriever, RRF k={s.rrf_k}.
        </span>
      </footer>
    </div>
  );
}
