"use client";

import { useState } from "react";
import { MODES, PERFECT, type ModeKey, type QuestionResult } from "@/lib/api";
import type { Example } from "@/lib/examples";
import Chain from "./Chain";
import type { View } from "./Inspector";

/** "2 of 2 right", "1 right, 20 wrong": the plain-language score for one mode on one question. */
export function verdict(r: QuestionResult, mode: ModeKey) {
  const m = r.modes[mode];
  const total = r.gold?.answers.length ?? 0;
  const right = m.answers.filter((a) => a.correct).length;
  const wrong = m.answers.filter((a) => a.correct === false).map((a) => a.name);
  const score = wrong.length > 2 ? `${right} right, ${wrong.length} wrong` : `${right} of ${total} right`;
  const wrongText = wrong.length ? wrong.slice(0, 3).join(", ") + (wrong.length > 3 ? ` and ${wrong.length - 3} more` : "") : "";
  return { score, wrongText, good: right === total && !wrong.length };
}

function perfectText(c: NonNullable<QuestionResult["ceiling"]>) {
  if (!c.applies) return "can’t answer it either: no such relation exists in the graph.";
  if (!c.answers.length) return "finds nothing.";
  if (c.f1 === 1) return c.answers.length === 1 ? "finds the right answer too." : `finds all ${c.answers.length} right answers too.`;
  const names = c.answers.slice(0, 3).map((a) => a.name).join(", ");
  return `finds ${names}${c.answers.length > 3 ? ` and ${c.answers.length - 3} more` : ""}.`;
}

export default function ExamplePanel({ ex, r, onOpen }: { ex: Example; r: QuestionResult; onOpen: (v: View) => void }) {
  const [show, setShow] = useState<"" | "passages" | "sql">("");
  const c = r.ceiling;
  const chains = r.chains.slice(0, 2);

  return (
    <article className="expanel" role="tabpanel">
      <div className="exhead">
        <span className="anslab">{ex.kicker}</span>
        <p className="exq">{r.text}</p>
        <p className="excap">{ex.caption}</p>
      </div>

      <div className="exblock">
        <h3 className="exh good">
          The right answer <span>· from {r.gold?.source}</span>
        </h3>
        <div className="chips">
          {r.gold?.answers.map((a) => (
            <span key={a} className="okchip">
              ✓ {a}
            </span>
          ))}
        </div>
      </div>

      <div className="exblock">
        <h3 className="exh">
          The chain of facts <span>· each link opens the sentence it came from</span>
        </h3>
        {chains.length ? (
          <>
            {chains.map((ch) => (
              <Chain key={ch.answer} segments={ch.segments} onOpen={onOpen} />
            ))}
            {r.chains.length > chains.length && <p className="small muted">and {r.chains.length - chains.length} more like it, one per answer</p>}
          </>
        ) : (
          <p className="small muted">{ex.noChain ?? "No chain in the graph reaches this answer."}</p>
        )}
      </div>

      <div className="verdicts">
        {MODES.map((m) => {
          const v = verdict(r, m.key);
          return (
            <div key={m.key} className={"verdict m-" + m.key}>
              <span className="vname">{m.label}</span>
              <span className={"vscore " + (v.good ? "good" : "")}>{v.score}</span>
              {v.wrongText && <span className="vwrong">✗ {v.wrongText}</span>}
              <p>{ex.why[m.key]}</p>
            </div>
          );
        })}
      </div>

      {c && (
        <p className="perfect">
          <i className="dash" />
          <span>
            <b>A {PERFECT.toLowerCase()} over the graph</b>{" "}
            {perfectText(c)}
          </span>
        </p>
      )}

      <div className="exmore">
        <div className="exbtns">
          <button className="btn quiet" aria-expanded={show === "passages"} onClick={() => setShow(show === "passages" ? "" : "passages")}>
            {show === "passages" ? "Hide" : "Show"} the passages text search read
          </button>
          <button className="btn quiet" aria-expanded={show === "sql"} onClick={() => setShow(show === "sql" ? "" : "sql")}>
            {show === "sql" ? "Hide" : "Show"} the SQL the model wrote
          </button>
        </div>
        {show === "passages" && (
          <ol className="plist">
            {r.modes.rag.passages!.map((p) => (
              <li key={p.id}>
                <button className="link" onClick={() => onOpen({ kind: "chunk", id: p.id })}>
                  {p.header}
                </button>
              </li>
            ))}
          </ol>
        )}
        {show === "sql" && <pre className="code">{r.modes.sql.sql}</pre>}
      </div>
    </article>
  );
}
