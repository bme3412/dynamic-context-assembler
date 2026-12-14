import type { ReactNode } from "react";
import type { Assembled } from "./api";

export const fmt = (n: number) => Math.round(n).toLocaleString("en-US");

type Spec = [RegExp | null, string, number];

/** The patterns worth marking in a text for this question: evidence, misleading text, query terms. */
export function specsFor(question: Assembled["question"]): Spec[] {
  const escaped = question.terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const terms = escaped.length ? new RegExp("\\b(" + escaped.join("|") + ")\\b") : null;
  const compile = (re: string | null) => (re ? new RegExp(re, "i") : null);
  return [
    ...question.facts.map((f): Spec => [compile(f.re), "ev", 3]),
    ...question.distractors.map((d): Spec => [compile(d.re), "bad", 2]),
    [terms, "q", 1],
  ];
}

export function highlight(text: string, specs: Spec[]): ReactNode[] {
  const found: [number, number, string, number][] = [];
  for (const [rx, cls, priority] of specs) {
    if (!rx) continue;
    const global = new RegExp(rx.source, "gi");
    let m: RegExpExecArray | null;
    while ((m = global.exec(text))) {
      if (!m[0].length) {
        global.lastIndex++;
        continue;
      }
      found.push([m.index, m.index + m[0].length, cls, priority]);
    }
  }
  found.sort((a, b) => b[3] - a[3] || a[0] - b[0]);
  const kept: typeof found = [];
  for (const r of found) if (!kept.some((k) => r[0] < k[1] && k[0] < r[1])) kept.push(r);
  kept.sort((a, b) => a[0] - b[0]);
  const out: ReactNode[] = [];
  let at = 0;
  kept.forEach(([a, b, cls], i) => {
    out.push(text.slice(at, a));
    out.push(
      <mark key={i} className={cls}>
        {text.slice(a, b)}
      </mark>,
    );
    at = b;
  });
  out.push(text.slice(at));
  return out;
}

const ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ";

/** Draw token boundaries. `tok` holds one symbol per token: its length in characters. */
export function tokenView(text: string, tok: string): ReactNode {
  const out: ReactNode[] = [];
  let at = 0;
  let i = 0;
  let k = 0;
  while (i < tok.length) {
    let length: number;
    if (tok[i] === "_") {
      const j = tok.indexOf("_", i + 1);
      length = Number(tok.slice(i + 1, j));
      i = j + 1;
    } else {
      length = ALPHABET.indexOf(tok[i++]);
    }
    out.push(
      <span key={k} className={"t" + (k % 2)}>
        {text.slice(at, at + length)}
      </span>,
    );
    k++;
    at += length;
  }
  return <span className="tokens">{out}</span>;
}

export function excerpt(text: string, rx: RegExp | null, pad = 150): string {
  const m = rx ? rx.exec(text) : null;
  if (!m) return text.slice(0, pad * 2) + (text.length > pad * 2 ? "…" : "");
  const a = Math.max(0, m.index - pad);
  const b = Math.min(text.length, m.index + m[0].length + pad);
  return (a ? "…" : "") + text.slice(a, b) + (b < text.length ? "…" : "");
}

export const KEPT_REASONS: Record<string, string> = {
  Required: "Always included. If this does not fit, the request fails.",
  Pinned: "You pinned this, so it is placed before the strategy runs.",
  "Fits in order": "It fit when its turn came in the original search order.",
  "High score": "Its words match the question well enough that it was placed while room remained.",
  "High score per token": "Its match score per token was high enough that it was placed while room remained.",
  "Best set": "It is part of the combination with the highest total match score that fits.",
  "Fills leftover": "It fit in the space left after the best set was placed.",
  Included: "Included because it fit.",
};

export const LEFT_OUT_REASONS: Record<string, string> = {
  "Over budget": "It did not fit in the space left when its turn came.",
  "No match": "It shares no words with the question, so its match score is zero.",
  Duplicate: "An identical copy of this page appears earlier in the results.",
  "Empty page": "The archive holds no readable text for this page.",
  Excluded: "You excluded this item.",
  "Not in best set": "The knapsack found a higher-scoring combination without it.",
  "Not routed": "The routing rules did not pick this tool for the question.",
  "Tools off": "Tool schemas are switched off.",
  "Switched off": "Optional instructions are switched off.",
  "Does not fit": "Required content exceeds the budget, so nothing was assembled.",
};

/** The reason shown on a decision row, in a few plain words. */
export const SHORT_REASONS: Record<string, string> = {
  Required: "required",
  Included: "fits",
  Pinned: "pinned by you",
  "Fits in order": "fits, taken in order",
  "High score": "good match",
  "High score per token": "good match per token",
  "Best set": "in the best combination",
  "Fills leftover": "fits the leftover space",
  "Over budget": "over budget",
  "No match": "no match with the question",
  Duplicate: "duplicate page",
  "Empty page": "no readable text",
  Excluded: "excluded by you",
  "Not in best set": "not in the best combination",
  "Not routed": "tool not needed",
  "Tools off": "tools switched off",
  "Switched off": "switched off",
  "Does not fit": "request failed",
};
