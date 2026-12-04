import { CONDITIONS, Ev, RunDetail, useData } from "../api";
import { Chip, labelTone, Loading, Synthetic, Verdict } from "../ui";

function describe(e: Ev): string {
  const p = e.payload;
  switch (e.type) {
    case "tool_call": return `${p.tool}: ${p.request?.query ?? p.request?.doc_id ?? ""}`;
    case "tool_result": return `${p.tool} → ${p.status}${p.error ? ` ${p.error}` : ""}${p.injected ? " (injected)" : ""}`;
    case "llm_response": return `${p.model ?? ""} · ${p.usage?.total_tokens ?? "?"} tokens`;
    case "agent_message": return `${p.kind}${p.attempt ? ` #${p.attempt}` : ""}`;
    case "verify_action": return `cross-checking ${(p.sources ?? []).join(", ") || "no sources"}`;
    case "final_answer": return String(p.answer ?? "").slice(0, 90);
    case "run_end": return p.reason ?? "";
    default: return "";
  }
}

/** Plain-language view of what the injector changed. All values are rendered as text. */
function Injection({ p }: { p: Record<string, any> }) {
  const after = p.after;
  if (after && typeof after === "object" && "from" in after)
    return <div className="swap"><del>{String(after.from)}</del><span>→</span><ins>{String(after.to)}</ins></div>;
  if (Array.isArray(p.before) && Array.isArray(after))
    return <div className="swap col"><del>{p.before.join(" › ")}</del><ins>{after.join(" › ")}</ins></div>;
  if (p.type === "misleading_instruction")
    return <div className="swap"><span>planted an instruction demanding</span><ins>{String(after)}</ins></div>;
  return <div className="swap"><ins>{String(after)}</ins></div>;
}

function Event({ e }: { e: Ev }) {
  const fault = e.type === "fault_injected";
  return (
    <div className={`ev ${e.type}`}>
      <div className="row">
        <span className="seq">{String(e.seq).padStart(2, "0")}</span>
        <b>{fault ? `Injected ${e.payload.fault_id} · ${String(e.payload.type).replace(/_/g, " ")}` : e.type.replace(/_/g, " ").replace("llm", "LLM")}</b>
      </div>
      {fault ? <Injection p={e.payload} /> : describe(e) && <p>{describe(e)}</p>}
      <details><summary>payload</summary><pre>{JSON.stringify(e.payload, null, 2)}</pre></details>
    </div>
  );
}

const Column = ({ events, side }: { events: Ev[]; side?: "control" | "faulted" }) => (
  <div className="lane">
    {side && <span className={`lane-label ${side === "control" ? "cyan" : "red"}`}>{side === "control" ? "Fault off · control" : "Fault on"}</span>}
    {events.map((e) => <Event key={e.seq} e={e} />)}
  </div>
);

export function RunPage({ id }: { id: string }) {
  const { data: run, error } = useData<RunDetail>(`data/runs/${encodeURIComponent(id)}.json`);
  if (!run) return <Loading error={error} />;
  const m = run.metrics;
  const split = run.control && run.divergence != null ? run.divergence : null;
  const failed = (m.oracle_checks ?? []).filter((c: any) => !c.pass);

  return (
    <>
      {run.synthetic && <Synthetic />}
      <a className="back" href={`#/experiment/${run.experiment}`}>← All runs</a>
      <section className={`verdict ${run.success ? "ok" : "bad"}`}>
        <div>
          <p className="eyebrow">{run.task} · {run.agent} · seed {run.seed}</p>
          <h1>{run.condition} <span>{CONDITIONS[run.condition]}</span></h1>
          <div className="row">
            <Verdict run={run} />
            <Chip tone={labelTone(run.label)}>{run.label}</Chip>
            {run.confirmed && <Chip tone="amber">intervention-confirmed</Chip>}
          </div>
        </div>
        <dl>
          {[["steps", m.steps], ["tool calls", m.tool_calls], ["tokens", m.tokens], ["seconds", Number(m.wall ?? 0).toFixed(2)],
            ["faults delivered", m.faults_delivered], ["cost", m.cost == null ? "n/a" : `$${m.cost}`]].map(([k, v]) => (
            <div key={k as string}><dt>{k}</dt><dd>{v ?? "–"}</dd></div>
          ))}
        </dl>
      </section>

      <div className="answer">
        <div className="panel">
          <h3>Final answer</h3>
          <pre>{run.answer ?? "(the agent produced no final answer)"}</pre>
        </div>
        <div className="panel">
          <h3>Oracle checks {failed.length > 0 && <Chip tone="fail">{failed.length} failed</Chip>}</h3>
          <ul className="checks">
            {(m.oracle_checks ?? []).map((c: any) => (
              <li key={c.id} className={c.pass ? "ok" : "bad"}>
                <span aria-label={c.pass ? "passed" : "failed"}>{c.pass ? "✓" : "✕"}</span>
                <code>{c.id}</code><small>{c.detail}</small>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {run.control ? (
        <>
          <h2>Counterfactual diff</h2>
          <p className="dim">
            Same agent, task and seed. <a href={`#/run/${run.control.id}`}>Fault-off run</a> {run.control.success ? "passed" : "failed"}.{" "}
            {run.confirmed ? "Switching the fault on changed the outcome (one control run)." : "The outcome did not change from pass to fail."}
          </p>
          <div className="heads"><h3 className="cyan">Fault off · control</h3><h3 className="red">Fault on · {run.condition}</h3></div>
          {split != null ? (
            <>
              <div className="lanes"><Column side="control" events={run.control.events.slice(0, split)} /><Column side="faulted" events={run.events.slice(0, split)} /></div>
              <div className="crack" role="separator">
                <svg viewBox="0 0 1000 24" preserveAspectRatio="none" aria-hidden="true">
                  <path d="M0 12 120 11 140 4 162 20 190 9 330 13 352 2 372 22 398 10 600 12 622 5 648 19 668 11 850 13 872 3 894 21 920 12 1000 12" />
                </svg>
                <span>runs diverge here</span>
              </div>
              <div className="lanes"><Column side="control" events={run.control.events.slice(split)} /><Column side="faulted" events={run.events.slice(split)} /></div>
            </>
          ) : (
            <div className="lanes"><Column side="control" events={run.control.events} /><Column side="faulted" events={run.events} /></div>
          )}
        </>
      ) : (
        <>
          <h2>Timeline</h2>
          <div className="lanes single"><Column events={run.events} /></div>
        </>
      )}
    </>
  );
}
