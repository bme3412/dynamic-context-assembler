"use client";

import type { Assembled, Entry, Meta, ModelAnswer } from "@/lib/api";
import { fmt } from "@/lib/text";

export interface AnswerState {
  status: "idle" | "loading" | "done";
  result?: ModelAnswer;
  key?: string;
}

interface Props {
  data: Assembled;
  llm: Meta["llm"];
  answer: AnswerState;
  stale: boolean;
  onRun: () => void;
  onRead: (di: number, pi: number) => void;
  onEvidence: () => void;
}

const CHECK = {
  docs: "The selected pages contain what the reference answer needs.",
  tool: "The selected pages do not state it. A lookup tool in the request can supply it.",
  none: "This context does not contain what the reference answer needs.",
};

function sources(entries: Entry[]) {
  const seen = new Set<string>();
  return entries.filter((e) => {
    if (e.cat !== "doc" || !e.keep || seen.has(e.meta.key!)) return false;
    seen.add(e.meta.key!);
    return true;
  });
}

interface Ceremony {
  year: number;
  wins: number;
  nominations: number;
}

/** A lookup result in a line or two, whatever shape the tool returned. */
function summarize(result: unknown): string[] {
  const r = (result ?? {}) as Record<string, unknown>;
  if (typeof r.error === "string") return [r.error];
  if (Array.isArray(r.ceremonies)) {
    const ceremonies = r.ceremonies as Ceremony[];
    if (!ceremonies.length) return ["No wins or nominations on record."];
    return ceremonies.map((c) => `${c.year} ceremony: ${c.wins} ${c.wins === 1 ? "win" : "wins"} from ${c.nominations} ${c.nominations === 1 ? "nomination" : "nominations"}`);
  }
  if (typeof r.winner === "string") return [`Winner, ${r.category} ${r.year}: ${r.winner}`];
  if (Array.isArray(r.winners)) return [`${r.winners.length} winners returned for ${r.category}.`];
  if (Array.isArray(r.results)) return [`${r.results.length} passages returned.`];
  const text = JSON.stringify(result);
  return [text.length > 160 ? text.slice(0, 160) + "…" : text];
}

/** Step 4: what the model said from this request, how it got there, and where it came from. */
export default function Answer({ data, llm, answer, stale, onRun, onRead, onEvidence }: Props) {
  if (data.failed) return <p className="notice">No request was built, so there is nothing to answer from. Make the window larger.</p>;

  const q = data.question;
  const ev = data.evaluation;
  const result = answer.result;
  const steps = result?.steps ?? [];
  const calls = steps.flatMap((s) => s.calls);
  const pages = sources(data.entries);
  const first = steps[0];
  const answered = llm.available && answer.status === "done" && result?.answer !== undefined;

  let main;
  if (!llm.available) {
    main = (
      <>
        {q.reference && (
          <div className="anscard">
            <span className="anslab">Reference answer from the dataset</span>
            <p>{q.reference}</p>
          </div>
        )}
        <p className="notice">
          No model is connected{q.reference ? "" : ", so a typed question cannot be answered yet"}. Add <span className="mono">OPENAI_API_KEY</span> to <span className="mono">.env</span> and restart the API.
        </p>
      </>
    );
  } else if (answer.status === "loading") {
    main = (
      <div className="pending">
        <span className="spin" /> Sending the request to {llm.model}…
      </div>
    );
  } else if (result?.error) {
    main = (
      <>
        <p className="notice err">{result.error}</p>
        <div className="acts">
          <button className="btn" onClick={onRun}>
            Try again
          </button>
        </div>
      </>
    );
  } else if (answered) {
    main = (
      <>
        <div className="anscard">
          <span className="anslab">{result!.model} answered</span>
          {(result!.answer || "The model returned no text.").split(/\n\s*\n/).map((para, i) => (
            <p key={i}>{para}</p>
          ))}
        </div>
        {result!.truncated && <p className="notice">The answer hit the room kept for it and was cut off. Keep more room for the answer in the settings.</p>}
        {stale && (
          <p className="notice">
            The request has changed since this answer.{" "}
            <button className="link" onClick={onRun}>
              Send the new request
            </button>
          </p>
        )}
      </>
    );
  } else {
    main = (
      <>
        <button className="btn" onClick={onRun}>
          Send this request to {llm.model}
        </button>
        <p className="note">The model sees only what is in the window above.</p>
      </>
    );
  }

  return (
    <>
      {main}

      {answered && (
        <>
          <p className="sub2">How the model got there</p>
          <ol className="trail">
            {steps.map((s, i) => (
              <li key={i}>
                <span className="tdot">{i + 1}</span>
                <div>
                  <b>Request {i + 1}</b> <span className="muted num">· {fmt(s.input_tokens)} tokens read</span>
                  <div className="tnext">
                    {s.calls.length ? (
                      <>
                        The model asked for {s.calls.length === 1 ? "a lookup" : `${s.calls.length} lookups`}:{" "}
                        {s.calls.map((c, k) => (
                          <span key={k} className="tcall">
                            {c.tool}
                          </span>
                        ))}
                      </>
                    ) : (
                      <>The model wrote its answer ({fmt(s.output_tokens)} tokens).</>
                    )}
                  </div>
                </div>
              </li>
            ))}
          </ol>
          <div className="stats">
            <div>
              <b>{steps.length}</b>
              <span>{steps.length === 1 ? "request" : "requests"}</span>
            </div>
            <div>
              <b>{fmt(result!.input_tokens ?? 0)}</b>
              <span>tokens read</span>
            </div>
            <div>
              <b>{fmt(result!.output_tokens ?? 0)}</b>
              <span>tokens written</span>
            </div>
            <div>
              <b>{((result!.ms ?? 0) / 1000).toFixed(1)}s</b>
              <span>total time</span>
            </div>
          </div>
          {first && (
            <p className="caption">
              For the first request the assembler counted {fmt(first.estimated_input)} tokens and the API billed {fmt(first.input_tokens)}.
            </p>
          )}
        </>
      )}

      {(answered || !llm.available) && (
        <>
          <p className="sub2">Where this comes from</p>
          <div className="srcgrid">
            {calls.map((c, i) => (
              <div key={"c" + i} className="src lookup">
                <span className="badge">
                  <i className="c-tool" />
                  Lookup in the Oscar records
                </span>
                <b className="mono">{c.tool}</b>
                <span className="muted">
                  {Object.entries(c.args)
                    .map(([k, v]) => `${k}: ${v}`)
                    .join(", ")}
                </span>
                {c.fits ? summarize(c.result).map((line, k) => <span key={k}>{line}</span>) : <span className="bad">The result was too large for the window and was not sent.</span>}
                <span className="muted num">{fmt(c.tokens)} tokens</span>
              </div>
            ))}
            {pages.slice(0, 6).map((e) => (
              <div key={e.id} className="src">
                <span className="badge">
                  <i className="c-doc" />
                  Web page · {e.meta.site}
                </span>
                <b>{e.meta.title}</b>
                <button className="link" onClick={() => onRead(e.meta.di!, e.meta.pi!)}>
                  Read the page
                </button>
              </div>
            ))}
          </div>
          {pages.length > 6 && <p className="caption">And {pages.length - 6} more pages in the window.</p>}
          {!calls.length && !pages.length && <p className="note">No pages or lookups were in the request.</p>}
        </>
      )}

      {ev && ev.verdict !== "fail" && (
        <div className={"evbox " + ev.verdict}>
          <i className={"dot " + ev.verdict} />
          <span>
            <b>Evidence check.</b> {CHECK[ev.verdict]}
            {ev.risks.length > 0 && ` It also holds text pointing at “${ev.risks[0].answer}”.`}{" "}
            <button className="link" onClick={onEvidence}>
              See the full check
            </button>
            {llm.available && q.reference && (
              <span className="refans">
                Reference answer: <b>{q.reference}</b>
              </span>
            )}
          </span>
        </div>
      )}
    </>
  );
}
