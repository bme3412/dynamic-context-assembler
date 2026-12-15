"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type BenchRow, type Benchmark } from "@/lib/api";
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

const AXIS = 0.8; // bars run from 0 to this nDCG@10

/** nDCG@10 bars from zero, with a dashed line at the BM25 baseline and the change against it. */
function Bars({ rows, base, best, latency }: { rows: { label: string; row: BenchRow }[]; base: number; best: number; latency?: boolean }) {
  const at = (v: number) => (v / AXIS) * 100 + "%";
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
  const [error, setError] = useState("");
  useEffect(() => {
    api.benchmark().then(setB, (e) => setError(e.message));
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
  if (!b) return <div className="page" />;

  const base = b.ablation[0].ndcg10;
  const best = Math.max(...b.ablation.map((r) => r.ndcg10), ...b.rerank_depth_sweep.map((r) => r.ndcg10));
  const byName = (s: string) => b.ablation.find((r) => r.config === s)!;
  const hybrid = byName("Hybrid RRF: BM25 + dense");
  const sweep = [{ label: "Off", row: hybrid }, ...b.rerank_depth_sweep.map((r) => ({ label: "Top " + r.config.split(" ").pop(), row: r }))];
  const comp = b.complementarity_top100;
  const totalRel = comp.both + comp.only_bm25 + comp.only_dense + comp.neither;
  const s = b.settings;

  return (
    <div className="page wide">
      <header>
        <div className="spread">
          <h1 className="title">Benchmark</h1>
          <span className="toplinks">{back}</span>
        </div>
        <p className="lede">
          Every configuration, run over all {b.queries} SciFact test claims against {fmt(b.documents)} abstracts and scored against the labels. The score is nDCG@10: 1 means the labelled abstracts fill the top of the list, 0 means
          none is in the top 10.
        </p>
      </header>

      <div className="bench">
        <Step n={1} title="Quality of each configuration">
          <Bars rows={b.ablation.map((row) => ({ label: row.config, row }))} base={base} best={best} latency />
          <p className="caption">
            Bars start at zero. The dashed line is BM25 alone; the right-hand column is the change against it. The time after each name is the median per query.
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
            MRR@10 is 1 divided by the rank of the first labelled abstract. Recall@100 is the share of labelled abstracts anywhere in the top 100: the most any later stage could recover. Times were measured on {b.machine} while other
            apps were busy, so read them relative to each other.
          </p>
        </Step>

        <Step n={3} title="How deep should the cross-encoder read?">
          <Bars rows={sweep} base={base} best={best} latency />
          <p className="caption">
            The hybrid pipeline with the reranker reading its top 10, 25 or 50. Each step deeper costs about {ms((b.rerank_depth_sweep[b.rerank_depth_sweep.length - 1].stage_ms.rerank ?? 0) / s.rerank_depth)} per candidate and, with this
            reranker, lowers the score.
          </p>
        </Step>

        <Step n={4} title="Do BM25 and dense search find different things?">
          <p style={{ marginTop: 0 }}>
            Of the {totalRel} labelled (claim, abstract) pairs, where each one appears in each retriever&apos;s top {s.candidates_per_retriever}:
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
                <b>{n}</b>
                <span>
                  {label} · {pct(n / totalRel)}
                </span>
              </div>
            ))}
          </div>
          <p className="caption">
            Fusion keeps both kinds of extra, which is where hybrid&apos;s gain comes from. The HNSW index returned {pct(b.hnsw_recall_at_100)} of the true 100 nearest neighbours (ef_search {s.hnsw_ef_search}), so the approximate index
            costs nothing here.
          </p>
        </Step>

        <Step n={5} title="What the numbers say">
          <ol className="findings">
            <li>
              <b>Hybrid wins.</b> BM25 and dense search merged with reciprocal rank fusion beat either one alone on every measure, at about {ms(hybrid.p50_ms)} per query.
            </li>
            <li>
              <b>The reranker made the best pipeline worse.</b> {s.rerank_model} was trained on web search questions, and SciFact&apos;s queries are scientific claims. On top of hybrid it lowers nDCG@10 from {f3(hybrid.ndcg10)} to{" "}
              {f3(byName("Hybrid RRF: BM25 + dense → rerank").ndcg10)} and multiplies the time by about {Math.round(byName("Hybrid RRF: BM25 + dense → rerank").p50_ms / hybrid.p50_ms)}. Test a reranker on your own data before
              shipping it.
            </li>
            <li>
              <b>Postgres full-text search is not BM25.</b> ts_rank_cd ignores how rare a word is, scores {f3(byName("Postgres FTS (ts_rank_cd)").ndcg10)}, and pulls dense search down when the two are fused, because fusion trusts both
              lists equally.
            </li>
            <li>
              <b>The baselines match published results.</b> BM25 at {f3(base)} and bge-small at {f3(byName("Dense (pgvector HNSW)").ndcg10)} are in line with SciFact numbers reported elsewhere, so the harness measures correctly.
            </li>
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
