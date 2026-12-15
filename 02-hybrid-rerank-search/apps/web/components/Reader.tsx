"use client";

import { useEffect, useRef } from "react";
import type { Dataset, SearchResult } from "@/lib/api";
import { highlight } from "@/lib/text";
import { SHORT, rankTable } from "./Results";

interface Props {
  r: SearchResult;
  ds: Dataset;
  id: string | null;
  onClose: () => void;
}

/** One document in full, with the query's matching words marked and its rank in every stage. */
export default function Reader({ r, ds, id, onClose }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const doc = id ? r.docs[id] : undefined;

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (id && !dialog.open) dialog.showModal();
    if (!id && dialog.open) dialog.close();
  }, [id]);

  const ranks = rankTable(r);
  const rel = id ? (r.query.relevant ?? []).includes(id) : false;

  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => e.target === ref.current && onClose()}>
      {id && doc && (
        <>
          <div className="dhead">
            <div className="spread">
              <h2>{doc.titled ? doc.title : `${ds.doc[0].toUpperCase() + ds.doc.slice(1)} ${id}`}</h2>
              <button aria-label="Close" className="x" onClick={onClose}>
                ✕
              </button>
            </div>
            <div className="small muted" style={{ marginTop: 6 }}>
              <span className="mono">{ds.label} doc {id}</span>
              {rel && <span className="relbadge">✓ Labelled relevant to this {ds.query}</span>}
            </div>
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
          </div>
          <div className="dbody">
            <p style={{ whiteSpace: "pre-wrap" }}>{highlight(doc.text, doc.match)}</p>
            <p className="caption">
              {doc.match.length
                ? `Words that share a stem with the query: ${doc.match.join(", ")}.`
                : `No word in this ${ds.doc} shares a stem with the query, so BM25 cannot find it. Only the dense search can.`}
            </p>
          </div>
        </>
      )}
    </dialog>
  );
}
