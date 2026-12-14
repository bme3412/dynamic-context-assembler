"use client";

import { useEffect, useRef, useState } from "react";
import { api, type Assembled, type Doc } from "@/lib/api";
import { fmt, highlight, specsFor, tokenView } from "@/lib/text";

export function useDoc(key: string | undefined) {
  const [loaded, setLoaded] = useState<Doc | null>(null);
  useEffect(() => {
    let live = true;
    if (key) api.doc(key).then((d) => live && setLoaded(d), () => {});
    return () => {
      live = false;
    };
  }, [key]);
  // A document loaded for an earlier key is not this one.
  return loaded && loaded.key === key ? loaded : null;
}

interface Props {
  data: Assembled;
  target: { di: number; pi: number } | null;
  unit: "page" | "passage";
  onClose: () => void;
}

/** A page's full extracted text, passage by passage, with what made it into the request marked. */
export default function Reader({ data, target, unit, onClose }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [tokens, setTokens] = useState(false);
  const key = target ? data.question.docs[target.di] : undefined;
  const doc = useDoc(key);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (target && !dialog.open) dialog.showModal();
    if (!target && dialog.open) dialog.close();
  }, [target]);

  useEffect(() => {
    if (doc && target && target.pi >= 0) document.getElementById("psg" + target.pi)?.scrollIntoView({ block: "center" });
  }, [doc, target]);

  const specs = specsFor(data.question);
  const byId = new Map(data.entries.map((e) => [e.id, e]));

  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => e.target === ref.current && onClose()}>
      {target && (
        <>
          <div className="dhead">
            <div className="spread">
              <h2>{doc ? doc.title || doc.url : "Loading…"}</h2>
              <button aria-label="Close" className="x" onClick={onClose}>
                ✕
              </button>
            </div>
            {doc && (
              <div className="small muted" style={{ marginTop: 6 }}>
                {doc.site} · {fmt(doc.htmlTokens)} tokens of HTML, {fmt(doc.n)} after cleaning (
                {doc.htmlTokens ? ((100 * doc.n) / doc.htmlTokens).toFixed(1) : 0}%) · {doc.passages.length} passages ·{" "}
                <a target="_blank" rel="noopener noreferrer" href={doc.url}>
                  original site
                </a>{" "}
                ·{" "}
                <button className="link" onClick={() => setTokens(!tokens)}>
                  {tokens ? "Show text" : "Show tokens"}
                </button>
              </div>
            )}
          </div>
          <div className="dbody">
            {doc && !doc.passages.length && (
              <p>No readable text survived extraction from this archived page. The search result still counts as one of the five.</p>
            )}
            {doc?.passages.map(([text, n, tok], i) => {
              const entry = unit === "passage" ? byId.get(`d${target.di}p${i}`) : byId.get(`d${target.di}`);
              const kept = !!entry?.keep;
              return (
                <div key={i} id={"psg" + i} className={"psg" + (kept ? " sel" : "")}>
                  <div className="psghead">
                    <span>passage {i + 1}</span>
                    <span>{n} tokens</span>
                    {unit === "passage" && entry && <span>match score {entry.score.toFixed(1)}</span>}
                    <span>{kept ? "in the request" : "not in the request"}</span>
                  </div>
                  <div className="psgtext">{tokens ? tokenView(text, tok) : highlight(text, specs)}</div>
                </div>
              );
            })}
          </div>
        </>
      )}
    </dialog>
  );
}
