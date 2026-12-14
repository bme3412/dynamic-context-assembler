"use client";

import CatIcon from "./CatIcon";
import { useState } from "react";
import type { Assembled, Entry, Meta, Settings } from "@/lib/api";
import { excerpt, fmt, highlight, LEFT_OUT_REASONS, specsFor } from "@/lib/text";
import { useDoc } from "./Reader";

interface Props {
  meta: Meta;
  data: Assembled;
  settings: Settings;
  open: string;
  toggle: (list: "off" | "pin", id: string) => void;
  onRead: (di: number, pi: number) => void;
}

interface Stage {
  title: string;
  rule: string;
  items: Entry[];
}

const PREVIEW = 6;

/** Step 5: the assembler's decisions as a flow, in the order it makes them, with each item's content shown. */
export default function Decisions({ meta, data, settings, open, toggle, onRead }: Props) {
  const [all, setAll] = useState(false);
  const of = (cat: Entry["cat"]) => data.entries.filter((e) => e.cat === cat);
  const pages = settings.unit === "page";
  const unit = pages ? "pages" : "passages";
  const method = meta.strategies.find((s) => s.id === settings.strategy)!;
  const style: Stage = {
    title: "Optional formatting instructions",
    rule: settings.strategy === "order" ? "Taken in order, optional instructions go in early." : "Lowest priority. They only go in if room is left at the end.",
    items: of("prompt").filter((e) => !e.fixed),
  };
  const stages: Stage[] = [
    { title: "Room for the model's answer", rule: "Set aside first. The model writes its answer in the same window it reads from.", items: of("reply") },
    { title: "Instructions and the question", rule: "Always included. If these do not fit, no request is sent.", items: of("prompt").filter((e) => e.fixed) },
    ...(settings.strategy === "order" ? [style] : []),
    {
      title: "Tool definitions",
      rule: { all: "The model is told about all five lookup tools.", routed: "The model is told only about the tools this question needs.", none: "Tools are switched off, so the model is told about none." }[settings.tools],
      items: of("tool"),
    },
    { title: `The ${unit} the search found`, rule: method.desc, items: of("doc") },
    ...(settings.strategy === "order" ? [] : [style]),
  ];

  // Room before and after every item, in the order the assembler considered them.
  const room = new Map<string, { before: number; after: number }>();
  let running = settings.budget;
  const totals = stages.map((stage) => {
    const start = running;
    for (const e of stage.items) {
      const after = e.keep ? running - e.n : running;
      room.set(e.id, { before: running, after });
      running = after;
    }
    return { start, used: start - running, end: running };
  });

  return (
    <div className="flow">
      <div className="fnode">
        <b>Start: an empty window</b>
        <span>{fmt(settings.budget)} tokens</span>
      </div>
      {stages.map((stage, k) => {
        const long = stage.items.length > PREVIEW * 2;
        const kept = stage.items.filter((e) => e.keep);
        const out = stage.items.filter((e) => !e.keep);
        const visible = long && !all ? [...kept.slice(0, PREVIEW), ...out.slice(0, 3)] : stage.items;
        return (
          <div key={stage.title} className="fstage">
            <div className="fline" aria-hidden="true" />
            <div className="fbox">
              <div className="fhead">
                <span className={"fnum c-" + (stage.items[0]?.cat ?? "prompt")}>{k + 1}</span>
                <span className="ftitle">
                  <b>{stage.title}</b>
                  <span className="frule">{stage.rule}</span>
                </span>
                <span className="fcost">{totals[k].used ? `− ${fmt(totals[k].used)}` : "0"} tokens</span>
              </div>
              <div className="gauge" role="img" aria-label={`The window after this step: ${fmt(settings.budget - totals[k].end)} of ${fmt(settings.budget)} tokens filled`}>
                {stages.slice(0, k + 1).flatMap((st, j) =>
                  st.items.filter((e) => e.keep).map((e) => <i key={e.id} className={"c-" + e.cat + (j < k ? " past" : "")} style={{ flex: `${e.n} 0 0` }} title={`${e.name} · ${fmt(e.n)} tokens`} />),
                )}
                <span style={{ flex: `${Math.max(totals[k].end, 0)} 0 0` }} />
              </div>
              <div className="gaugekey">
                <span>
                  <i className="now" /> added in this step
                </span>
                <span>
                  <i className="past" /> already in
                </span>
                <span>
                  <i className="empty" /> still empty
                </span>
              </div>
              <div className="frows">
                {visible.map((e) => (
                  <ItemRow key={e.id} e={e} data={data} settings={settings} room={room.get(e.id)!} current={open === e.id} sequential={settings.strategy !== "knap"} toggle={toggle} onRead={onRead} />
                ))}
              </div>
              {long && (
                <p className="caption">
                  {all ? `All ${stage.items.length} ${unit} shown.` : `Showing ${visible.length} of ${stage.items.length} ${unit} (${kept.length} went in, ${out.length} were left out).`}{" "}
                  <button className="link" onClick={() => setAll(!all)}>
                    {all ? "Show fewer" : "Show them all"}
                  </button>
                </p>
              )}
            </div>
            <div className="froom">
              {data.failed ? "does not fit" : totals[k].used ? `${fmt(totals[k].start)} − ${fmt(totals[k].used)} = ${fmt(totals[k].end)} tokens left` : `still ${fmt(totals[k].end)} tokens left`}
            </div>
          </div>
        );
      })}
      <div className="fline" aria-hidden="true" />
      <div className={"fnode" + (data.failed ? " bad" : "")}>
        <b>{data.failed ? "No request is sent" : "End: the request sent to the model"}</b>
        <span>{data.failed ? `the required content needs ${fmt(data.requiredTotal)} tokens` : `${fmt(data.used)} tokens used, ${fmt(data.free)} unused`}</span>
      </div>
      {!data.failed && (
        <div className="gauge final" aria-hidden="true">
          {stages.flatMap((st) => st.items.filter((e) => e.keep).map((e) => <i key={e.id} className={"c-" + e.cat} style={{ flex: `${e.n} 0 0` }} />))}
          <span style={{ flex: `${data.free} 0 0` }} />
        </div>
      )}
    </div>
  );
}

interface RowProps {
  e: Entry;
  data: Assembled;
  settings: Settings;
  room: { before: number; after: number };
  current: boolean;
  sequential: boolean;
  toggle: Props["toggle"];
  onRead: Props["onRead"];
}

function ItemRow({ e, data, settings, room, current, sequential, toggle, onRead }: RowProps) {
  const doc = useDoc(e.cat === "doc" ? e.meta.key : undefined);
  const q = data.question;
  const whyOut =
    e.reason === "Over budget" ? (sequential ? `It needs ${fmt(e.n)} tokens and only ${fmt(room.before)} were left.` : "It does not fit alongside the combination that was chosen.") : (LEFT_OUT_REASONS[e.reason] ?? e.reason);

  let title = e.name;
  let content: React.ReactNode;
  let extra: React.ReactNode = null;
  if (e.cat === "reply") {
    title = "Empty space for the answer";
    content = <span className="muted">Nothing is put here. It stays empty so the model has room to write.</span>;
  } else if (e.cat === "prompt") {
    content = <>“{e.meta.text}”</>;
    if (!e.fixed) extra = <RowLinks e={e} settings={settings} toggle={toggle} />;
  } else if (e.cat === "tool") {
    const calls = q.calls.filter((c) => c.tool === e.name);
    content = e.meta.schema!.description;
    extra = (
      <>
        <details className="why">
          <summary>See the definition the model receives</summary>
          <pre>{JSON.stringify(e.meta.schema, null, 2)}</pre>
          {calls.map((c, i) => (
            <div key={i}>
              <p>What it returns for this question ({c.n} tokens, added to a follow-up request):</p>
              <pre>{JSON.stringify(c.result, null, 1)}</pre>
            </div>
          ))}
        </details>
        <RowLinks e={e} settings={settings} toggle={toggle} />
      </>
    );
  } else {
    const specs = specsFor(q);
    const passage = doc && e.meta.pi! >= 0 ? doc.passages[e.meta.pi!][0] : null;
    const pageText = doc ? doc.passages.map((x) => x[0]).join("\n") : "";
    const anchor = specs.map((s) => s[0]).find((rx) => rx && rx.test(passage ?? pageText)) ?? null;
    title = e.name || "Untitled page";
    content = !e.n ? (
      <span className="muted">The archived page had no readable text.</span>
    ) : !doc ? (
      <span className="muted">Loading…</span>
    ) : (
      <>“{highlight(excerpt(passage ?? pageText, anchor, 130), specs)}”</>
    );
    extra = (
      <p className="rlinks">
        <span className="muted">
          {e.meta.site}
          {e.meta.pi! >= 0 ? ` · passage ${e.meta.pi! + 1}` : ""} · match score {e.score.toFixed(1)}
          {e.meta.dup ? " · duplicate of an earlier result" : ""}
        </span>
        {e.n > 0 && (
          <>
            <button className="link" onClick={() => onRead(e.meta.di!, e.meta.pi!)}>
              Read the full page
            </button>
            <button className="link" onClick={() => toggle("pin", e.id)}>
              {settings.pin.includes(e.id) ? "Unpin" : "Force it in"}
            </button>
            <button className="link" onClick={() => toggle("off", e.id)}>
              {settings.off.includes(e.id) ? "Allow again" : "Exclude"}
            </button>
          </>
        )}
      </p>
    );
  }

  return (
    <div className={`frow ${e.keep ? "in" : "out"}${current ? " on" : ""}`} data-rec={e.id}>
      <span className="fmark">{e.keep ? "✓ In" : "✕ Out"}</span>
      <div className="fbody">
        <div className="fname">
          <CatIcon cat={e.cat} />
          {title}
        </div>
        <div className="fcontent">{content}</div>
        {e.n > 0 && (e.keep || e.reason === "Over budget") && (
          <div className={"sizebar" + (e.n > room.before ? " over" : "")} title={`${fmt(e.n)} tokens against ${fmt(room.before)} left`}>
            <span className="sbtrack">
              <i className={"c-" + e.cat} style={{ width: `${Math.min(100, (100 * e.n) / Math.max(room.before, 1))}%` }} />
            </span>
            <span className="sbtext">
              {e.n > room.before ? `${(e.n / Math.max(room.before, 1)).toFixed(1)}× the ${fmt(room.before)} tokens that were left` : `${fmt(e.n)} of the ${fmt(room.before)} tokens that were left`}
            </span>
          </div>
        )}
        {!e.keep && <div className="fwhy">Left out: {whyOut}</div>}
        {extra}
      </div>
      <span className="ftok">
        <span className="fn">{fmt(e.n)}</span>
        <small>tokens</small>
      </span>
    </div>
  );
}

function RowLinks({ e, settings, toggle }: { e: Entry; settings: Settings; toggle: Props["toggle"] }) {
  return (
    <p className="rlinks">
      <button className="link" onClick={() => toggle("off", e.id)}>
        {settings.off.includes(e.id) ? "Allow again" : "Exclude"}
      </button>
    </p>
  );
}
