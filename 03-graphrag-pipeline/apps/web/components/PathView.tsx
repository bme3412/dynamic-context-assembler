"use client";

import { REL_LABEL, type Node, type Path, type Step } from "@/lib/api";
import type { View } from "./Inspector";

export function NodeChip({ n, onOpen }: { n: Node; onOpen: (v: View) => void }) {
  return (
    <button className={"node " + n.kind + (n.corpus ? " corpus" : "")} onClick={() => onOpen({ kind: "entity", key: n.key })}>
      {n.name}
      {n.corpus && n.ticker && <small>{n.ticker}</small>}
    </button>
  );
}

function StepLine({ s, onOpen }: { s: Step; onOpen: (v: View) => void }) {
  const extra = s.title ? ` (${s.title})` : s.jurisdiction ? ` (${s.jurisdiction})` : "";
  return (
    <div className="stepline">
      <NodeChip n={s.from} onOpen={onOpen} />
      <button className="relbtn" title={`Source: “${s.evidence}”`} onClick={() => onOpen({ kind: "chunk", id: s.chunk, quote: s.evidence })}>
        {REL_LABEL[s.rel] ?? s.rel}
        {extra} →
      </button>
      <NodeChip n={s.to} onOpen={onOpen} />
    </div>
  );
}

/** How an answer is reached in the graph: the shortest path from a company the question names, then the
 * answer's other board seats and offices, which are usually the rest of the reason. Each relation opens the
 * passage it was extracted from. */
export default function PathView({ p, correct, onOpen }: { p: Path; correct: boolean | null; onOpen: (v: View) => void }) {
  return (
    <div className="pathcard">
      <div className="pathh">
        <span className={correct === null ? "" : correct ? "good" : "bad"}>{correct === null ? "•" : correct ? "✓" : "✗"}</span> <b>{p.answer}</b>
      </div>
      {!p.node && <p className="small muted">Not an entity in the neighbourhood the graph search looked at.</p>}
      {p.path.map((s, i) => (
        <StepLine key={"p" + i} s={s} onOpen={onOpen} />
      ))}
      {p.context.length > 0 && (
        <>
          <div className="ctxlab">and</div>
          {p.context.map((s, i) => (
            <StepLine key={"c" + i} s={s} onOpen={onOpen} />
          ))}
        </>
      )}
    </div>
  );
}
