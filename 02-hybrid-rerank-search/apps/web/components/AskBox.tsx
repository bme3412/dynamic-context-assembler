"use client";

import { useEffect, useRef, useState } from "react";
import type { Meta, QueryRef } from "@/lib/api";

const words = (s: string) => (s.toLowerCase().match(/[a-z0-9]+/g) ?? []).filter((w) => w.length > 2);
const SHOWN = 60;

interface Props {
  meta: Meta;
  current: string;
  onAsk: (query: QueryRef) => void;
}

/** Shows the current query. Focus it to pick a sample or type a new query. */
export default function AskBox({ meta, current, onAsk }: Props) {
  const [draft, setDraft] = useState<string | null>(null);
  const [selected, setSelected] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const open = draft !== null;

  useEffect(() => {
    const close = (e: MouseEvent) => !box.current?.contains(e.target as Node) && setDraft(null);
    document.addEventListener("click", close);
    return () => document.removeEventListener("click", close);
  }, []);

  const text = (draft ?? "").trim();
  const terms = words(text);
  const samples = meta.queries
    .map((q, i) => ({ q, i, s: terms.length ? terms.filter((t) => q.text.toLowerCase().includes(t)).length / terms.length : 1 }))
    .filter((m) => m.s > 0)
    .sort((a, b) => b.s - a.s || a.i - b.i)
    .slice(0, SHOWN)
    .map((m) => m.q);
  const own = text && !meta.queries.some((q) => q.text.toLowerCase() === text.toLowerCase()) ? text : "";
  const options: QueryRef[] = [...(own ? [{ text: own }] : []), ...samples.map((q) => ({ id: q.id }))];

  const submit = (ref: QueryRef | undefined) => {
    if (!ref) return;
    onAsk(ref);
    setDraft(null);
    (document.activeElement as HTMLElement | null)?.blur();
  };

  return (
    <div className="ask" ref={box}>
      <textarea
        rows={3}
        value={draft ?? current}
        autoComplete="off"
        spellCheck={false}
        aria-label="Query"
        role="combobox"
        aria-expanded={open}
        aria-controls="suggest"
        onFocus={(e) => {
          setDraft("");
          setSelected(0);
          e.target.select();
        }}
        onChange={(e) => {
          setDraft(e.target.value);
          setSelected(0);
        }}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            setSelected((s) => Math.max(0, Math.min(options.length - 1, s + (e.key === "ArrowDown" ? 1 : -1))));
          } else if (e.key === "Enter") {
            e.preventDefault(); // Enter searches; it never adds a line break.
            submit(options[selected]);
          } else if (e.key === "Escape") {
            setDraft(null);
            e.currentTarget.blur();
          }
        }}
        placeholder={`Type a query, or pick a sample ${meta.dataset.query}`}
      />
      {open && (
        <div className="suggest" id="suggest" role="listbox">
          {own && (
            <button role="option" aria-selected={selected === 0} className="own" onMouseDown={(e) => (e.preventDefault(), submit({ text: own }))}>
              Search: “{own}”
            </button>
          )}
          {samples.length > 0 && <div className="lab">Sample {meta.dataset.queries} with relevance labels</div>}
          {samples.map((q, k) => {
            const position = k + (own ? 1 : 0);
            return (
              <button key={q.id} role="option" aria-selected={selected === position} onMouseDown={(e) => (e.preventDefault(), submit({ id: q.id }))}>
                {q.text}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
