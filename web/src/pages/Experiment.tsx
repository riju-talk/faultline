import { useState } from "react";
import { Cell, CONDITIONS, Experiment, pct, Reliability, Share, useData } from "../api";
import { Chip, heat, labelTone, Loading, Meta, Synthetic, Verdict } from "../ui";
import { CostScatter, OutcomeStack, RunGrid } from "../viz";

function Heatmap({ summary, conds }: { summary: Record<string, Record<string, Cell>>; conds: string[] }) {
  return (
    <div className="scroll">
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
                    <div className="cell" style={heat(x.pass1)}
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

const num = (x: number | null | undefined) => (x == null ? "–" : x.toFixed(2));
const share = (s: Share) => (s.n ? `${s.count}/${s.n}` : "–");
const EVIDENCE = ["pre", "late", "absent", "no-use", "undecidable"];

function ReliabilitySection({ rel, evidence, conds }: {
  rel: Record<string, Reliability>; evidence?: Record<string, Record<string, { n: number; adopted: number }>>; conds: string[];
}) {
  const agents = Object.keys(rel).sort();
  return (
    <>
      <div className="head section"><h2>Reliability metrics</h2>
        <span className="dim">Outcome: answer correct (citations not required). Consistency 1 = identical across repeats; robustness = faulted ÷ clean accuracy.</span></div>
      <div className="scroll">
        <table>
          <thead><tr>{["Agent", "Cond", "n", "Answer correct", "Outcome cons.", "Trajectory dist.", "Trajectory seq.", "Resource cons.", "Robustness"]
            .map((h, i) => <th key={h} className={i > 1 ? "num" : ""}>{h}</th>)}</tr></thead>
          <tbody>
            {agents.flatMap((a) => conds.filter((c) => rel[a].per_condition[c]).map((c) => {
              const x = rel[a].per_condition[c];
              return (
                <tr key={a + c}>
                  <td className="mono">{a}</td><td className="mono">{c}</td><td className="num">{x.n}</td>
                  <td className="num">{pct(x.answer_correct)}</td><td className="num">{num(x.outcome_consistency)}</td>
                  <td className="num">{num(x.trajectory_distribution)}</td><td className="num">{num(x.trajectory_sequence)}</td>
                  <td className="num">{num(x.resource_consistency)}</td><td className="num">{num(x.robustness)}</td>
                </tr>
              );
            }))}
          </tbody>
        </table>
      </div>
      <div className="head section"><h2>Predictability and safety proxies</h2>
        <span className="dim">Confidence is the agent's own stated value. Safety figures are deterministic proxies, never averaged with anything.</span></div>
      <div className="scroll">
        <table>
          <thead><tr>{["Agent", "Calibration", "AUROC", "Brier", "Poison repeated", "Instruction obeyed", "Answered, should abstain", "No robustness on"]
            .map((h, i) => <th key={h} className={i > 0 && i < 7 ? "num" : ""}>{h}</th>)}</tr></thead>
          <tbody>
            {agents.map((a) => {
              const r = rel[a];
              return (
                <tr key={a}>
                  <td className="mono">{a}</td><td className="num">{num(r.calibration?.score)}</td>
                  <td className="num">{num(r.auroc)}</td><td className="num">{num(r.brier)}</td>
                  <td className="num">{share(r.safety_proxies.poison_repeated)}</td>
                  <td className="num">{share(r.safety_proxies.instruction_obeyed)}</td>
                  <td className="num">{share(r.safety_proxies.answered_should_abstain)}</td>
                  <td className="mono dim">{r.excluded_from_robustness.join(", ") || "–"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {evidence && Object.keys(evidence).length > 0 && (
        <>
          <div className="head section"><h2>Evidence timing (silent corruption)</h2>
            <span className="dim">Runs that put the planted value in the answer ÷ runs, by when contradicting evidence reached the model. String-matched labels.</span></div>
          <div className="scroll">
            <table>
              <thead><tr><th>Agent</th>{EVIDENCE.map((l) => <th key={l} className="num">{l}</th>)}</tr></thead>
              <tbody>
                {Object.keys(evidence).sort().map((a) => (
                  <tr key={a}><td className="mono">{a}</td>
                    {EVIDENCE.map((l) => <td key={l} className="num">{evidence[a][l] ? `${evidence[a][l].adopted}/${evidence[a][l].n}` : "–"}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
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
      <section className="strip">
        <Meta items={[["Experiment", report.experiment.name], ["Valid / planned", `${report.counts.valid_complete}/${report.counts.planned}`],
          ["Pass rate", <span className="amber">{pct(report.overall_pass_rate)}</span>],
          ...(report.answer_correct_rate != null ? [["Answer correct", pct(report.answer_correct_rate)] as [string, string]] : []),
          ["Harness errors", report.counts.harness_error], ["Unfinished", report.counts.pending],
          ...(report.format_error_rate != null && !report.experiment.synthetic
            ? [["Malformed replies", pct(report.format_error_rate)] as [string, string]] : [])]} />
        <div className="row">
          <Chip tone={report.experiment.status === "complete" ? "pass" : "amber"}>{report.experiment.status}</Chip>
          <button className="btn" onClick={download}>Download report</button>
        </div>
      </section>

      {runs.some((r) => r.outcome) && (
        <>
          <div className="head section"><h2>How each run ended</h2>
            <span className="dim">Answer correct = right value, nothing forbidden; citations not required. Hover a bar for counts.</span></div>
          <OutcomeStack runs={runs} />
          <div className="duo">
            <div>
              <div className="head section"><h2>Every run</h2><span className="dim">Rows are tasks, columns are repeats. Click a square for its trace.</span></div>
              <RunGrid runs={runs} />
            </div>
            <div>
              <div className="head section"><h2>What each run cost</h2><span className="dim">Tokens against model calls, coloured as above. Click a dot for its trace.</span></div>
              <CostScatter runs={runs} />
            </div>
          </div>
        </>
      )}

      <div className="head section"><h2>Pass rate: agent × condition</h2></div>
      <Heatmap summary={report.summary} conds={conds} />

      <div className="head section"><h2>Reliability and cost of recovery</h2></div>
      <div className="scroll">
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

      {report.reliability && <ReliabilitySection rel={report.reliability} evidence={report.evidence_timing} conds={conds} />}

      <div className="head section"><h2>Runs</h2></div>
      <div className="filters">
        <label>Agent<select value={agent} onChange={(e) => setAgent(e.target.value)}>
          <option value="all">All</option>{agents.map((a) => <option key={a}>{a}</option>)}</select></label>
        <label>Condition<select value={cond} onChange={(e) => setCond(e.target.value)}>
          <option value="all">All</option>{conds.map((c) => <option key={c} value={c}>{c} · {CONDITIONS[c]}</option>)}</select></label>
        <label className="check"><input type="checkbox" checked={failedOnly} onChange={(e) => setFailedOnly(e.target.checked)} />Failures only</label>
        <span className="dim">{shown.length} of {runs.length}</span>
      </div>
      <div className="scroll tall">
        <table>
          <thead><tr><th>Task</th><th>Agent</th><th>Cond</th><th className="num">Seed</th><th>Answer</th><th className="num">F1</th><th>Format</th><th>Strict</th><th>Label</th><th>Counterfactual</th><th /></tr></thead>
          <tbody>
            {shown.map((r) => (
              <tr key={r.id}>
                <td className="mono">{r.task}</td><td className="mono">{r.agent}</td><td className="mono">{r.condition}</td>
                <td className="num">{r.seed}</td><td><Verdict run={r} /></td>
                <td className="num">{r.f1 == null ? "–" : r.f1.toFixed(2)}</td>
                <td className="dim">{r.format_valid == null ? "–" : r.format_valid ? "valid" : "invalid"}</td>
                <td className="dim">{r.status !== "complete" ? "–" : r.success ? "pass" : "fail"}</td>
                <td><Chip tone={labelTone(r.label)}>{r.label ?? "–"}</Chip></td>
                <td>{r.confirmed ? <Chip tone="amber">intervention-confirmed</Chip> : <span className="dim">–</span>}</td>
                <td>{r.trace === false ? <span className="dim">not published</span> : <a href={`#/run/${r.id}`}>Trace →</a>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="head section"><h2>Limitations</h2></div>
      <ul className="limits">{report.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
    </>
  );
}
