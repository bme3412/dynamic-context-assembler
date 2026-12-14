"use client";

import { useRef, useState } from "react";
import type { StrategyId, Sweep } from "@/lib/api";
import { fmt } from "@/lib/text";

export const SERIES: Record<StrategyId, string> = { order: "var(--s1)", bm25: "var(--s2)", density: "var(--s3)", knap: "var(--s4)" };

interface Props {
  sweep: Sweep;
  strategy?: StrategyId; // drawn with larger points
  budget?: number; // marked with a dashed line
  onPick?: (budget: number) => void;
}

/** Share of the answer's evidence that makes it into the window, by window size, one line per method. */
export default function RecallChart({ sweep, strategy, budget, onPick }: Props) {
  const [at, setAt] = useState<number | null>(null);
  const svg = useRef<SVGSVGElement>(null);
  const B = sweep.budgets;
  const W = 640, H = 250, L = 44, R = 16, T = 14, Bm = 34;
  const x = (b: number) => L + ((W - L - R) * Math.log(b / B[0])) / Math.log(B[B.length - 1] / B[0]);
  const y = (v: number) => T + (H - T - Bm) * (1 - v);
  const now = budget === undefined ? null : Math.min(Math.max(budget, B[0]), B[B.length - 1]);
  const nearest = (clientX: number) => {
    const box = svg.current!.getBoundingClientRect();
    const px = ((clientX - box.left) * W) / box.width;
    return B.reduce((best, b, i) => (Math.abs(x(b) - px) < Math.abs(x(B[best]) - px) ? i : best), 0);
  };
  const groups: string[][] = [];
  sweep.series.forEach((a, i) =>
    sweep.series.slice(i + 1).forEach((b) => {
      if (!a.points.every((pt, k) => pt.recall === b.points[k].recall)) return;
      const g = groups.find((g) => g.includes(a.name) || g.includes(b.name));
      if (!g) groups.push([a.name, b.name]);
      else for (const n of [a.name, b.name]) if (!g.includes(n)) g.push(n);
    }),
  );

  return (
    <>
      <p className="note" style={{ marginTop: 4 }}>
        Of the facts the answer needs that some page states, the share that makes it into the window, averaged over the {sweep.scored} of {sweep.questions} sample questions that have such a fact.
      </p>
      <div className="legend">
        {sweep.series.map((s) => (
          <span key={s.id}>
            <i style={{ background: SERIES[s.id] }} />
            {s.name}
          </span>
        ))}
      </div>
      <div className="chart">
        <svg ref={svg} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Line chart of evidence kept by window size for four methods">
          {[0, 0.25, 0.5, 0.75, 1].map((v) => (
            <g key={v}>
              <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="#e1e4ea" />
              <text x={L - 8} y={y(v) + 4} textAnchor="end" fill="#5b616e" fontSize="11">
                {v * 100}%
              </text>
            </g>
          ))}
          {[512, 1024, 2048, 4096, 8192, 16384].map((b) => (
            <text key={b} x={x(b)} y={H - 12} textAnchor="middle" fill="#5b616e" fontSize="11">
              {b < 1024 ? b : b / 1024 + "K"}
            </text>
          ))}
          {now !== null && <line x1={x(now)} x2={x(now)} y1={T} y2={H - Bm} stroke="#16181d" strokeDasharray="3 4" opacity=".55" />}
          {at !== null && <line x1={x(B[at])} x2={x(B[at])} y1={T} y2={H - Bm} stroke="#9aa0ab" />}
          {sweep.series.map((s) => (
            <g key={s.id}>
              <polyline fill="none" stroke={SERIES[s.id]} strokeWidth="2" strokeLinejoin="round" points={s.points.map((pt) => `${x(pt.budget)},${y(pt.recall)}`).join(" ")} />
              {s.points.map((pt) => (
                <circle key={pt.budget} cx={x(pt.budget)} cy={y(pt.recall)} r={s.id === strategy ? 4 : 2.5} fill={SERIES[s.id]} stroke="#fff" strokeWidth="1.5" />
              ))}
            </g>
          ))}
          <rect x={L} y={T} width={W - L - R} height={H - T - Bm} fill="transparent" onMouseMove={(e) => setAt(nearest(e.clientX))} onMouseLeave={() => setAt(null)} onClick={(e) => onPick?.(B[nearest(e.clientX)])} />
        </svg>
        {at !== null && (
          <div className="tip" style={{ top: 8, ...(x(B[at]) > W / 2 ? { right: `${100 - (100 * x(B[at])) / W + 2}%` } : { left: `${(100 * x(B[at])) / W + 2}%` }) }}>
            <b>{fmt(B[at])} tokens</b>
            {sweep.series.map((s) => (
              <div key={s.id}>
                <i className="sw" style={{ background: SERIES[s.id] }} />
                {s.name} {Math.round(s.points[at].recall * 100)}%
              </div>
            ))}
          </div>
        )}
      </div>
      {groups.length > 0 && <p className="note">{groups.map((g) => g.slice(0, -1).join(", ") + " and " + g[g.length - 1] + " score the same at every window size, so their lines overlap.").join(" ")}</p>}
      <details style={{ marginTop: 10 }}>
        <summary className="link">Show the numbers</summary>
        <table className="plain" style={{ marginTop: 8 }}>
          <thead>
            <tr>
              <th>Window</th>
              {sweep.series.map((s) => (
                <th key={s.id} className="r">
                  {s.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {B.map((b, i) => (
              <tr key={b}>
                <td className="num">{fmt(b)}</td>
                {sweep.series.map((s) => (
                  <td key={s.id} className="r">
                    {Math.round(s.points[i].recall * 100)}%
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  );
}
