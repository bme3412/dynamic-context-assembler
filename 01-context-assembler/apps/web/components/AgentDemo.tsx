"use client";

import { useEffect, useState } from "react";
import { api, type AgentItem, type AgentRun, type AgentRuns } from "@/lib/api";
import { fmt } from "@/lib/text";
import CatIcon from "./CatIcon";

const CATS: { id: string; label: string; of: (i: AgentItem) => boolean }[] = [
  { id: "prompt", label: "Instructions and the question", of: (i) => i.cat === "prompt" },
  { id: "tool", label: "Tool definitions", of: (i) => i.cat === "tool" },
  { id: "doc", label: "Web pages loaded up front", of: (i) => i.cat === "doc" },
  { id: "turn", label: "The model's earlier requests", of: (i) => i.cat === "turn" },
  { id: "result", label: "Tool results", of: (i) => i.cat === "result" && i.state !== "cleared" },
  { id: "digest", label: "Tool results cut to a digest", of: (i) => i.cat === "result" && i.state === "cleared" },
];

const sum = (items: AgentItem[], of: (i: AgentItem) => boolean) => items.filter(of).reduce((t, i) => t + i.n, 0);
const args = (a: Record<string, unknown>) =>
  Object.entries(a)
    .map(([k, v]) => `${k}: ${v}`)
    .join(", ");

function Verdict({ run }: { run: AgentRun }) {
  if (run.error) return <span className="bad">Did not finish</span>;
  if (run.of) return <span className={run.matches ? "good" : "bad"}>{run.matches ? "✓" : "✕"} {run.right!.length} of {run.of} right</span>;
  return <span className={run.matches ? "good" : "bad"}>{run.matches ? "✓ Right" : "✕ Wrong"}</span>;
}

/** Demo 2: recorded runs of an agent on a large window, under three rules for what each request carries. */
export default function AgentDemo() {
  const [d, setD] = useState<AgentRuns | null>(null);
  const [down, setDown] = useState(false);
  const [task, setTask] = useState(-1);
  const [policy, setPolicy] = useState("assembled");
  const [all, setAll] = useState(false);

  useEffect(() => {
    api.agent().then(setD, () => setDown(true));
  }, []);

  if (down) return <p className="notice err">The recorded agent runs could not be loaded.</p>;
  if (!d) return null;

  const long = d.questions.length - 1;
  const index = task < 0 ? long : task;
  const question = d.questions[index];
  const runs = d.policies.map((p) => ({ p, run: d.runs.find((r) => r.question === index && r.policy === p.id) })).filter((x) => x.run) as { p: AgentRuns["policies"][number]; run: AgentRun }[];
  const most = Math.max(...runs.map((x) => x.run.input_tokens));
  const least = Math.min(...runs.map((x) => x.run.input_tokens));
  const shown = runs.find((x) => x.p.id === policy) ?? runs[runs.length - 1];
  const run = shown.run;
  const peak = Math.max(...run.steps.map((s) => s.estimated));
  const steps = all || run.steps.length <= 10 ? run.steps : run.steps.slice(0, 10);
  const cut = run.steps.flatMap((s) => s.items).filter((i) => i.state === "cleared");
  const lastCut = run.steps[run.steps.length - 1].items.filter((i) => i.state === "cleared");

  return (
    <div className="agent">
      <section className="step">
        <div className="steph">
          <span className="stepn">1</span>
          <h2>The setup</h2>
        </div>
        <p>
          Here the window is <b>{fmt(d.budget)} tokens</b>, a size many current models offer or exceed. All {d.corpus.pages} archived web pages come to {fmt(d.corpus.tokens)} tokens, so the whole collection fits with
          room to spare. Nothing has to be left out.
        </p>
        <p>
          The model is also an agent now. It takes one action per step, such as a lookup in the Oscar records, and every step is a new request that reads the whole window again. So the question changes from
          what fits to <b>what each request should carry</b>.
        </p>
        <label className="sub2" htmlFor="agent-task" style={{ display: "block" }}>
          Task
        </label>
        <select id="agent-task" className="agentpick" value={index} onChange={(e) => (setTask(Number(e.target.value)), setAll(false))}>
          <option value={long}>Long task: answer all nine questions in one run</option>
          {d.questions.slice(0, long).map((q) => (
            <option key={q.index} value={q.index}>
              {q.kind}: {q.q}
            </option>
          ))}
        </select>
      </section>

      <section className="step">
        <div className="steph">
          <span className="stepn">2</span>
          <h2>Same model, same tools, {runs.length === 2 ? "two" : "three"} ways to fill the window</h2>
        </div>
        <p className="note" style={{ marginTop: 0 }}>
          Tokens read is the total across every request in the run. The bars share one scale.
          {most > least && (
            <>
              {" "}
              The largest run read <b>{Math.round(most / least)} times</b> as much as the smallest.
            </>
          )}
        </p>
        <div className="arms">
          {runs.map(({ p, run: r }) => (
            <button key={p.id} className={"arm" + (p.id === shown.p.id ? " on" : "")} aria-pressed={p.id === shown.p.id} onClick={() => (setPolicy(p.id), setAll(false))}>
              <span className="armh">
                <b>{p.name}</b>
                <Verdict run={r} />
              </span>
              <span className="muted">{p.id === "found" ? `The ${question.found.pages} pages the search returned for this question (${fmt(question.found.tokens)} tokens) go in up front. Nothing is ever removed.` : p.blurb}</span>
              <span className="armbar">
                <i style={{ width: `max(3px, ${(100 * r.input_tokens) / most}%)` }} />
              </span>
              <span className="armnums">
                <span>
                  <b>{fmt(r.input_tokens)}</b> tokens read
                </span>
                <span>
                  <b>{r.steps.length}</b> {r.steps.length === 1 ? "step" : "steps"}
                </span>
                <span>
                  <b>{fmt(r.peak)}</b> largest request
                </span>
              </span>
              {r.note && <span className={r.matches ? "muted" : "bad"}>{r.note}</span>}
            </button>
          ))}
        </div>
        {runs.length === 2 && <p className="caption">For the long task the search returns every page, so “send what the search found” is the same run as “send everything”.</p>}
      </section>

      <section className="step">
        <div className="steph">
          <span className="stepn">3</span>
          <h2>Step by step: {shown.p.name.toLowerCase()}</h2>
        </div>
        <p className="note" style={{ marginTop: 0 }}>
          Each row is one request. The bar is what the window held, to scale, and the full width is {fmt(peak)} tokens, the largest request in this run.
          {cut.length > 0 && ` By the last step, ${lastCut.length} old tool results had been cut to a one-line digest, from ${fmt(lastCut.reduce((t, i) => t + (i.was ?? 0), 0))} tokens to ${fmt(lastCut.reduce((t, i) => t + i.n, 0))}.`}
        </p>
        <div className="legend">
          {CATS.filter((c) => run.steps.some((s) => sum(s.items, c.of) > 0)).map((c) => (
            <span key={c.id}>
              {c.id === "digest" ? <i className="c-digest" /> : <CatIcon cat={c.id} />}
              {c.label}
            </span>
          ))}
        </div>
        <ol className="asteps">
          {steps.map((s) => (
            <li key={s.step}>
              <span className="stepno">{s.step}</span>
              <div>
                <div className="abar" title={CATS.map((c) => `${c.label}: ${fmt(sum(s.items, c.of))}`).join("\n")}>
                  {CATS.map((c) => {
                    const n = sum(s.items, c.of);
                    return n > 0 ? <i key={c.id} className={"c-" + c.id} style={{ width: `${(100 * n) / peak}%` }} /> : null;
                  })}
                </div>
                <div className="aact">
                  {s.calls.length ? (
                    s.calls.map((c, k) => (
                      <span key={k}>
                        <span className="tcall">{c.tool}</span> <span className="muted">{args(c.args)}</span> → {c.summary} <span className="muted num">({fmt(c.tokens)} tokens)</span>
                      </span>
                    ))
                  ) : (
                    <b>The model wrote its answer.</b>
                  )}
                </div>
              </div>
              <span className="num atok">
                <b>{fmt(s.input_tokens)}</b>
                <span className="muted">read</span>
              </span>
            </li>
          ))}
        </ol>
        {run.steps.length > 10 && (
          <button className="link" onClick={() => setAll(!all)}>
            {all ? "Show the first 10 steps only" : `Show all ${run.steps.length} steps`}
          </button>
        )}
      </section>

      <section className="step">
        <div className="steph">
          <span className="stepn">4</span>
          <h2>The answer</h2>
        </div>
        <div className="ansgrid">
          <div className="anscard">
            <span className="anslab">
              {run.model} answered · <Verdict run={run} />
            </span>
            {(run.answer ?? run.error ?? "").split(/\n+/).map((line, i) => (
              <p key={i}>{line}</p>
            ))}
          </div>
          <div className="anscard ref">
            <span className="anslab">Reference answer from the dataset</span>
            {question.reference.split(/\n+/).map((line, i) => (
              <p key={i}>{line}</p>
            ))}
          </div>
        </div>
        {run.note && <p className={"notice" + (run.matches ? "" : " err")}>{run.note}</p>}
      </section>

      <section className="step">
        <div className="steph">
          <span className="stepn">5</span>
          <h2>What to take from this, and what not to</h2>
        </div>
        <ul className="plainlist">
          <li>
            <b>A large window removes the limit, not the cost.</b> Loading every page costs about {fmt(d.corpus.tokens)} tokens on every step, whether or not the step needs them.
          </li>
          <li>
            <b>Extra pages can change the answer.</b> In these runs the wrong answers all came from the run that loaded every page. Open “Send everything” on the long task, or on the Lincoln and Wonder Woman
            questions, to see how.
          </li>
          <li>
            <b>Most of the saving is from fetching text only when it is needed.</b> Tool results in this dataset are small, so cutting old ones to a digest saves little here. It matters more as runs get
            longer.
          </li>
          <li>
            <b>These are single recorded runs.</b> Each is one real run of {run.model}, recorded on {d.recorded}. Another run can take different steps and give a different answer, so read the differences in
            correctness as examples, not rates.
          </li>
          <li>
            <b>Repeated text is cheaper, not free.</b> The provider caches a prefix it has seen before. In the “send everything” long task, {Math.round((100 * (d.runs.find((r) => r.question === long && r.policy === "everything")?.cached_tokens ?? 0)) / (d.runs.find((r) => r.question === long && r.policy === "everything")?.input_tokens ?? 1))}% of the tokens read were served from that cache at a reduced price.
          </li>
        </ul>
        <p className="caption">{d.graded} The agent was limited to one tool call per step.</p>
      </section>
    </div>
  );
}
