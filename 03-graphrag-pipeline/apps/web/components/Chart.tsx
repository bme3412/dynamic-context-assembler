"use client";

import { MODES, PERFECT, type Comparison, type SupplyRow } from "@/lib/api";
import { f2 } from "@/lib/text";

const GROUPS: { key: "hop1" | "hop2"; hops: number; label: string; note: (m: Record<string, SupplyRow>) => string }[] = [
  {
    key: "hop1",
    hops: 1,
    label: "1 link",
    note: () => "SQL leads. Walking the graph misses questions about a company outside the corpus (example 3).",
  },
  {
    key: "hop2",
    hops: 2,
    label: "2 links",
    note: (m) => `Text search collapses. The graph still holds the answer (${f2(m.ceiling.hop2)} with a perfect query), and SQL finds most of it.`,
  },
];
const PLOT = 220; // px for a score of 1

/** How much of the answer each method finds on the supply and geography questions, grouped by how many facts
 * in a row a question needs. Every number comes from the comparison endpoint (the mean over three runs). */
export default function Chart({ c }: { c: Comparison }) {
  const s = c.supply;
  const by = Object.fromEntries(s.modes.map((m) => [m.mode, m])) as Record<string, SupplyRow>;
  const count = (hops: number) => s.types.filter((t) => t.hops === hops).reduce((n, t) => n + t.n, 0);
  return (
    <figure className="chart3">
      <div className="chart3h">
        <div>
          <h2 className="h2" style={{ marginBottom: 6 }}>
            How much of the answer each method finds
          </h2>
          <p className="muted">
            Grouped by how many facts in a row a question needs. A <b className="ink">link</b> is one fact joining two things, such as “TSMC makes NVIDIA’s chips.” Scores run from 0 to 1 and count
            both missed and wrong answers.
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
      <div className="chart3g two">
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
              {g.label} <span>· {count(g.hops)} questions</span>
            </b>
            <p className="cgn">{g.note(by)}</p>
          </div>
        ))}
      </div>
      <figcaption>
        All {s.n_dev + s.n_heldout} questions, each method run three times; these are the averages. {s.n_heldout} of them were held out, frozen before the last changes to the graph and the SQL
        prompt: on those, SQL scores {f2(by.sql.heldout)}, walking the graph {f2(by.graph.heldout)} and text search {f2(by.rag.heldout)}.
      </figcaption>
    </figure>
  );
}
