"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";
import { api, REL_LABEL, type Chunk, type Entity } from "@/lib/api";

export type View = { kind: "entity"; key: string } | { kind: "chunk"; id: string; quote?: string };

interface Props {
  stack: View[];
  onOpen: (v: View) => void; // push a view
  onBack: () => void;
  onClose: () => void;
}

/** One dialog for a person or company (aliases, every edge with its evidence) and for a source passage
 * (the text with the quoted evidence marked, and a link to the filing on sec.gov). */
export default function Inspector({ stack, onOpen, onBack, onClose }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const view = stack[stack.length - 1];
  const viewKey = view ? (view.kind === "entity" ? "e:" + view.key : "c:" + view.id) : "";
  // What was loaded, and for which view: a stale result is simply not shown, so nothing is reset here.
  const [loaded, setLoaded] = useState<{ key: string; entity?: Entity; chunk?: Chunk; error?: string } | null>(null);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (view && !d.open) d.showModal();
    if (!view && d.open) d.close();
  }, [view]);

  useEffect(() => {
    if (!view) return;
    const fail = (e: Error) => setLoaded({ key: viewKey, error: e.message });
    if (view.kind === "entity") api.entity(view.key).then((entity) => setLoaded({ key: viewKey, entity }), fail);
    else api.chunk(view.id).then((chunk) => setLoaded({ key: viewKey, chunk }), fail);
  }, [view, viewKey]);

  const current = loaded?.key === viewKey ? loaded : null;
  const entity = current?.entity ?? null;
  const chunk = current?.chunk ?? null;
  const error = current?.error ?? "";

  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => e.target === ref.current && onClose()}>
      {view && (
        <>
          <div className="dhead">
            <div className="spread">
              <div style={{ display: "flex", gap: 10, alignItems: "center", minWidth: 0 }}>
                {stack.length > 1 && (
                  <button className="btn quiet" onClick={onBack} aria-label="Back">
                    ←
                  </button>
                )}
                <h2 style={{ minWidth: 0 }}>
                  {view.kind === "entity" ? (entity?.name ?? "…") : chunk ? `${chunk.company} · ${chunk.form}` : "…"}
                </h2>
              </div>
              <button aria-label="Close" className="x" onClick={onClose}>
                ✕
              </button>
            </div>
            {view.kind === "entity" && entity && (
              <p className="small muted" style={{ marginTop: 6 }}>
                {entity.kind === "person" ? "Person" : entity.corpus ? `Corpus company (${entity.ticker})` : "Company"} · {entity.n_edges} relation
                {entity.n_edges === 1 ? "" : "s"} in the graph
                {entity.aliases.length > 1 && <> · written as {entity.aliases.slice(0, 6).map((a) => `“${a}”`).join(", ")}</>}
              </p>
            )}
            {view.kind === "chunk" && chunk && (
              <p className="small muted" style={{ marginTop: 6 }}>
                {chunk.section} · filed {chunk.filed} · characters {chunk.start.toLocaleString()}–{chunk.end.toLocaleString()} of the cleaned text
                {chunk.url && (
                  <>
                    {" · "}
                    <a href={chunk.url} target="_blank" rel="noreferrer">
                      the filing on sec.gov ↗
                    </a>
                  </>
                )}
              </p>
            )}
          </div>
          <div className="dbody">
            {error && <p className="notice err">{error}</p>}
            {view.kind === "entity" && entity && <EntityBody e={entity} onOpen={onOpen} />}
            {view.kind === "chunk" && chunk && (
              <>
                <p className="psgtext">{quoteMarks(chunk.text, view.quote)}</p>
                {view.quote && <p className="caption">Marked: the words the extractor quoted as evidence.</p>}
              </>
            )}
          </div>
        </>
      )}
    </dialog>
  );
}

/** Mark the evidence quote in the passage. Quotes can join a list's lead-in to one item, so each line of the
 * quote is marked on its own. */
function quoteMarks(text: string, quote?: string) {
  if (!quote) return text;
  const pieces = quote
    .split(/\n|:\s|…/)
    .map((p) => p.trim())
    .filter((p) => p.length > 3);
  const spans: { start: number; end: number }[] = [];
  const lower = text.toLowerCase();
  for (const p of pieces) {
    // Find the piece by its start (the quote may rewrite bullets or spacing later on), then mark its full
    // length, extended to the end of the word it stops in.
    const i = lower.indexOf(p.toLowerCase().slice(0, 60));
    if (i < 0) continue;
    let end = Math.min(text.length, i + p.length);
    while (end < text.length && /\w/.test(text[end])) end++;
    spans.push({ start: i, end });
  }
  if (!spans.length) return text;
  spans.sort((a, b) => a.start - b.start);
  const out: ReactNode[] = [];
  let last = 0;
  for (const s of spans) {
    if (s.start < last) continue;
    out.push(text.slice(last, s.start), <mark key={s.start} className="ev">{text.slice(s.start, s.end)}</mark>);
    last = s.end;
  }
  out.push(text.slice(last));
  return out;
}

function EntityBody({ e, onOpen }: { e: Entity; onOpen: (v: View) => void }) {
  if (!e.edges.length) return <p className="muted">No relations.</p>;
  return (
    <ul className="edges">
      {e.edges.map((x, i) => (
        <li key={i}>
          <div className="edgeh">
            {x.direction === "out" ? (
              <>
                <span className="rel">{REL_LABEL[x.rel] ?? x.rel}</span>
                <button className="ent" onClick={() => onOpen({ kind: "entity", key: x.other.key })}>
                  {x.other.name}
                </button>
              </>
            ) : (
              <>
                <button className="ent" onClick={() => onOpen({ kind: "entity", key: x.other.key })}>
                  {x.other.name}
                </button>
                <span className="rel">is {REL_LABEL[x.rel] ?? x.rel} this</span>
              </>
            )}
            {x.other.corpus && <span className="tick">{x.other.ticker}</span>}
            {x.title && <span className="muted small">· {x.title}</span>}
            {x.jurisdiction && <span className="muted small">· {x.jurisdiction}</span>}
          </div>
          {x.evidence.map((ev, j) => (
            <button key={j} className="ev" onClick={() => onOpen({ kind: "chunk", id: ev.chunk, quote: ev.text })}>
              “{ev.text.length > 180 ? ev.text.slice(0, 180) + "…" : ev.text}”<cite>{ev.filer} {ev.form}</cite>
            </button>
          ))}
        </li>
      ))}
    </ul>
  );
}
