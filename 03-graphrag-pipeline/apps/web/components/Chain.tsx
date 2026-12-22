"use client";

import { REL_LABEL, type Segment } from "@/lib/api";
import type { View } from "./Inspector";
import { NodeChip } from "./PathView";

/** One chain of facts, read left to right from the company the question names. Each link is a button that
 * opens the sentence the relation was extracted from. */
export default function Chain({ segments, onOpen }: { segments: Segment[]; onOpen: (v: View) => void }) {
  return (
    <div className="chain">
      {segments.map((s, i) => {
        if ("node" in s) {
          // A subsidiary's country goes after its name: "Beta CAE Systems UK Limited · United Kingdom".
          const prev = segments[i - 1];
          // (only when the link points back to the subsidiary; a forward link would land on the parent)
          const place = prev && "link" in prev && prev.link.rel === "SUBSIDIARY_OF" && prev.link.dir === "back" ? prev.link.jurisdiction : null;
          return (
            <span key={i} className="chainnode">
              <NodeChip n={s.node} onOpen={onOpen} />
              {place && <span className="place">{place}</span>}
            </span>
          );
        }
        if ("gap" in s) return <span key={i} className="chaingap" aria-hidden />;
        const l = s.link;
        const label = (REL_LABEL[l.rel] ?? l.rel.toLowerCase()) + (l.title ? ` (${l.title})` : "");
        return (
          <button key={i} className="chainlink" title={`Source: “${l.evidence}”`} onClick={() => onOpen({ kind: "chunk", id: l.chunk, quote: l.evidence })}>
            {l.dir === "back" ? `← ${label}` : `${label} →`}
          </button>
        );
      })}
    </div>
  );
}
