import type { ReactNode } from "react";

export const fmt = (n: number) => Math.round(n).toLocaleString("en-US");
export const ms = (n: number) => (n >= 1000 ? (n / 1000).toFixed(2) + " s" : n < 10 ? n.toFixed(1) + " ms" : Math.round(n) + " ms");
export const f3 = (n: number) => n.toFixed(3);
export const pct = (n: number) => Math.round(n * 100) + "%";

/** Wrap every whole-word occurrence of `words` in <mark className="q">. */
export function highlight(text: string, words: string[]): ReactNode[] {
  if (!words.length) return [text];
  const escaped = [...words].sort((a, b) => b.length - a.length).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const rx = new RegExp("\\b(" + escaped.join("|") + ")\\b", "gi");
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(rx)) {
    if (m.index > last) out.push(text.slice(last, m.index));
    out.push(
      <mark key={m.index} className="q">
        {m[0]}
      </mark>,
    );
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}
