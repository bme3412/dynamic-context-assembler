"use client";

import type { SearchResult } from "@/lib/api";
import { ms } from "@/lib/text";

/** Wall-clock time per stage, as one bar split by stage. */
export default function Timing({ r }: { r: SearchResult }) {
  const total = r.stages.reduce((a, s) => a + s.ms, 0) || 1;
  const slowest = r.stages.reduce((a, s) => (s.ms > a.ms ? s : a));
  return (
    <>
      <p className="summary" style={{ marginTop: 0 }}>
        {ms(r.totalMs)} in total. {slowest.label} took {Math.round((slowest.ms / total) * 100)}% of it.
      </p>
      <div className="tbar" role="img" aria-label={r.stages.map((s) => `${s.label} ${ms(s.ms)}`).join(", ")} style={{ marginTop: 12 }}>
        {r.stages.map((s) => (
          <i key={s.key} className={"c-" + s.key} style={{ flex: `${s.ms} 0 0` }} title={`${s.label}: ${ms(s.ms)}`} />
        ))}
      </div>
      <div className="legend">
        {r.stages.map((s) => (
          <span key={s.key}>
            <i className={"c-" + s.key} />
            {s.label} <b>{ms(s.ms)}</b>
          </span>
        ))}
      </div>
      <p className="caption" style={{ marginTop: 14 }}>
        {r.cached ? "Results are cached, so these are the times from the first time this search ran. " : ""}
        BM25 scores in memory; dense embeds the query and asks pgvector&apos;s HNSW index; fusion is arithmetic on two lists. The cross-encoder runs a transformer once per candidate, on a CPU here, which is why it dominates whenever it is on.
      </p>
    </>
  );
}
