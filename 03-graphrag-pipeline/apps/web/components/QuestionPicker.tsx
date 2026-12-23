"use client";

import { useState } from "react";
import { MODES, SETS, STATIC, type Meta } from "@/lib/api";

/** The eval questions in two sets, grouped by type, each with the three modes' F1 as small bars, and a box
 * for a question of your own. */
export default function QuestionPicker({ meta, current, onPick, onAsk, busy }: {
  meta: Meta;
  current: string | null;
  onPick: (id: string) => void;
  onAsk: (text: string) => void;
  busy: boolean;
}) {
  const [own, setOwn] = useState("");
  const [open, setOpen] = useState<string | null>(meta.questions.find((q) => q.id === current)?.type ?? null);

  return (
    <div>
      {SETS.map((set) => (
        <div key={set.key} className="qset">
        <h3 className="qseth">
          {set.label} <span className="muted small">{meta.questions.filter((q) => q.set === set.key).length}</span>
        </h3>
        <div className="qgroups">
          {meta.types.filter((t) => t.set === set.key).map((t) => {
            const qs = meta.questions.filter((q) => q.type === t.id);
            const isOpen = open === t.id;
            return (
              <div key={t.id} className="qgroup">
                <button className="qgh" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : t.id)}>
                  <span className="hops">{t.hops} link{t.hops === 1 ? "" : "s"}</span>
                  <span className="qgl">{t.label}</span>
                  <span className="muted small">{qs.length}</span>
                </button>
                {isOpen && (
                  <ul>
                    {qs.map((q) => (
                      <li key={q.id}>
                        <button className="qitem" aria-current={q.id === current} onClick={() => onPick(q.id)}>
                          <span>
                            {q.text}
                            {q.heldout && <span className="tag">held out</span>}
                          </span>
                          <span className="minibars" aria-label={MODES.map((m) => `${m.short} F1 ${q.f1[m.key].toFixed(2)}`).join(", ")}>
                            {MODES.map((m) => (
                              <i key={m.key} className={"m-" + m.key} style={{ height: `${Math.max(2, q.f1[m.key] * 18)}px` }} />
                          ))}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </div>
      </div>
      ))}
      {STATIC ? (
        <p className="help ownq">Asking your own question needs the API, so it runs locally; this demo shows the measured questions.</p>
      ) : (
      <form
        className="ownq"
        onSubmit={(e) => {
          e.preventDefault();
          if (own.trim().length >= 8) onAsk(own.trim());
        }}
      >
        <label htmlFor="own" className="lab">
          Or ask your own
        </label>
        <div className="ask">
          <textarea id="own" rows={2} value={own} placeholder="Which directors of Intel also sit on the board of a company Intel names as a competitor?" onChange={(e) => setOwn(e.target.value)} />
        </div>
        <div className="spread" style={{ marginTop: 8 }}>
          <span className="help">Runs all three modes live with the OpenAI API (a fraction of a cent). There is no answer key, so nothing is scored.</span>
          <button className="btn" type="submit" disabled={busy || own.trim().length < 8}>
            Ask
          </button>
        </div>
      </form>
      )}
    </div>
  );
}
