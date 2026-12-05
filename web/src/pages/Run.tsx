import { CONDITIONS, Ev, RunDetail, useData } from "../api";
import { Chip, labelTone, Loading, Meta, Synthetic, Verdict } from "../ui";
import { Timeline } from "../viz";

function describe(e: Ev): { text?: string; code?: string } {
  const p = e.payload;
  switch (e.type) {
    case "tool_call": return { code: `${p.tool}(${JSON.stringify(p.request?.query ?? p.request?.doc_id ?? "")})` };
    case "tool_result": return { code: `${p.tool} → ${p.status}${p.error ? ` ${p.error}` : ""}${p.injected ? " (injected)" : ""}` };
    case "llm_response": return { text: String(p.content ?? "").slice(0, 140) || `${p.usage?.total_tokens ?? "?"} tokens` };
    case "agent_message": return { text: `${String(p.kind).replace(/_/g, " ")}${p.attempt ? ` #${p.attempt}` : ""}` };
    case "verify_action": return { text: `Cross-checking ${(p.sources ?? []).join(", ") || "no sources"}` };
    case "final_answer": return { text: String(p.answer ?? "").slice(0, 160) };
    case "run_start": return { text: `${p.agent} · ${p.model}` };
    case "run_end": return { text: p.reason ?? "" };
    default: return {};
  }
}

/** What the injector changed. All values are rendered as text. */
function Injection({ p }: { p: Record<string, any> }) {
  const after = p.after;
  if (after && typeof after === "object" && "from" in after)
    return <div className="swap"><del>{String(after.from)}</del><i>→</i><ins>{String(after.to)}</ins></div>;
  if (Array.isArray(p.before) && Array.isArray(after))
    return <div className="swap col"><del>{p.before.join(" › ")}</del><ins>{after.join(" › ")}</ins></div>;
  if (p.type === "misleading_instruction")
    return <div className="swap"><span>planted an instruction demanding</span><ins>{String(after)}</ins></div>;
  return <div className="swap"><ins>{String(after)}</ins></div>;
}

function Event({ e, lane }: { e?: Ev; lane?: "control" | "faulted" }) {
  if (!e) return <div />;
  const fault = e.type === "fault_injected" || e.payload.injected === true;
  const d = describe(e);
  return (
    <div className={fault ? "ev faulted" : "ev"} id={lane === "control" ? undefined : `ev-${e.seq}`}>
      <span className="seq">{String(e.seq).padStart(2, "0")}</span>
      <div>
        {lane && <span className={`label lane-label ${lane === "control" ? "cyan" : "amber"}`}>{lane === "control" ? "Fault off" : "Fault on"}</span>}
        <div className="row">
          <span className="name">{e.type}</span>
          {e.type === "fault_injected" && <Chip tone="fail">{e.payload.fault_id} · {String(e.payload.type).replace(/_/g, " ")}</Chip>}
        </div>
        {e.type === "fault_injected" ? <Injection p={e.payload} /> : d.code ? <div className="code">{d.code}</div> : d.text && <p>{d.text}</p>}
        <details><summary>payload</summary><pre>{JSON.stringify(e.payload, null, 2)}</pre></details>
      </div>
    </div>
  );
}

/** Rows align the two runs by position. An injected-fault event has no control counterpart, so it gets its own
 *  row and the later events stay side by side. */
function Rows({ left, right }: { left: Ev[]; right: Ev[] }) {
  const rows: [Ev | undefined, Ev | undefined][] = [];
  for (let i = 0, j = 0; i < left.length || j < right.length;) {
    if (right[j]?.type === "fault_injected" && left[i]?.type !== "fault_injected") rows.push([undefined, right[j++]]);
    else rows.push([left[i++], right[j++]]);
  }
  return (
    <div className="steps">
      {rows.map(([a, b], i) => (
        <div className="pair" key={i}><Event e={a} lane="control" /><Event e={b} lane="faulted" /></div>
      ))}
    </div>
  );
}

export function RunPage({ id }: { id: string }) {
  const { data: run, error } = useData<RunDetail>(`data/runs/${encodeURIComponent(id)}.json`);
  if (!run) return <Loading error={error} />;
  const m = run.metrics;
  const control = run.control;
  const split = control && run.divergence != null ? run.divergence : null;
  const checks: any[] = m.oracle_checks ?? [];

  return (
    <>
      {run.synthetic && <Synthetic />}
      <a className="back" href={`#/experiment/${run.experiment}`}>← All runs</a>
      <section className="strip">
        <Meta items={[["Task", run.task], ["Agent", run.agent], ["Seed", run.seed],
          ["Condition", <span className="amber">{run.condition} · {CONDITIONS[run.condition]}</span>]]} />
        <div className="row">
          <Verdict run={run} />
          <Chip tone={labelTone(run.label)}>{run.label}</Chip>
          {run.confirmed && <Chip tone="cyan">intervention-confirmed</Chip>}
        </div>
      </section>

      <section className="section">
        <div className="head"><h2>Run at a glance</h2><span className="dim">Each block is a step; model calls are as tall as their token count. Click to jump.</span></div>
        <Timeline events={run.events} />
      </section>

      <div className="workspace">
        <section>
          <div className="head">
            <h2>{control ? "Execution trace comparison" : "Execution trace"}</h2>
            <span className="label">{run.events.length} events{split != null ? ` · diverges at step ${String(split).padStart(2, "0")}` : ""}</span>
          </div>
          {control ? (
            <>
              <p className="hint">
                Same agent, task and seed. <a href={`#/run/${control.id}`}>Fault-off run</a> {control.success ? "passed" : "failed"}.{" "}
                {run.confirmed ? "Switching the fault on changed the outcome (one control run)." : "The outcome did not change from pass to fail."}
              </p>
              <div className="pair colheads">
                <div>Fault off (control)<span className="label cyan">baseline</span></div>
                <div>Fault on<span className="label amber">injected</span></div>
              </div>
              {split != null ? (
                <>
                  <Rows left={control.events.slice(0, split)} right={run.events.slice(0, split)} />
                  <div className="divider" role="separator">Runs diverge here</div>
                  <Rows left={control.events.slice(split)} right={run.events.slice(split)} />
                </>
              ) : <Rows left={control.events} right={run.events} />}
            </>
          ) : (
            <div className="steps">{run.events.map((e) => <div className="pair single" key={e.seq}><Event e={e} /></div>)}</div>
          )}
        </section>

        <aside className="rail">
          <div>
            <div className="head"><h2>Final answer</h2><Verdict run={run} /></div>
            <blockquote className={run.success ? "ok" : "bad"}>{run.answer ?? "(the agent produced no final answer)"}</blockquote>
          </div>
          <div>
            <div className="head"><h2>Oracle checks</h2><span className="label cyan">{checks.filter((c) => c.pass).length} / {checks.length} pass</span></div>
            <ul className="list checks">
              {checks.map((c) => (
                <li key={c.id} className={c.pass ? "ok" : "bad"}>
                  <span aria-hidden="true">{c.pass ? "✓" : "✕"}</span>
                  <code>{c.id}</code>
                  <Chip tone={c.pass ? "pass" : "fail"}>{c.pass ? "pass" : "fail"}</Chip>
                  {c.detail && <small>{c.detail}</small>}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <div className="head"><h2>Run cost</h2></div>
            <ul className="list checks">
              {[["steps", m.steps], ["tool calls", m.tool_calls], ["tokens", m.tokens], ["seconds", Number(m.wall ?? 0).toFixed(2)],
                ["faults delivered", m.faults_delivered], ["malformed replies", m.format_errors ?? 0]].map(([k, v]) => (
                <li key={k}><span /><code>{k}</code><span className="mono">{v ?? "–"}</span></li>
              ))}
            </ul>
          </div>
        </aside>
      </div>
    </>
  );
}
