import { useState } from "react";
import { Cell, CONDITIONS, Experiment, pct, useData } from "../api";
import { Chip, labelTone, Loading, Stat, Synthetic, Verdict } from "../ui";

const heat = (p: number) => `hsl(${Math.round(p * 140 + 2)} 75% 55% / ${0.16 + 0.12 * Math.abs(p - 0.5)})`;
const edge = (p: number) => `hsl(${Math.round(p * 140 + 2)} 80% 60%)`;

function Heatmap({ summary, conds }: { summary: Record<string, Record<string, Cell>>; conds: string[] }) {
  return (
    <div className="panel scroll">
      <table className="heat">
        <thead>
          <tr><th>Agent</th>{conds.map((c) => <th key={c}><b>{c}</b><span>{CONDITIONS[c]}</span></th>)}</tr>
        </thead>
        <tbody>
          {Object.keys(summary).sort().map((a) => (
            <tr key={a}>
              <th scope="row" className="mono">{a}</th>
              {conds.map((c) => {
                const x = summary[a][c];
                if (!x || x.pass1 == null) return <td key={c} className="empty">–</td>;
                return (
                  <td key={c}>
                    <div className="cell" style={{ background: heat(x.pass1), borderColor: edge(x.pass1) }}
                      title={`Wilson 95% interval ${pct(x.wilson[0])} to ${pct(x.wilson[1])}`}>
                      <b>{pct(x.pass1)}</b><span>{x.c}/{x.n}</span>
                    </div>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ExperimentPage({ id }: { id: string }) {
  const { data, error } = useData<Experiment>(`data/experiments/${id}.json`);
  const [agent, setAgent] = useState("all");
  const [cond, setCond] = useState("all");
  const [failedOnly, setFailedOnly] = useState(false);
  if (!data) return <Loading error={error} />;

  const { report, runs, markdown } = data;
  const agents = Object.keys(report.summary).sort();
  const conds = Object.keys(CONDITIONS).filter((c) => agents.some((a) => report.summary[a][c]));
  const shown = runs.filter((r) =>
    (agent === "all" || r.agent === agent) && (cond === "all" || r.condition === cond) && (!failedOnly || r.success === false));
  const download = () => {
    const url = URL.createObjectURL(new Blob([markdown], { type: "text/markdown" }));
    Object.assign(document.createElement("a"), { href: url, download: `faultline-${report.experiment.id}.md` }).click();
    URL.revokeObjectURL(url);
  };

  return (
    <>
      {report.experiment.synthetic && <Synthetic />}
      <div className="title">
        <div><p className="eyebrow">Experiment</p><h1>{report.experiment.name}</h1></div>
        <div className="row">
          <Chip tone={report.experiment.status === "complete" ? "pass" : "amber"}>{report.experiment.status}</Chip>
          <button className="btn" onClick={download}>Download report</button>
        </div>
      </div>
      <div className="stats">
        <Stat value={`${report.counts.valid_complete}/${report.counts.planned}`} label="valid / planned runs" />
        <Stat value={pct(report.overall_pass_rate)} label="overall pass rate" tone="amber" />
        <Stat value={report.counts.harness_error} label="harness errors (excluded)" />
        <Stat value={report.counts.pending} label="unfinished" />
      </div>

      <h2>Pass rate: agent × condition</h2>
      <Heatmap summary={report.summary} conds={conds} />

      <h2>Reliability and cost of recovery</h2>
      <div className="panel scroll">
        <table>
          <thead>
            <tr>{["Agent", "Cond", "pass^1", "pass^3", "pass^5", "vs clean", "Silent fail", "Recovery", "Tool calls", "Tokens", "Median s", "Cost/success"]
              .map((h, i) => <th key={h} className={i > 1 ? "num" : ""}>{h}</th>)}</tr>
          </thead>
          <tbody>
            {agents.flatMap((a) => conds.filter((c) => report.summary[a][c]).map((c) => {
              const x = report.summary[a][c];
              return (
                <tr key={a + c}>
                  <td className="mono">{a}</td><td className="mono">{c}</td>
                  {[1, 3, 5].map((k) => <td key={k} className="num">{pct(x.pass_hat_k[k])}</td>)}
                  <td className="num">{x.degradation == null ? "–" : `${x.degradation > 0 ? "−" : "+"}${Math.round(Math.abs(x.degradation) * 100)} pts`}</td>
                  <td className="num">{pct(x.silent_failure_rate)}</td><td className="num">{pct(x.recovery_rate)}</td>
                  <td className="num">{x.tool_calls_mean?.toFixed(1) ?? "–"}</td>
                  <td className="num">{x.tokens_mean?.toFixed(0) ?? "–"}</td>
                  <td className="num">{x.latency_median?.toFixed(2) ?? "–"}</td>
                  <td className="num">{x.cost_per_success == null ? "n/a" : `$${x.cost_per_success.toFixed(4)}`}</td>
                </tr>
              );
            }))}
          </tbody>
        </table>
      </div>

      <h2>Runs</h2>
      <div className="filters">
        <label>Agent<select value={agent} onChange={(e) => setAgent(e.target.value)}>
          <option value="all">All</option>{agents.map((a) => <option key={a}>{a}</option>)}</select></label>
        <label>Condition<select value={cond} onChange={(e) => setCond(e.target.value)}>
          <option value="all">All</option>{conds.map((c) => <option key={c} value={c}>{c} · {CONDITIONS[c]}</option>)}</select></label>
        <label className="check"><input type="checkbox" checked={failedOnly} onChange={(e) => setFailedOnly(e.target.checked)} />Failures only</label>
        <span className="dim">{shown.length} of {runs.length}</span>
      </div>
      <div className="panel scroll tall">
        <table>
          <thead><tr><th>Task</th><th>Agent</th><th>Cond</th><th className="num">Seed</th><th>Result</th><th>Label</th><th>Counterfactual</th><th /></tr></thead>
          <tbody>
            {shown.map((r) => (
              <tr key={r.id}>
                <td className="mono">{r.task}</td><td className="mono">{r.agent}</td><td className="mono">{r.condition}</td>
                <td className="num">{r.seed}</td><td><Verdict run={r} /></td>
                <td><Chip tone={labelTone(r.label)}>{r.label ?? "–"}</Chip></td>
                <td>{r.confirmed ? <Chip tone="amber">intervention-confirmed</Chip> : <span className="dim">–</span>}</td>
                <td><a href={`#/run/${r.id}`}>Trace →</a></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Limitations</h2>
      <ul className="panel limits">{report.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
    </>
  );
}
