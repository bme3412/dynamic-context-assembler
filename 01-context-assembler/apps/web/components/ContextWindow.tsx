"use client";

import CatIcon from "./CatIcon";
import { useEffect, useRef, useState } from "react";
import { api, type Assembled, type Entry, type Meta, type QuestionRef, type Settings, type Sweep } from "@/lib/api";
import { fmt, highlight, SHORT_REASONS, specsFor } from "@/lib/text";
import RecallChart, { SERIES } from "./RecallChart";

const CATS: [Entry["cat"], string][] = [
  ["prompt", "Instructions"],
  ["tool", "Tool schemas"],
  ["doc", "Documents"],
  ["reply", "Reply reserve"],
];
const budgetFromSlider = (v: number) => Math.round((256 * Math.pow(64, v / 100)) / 32) * 32;
const sliderFromBudget = (b: number) => Math.round((100 * Math.log(b / 256)) / Math.log(64));

interface Props {
  meta: Meta;
  data: Assembled;
  question: QuestionRef;
  settings: Settings;
  change: (patch: Partial<Settings>) => void;
  part: "controls" | "results" | "more";
  evidenceOpen: boolean;
  setEvidenceOpen: (open: boolean) => void;
  onJump: (id: string) => void;
  onRead: (di: number, pi: number) => void;
  onReset: () => void;
}

function Seg<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: [T, string][]; onChange: (v: T) => void }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map(([v, name]) => (
        <button key={v} aria-pressed={v === value} onClick={() => onChange(v)}>
          {name}
        </button>
      ))}
    </div>
  );
}

/** Two halves of one thing: the controls (left column) and what they produce (right column). */
export default function ContextWindow({ meta, data, question, settings, change, part, evidenceOpen, setEvidenceOpen, onJump, onRead, onReset }: Props) {
  const kept = data.entries.filter((e) => e.keep).sort((a, b) => CATS.findIndex((c) => c[0] === a.cat) - CATS.findIndex((c) => c[0] === b.cat));
  const docs = data.entries.filter((e) => e.cat === "doc");
  const pages = settings.unit === "page";
  const unit = pages ? "pages" : "passages";
  const found = docs.reduce((s, e) => s + e.n, 0);
  const sources = new Set(docs.map((e) => e.meta.key)).size;
  const copies = docs.filter((e) => e.meta.dup && e.meta.pi! <= 0).length;
  const fixed = data.entries.filter((e) => e.fixed && e.cat === "prompt").reduce((s, e) => s + e.n, 0);
  const room = Math.max(settings.budget - settings.reserve - fixed - data.counts.tool, 0);
  const byId = Object.fromEntries(data.compare.map((r) => [r.id, r]));
  const sequential = settings.strategy !== "knap";

  // Walk the documents in the order they were considered, tracking the room that is left.
  const fill = docs.reduce<{ e: Entry; before: number; after: number }[]>((rows, e) => {
    const before = rows.length ? rows[rows.length - 1].after : room;
    return [...rows, { e, before, after: e.keep ? before - e.n : before }];
  }, []);
  const shown = pages ? fill : fill.slice(0, 6);

  if (part === "more")
    return (
      <div className="more">
          <details className="sub">
            <summary>Compare the four methods across every sample question</summary>
            <Lazy>
              <Compare data={data} settings={settings} change={change} />
            </Lazy>
          </details>
          <details className="sub">
            <summary>See the exact request sent to the model</summary>
            <Lazy>
              <RequestView data={data} question={question} settings={settings} />
            </Lazy>
          </details>
          {data.evaluation && (
            <details className="sub" id="evidence" open={evidenceOpen} onToggle={(e) => e.currentTarget.open !== evidenceOpen && setEvidenceOpen(e.currentTarget.open)}>
              <summary>Check whether the answer&apos;s evidence made it in</summary>
              <div>
                <Evidence data={data} onRead={onRead} />
              </div>
            </details>
          )}
      </div>
    );

  if (part === "controls")
    return (
      <>
      <div className="budget">
        <label htmlFor="budget">Size of the model&apos;s window</label>
        <output>
          {fmt(settings.budget)} <small>tokens</small>
        </output>
      </div>
      <input id="budget" type="range" min={0} max={100} step={1} value={sliderFromBudget(settings.budget)} onChange={(e) => change({ budget: budgetFromSlider(+e.target.value) })} />

        <div className="advin">
          <div className="field">
            <span className="lab">When they don&apos;t all fit, which {unit} get in?</span>
            <div className="cards">
              {meta.strategies.map((s) => (
                <button key={s.id} aria-pressed={s.id === settings.strategy} onClick={() => change({ strategy: s.id })}>
                  <b>{s.name}</b>
                  <span>{s.desc}</span>
                  <em>
                    keeps {byId[s.id].kept} of {byId[s.id].total}
                    {byId[s.id].recall !== null && (byId[s.id].recall === 1 ? " · has the answer" : " · misses the answer")}
                  </em>
                </button>
              ))}
            </div>
          </div>
          <div className="field">
            <span className="lab">Whole pages, or pieces of pages?</span>
            <Seg label="Unit of selection" value={settings.unit} options={[["page", "Whole pages"], ["passage", "Passages"]]} onChange={(v) => change({ unit: v, off: [], pin: [] })} />
            <details className="why"><summary>Why it matters</summary><p>A whole page is all or nothing: a 5,000-token page cannot go into 3,000 tokens of room, even if one paragraph of it holds the answer. Cut into passages of about 220 tokens, that paragraph can go in alone.</p></details>
          </div>
          <div className="field">
            <span className="lab">Which lookup tools does the model get?</span>
            <Seg label="Tool schemas" value={settings.tools} options={[["all", "All five"], ["routed", "Only needed"], ["none", "None"]]} onChange={(v) => change({ tools: v })} />
            <details className="why"><summary>Why it matters</summary><p>
              A tool lets the model look something up in a table of Oscar results instead of relying on the pages. Describing a tool to the model costs tokens whether or not it gets used: all five cost {fmt(data.entries.filter((e) => e.cat === "tool").reduce((s, e) => s + e.n, 0))}.
            </p></details>
          </div>
          <div className="field">
            <label htmlFor="reserve">
              Room kept for the answer <span className="num">{fmt(settings.reserve)} tokens</span>
            </label>
            <input id="reserve" type="range" min={64} max={2048} step={64} value={settings.reserve} onChange={(e) => change({ reserve: +e.target.value })} style={{ margin: 0 }} />
            <details className="why"><summary>Why it matters</summary><p>The model&apos;s answer has to fit in the same window as what it reads. This much is set aside before anything else is placed. Too little and the answer gets cut off.</p></details>
          </div>
          <div className="field">
            <span className="lab">Smaller choices</span>
            <div className="checks">
              <label>
                <input type="checkbox" checked={settings.dedupe} onChange={(e) => change({ dedupe: e.target.checked })} />
                <span>
                  Skip pages the search returned more than once <span className="muted">({copies ? `${copies} here` : "none here"})</span>
                </span>
              </label>
              <label>
                <input type="checkbox" checked={settings.style} onChange={(e) => change({ style: e.target.checked })} />
                <span>
                  Include the optional formatting instructions <span className="muted">(34 tokens, added last if there is room)</span>
                </span>
              </label>
            </div>
          </div>
          <div>
            <button className="btn quiet" onClick={onReset}>
              Reset to defaults
            </button>
          </div>
        </div>
      </>
    );

  return (
    <>
      <p className="explain">
        The search found{" "}
        <b>
          {docs.length} {unit} totalling {fmt(found)} tokens
        </b>
        {!pages && ` (from ${sources} pages)`}. The window holds <b>{fmt(settings.budget)}</b>, and some of that is already spoken for.
        <span className="muted"> (A token is about three quarters of a word.)</span>
      </p>

      {data.failed ? (
        <p className="notice err">
          The instructions, the question and the space kept for the answer need {fmt(data.requiredTotal)} tokens, more than this window holds. No request can be built. Make the window larger.
        </p>
      ) : (
        <>
          <table className="ledger">
            <tbody>
              <tr>
                <td>Window</td>
                <td className="r">{fmt(settings.budget)}</td>
              </tr>
              <tr>
                <td>
                  <CatIcon cat="reply" />
                  Kept empty for the model&apos;s answer
                </td>
                <td className="r">− {fmt(settings.reserve)}</td>
              </tr>
              <tr>
                <td>
                  <CatIcon cat="prompt" />
                  Instructions and your question
                </td>
                <td className="r">− {fmt(fixed)}</td>
              </tr>
              <tr>
                <td>
                  <CatIcon cat="tool" />
                  Tool definitions <span className="muted">({data.entries.filter((e) => e.cat === "tool" && e.keep).length} lookup tools the model may call)</span>
                </td>
                <td className="r">− {fmt(data.counts.tool)}</td>
              </tr>
              <tr className="total">
                <td>
                  <CatIcon cat="doc" />
                  Room left for {unit}
                </td>
                <td className="r">{fmt(room)}</td>
              </tr>
            </tbody>
          </table>

          <div className="bar" role="group" aria-label="The window, one segment per item">
            {kept.map((e) => (
              <button key={e.id} className={"c-" + e.cat} style={{ flex: `${e.n} 0 0` }} title={`${e.name} · ${fmt(e.n)} tokens`} aria-label={`${e.name}, ${e.n} tokens`} onClick={() => onJump(e.id)} />
            ))}
            <div className="free" style={{ flex: `${data.free} 0 0` }} title={`Unused · ${fmt(data.free)} tokens`} />
          </div>
          <p className="caption">The window as sent. Each block is one item, sized by its tokens. Grey on the right is unused ({fmt(data.free)} tokens).</p>

          <p className="summary">
            <b>
              {docs.filter((e) => e.keep).length} of {docs.length} {unit} fit.
            </b>{" "}
            {meta.strategies.find((x) => x.id === settings.strategy)!.desc}
          </p>
          <ol className="fill">
            {shown.map(({ e, before, after }, i) => (
              <li key={e.id} className={e.keep ? "in" : "out"}>
                <button onClick={() => onJump(e.id)}>
                  <span className="rk">{i + 1}</span>
                  <span className="nm">
                    {e.name}
                    {!pages && <span className="muted"> · passage {e.meta.pi! + 1}</span>}
                  </span>
                  <span className="tk">{fmt(e.n)}</span>
                  <span className="rs">
                    {e.keep
                      ? sequential
                        ? `fits, ${fmt(after)} left`
                        : "in the best combination"
                      : e.reason === "Over budget"
                        ? sequential
                          ? `too big, only ${fmt(before)} left`
                          : "does not fit"
                        : (SHORT_REASONS[e.reason] ?? e.reason.toLowerCase())}
                  </span>
                </button>
              </li>
            ))}
          </ol>
          {fill.length > shown.length && <p className="caption">And {fill.length - shown.length} more passages, all listed in step 4.</p>}
          <p className="note">{data.lesson}</p>
        </>
      )}

    </>
  );
}

/** Renders its children only once the surrounding <details> has been opened. */
function Lazy({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const details = ref.current?.parentElement as HTMLDetailsElement | null;
    if (!details) return;
    const onToggle = () => details.open && setShown(true);
    details.addEventListener("toggle", onToggle);
    return () => details.removeEventListener("toggle", onToggle);
  }, []);
  return <div ref={ref}>{shown && children}</div>;
}

function Evidence({ data, onRead }: { data: Assembled; onRead: (di: number, pi: number) => void }) {
  const ev = data.evaluation!;
  const specs = specsFor(data.question);
  return (
    <>
      <p>
        Reference answer from the dataset: <b>{data.question.reference}</b>
        {data.question.cragAnswer === "invalid question" && <span className="muted"> (CRAG marks this question as a false premise)</span>}
      </p>
      <p className="note" style={{ marginBottom: 14 }}>
        This check runs without a model. It tests whether the selected context contains each fact the reference answer needs, using hand-written patterns the strategies never see.
      </p>
      <ul className="facts">
        {ev.facts.map((f, i) => (
          <li key={i}>
            <div className="check" style={{ marginTop: 0 }}>
              <i className={"dot " + f.how} />
              <span>
                <b>{f.label}</b> <span className="muted">· {{ docs: "found in a selected page", tool: "needs a tool call", none: "missing" }[f.how]}</span>
              </span>
            </div>
            {f.how === "docs" && f.hit ? (
              <blockquote>
                {highlight(f.hit.excerpt, specs)}
                <cite>
                  {f.hit.title} · {f.hit.site} ·{" "}
                  <button className="link" onClick={() => onRead(f.hit!.di, f.hit!.pi)}>
                    Read in context
                  </button>
                </cite>
              </blockquote>
            ) : (
              <blockquote>
                {f.how === "tool" ? (
                  <>
                    The lookup tool <span className="mono">{f.tool}</span> is in the request and can supply this.
                  </>
                ) : f.available ? (
                  "A page that states this was left out of the context."
                ) : (
                  "No retrieved page states this, and no lookup tool that could is in the request."
                )}
              </blockquote>
            )}
          </li>
        ))}
        {ev.risks.map((r, i) => (
          <li key={"r" + i}>
            <div className="check" style={{ marginTop: 0 }}>
              <i className="dot risk" />
              <span>
                <b>Misleading text in the context</b> <span className="muted">· {r.label}</span>
              </span>
            </div>
            <blockquote>
              {highlight(r.hit.excerpt, specs)}
              <cite>
                {r.hit.title} ·{" "}
                <button className="link" onClick={() => onRead(r.hit.di, r.hit.pi)}>
                  Read in context
                </button>
              </cite>
            </blockquote>
          </li>
        ))}
      </ul>
    </>
  );
}

function RequestView({ data, question, settings }: { data: Assembled; question: QuestionRef; settings: Settings }) {
  const [full, setFull] = useState(false);
  const [body, setBody] = useState<{ request: unknown } | null>(null);
  useEffect(() => {
    let live = true;
    api.request(question, settings, full).then((r) => live && setBody(r), () => {});
    return () => {
      live = false;
    };
  }, [question, settings, full]);
  const s = data.serialized;
  return (
    <>
      <p>
        The items add up to {fmt(s.counted)} input tokens. Recounting the finished messages gives {fmt(s.recount)}. With the {fmt(data.counts.reply)}-token reply reservation that is{" "}
        {fmt(s.recount + data.counts.reply)} of {fmt(data.budget)}.
      </p>
      <div className="acts">
        <button className="btn quiet" onClick={() => setFull(!full)}>
          {full ? "Shorten source text" : "Show full source text"}
        </button>
      </div>
      <pre>{body ? JSON.stringify(body.request, null, 2) : "Loading…"}</pre>
    </>
  );
}

const OUTCOMES = { docs: "From pages", tool: "With lookup", none: "Not answerable", fail: "Fails" };

function Compare({ data, settings, change }: { data: Assembled; settings: Settings; change: (patch: Partial<Settings>) => void }) {
  const [sweep, setSweep] = useState<Sweep | null>(null);
  const { unit, tools, dedupe, style, reserve } = settings;
  useEffect(() => {
    let live = true;
    api.sweep({ ...settings, off: [], pin: [] }).then((r) => live && setSweep(r), () => {});
    return () => {
      live = false;
    };
    // The sweep covers every budget and strategy, so only these settings change it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [unit, tools, dedupe, style, reserve]);

  const table = (
    <>
      <p>This question with a {fmt(settings.budget)}-token window. Select a row to switch method.</p>
      <table className="plain" style={{ marginTop: 8 }}>
        <thead>
          <tr>
            <th>Method</th>
            <th className="r">Document tokens</th>
            <th className="r">Kept</th>
            <th className="r">Answer evidence kept</th>
            <th>Outcome</th>
          </tr>
        </thead>
        <tbody>
          {data.compare.map((r) => (
            <tr key={r.id} className={"pick" + (r.id === settings.strategy ? " cur" : "")} onClick={() => change({ strategy: r.id })}>
              <td>
                <i className="sw" style={{ background: SERIES[r.id] }} />
                {r.name}
              </td>
              <td className="r">{fmt(r.docTokens)}</td>
              <td className="r">
                {r.kept}/{r.total}
              </td>
              <td className="r">{r.recall === null ? "–" : Math.round(r.recall * 100) + "%"}</td>
              <td>
                {r.verdict ? OUTCOMES[r.verdict] : "No reference answer"}
                {r.risk ? " · misleading text" : ""}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
  if (!sweep) return <>{table}<p className="note">Running every strategy at every budget…</p></>;

  return (
    <>
      {table}
      <p style={{ marginTop: 22, fontWeight: 600 }}>How much of the answer&apos;s evidence survives, by window size</p>
      <RecallChart sweep={sweep} strategy={settings.strategy} budget={settings.budget} onPick={(budget) => change({ budget })} />
    </>
  );
}
