"use client";

import { useState } from "react";
import type { SearchResult } from "@/lib/api";
import { f3, ms } from "@/lib/text";

interface Props {
  r: SearchResult;
  rrfK: number;
  onRead: (id: string) => void;
}

/** Every stage's top 10 side by side. Hovering a result lights it up in every list. */
export default function StageColumns({ r, rrfK, onRead }: Props) {
  const [hover, setHover] = useState<string | null>(null);
  const rel = new Set(r.query.relevant ?? []);

  return (
    <>
      <div className="cols" style={{ "--n": r.stages.length } as React.CSSProperties} onMouseLeave={() => setHover(null)}>
        {r.stages.map((s) => (
          <div key={s.key} className="col" style={{ "--swatch": `var(--c-${s.key === "pg_fts" ? "fts" : s.key})` } as React.CSSProperties}>
            <div className="colh">
              <b>{s.label}</b>
              <span>
                <span>{ms(s.ms)}</span>
                {s.metrics && <span>nDCG@10 {f3(s.metrics.ndcg10)}</span>}
              </span>
            </div>
            <ol>
              {s.hits.slice(0, 10).map((h, i) => (
                <li key={h.id} className={(rel.has(h.id) ? "rel " : "") + (hover === h.id ? "hov" : "")}>
                  <button onMouseEnter={() => setHover(h.id)} onFocus={() => setHover(h.id)} onClick={() => onRead(h.id)} title={r.docs[h.id]?.title}>
                    <span className="rk">{i + 1}</span>
                    <span className="t">{r.docs[h.id]?.title ?? h.id}</span>
                  </button>
                </li>
              ))}
            </ol>
          </div>
        ))}
      </div>
      <p className="caption">
        {r.stages.length === 1
          ? "One stage is on, so this is its top 10. Turn on Hybrid or the reranker to compare lists. "
          : "Hover a title to find the same abstract in the other lists. "}
        A green edge marks an abstract labelled relevant.
        {r.stages.some((s) => s.key === "fusion") &&
          ` Fusion scores each abstract 1/(${rrfK} + rank) in each list it appears in, so one near the top of both lists beats one at the top of only one.`}
      </p>
    </>
  );
}
