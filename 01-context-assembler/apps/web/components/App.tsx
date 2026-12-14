"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Assembled, type Meta, type QuestionRef, type Settings } from "@/lib/api";
import Answer, { type AnswerState } from "./Answer";
import AskBox from "./AskBox";
import ContextWindow from "./ContextWindow";
import DataView from "./DataView";
import Decisions from "./Decisions";
import Reader from "./Reader";

const keyOf = (q: QuestionRef, s: Settings) => JSON.stringify([q, s]);

function Step({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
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

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [down, setDown] = useState(false);
  const [view, setView] = useState<"assembler" | "data">("assembler");
  const [question, setQuestion] = useState<QuestionRef>({ index: 0 });
  const [settings, setSettings] = useState<Settings | null>(null);
  const [data, setData] = useState<Assembled | null>(null);
  const [error, setError] = useState("");
  const [answer, setAnswer] = useState<AnswerState>({ status: "idle" });
  const [open, setOpen] = useState("");
  const [evidenceOpen, setEvidenceOpen] = useState(false);
  const [reading, setReading] = useState<{ di: number; pi: number } | null>(null);
  const run = useRef(0);

  useEffect(() => {
    api.meta().then(
      (m) => {
        // A link such as /?q=6&budget=8192&strategy=order opens a specific situation.
        const p = new URLSearchParams(window.location.search);
        const q = Number(p.get("q"));
        const patch: Partial<Settings> = {};
        const budget = Number(p.get("budget"));
        if (budget >= 64) patch.budget = budget;
        const strategy = p.get("strategy");
        if (m.strategies.some((x) => x.id === strategy)) patch.strategy = strategy as Settings["strategy"];
        const unit = p.get("unit");
        if (unit === "page" || unit === "passage") patch.unit = unit;
        const tools = p.get("tools");
        if (tools === "all" || tools === "routed" || tools === "none") patch.tools = tools;
        setMeta(m);
        setSettings({ ...m.defaults, ...patch });
        if (p.has("q") && Number.isInteger(q) && q >= 0 && q < m.questions.length) setQuestion({ index: q });
      },
      () => setDown(true),
    );
  }, []);

  // Rebuild the request whenever the question or any control changes.
  useEffect(() => {
    if (!settings) return;
    const abort = new AbortController();
    api.assemble(question, settings, abort.signal).then(
      (d) => {
        setData(d);
        setError("");
      },
      (e) => e.name !== "AbortError" && setError(e.message),
    );
    return () => abort.abort();
  }, [question, settings]);

  const send = useCallback(() => {
    if (!settings) return;
    const id = ++run.current;
    const key = keyOf(question, settings);
    setAnswer({ status: "loading", key });
    api.answer(question, settings).then(
      (result) => id === run.current && setAnswer({ status: "done", result, key }),
      (e) => id === run.current && setAnswer({ status: "done", result: { error: e.message }, key }),
    );
  }, [question, settings]);

  if (down)
    return (
      <div className="page">
        <h1 className="title">Dynamic Context Assembler</h1>
        <p className="notice err">
          The API is not reachable at localhost:8000. Start it with <span className="mono">uv run uvicorn apps.api.main:app --port 8000</span> and reload.
        </p>
      </div>
    );
  if (!meta || !settings) return <div className="page" />;

  const choose = (q: QuestionRef) => {
    run.current++;
    setAnswer({ status: "idle" });
    setOpen("");
    setQuestion(q);
    setSettings({ ...settings, off: [], pin: [] });
  };
  const change = (patch: Partial<Settings>) => setSettings({ ...settings, ...patch });
  const toggle = (list: "off" | "pin", id: string) => {
    const other = list === "off" ? "pin" : "off";
    const has = settings[list].includes(id);
    change({ [list]: has ? settings[list].filter((x) => x !== id) : [...settings[list], id], [other]: settings[other].filter((x) => x !== id) });
  };
  const jump = (id: string) => {
    setOpen(id);
    requestAnimationFrame(() => {
      const row = document.querySelector(`[data-rec="${id}"]`);
      row?.scrollIntoView({ block: "center", behavior: "smooth" });
      row?.classList.add("flash");
      setTimeout(() => row?.classList.remove("flash"), 1500);
    });
  };
  const current = "text" in question ? question.text : meta.questions[question.index].q;
  const index = data?.question.index ?? null;
  const stale = answer.status === "done" && answer.key !== keyOf(question, settings);

  if (view === "data")
    return (
      <div className="page wide">
        <button className="link" onClick={() => setView("assembler")}>
          ← Back to the assembler
        </button>
        <h1 className="title" style={{ marginTop: 14 }}>
          The data
        </h1>
        <DataView question={index} initial={{ table: "questions", scoped: false }} />
      </div>
    );

  const windowProps = {
    meta,
    data: data!,
    question,
    settings,
    change,
    evidenceOpen,
    setEvidenceOpen,
    onJump: jump,
    onRead: (di: number, pi: number) => setReading({ di, pi }),
    onReset: () => setSettings(meta.defaults),
  };

  return (
    <div className="page wide">
      <header>
        <div className="spread">
          <h1 className="title">Dynamic Context Assembler</h1>
          <span className="toplinks">
            <Link className="link" href="/how-it-works">
              How it works
            </Link>
            <Link className="link" href="/demo">
              Demo video
            </Link>
          </span>
        </div>
        <p className="lede">
          A language model can only read a fixed amount of text per request, called its context window. The assembler is the piece that decides what goes into that window when there is more to say than room to
          say it.
        </p>
        <p className="lede">
          Ask a question about the Oscars. A search brings back five web pages, anywhere from 2,500 to 39,000 tokens of text, and the window here starts at 4,096. The assembler sets aside room for the
          answer, adds the instructions and the lookup tools the model may call, then fits in the pages that match the question best. Change the window size or the rules on the left, and the right shows exactly
          what the model gets to read, what is left out, and why.
        </p>
      </header>

      <div className="split">
        <aside className="controls" aria-label="Settings">
          <Step n={1} title="Question">
            <AskBox meta={meta} current={current} onAsk={choose} />
            <p className="caption">Select it to pick a sample question or type your own.</p>
          </Step>
          {data && (
            <Step n={2} title="Settings">
              <ContextWindow part="controls" {...windowProps} />
            </Step>
          )}
        </aside>

        <div className="results" aria-live="polite">
          {error && <p className="notice err">{error}</p>}
          {data && (
            <>
              <Step n={3} title="What fits in the window">
                <ContextWindow part="results" {...windowProps} />
              </Step>

              <Step n={4} title="Answer">
                <Answer
                  data={data}
                  llm={meta.llm}
                  answer={answer}
                  stale={stale}
                  onRun={send}
                  onRead={(di, pi) => setReading({ di, pi })}
                  onEvidence={() => {
                    setEvidenceOpen(true);
                    requestAnimationFrame(() => document.getElementById("evidence")?.scrollIntoView({ block: "start", behavior: "smooth" }));
                  }}
                />
              </Step>

              <Step n={5} title="How the request was built">
                <p className="note" style={{ marginTop: 0 }}>
                  The assembler fills the window in this order. Every item is shown with what it contains, what it costs, and whether it went in. The line under each box is the room left after it.
                </p>
                <Decisions meta={meta} data={data} settings={settings} open={open} toggle={toggle} onRead={(di, pi) => setReading({ di, pi })} />
              </Step>

              <Step n={6} title="More detail">
                <ContextWindow part="more" {...windowProps} />
              </Step>

              <Reader data={data} target={reading} unit={settings.unit} onClose={() => setReading(null)} />
            </>
          )}
        </div>
      </div>

      <footer className="foot">
        <span>
          <button className="link" onClick={() => (setView("data"), window.scrollTo(0, 0))}>
            View the data
          </button>
          {" · "}
          <Link className="link" href="/how-it-works">
            How it works
          </Link>
          {" · "}
          <Link className="link" href="/demo">
            Demo video
          </Link>
        </span>
        <span>
          Questions and pages from CRAG (CC BY-NC 4.0). Tokens counted with o200k_base.{meta.llm.available ? ` Model: ${meta.llm.model}.` : " No model connected."}
        </span>
      </footer>
    </div>
  );
}
