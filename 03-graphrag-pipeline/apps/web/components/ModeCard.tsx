"use client";

import type { ModeKey, ModeResult } from "@/lib/api";
import { f2, fmt, ms } from "@/lib/text";

/** One mode's answer: each entity marked right or wrong against the answer key, what it missed, its F1,
 * and what it cost. */
export default function ModeCard({ mode, label, r, active, onShow }: {
  mode: ModeKey | "ceiling";
  label: string;
  r: Pick<ModeResult, "answers" | "missed" | "f1"> & { tokens?: number; ms?: number; note?: string };
  active: boolean;
  onShow: () => void;
}) {
  const live = r.f1 === null;
  return (
    <article className={"mcard m-" + mode + (active ? " on" : "")}>
      <header>
        <b>{label}</b>
        {!live && <span className={"f1 " + (r.f1! >= 0.8 ? "hi" : r.f1! >= 0.4 ? "mid" : "lo")}>F1 {f2(r.f1)}</span>}
      </header>
      {r.note ? (
        <p className="small muted">{r.note}</p>
      ) : r.answers.length === 0 ? (
        <p className="small muted">No answer.</p>
      ) : (
        <ul className="alist">
          {r.answers.slice(0, 12).map((a, i) => (
            <li key={i} className={a.correct === null ? "" : a.correct ? "ok" : "no"}>
              <span aria-hidden>{a.correct === null ? "•" : a.correct ? "✓" : "✗"}</span>
              <span className="visually-hidden">{a.correct === null ? "" : a.correct ? "correct: " : "not in the answer key: "}</span>
              {a.name}
            </li>
          ))}
          {r.answers.length > 12 && <li className="muted">and {r.answers.length - 12} more</li>}
        </ul>
      )}
      {r.missed.length > 0 && (
        <p className="missedl">
          Missed: {r.missed.slice(0, 6).join(", ")}
          {r.missed.length > 6 ? ` and ${r.missed.length - 6} more` : ""}
        </p>
      )}
      <footer>
        {r.tokens !== undefined && r.ms !== undefined ? (
          <span>
            {fmt(r.tokens)} tokens · {ms(r.ms)}
          </span>
        ) : (
          <span>no model</span>
        )}
        <button className="link small" onClick={onShow} aria-pressed={active}>
          How it got there ↓
        </button>
      </footer>
    </article>
  );
}
