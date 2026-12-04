import { useEffect, useState } from "react";
import { Cell, CONDITIONS, Experiment, ExperimentRow, pct, useData } from "../api";
import { heat, Loading } from "../ui";

type Loaded = { row: ExperimentRow; exp: Experiment };

const short = (model: string) => model.split("/").pop() ?? model;

function pool(cells: (Cell | undefined)[]) {
  const have = cells.filter((x): x is Cell => !!x);
  return { c: have.reduce((n, x) => n + x.c, 0), n: have.reduce((n, x) => n + x.n, 0) };
}

function Square({ c, n }: { c: number; n: number }) {
  if (!n) return <td className="empty">–</td>;
  return (
    <td>
      <div className="cell" style={heat(c / n)}>
        <b>{pct(c / n)}</b><span>{c}/{n}</span>
      </div>
    </td>
  );
}

export function ComparePage() {
  const index = useData<{ experiments: ExperimentRow[] }>("data/index.json");
  const [loaded, setLoaded] = useState<Loaded[]>();
  const [error, setError] = useState<string>();

  useEffect(() => {
    if (!index.data) return;
    // newest finished experiment per real model
    const latest = new Map<string, ExperimentRow>();
    for (const e of index.data.experiments) {
      if (!e.synthetic && e.status === "complete" && !latest.has(e.model)) latest.set(e.model, e);
    }
    Promise.all([...latest.values()].map(async (row) => {
      const r = await fetch(`data/experiments/${row.id}.json`);
      if (!r.ok) throw new Error(`${r.status} for ${row.id}`);
      return { row, exp: (await r.json()) as Experiment };
    })).then(setLoaded, (e) => setError(String(e.message ?? e)));
  }, [index.data]);

  if (!loaded) return <Loading error={index.error ?? error} />;
  if (!loaded.length) {
    return <div className="empty-state">No finished real-model experiments yet. Synthetic runs are never compared here.</div>;
  }

  const models = [...loaded].sort((a, b) => a.row.model.localeCompare(b.row.model));
  const agents = [...new Set(models.flatMap((m) => Object.keys(m.exp.report.summary)))].sort();
  const conds = Object.keys(CONDITIONS).filter((c) => models.some((m) => agents.some((a) => m.exp.report.summary[a]?.[c])));

  return (
    <>
      <div className="head"><h1>Model comparison</h1><span className="label">real runs only</span></div>
      <p className="hint">
        Passed runs out of valid runs, pooled over tasks and seeds. Compare a faulted column with C0 for the same model:
        a model that already fails clean tells you little about faults. Differences between small counts are not significant.
      </p>

      <div className="head section"><h2>Model × condition (all agents)</h2></div>
      <div className="scroll">
        <table className="heat">
          <thead><tr><th>Model</th>{conds.map((c) => <th key={c}><b>{c}</b><span>{CONDITIONS[c]}</span></th>)}</tr></thead>
          <tbody>
            {models.map((m) => (
              <tr key={m.row.id}>
                <th scope="row" className="mono"><a href={`#/experiment/${m.row.id}`}>{short(m.row.model)}</a></th>
                {conds.map((c) => <Square key={c} {...pool(agents.map((a) => m.exp.report.summary[a]?.[c]))} />)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="head section"><h2>Model × agent (faulted conditions only)</h2></div>
      <div className="scroll">
        <table className="heat">
          <thead><tr><th>Model</th>{agents.map((a) => <th key={a}><b>{a}</b></th>)}<th><b>Malformed</b><span>runs</span></th></tr></thead>
          <tbody>
            {models.map((m) => (
              <tr key={m.row.id}>
                <th scope="row" className="mono">{short(m.row.model)}</th>
                {agents.map((a) => <Square key={a} {...pool(conds.filter((c) => c !== "C0").map((c) => m.exp.report.summary[a]?.[c]))} />)}
                <td className="num">{pct(m.exp.report.format_error_rate)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
