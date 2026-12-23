"use client";

import Link from "next/link";
import { type ReactNode, useEffect, useState } from "react";
import { api, MODES, PERFECT, type Meta, type QuestionResult } from "@/lib/api";
import { fmt } from "@/lib/text";
import HowItAnswered, { type Tab } from "./HowItAnswered";
import Inspector, { type View } from "./Inspector";
import ModeCard from "./ModeCard";
import { NodeChip } from "./PathView";
import QuestionPicker from "./QuestionPicker";

function Step({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <section className="step">
      <div className="steph">
        <span className="stepn">{n}</span>
        <h2>{title}</h2>
      </div>
      {children}
    </section>
  );
}

type Query = { id: string } | { text: string };

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [down, setDown] = useState(false);
  const [query, setQuery] = useState<Query | null>(null);
  const [result, setResult] = useState<QuestionResult | null>(null);
  const [doneKey, setDoneKey] = useState("");
  const [error, setError] = useState("");
  const [tab, setTab] = useState<Tab>("graph");
  const [stack, setStack] = useState<View[]>([]);

  useEffect(() => {
    api.meta().then(
      (m) => {
        const p = new URLSearchParams(window.location.search);
        const q = p.get("q");
        setMeta(m);
        setQuery(q && m.questions.some((x) => x.id === q) ? { id: q } : { id: m.default });
      },
      () => setDown(true),
    );
  }, []);

  useEffect(() => {
    if (!query) return;
    const abort = new AbortController();
    const k = JSON.stringify(query);
    const req = "id" in query ? api.question(query.id, abort.signal) : api.ask(query.text, abort.signal);
    req.then(
      (r) => {
        setResult(r);
        setError("");
        setDoneKey(k);
      },
      (e) => {
        if (e.name === "AbortError") return;
        setError(e.message);
        setDoneKey(k);
      },
    );
    if ("id" in query) window.history.replaceState(null, "", window.location.pathname + "?q=" + query.id);
    else window.history.replaceState(null, "", window.location.pathname);
    return () => abort.abort();
  }, [query]);

  const open = (v: View) => setStack((s) => [...s, v]);

  if (down)
    return (
      <div className="page">
        <h1 className="title">GraphRAG over SEC filings</h1>
        <p className="notice err">
          The API is not reachable at localhost:8003. Start it from the project folder with <span className="mono">uv run uvicorn apps.api.main:app --port 8003</span> and reload.
        </p>
      </div>
    );
  if (!meta || !query) return <div className="page" />;

  const loading = doneKey !== JSON.stringify(query);
  const live = result !== null && result.gold === null;

  return (
    <div className="page wide">
      <header>
        <div className="spread">
          <h1 className="title">All {meta.questions.length} questions</h1>
          <span className="toplinks">
            <Link className="link" href="/">
              Overview
            </Link>
            <Link className="link" href="/results">
              Full results
            </Link>
          </span>
        </div>
        <p className="lede">
          Every question in the test, with each method&apos;s answer marked against the answer key and the reasoning behind it. The graph holds {fmt(meta.stats.people)} people,{" "}
          {fmt(meta.stats.companies)} companies and {fmt(meta.stats.edges)} relations, each traceable to the sentence it came from.
        </p>
      </header>

      <div className="split">
        <aside className="controls" aria-label="Questions">
          <Step n={1} title="Question">
            <p className="help" style={{ marginBottom: 10 }}>
              {meta.questions.filter((q) => q.set === "boards").length} questions on boards and subsidiaries, with answers from structured filings (Form 3/4, Exhibit 21), and{" "}
              {meta.questions.filter((q) => q.set === "supply").length} on supply chains and geography, with answers labelled by hand from the 10-Ks; the ones marked <i>held out</i> were
              never used to tune anything. Bars: score (0 to 1) for{" "}
              {MODES.map((m, i) => (
                <span key={m.key}>
                  <i className={"sw m-" + m.key} />
                  {m.short}
                  {i < MODES.length - 1 ? ", " : "."}
                </span>
              ))}
            </p>
            <QuestionPicker meta={meta} current={"id" in query ? query.id : null} onPick={(id) => setQuery({ id })} onAsk={(text) => (setQuery({ text }), window.scrollTo({ top: 0, behavior: "smooth" }))} busy={loading} />
          </Step>
        </aside>

        <div className="results" aria-live="polite">
          {error && <p className="notice err">{error}</p>}
          {loading && (
            <div className="pending top">
              <span className="spin" />
              {"text" in query ? "Answering live with all three modes: three model calls, usually 10–30 seconds." : "Loading…"}
            </div>
          )}
          {result && (
            <div style={{ opacity: loading ? 0.5 : 1, transition: "opacity 0.2s" }}>
              <Step n={2} title={live ? "Your question" : `${result.label}, ${result.hops} link${result.hops === 1 ? "" : "s"}`}>
                <p className="qtext">{result.text}</p>
                {result.seeds.length > 0 && (
                  <p className="small muted seeds">
                    Names {result.seeds.map((s) => <NodeChip key={s.key} n={s} onOpen={open} />)}
                  </p>
                )}
                {result.gold ? (
                  <div className="gold">
                    <span className="anslab">Answer key</span>
                    <ul className="alist">
                      {result.gold.answers.map((a) => (
                        <li key={a}>{a}</li>
                      ))}
                    </ul>
                    <p className="small muted">
                      From {result.gold.source}. Path: <span className="mono">{result.gold.path}</span>
                    </p>
                  </div>
                ) : (
                  <p className="notice">A question of your own has no answer key, so the answers below are not scored.{result.cached ? " (Answered earlier; shown from the cache.)" : ""}</p>
                )}
              </Step>

              <Step n={3} title="Three ways to answer">
                <div className="mcards">
                  {MODES.map((m) => (
                    <ModeCard key={m.key} mode={m.key} label={m.label} r={result.modes[m.key]} active={tab === m.key} onShow={() => setTab(m.key)} />
                  ))}
                  {result.ceiling && (
                    <ModeCard mode="ceiling" label={PERFECT} r={result.ceiling} active={tab === "ceiling"} onShow={() => setTab("ceiling")} />
                  )}
                </div>
                <p className="note small">
                  {MODES.map((m) => (
                    <span key={m.key} className="blurb">
                      <b>{m.label}:</b> {m.blurb}{" "}
                    </span>
                  ))}
                  {result.ceiling && (
                    <span className="blurb">
                      <b>{PERFECT}:</b> a hand-written query for this question type, run on the graph with no model; the most the graph can give.
                    </span>
                  )}
                </p>
              </Step>

              <Step n={4} title="How it got there">
                <div className="seg" role="group" aria-label="Which mode to explain">
                  {MODES.map((m) => (
                    <button key={m.key} aria-pressed={tab === m.key} onClick={() => setTab(m.key)}>
                      <i className={"sw m-" + m.key} />
                      {m.label}
                    </button>
                  ))}
                  {result.ceiling && (
                    <button aria-pressed={tab === "ceiling"} onClick={() => setTab("ceiling")}>
                      <i className="sw m-ceiling" />
                      {PERFECT}
                    </button>
                  )}
                </div>
                <div style={{ marginTop: 16 }}>
                  <HowItAnswered r={result} tab={tab === "ceiling" && !result.ceiling ? "graph" : tab} onOpen={open} />
                </div>
              </Step>
            </div>
          )}
        </div>
      </div>

      <footer className="foot">
        <span>
          <Link className="link" href="/">
            Overview
          </Link>
          {" · "}
          <Link className="link" href="/results">
            Full results
          </Link>
        </span>
        <span>
          Stored answers are the first of three measured runs. Model {meta.model}; filings from SEC EDGAR.
        </span>
      </footer>

      <Inspector stack={stack} onOpen={open} onBack={() => setStack((s) => s.slice(0, -1))} onClose={() => setStack([])} />
    </div>
  );
}
