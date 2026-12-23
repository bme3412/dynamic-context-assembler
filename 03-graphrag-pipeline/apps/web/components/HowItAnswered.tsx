"use client";

import type { Path, QuestionResult } from "@/lib/api";
import { highlight, markWords } from "@/lib/text";
import type { View } from "./Inspector";
import PathView from "./PathView";

export type Tab = "rag" | "graph" | "sql" | "ceiling";

const correctOf = (paths: Path[], answers: { name: string; correct: boolean | null }[]) =>
  paths.map((p) => ({ p, correct: answers.find((a) => a.name === p.answer)?.correct ?? null }));

/** What each mode looked at to answer: the passages RAG read, the graph paths behind graph search's and
 * SQL's answers, the SQL itself, and the exact traversal. */
export default function HowItAnswered({ r, tab, onOpen }: { r: QuestionResult; tab: Tab; onOpen: (v: View) => void }) {
  if (tab === "rag") {
    const m = r.modes.rag;
    const right = markWords(m.answers.filter((a) => a.correct !== false).map((a) => a.name));
    const wrong = markWords(m.answers.filter((a) => a.correct === false).map((a) => a.name));
    const missed = markWords(m.missed);
    return (
      <div>
        <p className="explain">
          Text search found these 10 passages, and the model answered from them alone.{" "}
          {r.gold ? (
            <>
              Names of <mark className="ev">right answers</mark>, <mark className="bad">wrong answers</mark> and <mark className="q">missed answers</mark> are marked.
            </>
          ) : (
            <>The model&apos;s answers are marked.</>
          )}
        </p>
        <ol className="psgs">
          {m.passages!.map((p, i) => (
            <li key={p.id}>
              <button className="psgbtn" onClick={() => onOpen({ kind: "chunk", id: p.id })}>
                <span className="psghead">
                  <span>#{i + 1}</span>
                  <span>{p.header}</span>
                </span>
                <span className="psgsnip">
                  {highlight(p.text, [
                    { words: right, cls: "ev" },
                    { words: wrong, cls: "bad" },
                    { words: missed, cls: "q" },
                  ])}
                </span>
              </button>
            </li>
          ))}
        </ol>
        {m.reasoning && <p className="note">The model&apos;s own account: “{m.reasoning}”</p>}
      </div>
    );
  }

  if (tab === "graph") {
    const m = r.modes.graph;
    return (
      <div>
        <p className="explain">
          {r.seeds.length ? (
            <>
              The question names {r.seeds.map((s) => s.name).join(" and ")}. Walking the graph collected every fact within 3 links of it and gave the model those {m.n_facts} facts. For each answer, the
              path through the graph that supports it; every relation opens the passage it was extracted from.
            </>
          ) : (
            m.note
          )}
        </p>
        <div className="paths">
          {correctOf(m.paths ?? [], m.answers).map(({ p, correct }) => (
            <PathView key={p.answer} p={p} correct={correct} onOpen={onOpen} />
          ))}
        </div>
        {m.reasoning && <p className="note">The model&apos;s own account: “{m.reasoning}”</p>}
      </div>
    );
  }

  if (tab === "sql") {
    const m = r.modes.sql;
    return (
      <div>
        <p className="explain">
          The model wrote this query over the graph&apos;s <span className="mono">entities</span> and <span className="mono">edges</span> tables. Postgres ran it read-only and returned{" "}
          {m.n_rows} row{m.n_rows === 1 ? "" : "s"}; the first column is the answer.
          {m.attempts! > 1 && " The first query failed, and the model rewrote it from the error."}
          {m.error && ` It still failed: ${m.error}`}
        </p>
        <pre className="code">{m.sql}</pre>
        {(m.columns?.length ?? 0) > 1 && (m.rows?.length ?? 0) > 0 && (
          <>
            <h3 className="sub2">What it returned</h3>
            <div className="sqlrows">
              <table className="plain">
                <thead>
                  <tr>{m.columns!.map((c, i) => <th key={i} className={typeof m.rows![0][i] === "number" ? "r" : undefined}>{c}</th>)}</tr>
                </thead>
                <tbody>
                  {m.rows!.map((row, i) => (
                    <tr key={i}>
                      {row.map((v, j) => <td key={j} className={typeof v === "number" ? "r" : undefined}>{v === null ? "–" : String(v)}</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {m.n_rows! > m.rows!.length && <p className="note">First {m.rows!.length} of {m.n_rows} rows.</p>}
          </>
        )}
        {(m.paths?.length ?? 0) > 0 && (
          <>
            <h3 className="sub2">The same answers in the graph</h3>
            <div className="paths">
              {correctOf(m.paths!, m.answers).map(({ p, correct }) => (
                <PathView key={p.answer} p={p} correct={correct} onOpen={onOpen} />
              ))}
            </div>
          </>
        )}
      </div>
    );
  }

  const c = r.ceiling!;
  return (
    <div>
      <p className="explain">
        {c.applies
          ? "A hand-written query for this question type, run on the same graph with no model: the most the graph can give. Where it is wrong, the graph itself is wrong, and the fault is in how facts were extracted, not in how they were queried."
          : "The graph has no relation for this question (compensation consultants and proxy solicitors weren't extracted), so no query over it can answer. Only text search, which reads the filings, can."}
      </p>
      {c.paths.length > 0 ? (
        <div className="paths">
          {correctOf(c.paths, c.answers).map(({ p, correct }) => (
            <PathView key={p.answer} p={p} correct={correct} onOpen={onOpen} />
          ))}
        </div>
      ) : (
        <ul className="alist">
          {c.answers.map((a) => (
            <li key={a.name} className={a.correct ? "ok" : "no"}>
              <span aria-hidden>{a.correct ? "✓" : "✗"}</span>
              <span className="visually-hidden">{a.correct ? "correct: " : "not in the answer key: "}</span>
              {a.name}
            </li>
          ))}
          {c.answers.length === 0 && <li className="muted">No answer.</li>}
        </ul>
      )}
      {c.missed.length > 0 && <p className="missedl">Missed: {c.missed.join(", ")}</p>}
    </div>
  );
}
