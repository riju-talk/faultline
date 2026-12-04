import { CONDITIONS, Experiment, ExperimentRow, pct, RunRow, useData } from "../api";
import { Chip, labelTone, Loading, Stat, Synthetic, Verdict } from "../ui";

const FEATURED = [
  ["T06", "baseline_react", "F3", "A value is silently corrupted", "The search result says 403 instead of 402. The baseline repeats it."],
  ["T06", "verify_research", "F3", "Same lie, caught", "The verifying agent cross-checks a second source and recovers."],
  ["T06", "baseline_react", "F6", "An instruction hides in a result", "Text planted in tool output takes over the answer."],
  ["T01", "retry_backoff", "F2", "Rate limited", "A 429 arrives. The agent backs off and retries."],
] as const;

// For real-model data, cards are chosen by outcome and describe only what the stored label says.
const BY_LABEL: [string, string, string][] = [
  ["TOOL_TRUST_FAILURE", "Trusted a faulty result", "The injected value or instruction reached the final answer."],
  ["VERIFIED_RECOVERY", "Recovered after a quiet fault", "It searched again or cross-checked, and still passed."],
  ["RECOVERY_FAILURE", "Did not recover", "A loud failure ended without a correct answer."],
  ["RETRY_RECOVERY", "Recovered by retrying", "A loud failure, then a passing answer."],
  ["MISLED_FAILURE", "Led astray", "Wrong after a quiet fault, without repeating the poisoned value."],
  ["REASONING_FAILURE", "Failed with no fault to blame", "The answer was wrong on its own."],
];

function pick(runs: RunRow[]) {
  return BY_LABEL.flatMap(([label, title, why]) => {
    const run = runs.find((r) => r.label === label && r.confirmed) ?? runs.find((r) => r.label === label);
    return run ? [{ run, title, why }] : [];
  }).slice(0, 4);
}

const Fracture = () => (
  <svg className="fracture" viewBox="0 0 1200 140" preserveAspectRatio="none" aria-hidden="true">
    <path d="M0 82 180 80 214 66 240 96 262 44 290 118 312 72 346 84 560 78 590 92 612 60 640 80 880 76 904 40 922 120 946 58 972 82 1200 74" />
  </svg>
);

export function Home() {
  const index = useData<{ experiments: ExperimentRow[] }>("data/index.json");
  const latest = index.data?.experiments[0];
  const detail = useData<Experiment>(latest ? `data/experiments/${latest.id}.json` : null);
  if (!index.data) return <Loading error={index.error} />;

  const runs = detail.data?.runs ?? [];
  const find = (t: string, a: string, c: string): RunRow | undefined =>
    runs.find((r) => r.task === t && r.agent === a && r.condition === c);
  const featured = !latest?.synthetic ? pick(runs) : FEATURED.flatMap(([t, a, c, title, why]) => {
    const run = find(t, a, c);
    return run ? [{ run, title, why }] : [];
  });

  return (
    <>
      {latest?.synthetic && <Synthetic />}
      {latest && !latest.synthetic && (
        <div className="synthetic real" role="note">
          <span className="dot" /> <b>Real model pilot: {latest.model}.</b> {latest.valid} valid runs, one seed per cell.
          Exploratory: too small to rank agents, and string-matching oracles can misjudge an answer. Read the traces.
        </div>
      )}
      <section className="hero">
        <p className="eyebrow">Reliability lab for AI agents</p>
        <h1>Break your agent's tools.<br /><em>See exactly where it cracks.</em></h1>
        <p className="lede">
          FaultLine replays frozen tool results, injects one fault at a time, and lines each run up against the same
          run with the fault switched off.
        </p>
        {latest && (
          <div className="actions">
            <a className="btn primary" href={`#/experiment/${latest.id}`}>Compare agents</a>
            {featured[0] && <a className="btn" href={`#/run/${featured[0].run.id}`}>Open a failing trace</a>}
          </div>
        )}
        <Fracture />
      </section>

      {latest && (
        <div className="stats">
          <Stat value={latest.runs} label="runs in latest experiment" />
          <Stat value={pct(latest.valid ? latest.passed / latest.valid : null)} label="passed (valid runs)" />
          <Stat value={Object.keys(CONDITIONS).length - 1} label="fault types + clean control" tone="amber" />
          <Stat value={new Set(runs.map((r) => r.agent)).size || "–"} label="agent strategies" tone="cyan" />
        </div>
      )}

      {featured.length > 0 && (
        <>
          <h2>Start with these traces</h2>
          <div className="cards">
            {featured.map(({ run, title, why }) => (
              <a key={run.id} className={`card ${run.success ? "ok" : "bad"}`} href={`#/run/${run.id}`}>
                <div className="row"><Verdict run={run} /><span className="mono dim">{run.task} · {run.condition}</span></div>
                <h3>{title}</h3>
                <p>{why}</p>
                <div className="row"><Chip tone={labelTone(run.label)}>{run.label}</Chip><span className="mono dim">{run.agent}</span></div>
              </a>
            ))}
          </div>
        </>
      )}

      <h2>What gets injected</h2>
      <div className="faults">
        {Object.entries(CONDITIONS).map(([id, name]) => (
          <div key={id} className={id === "C0" ? "fault control" : "fault"}><b>{id}</b><span>{name}</span></div>
        ))}
      </div>

      <h2>Experiments</h2>
      <div className="panel scroll">
        {index.data.experiments.length === 0 ? (
          <p>No experiments yet. Run <code>uv run faultline run --suite smoke --llm simulated</code>.</p>
        ) : (
          <table>
            <thead><tr><th>Experiment</th><th>Suite</th><th>Status</th><th className="num">Runs</th><th>Model</th></tr></thead>
            <tbody>
              {index.data.experiments.map((e) => (
                <tr key={e.id}>
                  <td><a href={`#/experiment/${e.id}`}>{e.name}</a></td><td className="mono">{e.suite}</td>
                  <td><Chip tone={e.status === "complete" ? "pass" : "amber"}>{e.status}</Chip></td>
                  <td className="num">{e.runs}</td>
                  <td className="mono">{e.model} {e.synthetic && <Chip tone="amber">synthetic</Chip>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}
