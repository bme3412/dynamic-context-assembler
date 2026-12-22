"use client";

import { MODES, PERFECT, type Comparison, type ModeRow } from "@/lib/api";
import { f2 } from "@/lib/text";

const GROUPS: { key: "hop1" | "hop2" | "hop3"; label: string; n: string; note: (m: Record<string, ModeRow>) => string }[] = [
  { key: "hop1", label: "1 link", n: "15 questions", note: () => "All three do well. SQL loses points to one silent bug (example 5)." },
  { key: "hop2", label: "2 links", n: "26 questions", note: () => "Text search starts to miss. SQL nearly matches a perfect query." },
  {
    key: "hop3",
    label: "3 links",
    n: "20 questions",
    note: (m) => `Text search collapses. The graph still holds the answer (${f2(m.ceiling.hop3)} with a perfect query).`,
  },
];
const PLOT = 220; // px for a score of 1

/** How much of the answer each method finds, grouped by how many facts in a row a question needs. Every
 * number comes from the comparison endpoint (the mean over three runs). */
export default function Chart({ c }: { c: Comparison }) {
  const by = Object.fromEntries(c.modes.map((m) => [m.mode, m])) as Record<string, ModeRow>;
  return (
    <figure className="chart3">
      <div className="chart3h">
        <div>
          <h2 className="h2" style={{ marginBottom: 6 }}>
            How much of the answer each method finds
          </h2>
          <p className="muted">
            Grouped by how many facts in a row a question needs. A <b className="ink">link</b> is one fact joining two things, such as “KLA names Applied Materials as a competitor.” Scores run from 0
            to 1 and count both missed and wrong answers.
          </p>
        </div>
        <div className="legend" style={{ marginTop: 0 }}>
          {MODES.map((m) => (
            <span key={m.key}>
              <i className={"m-" + m.key} />
              {m.label}
            </span>
          ))}
          <span>
            <i className="dash" />
            {PERFECT}
          </span>
        </div>
      </div>
      <div className="chart3g">
        {GROUPS.map((g) => (
          <div key={g.key} className="cgroup">
            <div className="cplot" style={{ height: PLOT + 16 }}>
              <div className="cline" style={{ bottom: by.ceiling[g.key] * PLOT }} />
              <span className="clinev" style={{ bottom: by.ceiling[g.key] * PLOT + 4 }}>
                {f2(by.ceiling[g.key])}
              </span>
              {MODES.map((m) => (
                <i key={m.key} className={"cbar m-" + m.key} style={{ height: Math.max(2, by[m.key][g.key] * PLOT) }} title={`${m.label}: ${f2(by[m.key][g.key])}`} />
              ))}
            </div>
            <div className="cvals">
              {MODES.map((m) => (
                <span key={m.key}>{f2(by[m.key][g.key])}</span>
              ))}
            </div>
            <b className="cgl">
              {g.label} <span>· {g.n}</span>
            </b>
            <p className="cgn">{g.note(by)}</p>
          </div>
        ))}
      </div>
      <figcaption>
        Left out above: 10 questions about facts the graph was never built to hold, such as which consultant sets a company’s executive pay. On those, text search scores {f2(by.rag.lookups)} and
        both graph methods {f2(by.graph.lookups)} (example 3). Each method ran three times; these are the averages.
      </figcaption>
    </figure>
  );
}
