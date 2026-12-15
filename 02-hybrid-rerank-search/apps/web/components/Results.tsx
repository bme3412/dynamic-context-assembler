"use client";

import type { Dataset, SearchResult, Stage } from "@/lib/api";
import { f3, highlight, ms } from "@/lib/text";

export const SHORT: Record<Stage["key"], string> = { bm25: "BM25", pg_fts: "FTS", dense: "Dense", fusion: "RRF", rerank: "Rerank" };

/** 1-based rank of each document in each stage's list (top 100). */
export function rankTable(r: SearchResult) {
  return Object.fromEntries(r.stages.map((s) => [s.key, new Map(s.hits.map((h, i) => [h.id, i + 1]))])) as Record<Stage["key"], Map<string, number>>;
}

function Provenance({ r, id, ranks }: { r: SearchResult; id: string; ranks: ReturnType<typeof rankTable> }) {
  const before = r.stages.filter((s) => s.key !== "rerank");
  const pre = before[before.length - 1].key; // what the reranker was handed: fusion, or the single retriever
  const reranked = r.stages.some((s) => s.key === "rerank");
  const was = ranks[pre].get(id);
  const now = ranks[reranked ? "rerank" : pre].get(id);
  return (
    <div className="prov">
      {before.map((s) => {
        const at = ranks[s.key].get(id);
        return (
          <span key={s.key} className={"pchip" + (at ? "" : " miss")} title={`${s.label}: ${at ? "rank " + at : "not in its top " + s.hits.length}`}>
            <i className={"c-" + s.key} />
            {SHORT[s.key]} {at ? "#" + at : "–"}
          </span>
        );
      })}
      {reranked && was && now && (
        <span className={"move " + (was > now ? "up" : was < now ? "down" : "same")} title={`${SHORT[pre]} rank ${was} → rank ${now} after reranking`}>
          {was > now ? `↑ ${was - now}` : was < now ? `↓ ${now - was}` : "no change"} after rerank
        </span>
      )}
    </div>
  );
}

interface Props {
  r: SearchResult;
  ds: Dataset;
  onRead: (id: string) => void;
}

/** The final top 10, each with where it ranked in every earlier stage. */
export default function Results({ r, ds, onRead }: Props) {
  const ranks = rankTable(r);
  const rel = new Set(r.query.relevant ?? []);
  const last = r.stages[r.stages.length - 1];
  const finalIds = r.final.map((h) => h.id);
  const found = finalIds.filter((id) => rel.has(id)).length;
  const first = finalIds.findIndex((id) => rel.has(id));
  const missed = [...rel].filter((id) => !finalIds.includes(id) && r.docs[id]);

  return (
    <>
      <div className="stats">
        {last.metrics ? (
          <>
            <div>
              <b>{f3(last.metrics.ndcg10)}</b>
              <span>nDCG@10 (1 is perfect)</span>
            </div>
            <div>
              <b>
                {found} of {rel.size}
              </b>
              <span>labelled {ds.docs} in the top 10</span>
            </div>
            <div>
              <b>{first >= 0 ? "#" + (first + 1) : "none"}</b>
              <span>first relevant result</span>
            </div>
          </>
        ) : (
          <div style={{ gridColumn: "span 3" }}>
            <b>No labels</b>
            <span>A query you type has no relevance labels, so it cannot be scored. Pick a sample {ds.query} to see a score.</span>
          </div>
        )}
        <div>
          <b>{ms(r.totalMs)}</b>
          <span>total search time</span>
        </div>
      </div>

      <ol className="hits">
        {r.final.map((h, i) => {
          const d = r.docs[h.id];
          const isRel = rel.has(h.id);
          return (
            <li key={h.id} className={isRel ? "rel" : ""}>
              <span className="hrank">{i + 1}</span>
              <div>
                <button className="htitle" onClick={() => onRead(h.id)}>
                  {d.titled ? d.title : highlight(d.title, d.match)}
                </button>
                {isRel && <span className="relbadge">✓ Labelled relevant</span>}
                {d.snip && <p className="hsnip">{highlight(d.snip, d.match)}</p>}
                <Provenance r={r} id={h.id} ranks={ranks} />
              </div>
              <span className="hscore" title={`Score from the ${last.label} stage`}>
                {h.score.toFixed(3)}
                <small>{SHORT[last.key]} score</small>
              </span>
            </li>
          );
        })}
      </ol>
      <p className="caption">
        Highlighted words share a stem with the query: they are what BM25 matched.{" "}{ds.doc[0].toUpperCase() + ds.doc.slice(1)} with few highlights that still ranks high was found by meaning, through the dense search.
      </p>

      {missed.length > 0 && (
        <div className="missed">
          <p className="sub2">Labelled relevant, but not in the top 10</p>
          <ul>
            {missed.map((id) => (
              <li key={id}>
                <button className="htitle" onClick={() => onRead(id)}>
                  {r.docs[id].title}
                </button>
                <div className="prov">
                  {r.stages.map((s) => {
                    const at = ranks[s.key].get(id);
                    return (
                      <span key={s.key} className={"pchip" + (at ? "" : " miss")}>
                        <i className={"c-" + s.key} />
                        {SHORT[s.key]} {at ? "#" + at : `not in top ${s.hits.length}`}
                      </span>
                    );
                  })}
                </div>
              </li>
            ))}
          </ul>
          <p className="caption">
            A document no first-stage retriever returns can never be recovered later: fusion and reranking only reorder what they are given.
          </p>
        </div>
      )}
    </>
  );
}
