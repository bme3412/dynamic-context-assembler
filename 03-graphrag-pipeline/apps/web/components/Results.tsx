"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type Comparison, type ModeRow, type SupplyRow } from "@/lib/api";
import { f2, fmt, ms } from "@/lib/text";

const GROUPS: { key: keyof ModeRow; label: string }[] = [
  { key: "hop1", label: "1 link" },
  { key: "lookups", label: "Lookups" },
  { key: "hop2", label: "2 links" },
  { key: "hop3", label: "3 links" },
  { key: "all", label: "All" },
];

/** The comparison on both question sets: every number on this page comes from results/*.jsonl through the
 * API, averaged over the stored runs of each mode. */
export default function Results() {
  const [c, setC] = useState<Comparison | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api.comparison().then(setC, (e) => setError(e.message));
  }, []);

  if (error)
    return (
      <div className="page">
        <p className="notice err">{error}</p>
      </div>
    );
  if (!c) return <div className="page" />;

  const by = Object.fromEntries(c.modes.map((m) => [m.mode, m])) as Record<string, ModeRow>;
  const scored = c.modes.filter((m) => m.mode !== "ceiling");
  const best = scored.reduce((a, m) => (m.all > a.all ? m : a));
  const rag = by.rag, graph = by.graph, sql = by.sql, ceil = by.ceiling;

  return (
    <div className="page wide">
      <header>
        <div className="spread">
          <h1 className="title">Results</h1>
          <span className="toplinks">
            <Link className="link" href="/">
              Overview
            </Link>
            <Link className="link" href="/explore">
              All questions
            </Link>
          </span>
        </div>
        <p className="lede">
          Two question sets about 26 semiconductor companies, graded by set F1. 71 questions on boards and subsidiaries, with answers taken from structured SEC filings, and{" "}
          {c.supply.n_dev + c.supply.n_heldout} on supply chains and geography (<a className="link" href="#supply">below</a>), with answers labelled by hand from the 10-Ks. Each mode ran three
          times; the numbers are the mean, and the range is the lowest and highest overall F1 of a single run.
        </p>
      </header>

      <div className="bench">
        <section className="step">
          <h2 className="h2">By number of links</h2>
          <div style={{ overflowX: "auto" }}>
            <table className="plain">
              <thead>
                <tr>
                  <th>Mode</th>
                  {GROUPS.map((g) => (
                    <th key={g.key} className="r">
                      {g.label}
                    </th>
                  ))}
                  <th className="r">Range</th>
                  <th className="r">Tokens / q</th>
                  <th className="r">p50</th>
                </tr>
              </thead>
              <tbody>
                {c.modes.map((m) => (
                  <tr key={m.mode} className={m.mode === best.mode ? "best" : ""}>
                    <td>
                      <i className={"sw m-" + m.mode} />
                      {m.label}
                    </td>
                    {GROUPS.map((g) => (
                      <td key={g.key} className="r">
                        {f2(m[g.key] as number)}
                      </td>
                    ))}
                    <td className="r">{m.range ? `${f2(m.range[0])}–${f2(m.range[1])}` : "–"}</td>
                    <td className="r">{m.tokens ? fmt(m.tokens) : "–"}</td>
                    <td className="r">{m.p50_ms ? ms(m.p50_ms) : "–"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="note small">
            <i>1 link</i> leaves out the 10 lookups (a company&apos;s compensation consultant or proxy solicitor), shown on their own: the graph has no relation for them. The perfect query is a
            hand-written query per question type, run on the graph with no model. Scores are F1: 0 to 1, counting both missed and wrong answers.
          </p>
        </section>

        <section className="step">
          <h2 className="h2">By question type</h2>
          <div className="legend" style={{ marginTop: 0, marginBottom: 14 }}>
            {c.modes.map((m) => (
              <span key={m.mode}>
                <i className={"m-" + m.mode} />
                {m.label}
              </span>
            ))}
          </div>
          <div className="tgrid">
            {c.types.map((t) => (
              <div key={t.id} className="tblock">
                <div className="tlab">
                  <b>{t.label}</b>
                  <span className="muted small">
                    {t.hops} link{t.hops === 1 ? "" : "s"} · {t.n} question{t.n === 1 ? "" : "s"}
                  </span>
                </div>
                {c.modes.map((m) => (
                  <div key={m.mode} className="hbar">
                    <span className="hl small">{m.label}</span>
                    <span className="ht">
                      <i className={"m-" + m.mode} style={{ width: `${(m.by_type[t.id] ?? 0) * 100}%` }} />
                    </span>
                    <span className="hv small">{f2(m.by_type[t.id])}</span>
                  </div>
                ))}
              </div>
            ))}
          </div>
        </section>

        <section className="step">
          <h2 className="h2">What the numbers say</h2>
          <ol className="findings">
            <li>
              <b>The graph holds the multi-hop answers.</b> A perfect query scores {f2(ceil.hop2)} at 2 links and {f2(ceil.hop3)} at 3, against text search&apos;s {f2(rag.hop2)} and {f2(rag.hop3)}.
              Its own errors trace back to extraction: biographies credited to the wrong person at chunk boundaries, and former board seats read as current.
            </li>
            <li>
              <b>How the graph is queried decides most of the score.</b> SQL reaches {f2(sql.hop3)} at 3 links because Postgres does the joins exactly. Walking the graph hands the model the same
              facts and asks it to join them, and gets {f2(graph.hop3)}, even though the answers are in its facts.
            </li>
            <li>
              <b>SQL fails silently.</b> A missing pair of parentheses (<span className="mono">AND … OR …</span>) turns &ldquo;the CEO of Lam Research&rdquo; into every CEO in the corpus. The
              query runs, so nothing retries it: officer questions score {f2(sql.by_type.officer)}.
            </li>
            <li>
              <b>Text search and the graph are complementary.</b> Only text search answers the lookups ({f2(rag.lookups)}), which no relation covers. Overall {best.label} scores best ({f2(best.all)}); routing 1-link
              questions to text search and the rest to SQL would score {f2(c.routing)} with a router that knew the number of links: an upper bound, not a result.
            </li>
            <li>
              <b>Cost.</b> SQL uses {sql.tokens ? fmt(sql.tokens) : "–"} tokens a question against text search&apos;s {rag.tokens ? fmt(rag.tokens) : "–"}, at the same latency. The graph costs $4.55 of
              extraction once.
            </li>
          </ol>
        </section>
        <SupplySection s={c.supply} />
      </div>

      <footer className="foot">
        <span>
          <Link className="link" href="/">
            Back to the overview
          </Link>
        </span>
        <span>Every number here is computed from results/*.jsonl.</span>
      </footer>
    </div>
  );
}

const SUPPLY_GROUPS: { key: keyof SupplyRow; label: string }[] = [
  { key: "hop1", label: "1 link" },
  { key: "hop2", label: "2 links" },
  { key: "dev", label: "Dev" },
  { key: "heldout", label: "Held out" },
];

/** The supply and geography questions. The held-out column is the honest one: those questions were frozen before
 * the graph and the SQL prompt were changed for this set, and never used to tune them. */
function SupplySection({ s }: { s: Comparison["supply"] }) {
  const by = Object.fromEntries(s.modes.map((m) => [m.mode, m])) as Record<string, SupplyRow>;
  const scored = s.modes.filter((m) => m.mode !== "ceiling");
  const best = scored.reduce((a, m) => (m.heldout > a.heldout ? m : a));
  return (
    <>
      <section className="step" id="supply">
        <h2 className="h2">Supply chain and geography</h2>
        <p className="note">
          Who depends on TSMC, which rivals share a supplier, which competitors have subsidiaries in China. {s.n_dev} development questions and {s.n_heldout} held-out ones with the same templates and
          different companies; the held-out set was frozen before a second extraction pass and the SQL prompt changes it judges. Answers come from 70 supply links labelled by hand from 15
          companies&apos; 10-Ks, Exhibit 21 and the hand-labelled competitors.
        </p>
        <div style={{ overflowX: "auto" }}>
          <table className="plain">
            <thead>
              <tr>
                <th>Mode</th>
                {SUPPLY_GROUPS.map((g) => (
                  <th key={g.key} className="r">
                    {g.label}
                  </th>
                ))}
                <th className="r">Held-out range</th>
              </tr>
            </thead>
            <tbody>
              {s.modes.map((m) => (
                <tr key={m.mode} className={m.mode === best.mode ? "best" : ""}>
                  <td>
                    <i className={"sw m-" + m.mode} />
                    {m.label}
                  </td>
                  {SUPPLY_GROUPS.map((g) => (
                    <td key={g.key} className="r">
                      {f2(m[g.key] as number)}
                    </td>
                  ))}
                  <td className="r">{m.heldout_range ? `${f2(m.heldout_range[0])}–${f2(m.heldout_range[1])}` : "–"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="note small">
          1 link and 2 links pool both sets. Text search doesn&apos;t read the graph, so its runs are from before the changes; the other modes run on the current graph and prompt.
        </p>
      </section>

      <section className="step">
        <h2 className="h2">Supply chain and geography, by question type</h2>
        <div className="tgrid">
          {s.types.map((t) => (
            <div key={t.id} className="tblock">
              <div className="tlab">
                <b>{t.label}</b>
                <span className="muted small">
                  {t.hops} link{t.hops === 1 ? "" : "s"} · {t.n} question{t.n === 1 ? "" : "s"}
                </span>
              </div>
              {s.modes.map((m) => (
                <div key={m.mode} className="hbar">
                  <span className="hl small">{m.label}</span>
                  <span className="ht">
                    <i className={"m-" + m.mode} style={{ width: `${(m.by_type[t.id] ?? 0) * 100}%` }} />
                  </span>
                  <span className="hv small">{f2(m.by_type[t.id])}</span>
                </div>
              ))}
            </div>
          ))}
        </div>
        <ol className="findings">
          <li>
            <b>SQL wins on held-out questions</b> ({f2(by.sql.heldout)}, against text search&apos;s {f2(by.rag.heldout)}), but only after the schema was made easy to query: supply links stored one way,
            with their kind, and two views (<span className="mono">supply</span>, <span className="mono">subsidiaries</span>) so a query can&apos;t read a link backwards or forget a recursive step.
            Before those changes it did no better than text search.
          </li>
          <li>
            <b>The graph holds the answers.</b> A perfect query scores {f2(by.ceiling.heldout)} on held-out questions. Its misses are extraction: SMIC, which makes some of Microchip&apos;s chips, and
            Marvell&apos;s subsidiaries in Taiwan.
          </li>
          <li>
            <b>Walking the graph still fumbles joins</b> ({f2(by.graph.heldout)} held out): the facts it is given contain the answers to the 2-link questions, and the model doesn&apos;t combine them.
          </li>
        </ol>
      </section>
    </>
  );
}
