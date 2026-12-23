"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, MODES, STATIC, type Comparison, type QuestionResult, type SupplyRow } from "@/lib/api";
import { EXAMPLES } from "@/lib/examples";
import { f2 } from "@/lib/text";
import Chart from "./Chart";
import ExamplePanel from "./ExamplePanel";
import HowItAnswered, { type Tab } from "./HowItAnswered";
import Inspector, { type View } from "./Inspector";
import ModeCard from "./ModeCard";
import { NodeChip } from "./PathView";

/** The front page: the finding, the chart behind it, five examples that show why, and a box to try it live. */
export default function Home() {
  const [c, setC] = useState<Comparison | null>(null);
  const [down, setDown] = useState(false);
  const [pick, setPick] = useState(1);
  const [results, setResults] = useState<Record<string, QuestionResult>>({});
  const [stack, setStack] = useState<View[]>([]);
  const open = (v: View) => setStack((s) => [...s, v]);

  useEffect(() => {
    api.comparison().then(setC, () => setDown(true));
  }, []);

  const ex = EXAMPLES[pick];
  useEffect(() => {
    if (results[ex.id]) return;
    api.question(ex.id).then((r) => setResults((all) => ({ ...all, [ex.id]: r })), () => {});
  }, [ex.id, results]);

  if (down)
    return (
      <div className="page">
        <h1 className="title">GraphRAG over SEC filings</h1>
        <p className="notice err">
          The API is not reachable at localhost:8003. Start it from the project folder with <span className="mono">uv run uvicorn apps.api.main:app --port 8003</span> and reload.
        </p>
      </div>
    );

  const by = c ? (Object.fromEntries(c.supply.modes.map((m) => [m.mode, m])) as Record<string, SupplyRow>) : null;
  const nSupply = c ? c.supply.n_dev + c.supply.n_heldout : 0;
  const r = results[ex.id];

  return (
    <div className="page story">
      <header className="hero">
        <div className="spread">
          <span className="eyebrow">Project 03 · Questions about 26 chip companies’ SEC filings</span>
          <span className="toplinks">
            <a className="link" href="#examples">
              Examples
            </a>
            <a className="link" href="#try">
              Try it
            </a>
            <Link className="link" href="/explore">
              All questions
            </Link>
            <Link className="link" href="/results">
              Full results
            </Link>
          </span>
        </div>
        <h1 className="herot">Searching the filings answers simple questions. Questions that chain facts together need a graph.</h1>
        <p className="herol">
          {nSupply || "The"} questions an investor might ask about the supply chains and geography of 26 semiconductor companies: who makes their chips, who else depends on the same suppliers,
          which competitors have subsidiaries in China or Taiwan. The answers were labelled by hand from the companies’ 10-Ks and subsidiary lists. Each question was answered three ways: by searching
          the text of the filings, by walking a graph of facts extracted from them, and by querying that graph with SQL.
          {by && (
            <>
              {" "}
              <b className="ink">
                The result: for a question that needs one fact, text search scores {f2(by.rag.hop1)} out of 1 and SQL {f2(by.sql.hop1)}. For a question that chains two facts, text search drops to{" "}
                {f2(by.rag.hop2)}, while SQL scores {f2(by.sql.hop2)}, against the {f2(by.ceiling.hop2)} a perfect query would get.
              </b>
            </>
          )}
        </p>
      </header>

      {c && <Chart c={c} />}

      <section id="examples" className="storysec">
        <div>
          <h2 className="h2big">See it on real questions</h2>
          <p className="muted">Five of the {nSupply || ""} questions, one for each part of the story.</p>
        </div>
        <div role="tablist" aria-label="Examples" className="extabs">
          {EXAMPLES.map((e, i) => (
            <button key={e.id} role="tab" aria-selected={i === pick} onClick={() => setPick(i)}>
              <span>{i + 1}</span>
              {e.label}
            </button>
          ))}
        </div>
        {r ? (
          <ExamplePanel key={ex.id} ex={ex} r={r} onOpen={open} />
        ) : (
          <div className="pending">
            <span className="spin" /> Loading the example…
          </div>
        )}
      </section>

      <TryIt onOpen={open} />

      <footer className="foot">
        <span>
          <Link className="link" href="/explore">
            Browse all the questions
          </Link>
          {" · "}
          <Link className="link" href="/results">
            Full results by question type
          </Link>
        </span>
        <span>Filings from SEC EDGAR. Answers labelled by hand from the 10-Ks and Exhibit 21. An earlier round of questions, on boards and officers, is in the full results.</span>
      </footer>

      <Inspector stack={stack} onOpen={open} onBack={() => setStack((s) => s.slice(0, -1))} onClose={() => setStack([])} />
    </div>
  );
}

/** Ask a question of your own: all three methods answer it live. The stored-answers demo has no API, so it
 * explains how to run that part locally instead. */
function TryIt({ onOpen }: { onOpen: (v: View) => void }) {
  if (STATIC) return <TryItLocally />;
  return <TryItLive onOpen={onOpen} />;
}

function TryItLocally() {
  return (
    <section id="try" className="storysec">
      <div>
        <h2 className="h2big">Try it yourself</h2>
        <p className="muted">
          This is the stored-answers demo: every page shows exactly what was measured, with no model running behind it. Answering a new question live needs the API, the graph in Postgres and an
          OpenAI key, so that part runs locally.
        </p>
      </div>
      <div className="tryres">
        <p>
          Meanwhile, every one of the{" "}
          <Link className="link" href="/explore">
            stored questions
          </Link>{" "}
          has each method’s answer, the passages and SQL behind it, and the chain of facts, all clickable down to the sentence in the filing.
        </p>
        <pre className="code">{`git clone https://github.com/bme3412/dynamic-context-assembler
cd dynamic-context-assembler/03-graphrag-pipeline
# build the graph (see the README), then:
uv run uvicorn apps.api.main:app --port 8003
(cd apps/web && npm install && npm run dev)   # http://localhost:3003`}</pre>
      </div>
    </section>
  );
}

function TryItLive({ onOpen }: { onOpen: (v: View) => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [r, setR] = useState<QuestionResult | null>(null);
  const [tab, setTab] = useState<Tab>("graph");

  const ask = (q: string) => {
    setBusy(true);
    setError("");
    api.ask(q).then(
      (res) => {
        setR(res);
        setBusy(false);
      },
      (e) => {
        setError(e.message);
        setBusy(false);
      },
    );
  };
  const samples = [
    "Which of the companies AMD names as competitors in its 10-K use TSMC?",
    "Which suppliers does Broadcom name in its 10-K?",
    "Which of the companies Marvell names as competitors in its 10-K have a subsidiary in Taiwan?",
  ];

  return (
    <section id="try" className="storysec">
      <div>
        <h2 className="h2big">Try it yourself</h2>
        <p className="muted">
          Ask about the suppliers, customers, competitors, subsidiaries or boards of any of the 26 companies. All three methods answer live, with the same model as in the tests. There is no answer key for
          your question, so nothing is scored; each answer shows how it was reached.
        </p>
      </div>
      <form
        className="tryform"
        onSubmit={(e) => {
          e.preventDefault();
          if (text.trim().length >= 8) ask(text.trim());
        }}
      >
        <label htmlFor="tryq" className="visually-hidden">
          Your question
        </label>
        <div className="ask">
          <textarea id="tryq" rows={2} value={text} placeholder={samples[0]} onChange={(e) => setText(e.target.value)} />
        </div>
        <div className="spread" style={{ marginTop: 10 }}>
          <span className="trysamples">
            Or try:{" "}
            {samples.map((s) => (
              <button key={s} type="button" className="link" onClick={() => (setText(s), ask(s))} disabled={busy}>
                {s}
              </button>
            ))}
          </span>
          <button className="btn" type="submit" disabled={busy || text.trim().length < 8}>
            {busy ? "Answering…" : "Ask"}
          </button>
        </div>
      </form>
      {busy && (
        <div className="pending">
          <span className="spin" /> Three model calls, usually 10–30 seconds.
        </div>
      )}
      {error && <p className="notice err">{error}</p>}
      {r && !busy && (
        <div className="tryres">
          <p className="exq">{r.text}</p>
          {r.seeds.length > 0 ? (
            <p className="small muted seeds">
              Starts from {r.seeds.map((s) => <NodeChip key={s.key} n={s} onOpen={onOpen} />)}
            </p>
          ) : (
            <p className="small muted">The question names none of the 26 companies, so walking the graph has nowhere to start.</p>
          )}
          <div className="mcards three">
            {MODES.map((m) => (
              <ModeCard key={m.key} mode={m.key} label={m.label} r={r.modes[m.key]} active={tab === m.key} onShow={() => setTab(m.key)} />
            ))}
          </div>
          <div className="seg" role="group" aria-label="Which method to explain" style={{ marginTop: 16 }}>
            {MODES.map((m) => (
              <button key={m.key} aria-pressed={tab === m.key} onClick={() => setTab(m.key)}>
                <i className={"sw m-" + m.key} />
                {m.label}
              </button>
            ))}
          </div>
          <div style={{ marginTop: 16 }}>
            <HowItAnswered r={r} tab={tab === "ceiling" ? "graph" : tab} onOpen={onOpen} />
          </div>
        </div>
      )}
    </section>
  );
}
