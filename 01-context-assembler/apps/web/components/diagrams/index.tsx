"use client";

import CatIcon from "../CatIcon";
import type { ReactNode } from "react";
import type { Explainer } from "@/lib/api";
import { fmt } from "@/lib/text";

/** Shared frame: a bordered figure with a caption underneath. */
function Figure({ caption, children }: { caption: ReactNode; children: ReactNode }) {
  return (
    <figure className="dg">
      {children}
      <figcaption>{caption}</figcaption>
    </figure>
  );
}

const pct = (part: number, whole: number) => `${Math.max((100 * part) / whole, 0)}%`;

/** 1. What the search returned against what the window holds. */
export function WindowVsFound({ d }: { d: Explainer["window"] }) {
  const max = Math.max(...d.found.map((f) => f.tokens));
  return (
    <Figure caption={`Page text the search returned for each sample question. The dashed line is a ${fmt(d.budget)}-token window. Bars are to scale.`}>
      <div className="hbars" style={{ "--mark": pct(d.budget, max) } as React.CSSProperties}>
        {d.found.map((f) => (
          <div key={f.index} className="hbar">
            <span className="hl" title={f.q}>
              {f.q}
            </span>
            <span className="ht">
              <i className="c-doc" style={{ width: pct(f.tokens, max) }} />
            </span>
            <span className="hv">{fmt(f.tokens)}</span>
          </div>
        ))}
        <div className="hbar key">
          <span className="hl" />
          <span className="ht">
            <b style={{ left: pct(d.budget, max) }}>window: {fmt(d.budget)}</b>
          </span>
          <span className="hv" />
        </div>
      </div>
    </Figure>
  );
}

/** 2. One real sentence, cut where the tokenizer cuts it. */
export function Tokens({ d }: { d: Explainer["token"] }) {
  return (
    <Figure caption={`A sentence from ${d.site}. ${d.words} words become ${d.pieces.length} tokens. Each shaded piece is one token; note how "Tenet" and "2021" are split.`}>
      <p className="tokens big">
        {d.pieces.map((piece, i) => (
          <span key={i} className={"t" + (i % 2)}>
            {piece}
          </span>
        ))}
      </p>
    </Figure>
  );
}

/** 3. HTML in, readable text out. */
export function Cleaning({ d }: { d: Explainer["cleaning"] }) {
  const p = d.page;
  return (
    <Figure caption={`"${p.title}" (${p.site}). The bar is the archived HTML; the sliver at its left edge is the readable text, to scale.`}>
      <div className="funnel">
        <div>
          <b>{fmt(p.html)}</b>
          <span>tokens of archived HTML</span>
        </div>
        <i>→</i>
        <div>
          <b>{fmt(p.text)}</b>
          <span>tokens of readable text ({((100 * p.text) / p.html).toFixed(1)}%)</span>
        </div>
        <i>→</i>
        <div>
          <b>{p.passages}</b>
          <span>passages of about 220 tokens</span>
        </div>
      </div>
      <div className="scale">
        <i className="c-doc" style={{ width: `max(3px, ${pct(p.text, p.html)})` }} />
      </div>
    </Figure>
  );
}

const SEG_LABEL: Record<string, string> = { reply: "Room for the answer", prompt: "Instructions and question", tool: "Tool definitions", doc: "Pages" };

/** 4. The window and everything that shares it. */
export function Anatomy({ d }: { d: Explainer["anatomy"] }) {
  const parts: [string, number][] = [
    ["reply", d.reply],
    ["prompt", d.fixed],
    ["tool", d.tools],
    ["doc", d.room],
  ];
  return (
    <Figure caption="The default window for the Tenet question. The first three are taken out before any page is considered; what remains is the room for pages.">
      <div className="bar tall">
        {parts.map(([cat, n]) => (
          <div key={cat} className={"c-" + cat + (cat === "doc" ? " room" : "")} style={{ flex: `${n} 0 0` }} />
        ))}
      </div>
      <div className="anat">
        {parts.map(([cat, n]) => (
          <div key={cat} style={{ flex: `${Math.max(n, 520)} 0 0` }}>
            <CatIcon cat={cat} />
            <b>{fmt(n)}</b>
            <span>{cat === "doc" ? "Room left for pages" : SEG_LABEL[cat]}</span>
          </div>
        ))}
      </div>
      <p className="eq">
        {fmt(d.budget)} − {fmt(d.reply)} − {fmt(d.fixed)} − {fmt(d.tools)} = <b>{fmt(d.room)}</b>
      </p>
    </Figure>
  );
}

/** 5. Match scores for the five pages. */
export function Scores({ d }: { d: Explainer["scores"] }) {
  const max = Math.max(...d.pages.map((p) => p.score));
  return (
    <Figure caption="The five pages returned for the Tenet question, ranked by match score. A higher score means more of the question's words, weighted by how rare each word is.">
      <p className="terms">
        Words it looks for:{" "}
        {d.terms.map((t) => (
          <mark key={t} className="q">
            {t}
          </mark>
        ))}
      </p>
      <div className="hbars">
        {d.pages.map((p) => (
          <div key={p.title} className="hbar">
            <span className="hl" title={p.title}>
              {p.title}
              {p.misleading && <em>about the wrong year</em>}
            </span>
            <span className="ht">
              <i className="c-doc" style={{ width: pct(p.score, max), opacity: p.keep ? 1 : 0.35 }} />
            </span>
            <span className="hv">{p.score.toFixed(1)}</span>
          </div>
        ))}
      </div>
    </Figure>
  );
}

/** 6. The same five pages under each of the four methods. */
export function Methods({ d }: { d: Explainer["methods"] }) {
  return (
    <Figure caption={`"${d.question}" with an ${fmt(d.budget)}-token window, which leaves ${fmt(d.room)} tokens for pages. Each outlined track is that room; filled blocks are the pages that went in, to scale.`}>
      <div className="multi">
        {d.methods.map((m) => {
          const kept = m.docs.filter((x) => x.keep);
          const out = m.docs.filter((x) => !x.keep);
          return (
            <div key={m.id}>
              <b>{m.name}</b>
              <div className="track">
                {kept.map((x, i) => (
                  <i key={i} className="c-doc" style={{ width: pct(x.n, d.room) }} title={`${x.title} · ${fmt(x.n)} tokens`} />
                ))}
              </div>
              <span>
                {kept.length} of {m.docs.length} pages in ({kept.map((x) => fmt(x.n)).join(" + ")} tokens)
              </span>
              <span className="muted">Left out: {out.map((x) => fmt(x.n)).join(", ")}</span>
            </div>
          );
        })}
      </div>
    </Figure>
  );
}

/** 7. One large page, whole and cut into passages. */
export function Passages({ d }: { d: Explainer["passages"] }) {
  const keptParts = d.parts.filter((p) => p.keep);
  const total = d.parts.reduce((s, p) => s + p.n, 0);
  return (
    <Figure caption={`"${d.title}" (${d.site}). Whole, it is larger than the room for pages, so none of it goes in. In passages, the ${keptParts.length} that match the question go in and the other ${d.parts.length - keptParts.length} stay out.`}>
      <div className="rows2">
        <span>Room for pages</span>
        <div className="track" style={{ width: pct(d.room, d.whole) }} />
        <span className="num">{fmt(d.room)}</span>
        <span>The whole page</span>
        <div className="track solid">
          <i className="c-doc" style={{ width: "100%", opacity: 0.35 }} />
        </div>
        <span className="num">{fmt(d.whole)}</span>
        <span>Its {d.parts.length} passages</span>
        <div className="track solid split">
          {d.parts.map((p, i) => (
            <i key={i} className={p.keep ? "c-doc" : ""} style={{ width: pct(p.n, total) }} title={`passage ${i + 1} · ${p.n} tokens · match score ${p.score}`} />
          ))}
        </div>
        <span className="num">{fmt(keptParts.reduce((s, p) => s + p.n, 0))} in</span>
      </div>
    </Figure>
  );
}

/** 8. A request that needs a lookup: who sends what to whom. */
export function ToolSequence({ d }: { d: Explainer["tools"] }) {
  const args = Object.entries(d.call.args)
    .map(([k, v]) => `${k}: ${v}`)
    .join(", ");
  const W = 700, X = [90, 350, 610], top = 44, gap = 46;
  const messages: [number, number, string][] = [
    [0, 1, `Request 1 · ${fmt(d.request1)} tokens`],
    [1, 0, `Call ${d.call.tool}`],
    [0, 2, "Run the lookup"],
    [2, 0, `Result · ${d.call.n} tokens`],
    [0, 1, "Request 2 · adds the call and its result"],
    [1, 0, `Answer · ${d.reference}`],
  ];
  const H = top + gap * messages.length + 24;
  return (
    <Figure caption={`"${d.question}" The pages say when he won but not that year's Best Picture, so the model calls ${d.call.tool}(${args}). The answer takes two requests.`}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Sequence diagram of a tool call between the assembler, the model and the Oscar table" style={{ width: "100%", height: "auto" }}>
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0 0L10 5L0 10z" fill="#16181d" />
          </marker>
        </defs>
        {["Assembler", "Model", "Oscar table"].map((name, i) => (
          <g key={name}>
            <rect x={X[i] - 62} y={4} width={124} height={26} rx={13} fill="#16181d" />
            <text x={X[i]} y={22} textAnchor="middle" fill="#fff" fontSize="13" fontWeight="600">
              {name}
            </text>
            <line x1={X[i]} x2={X[i]} y1={30} y2={H - 6} stroke="#c9ced8" strokeDasharray="4 4" />
          </g>
        ))}
        {messages.map(([from, to, label], i) => {
          const yy = top + gap * i + 26;
          const pad = from < to ? 4 : -4;
          return (
            <g key={i}>
              <text x={(X[from] + X[to]) / 2} y={yy - 8} textAnchor="middle" fontSize="12.5" fill="#16181d">
                {label}
              </text>
              <line x1={X[from] + pad} x2={X[to] - pad} y1={yy} y2={yy} stroke="#16181d" strokeWidth="1.5" markerEnd="url(#arrow)" />
            </g>
          );
        })}
      </svg>
    </Figure>
  );
}
