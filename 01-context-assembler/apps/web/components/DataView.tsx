"use client";

import { useEffect, useMemo, useState } from "react";
import { api, type Cell, type Table, type TableInfo } from "@/lib/api";
import { fmt } from "@/lib/text";

interface Props {
  question: number | null;
  initial: { table: string; scoped: boolean };
}

const show = (v: Cell) => (v === true ? "True" : v === false ? "False" : String(v));

/** The underlying tables as rows and columns: sort by a column, filter, unfold a row. */
export default function DataView({ question, initial }: Props) {
  const [tables, setTables] = useState<TableInfo[]>([]);
  const [name, setName] = useState(initial.table);
  const [scoped, setScoped] = useState(initial.scoped);
  const [loaded, setLoaded] = useState<{ key: string; table: Table } | null>(null);
  const [filter, setFilter] = useState("");
  const [sort, setSort] = useState<{ col: number; dir: 1 | -1 } | null>(null);
  const [limit, setLimit] = useState(100);
  const [wide, setWide] = useState<Set<string>>(new Set());

  const wanted = `${name}|${scoped ? question : ""}`;
  useEffect(() => {
    api.tables().then(setTables, () => {});
  }, []);
  useEffect(() => {
    let live = true;
    api.table(name, scoped ? question : null).then((table) => live && setLoaded({ key: wanted, table }), () => {});
    return () => {
      live = false;
    };
  }, [name, scoped, question, wanted]);
  const table = loaded && loaded.key === wanted ? loaded.table : null;

  const rows = useMemo(() => {
    if (!table) return [];
    let out = table.rows.map((v, i) => ({ v, i: table.index[i] }));
    const f = filter.toLowerCase();
    if (f) out = out.filter((r) => r.v.some((c) => c !== null && String(c).toLowerCase().includes(f)));
    if (sort)
      out = [...out].sort((a, b) => {
        const p = a.v[sort.col];
        const q = b.v[sort.col];
        if (p === null) return 1;
        if (q === null) return -1;
        return (typeof p === "number" && typeof q === "number" ? p - q : String(p).localeCompare(String(q))) * sort.dir;
      });
    return out;
  }, [table, filter, sort]);

  const pick = (n: string) => {
    setName(n);
    setSort(null);
    setLimit(100);
  };
  const info = tables.find((t) => t.name === name);

  return (
    <section aria-label="Underlying data">
      <p className="note" style={{ marginTop: 12 }}>
        Every table the assembler works from, as rows and columns. Select a column to sort, a row to unfold its full text.
      </p>
      <div className="dtabs" role="tablist">
        {tables.map((t) => (
          <button key={t.name} role="tab" aria-selected={t.name === name} onClick={() => pick(t.name)}>
            {t.name}
            <span>{fmt(t.rows)}</span>
          </button>
        ))}
      </div>
      <div className="dbar">
        <input type="text" placeholder="Filter rows…" aria-label="Filter rows" value={filter} onChange={(e) => (setFilter(e.target.value), setLimit(100))} />
        {info?.scoped && question !== null && (
          <label>
            <input type="checkbox" checked={scoped} onChange={(e) => setScoped(e.target.checked)} /> Current question only
          </label>
        )}
        <span className="muted">{info?.note}</span>
      </div>
      <div className="dfwrap">
        {table ? (
          <table className="df">
            <thead>
              <tr>
                <th className="ix" />
                {table.cols.map((c, k) => (
                  <th key={c} aria-sort={sort?.col === k ? (sort.dir > 0 ? "ascending" : "descending") : "none"} onClick={() => setSort(sort?.col === k ? { col: k, dir: sort.dir > 0 ? -1 : 1 } : { col: k, dir: 1 })}>
                    {c}
                    {sort?.col === k ? (sort.dir > 0 ? " ▲" : " ▼") : ""}
                    <small>{table.dtypes[k]}</small>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.slice(0, limit).map((r) => {
                const id = name + r.i;
                return (
                  <tr
                    key={r.i}
                    className={wide.has(id) ? "wide" : undefined}
                    onClick={() => {
                      const next = new Set(wide);
                      if (!next.delete(id)) next.add(id);
                      setWide(next);
                    }}
                  >
                    <td className="ix">{r.i}</td>
                    {r.v.map((c, k) => (c === null ? <td key={k} className="nul">NaN</td> : <td key={k} className={typeof c === "number" ? "r" : undefined}>{show(c)}</td>))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        ) : (
          <p className="muted" style={{ padding: 16 }}>
            Loading…
          </p>
        )}
      </div>
      {table && (
        <div className="dfoot">
          <span>
            {fmt(rows.length)} rows × {table.cols.length} columns
            {rows.length < table.total ? ` (of ${fmt(table.total)})` : ""}
            {limit < rows.length ? ` · showing the first ${fmt(limit)}` : ""}
          </span>
          {limit < rows.length && (
            <button className="link" onClick={() => setLimit(limit + 100)}>
              Show 100 more rows
            </button>
          )}
        </div>
      )}
    </section>
  );
}
