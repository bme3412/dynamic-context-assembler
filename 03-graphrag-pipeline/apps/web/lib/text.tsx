import type { ReactNode } from "react";

export const fmt = (n: number) => Math.round(n).toLocaleString("en-US");
export const ms = (n: number) => (n >= 1000 ? (n / 1000).toFixed(1) + " s" : Math.round(n) + " ms");
export const f2 = (n: number | null | undefined) => (n === null || n === undefined ? "–" : n.toFixed(2));

/** Fold accents and case, one character at a time so positions in the folded text match the original
 * ('Sundström' finds 'Sundstrom'; a ligature can't shift the marks after it). */
const fold = (s: string) =>
  s
    .split("") // UTF-16 units, so the folded string has exactly the original's length
    .map((c) => (c.normalize("NFKD").replace(/[\u0300-\u036f]/g, "")[0] ?? c).toLowerCase()[0] ?? c)
    .join("");

/** Words worth marking for a name: a person's surname, a company's first distinctive word. */
export function markWords(names: string[]): string[] {
  const stop = new Set(["inc", "corp", "corporation", "the", "co", "ltd", "llc", "mr", "ms", "dr", "jr"]);
  const out = new Set<string>();
  for (const n of names) {
    const words = n.replace(/[.,()"“”]/g, " ").split(/\s+/).filter((w) => w.length > 2 && !stop.has(w.toLowerCase()));
    if (!words.length) continue;
    out.add(words.length > 1 && /^[A-Z][a-z]/.test(words[0]) && /^[A-Z][a-z]/.test(words[words.length - 1]) ? words[words.length - 1] : words[0]);
  }
  return [...out];
}

/** Wrap whole-word, accent-insensitive occurrences of each word in <mark className={cls}>. */
export function highlight(text: string, marks: { words: string[]; cls: string }[]): ReactNode[] {
  const all = marks.flatMap((m) => m.words.map((w) => ({ w: fold(w), cls: m.cls }))).filter((x) => x.w.length > 1);
  if (!all.length) return [text];
  const folded = fold(text);
  const hits: { start: number; end: number; cls: string }[] = [];
  for (const { w, cls } of all.sort((a, b) => b.w.length - a.w.length)) {
    const rx = new RegExp("\\b" + w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\b", "g");
    for (const m of folded.matchAll(rx)) {
      const start = m.index;
      const end = start + m[0].length;
      if (!hits.some((h) => start < h.end && end > h.start)) hits.push({ start, end, cls });
    }
  }
  hits.sort((a, b) => a.start - b.start);
  const out: ReactNode[] = [];
  let last = 0;
  for (const h of hits) {
    if (h.start > last) out.push(text.slice(last, h.start));
    out.push(
      <mark key={h.start} className={h.cls}>
        {text.slice(h.start, h.end)}
      </mark>,
    );
    last = h.end;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}
