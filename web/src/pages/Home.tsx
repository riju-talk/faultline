import { CONDITIONS, Experiment, ExperimentRow, pct, RunRow, useData } from "../api";
import { Chip, labelTone, Loading, Meta, Synthetic, Verdict } from "../ui";
import { CREDITS } from "../credits";
import { ExperimentStack, GateBars } from "../viz";

const FEATURED = [
  ["T06", "baseline_react", "F3", "A value is silently corrupted", "The search result says 409 instead of 402. The baseline repeats it."],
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

function bars(exps: ExperimentRow[]) {
  return exps.map((e) => ({
    id: e.id, label: e.model.split("/").pop() ?? e.model, c: e.correct ?? 0, n: e.valid,
    value: e.valid ? (e.correct ?? 0) / e.valid : 0,
  })).sort((a, b) => b.value - a.value);
}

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

  const real = index.data.experiments.filter((e) => !e.synthetic);
  const studyGate = real.filter((e) => e.name.startsWith("gate-hotpot-"));
  const oldGate = real.filter((e) => e.name.startsWith("gate-v2-"));
  const study = real.filter((e) => e.name.startsWith("study-"));
  const passed = studyGate.filter((e) => e.valid && (e.correct ?? 0) / e.valid >= 0.4);
  const group = (e: ExperimentRow) => e.name.startsWith("study-") ? "study run" : e.name.startsWith("gate-hotpot-") ? "study gate" : e.name.startsWith("gate-v2-") ? "tutorial gate (superseded)" : e.name;
  const valid = real.reduce((n, e) => n + e.valid, 0);
  const correct = real.reduce((n, e) => n + (e.correct ?? 0), 0);
  const weighted = (k: "mean_f1" | "format_valid", es: ExperimentRow[]) => {
    const w = es.filter((e) => e[k] != null);
    const n = w.reduce((s, e) => s + e.valid, 0);
    return n ? w.reduce((s, e) => s + (e[k] ?? 0) * e.valid, 0) / n : null;
  };
  const med = (k: "median_tokens" | "median_wall") => {
    const v = real.map((e) => e[k]).filter((x): x is number => x != null).sort((a, b) => a - b);
    return v.length ? v[Math.floor(v.length / 2)] : null;
  };
  const f1 = weighted("mean_f1", real), fmt = weighted("format_valid", real), tok = med("median_tokens"), sec = med("median_wall");
  return (
    <>
      {latest?.synthetic && <Synthetic />}
      {latest && !latest.synthetic && (
        <div className="banner real" role="note">
          {study.length
            ? <>Study results: {study.length} model{study.length > 1 ? "s" : ""}, 150 questions from four datasets, five conditions, three agents. Exploratory beyond the three pre-registered hypotheses.</>
            : <>Real runs only. Study gate: {passed.length} of {studyGate.length} model{studyGate.length === 1 ? "" : "s"} cleared the 40% bar. The fault study was stopped after 33 of 6,750 runs, so its hypotheses are untested.</>}
        </div>
      )}
      <section className="hero">
        <h1>Which small models can we trust <em>when their tools fail?</em></h1>
        <p>
          FaultLine replays frozen tool results, injects one fault at a time, and lines each run up against the same
          run with the fault switched off.
        </p>
        {latest && (
          <div className="actions">
            <a className="btn primary" href={`#/experiment/${latest.id}`}>Open latest experiment</a>
            {featured[0] && <a className="btn" href={`#/run/${featured[0].run.id}`}>Open a failing trace</a>}
          </div>
        )}
      </section>
      {latest && (
        <Meta big items={[
          ["Real runs", valid.toLocaleString()],
          ["Answered correctly", valid ? `${Math.round((correct / valid) * 100)}%` : "–"],
          ["Mean F1 (study set)", f1 == null ? "–" : f1.toFixed(2)],
          ["Valid answer format", fmt == null ? "–" : `${Math.round(fmt * 100)}%`],
          ["Median tokens / run", tok == null ? "–" : Math.round(tok).toLocaleString()],
          ["Median seconds / run", sec == null ? "–" : sec.toFixed(1)],
          ["Models in the study", `${passed.length} of ${studyGate.length}`],
        ]} />
      )}

      {real.length > 0 && (
        <section className="section">
          <div className="head"><h2>Every run at a glance</h2>
            <span className="dim">{real.length} experiments, {valid.toLocaleString()} runs. Each bar is one experiment; hover a segment for counts, click a bar to open it.</span></div>
          <ExperimentStack onPick={(id) => { location.hash = `#/experiment/${id}`; }}
            rows={real.map((e) => ({ id: e.id, label: e.model.split("/").pop() ?? e.model, group: group(e), counts: e.outcomes ?? { correct: e.correct ?? 0 } }))} />
        </section>
      )}

      {studyGate.length > 0 && (
        <section className="section">
          <div className="head"><h2>Study gate: can each model answer the questions at all?</h2>
            <span className="dim">No faults, plain agent, 60 HotpotQA questions × 3 repeats, exact match. A model needs 40% to enter the study. Click a bar for its runs.</span></div>
          <GateBars bar={{ at: 0.4, label: "40% bar" }} onPick={(id) => { location.hash = `#/experiment/${id}`; }} rows={bars(studyGate)} />
        </section>
      )}
      {oldGate.length > 0 && (
        <section className="section">
          <div className="head"><h2>Earlier gate on the tutorial tasks (superseded)</h2>
            <span className="dim">8 hand-written tasks × 5 repeats with strict answer format. Most failures were format errors, which is why the study scores the answer and reports format separately.</span></div>
          <GateBars bar={{ at: 0.4, label: "40% bar" }} onPick={(id) => { location.hash = `#/experiment/${id}`; }} rows={bars(oldGate)} />
        </section>
      )}

      {featured.length > 0 && (
        <section className="section">
          <div className="head"><h2>Start with these traces</h2></div>
          <ul className="list">
            {featured.map(({ run, title, why }) => (
              <li key={run.id}>
                <a className="item" href={`#/run/${run.id}`}>
                  <span><Verdict run={run} /></span>
                  <span><b>{title}</b><p>{why}</p></span>
                  <span className="row"><span className="mono dim">{run.task} · {run.condition} · {run.agent}</span><Chip tone={labelTone(run.label)}>{run.label}</Chip></span>
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="section">
        <div className="head"><h2>What gets injected</h2></div>
        <div className="faults">
          {Object.entries(CONDITIONS).map(([id, name]) => <div key={id}><b>{id}</b><span>{name}</span></div>)}
        </div>
      </section>

      <section className="section">
        <div className="head"><h2>Experiments</h2></div>
        <div className="scroll">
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
      </section>

      <section className="section" id="credits">
        <div className="head"><h2>References and credits</h2>
          <span className="dim">Data, models, methods and software this project uses or builds on. Licences as published by each project.</span></div>
        <div className="credits">
          {CREDITS.map((g) => (
            <div key={g.group}>
              <h3 className="label">{g.group}</h3>
              <ul>{g.items.map((c) => (
                <li key={c.name}><a href={c.href} target="_blank" rel="noreferrer">{c.name}</a><span>{c.detail}</span></li>
              ))}</ul>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
