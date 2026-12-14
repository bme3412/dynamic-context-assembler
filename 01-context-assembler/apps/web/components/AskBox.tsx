"use client";

import { useEffect, useRef, useState } from "react";
import type { Meta, QuestionRef } from "@/lib/api";

const words = (s: string) => (s.toLowerCase().match(/[a-z0-9]+/g) ?? []).filter((w) => w.length > 2);

interface Props {
  meta: Meta;
  current: string;
  onAsk: (question: QuestionRef) => void;
}

/** Shows the current question. Focus it to pick a sample or type a new one. */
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
  const samples = meta.questions
    .map((q) => ({ q, s: terms.length ? terms.filter((t) => q.q.toLowerCase().includes(t)).length / terms.length : 1 }))
    .filter((m) => m.s > 0)
    .sort((a, b) => b.s - a.s || a.q.index - b.q.index)
    .map((m) => m.q);
  const own = text && !meta.questions.some((q) => q.q.toLowerCase() === text.toLowerCase()) ? text : "";
  const options: QuestionRef[] = [...(own ? [{ text: own }] : []), ...samples.map((q) => ({ index: q.index }))];

  const submit = (ref: QuestionRef | undefined) => {
    if (!ref) return;
    onAsk(ref);
    setDraft(null);
    (document.activeElement as HTMLElement | null)?.blur();
  };

  return (
    <div className="ask" ref={box}>
      <textarea
        rows={2}
        value={draft ?? current}
        autoComplete="off"
        spellCheck={false}
        aria-label="Question"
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
            e.preventDefault(); // Enter asks the question; it never adds a line break.
            submit(options[selected]);
          }
          else if (e.key === "Escape") {
            setDraft(null);
            e.currentTarget.blur();
          }
        }}
        placeholder="Type a question, or pick a sample"
      />
      {open && (
        <div className="suggest" id="suggest" role="listbox">
          {own && (
            <button role="option" aria-selected={selected === 0} className="own" onMouseDown={(e) => (e.preventDefault(), submit({ text: own }))}>
              Ask: “{own}”
            </button>
          )}
          {samples.length > 0 && <div className="lab">Sample questions</div>}
          {samples.map((q, k) => {
            const position = k + (own ? 1 : 0);
            return (
              <button key={q.index} role="option" aria-selected={selected === position} onMouseDown={(e) => (e.preventDefault(), submit({ index: q.index }))}>
                {q.q}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
