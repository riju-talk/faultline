/** Small SVG charts for the dashboard. Palette: the dataviz reference dark steps, validated against the page
 *  background (#fdfffc): the palette's own hexes; turquoise and amber are below 3:1 there, so every value is labelled. Every value is also in a direct label or a table view; hover adds detail. */
import { useRef, useState, type ReactNode } from "react";
import type { Ev, RunRow } from "./api";

export const SERIES = ["#ff9f1c", "#41ead4", "#f71735", "#011627", "#8a96a3"]; // fixed order, never cycled

export const OUTCOMES = [
  { key: "correct", name: "Correct answer", color: SERIES[1] },
  { key: "wrong", name: "Wrong answer", color: SERIES[2] },
  { key: "malformed", name: "Answer in the wrong format", color: SERIES[0] },
  { key: "no_answer", name: "No answer (ran out of steps)", color: SERIES[4] },
] as const;
const OUTCOME = Object.fromEntries(OUTCOMES.map((o) => [o.key, o]));

/** One tooltip per chart, positioned inside the chart frame. Content is rendered as React text, never HTML. */
function useTip() {
  const frame = useRef<HTMLDivElement>(null);
  const [tip, setTip] = useState<{ x: number; y: number; body: ReactNode } | null>(null);
  const show = (e: { clientX: number; clientY: number } | { currentTarget: Element }, body: ReactNode) => {
    const box = frame.current?.getBoundingClientRect();
    if (!box) return;
    const p = "clientX" in e ? { x: e.clientX, y: e.clientY }
      : (({ left, top, width }) => ({ x: left + width / 2, y: top }))(e.currentTarget.getBoundingClientRect());
    setTip({ x: p.x - box.left, y: p.y - box.top, body });
  };
  const node = tip && (
    <div className="tip" style={{ left: tip.x, top: tip.y }} role="tooltip">{tip.body}</div>
  );
  return { frame, show, hide: () => setTip(null), node };
}

const Key = ({ color, line }: { color: string; line?: boolean }) =>
  <i className={line ? "key line" : "key"} style={{ background: color }} aria-hidden="true" />;

export function Legend({ items }: { items: readonly { name: string; color: string }[] }) {
  return <div className="legend">{items.map((i) => <span key={i.name}><Key color={i.color} />{i.name}</span>)}</div>;
}

/** Horizontal bars, one series, with a dashed reference line (e.g. the 40% gate). */
export function GateBars({ rows, bar, onPick }: {
  rows: { id: string; label: string; value: number; n: number; c: number }[];
  bar?: { at: number; label: string }; onPick?: (id: string) => void;
}) {
  const { frame, show, hide, node } = useTip();
  const W = 860, L = 210, R = 56, H = 34, top = 22;
  const x = (v: number) => L + v * (W - L - R);
  const h = top + rows.length * H + 22;
  return (
    <div className="viz" ref={frame}>
      <svg viewBox={`0 0 ${W} ${h}`} style={{ width: W }} role="img" aria-label="Share of clean runs answered correctly, by model">
        {[0, 0.25, 0.5, 0.75, 1].map((t) => (
          <g key={t}>
            <line x1={x(t)} x2={x(t)} y1={top - 6} y2={h - 18} className="grid" />
            <text x={x(t)} y={h - 4} className="tick" textAnchor="middle">{t * 100}%</text>
          </g>
        ))}
        {rows.map((r, i) => {
          const y = top + i * H;
          const tipBody = <><b>{Math.round(r.value * 100)}%</b> <span>{r.c} of {r.n} clean runs correct</span><small>{r.label}</small></>;
          return (
            <g key={r.id} className={onPick ? "mark pick" : "mark"} tabIndex={0} role="button"
              aria-label={`${r.label}: ${r.c} of ${r.n}`}
              onPointerMove={(e) => show(e, tipBody)} onPointerLeave={hide}
              onFocus={(e) => show(e, tipBody)} onBlur={hide}
              onClick={() => onPick?.(r.id)} onKeyDown={(e) => e.key === "Enter" && onPick?.(r.id)}>
              <rect x={0} y={y} width={W} height={H} fill="transparent" />
              <text x={L - 12} y={y + H / 2 + 4} className="cat" textAnchor="end">{r.label}</text>
              <rect x={x(0)} y={y + 9} width={Math.max(x(r.value) - x(0), 3)} height={H - 18} rx={4} fill={SERIES[i % SERIES.length]} />
              <text x={x(r.value) + 8} y={y + H / 2 + 4} className="val">{r.c}/{r.n}</text>
            </g>
          );
        })}
        {bar && (
          <g className="ref">
            <line x1={x(bar.at)} x2={x(bar.at)} y1={top - 12} y2={h - 18} />
            <text x={x(bar.at) + 6} y={top - 10}>{bar.label}</text>
          </g>
        )}
      </svg>
      {node}
    </div>
  );
}

/** Per task: how each run ended, as a 100% stacked bar with a 2px surface gap between segments. */
export function OutcomeStack({ runs }: { runs: RunRow[] }) {
  const { frame, show, hide, node } = useTip();
  const [table, setTable] = useState(false);
  const tasks = [...new Set(runs.map((r) => r.task))].sort();
  const count = (t: string, k: string) => runs.filter((r) => r.task === t && r.outcome === k).length;
  const W = 1000, L = 48, R = 56, H = 30, top = 8;
  const h = top + tasks.length * H + 4;
  return (
    <div>
      <div className="viz-bar">
        <Legend items={OUTCOMES} />
        <button className="btn small" onClick={() => setTable(!table)}>{table ? "Show chart" : "Show table"}</button>
      </div>
      {table ? (
        <div className="scroll">
          <table>
            <thead><tr><th>Task</th>{OUTCOMES.map((o) => <th key={o.key} className="num">{o.name}</th>)}<th className="num">Runs</th></tr></thead>
            <tbody>{tasks.map((t) => (
              <tr key={t}><td className="mono">{t}</td>{OUTCOMES.map((o) => <td key={o.key} className="num">{count(t, o.key)}</td>)}
                <td className="num">{runs.filter((r) => r.task === t).length}</td></tr>
            ))}</tbody>
          </table>
        </div>
      ) : (
        <div className="viz" ref={frame}>
          <svg viewBox={`0 0 ${W} ${h}`} style={{ width: W }} role="img" aria-label="How runs ended, by task">
            {tasks.map((t, i) => {
              const n = runs.filter((r) => r.task === t).length || 1;
              const y = top + i * H;
              let at = L;
              const span = W - L - R;
              const correct = count(t, "correct");
              return (
                <g key={t}>
                  <text x={L - 10} y={y + H / 2 + 4} className="cat mono" textAnchor="end">{t}</text>
                  {OUTCOMES.map((o) => {
                    const c = count(t, o.key);
                    if (!c) return null;
                    const w = (c / n) * span;
                    const x0 = at;
                    at += w;
                    const body = <><b>{c} of {n}</b> <span>{o.name}</span><small>Task {t}</small></>;
                    return (
                      <rect key={o.key} className="mark seg" x={x0 + 1} y={y + 6} width={Math.max(w - 2, 1)} height={H - 12}
                        rx={3} fill={o.color} tabIndex={0} aria-label={`${t}, ${o.name}: ${c} of ${n}`}
                        onPointerMove={(e) => show(e, body)} onPointerLeave={hide} onFocus={(e) => show(e, body)} onBlur={hide} />
                    );
                  })}
                  <text x={W - R + 10} y={y + H / 2 + 4} className="val">{correct}/{n}</text>
                </g>
              );
            })}
          </svg>
          {node}
        </div>
      )}
    </div>
  );
}

/** One 100% stacked bar per experiment: how every run ended. Click a bar to open the experiment. */
export function ExperimentStack({ rows, onPick }: {
  rows: { id: string; label: string; group: string; counts: Record<string, number> }[]; onPick?: (id: string) => void;
}) {
  const { frame, show, hide, node } = useTip();
  const W = 1000, L = 230, R = 70, H = 32, top = 6;
  const h = top + rows.length * H + 4;
  return (
    <div>
      <div className="viz-bar"><Legend items={OUTCOMES} /></div>
      <div className="viz" ref={frame}>
        <svg viewBox={`0 0 ${W} ${h}`} style={{ width: W }} role="img" aria-label="How every run ended, by experiment">
          {rows.map((r, i) => {
            const n = Object.values(r.counts).reduce((a, b) => a + b, 0) || 1;
            const y = top + i * H;
            let at = L;
            return (
              <g key={r.id} className="mark pick" onClick={() => onPick?.(r.id)} role="button" tabIndex={0}
                onKeyDown={(e) => e.key === "Enter" && onPick?.(r.id)} aria-label={`${r.label}: ${r.counts.correct ?? 0} of ${n} correct`}>
                <text x={L - 12} y={y + H / 2 - 2} className="cat" textAnchor="end">{r.label}</text>
                <text x={L - 12} y={y + H / 2 + 11} className="tick" textAnchor="end">{r.group}</text>
                {OUTCOMES.map((o) => {
                  const c = r.counts[o.key] ?? 0;
                  if (!c) return null;
                  const w = (c / n) * (W - L - R);
                  const x0 = at;
                  at += w;
                  const body = <><b>{c} of {n}</b> <span>{o.name}</span><small>{r.label} · {r.group}</small></>;
                  return <rect key={o.key} x={x0 + 1} y={y + 6} width={Math.max(w - 2, 1)} height={H - 12} rx={3} fill={o.color}
                    onPointerMove={(e) => show(e, body)} onPointerLeave={hide} />;
                })}
                <text x={W - R + 10} y={y + H / 2 + 4} className="val">{Math.round(((r.counts.correct ?? 0) / n) * 100)}%</text>
              </g>
            );
          })}
        </svg>
        {node}
      </div>
    </div>
  );
}

/** Every run as a cell: rows are tasks, columns are seeds (and conditions/agents when there are several).
 *  Click a cell to open its trace. */
export function RunGrid({ runs }: { runs: RunRow[] }) {
  const { frame, show, hide, node } = useTip();
  const tasks = [...new Set(runs.map((r) => r.task))].sort();
  const cols = [...new Set(runs.map((r) => `${r.agent}|${r.condition}|${r.seed}`))].sort();
  const multi = new Set(runs.map((r) => `${r.agent}|${r.condition}`)).size > 1;
  const S = 26, L = 48, top = multi ? 8 : 22;
  const W = L + cols.length * S + 8, h = top + tasks.length * S + 6;
  const at = new Map(runs.map((r) => [`${r.task}|${r.agent}|${r.condition}|${r.seed}`, r]));
  return (
    <div className="viz" ref={frame}>
      <svg viewBox={`0 0 ${W} ${h}`} style={{ width: W }} role="img" aria-label="Every run, by task and seed">
        {!multi && cols.map((c, j) => (
          <text key={c} x={L + j * S + S / 2} y={14} className="tick" textAnchor="middle">{j + 1}</text>
        ))}
        {tasks.map((t, i) => (
          <g key={t}>
            <text x={L - 10} y={top + i * S + S / 2 + 4} className="cat mono" textAnchor="end">{t}</text>
            {cols.map((c, j) => {
              const r = at.get(`${t}|${c}`);
              if (!r) return null;
              const o = OUTCOME[r.outcome ?? ""] ?? { name: r.status, color: "#c9d1d8" };
              const body = <><b>{o.name}</b> <span>{r.task} · {r.agent} · {r.condition} · seed {r.seed}</span>
                <small>{r.steps ?? "?"} model calls · {r.tool_calls ?? "?"} tool calls · {r.tokens ?? "?"} tokens{r.trace === false ? "" : " · click for trace"}</small></>;
              const open = () => { if (r.trace !== false) location.hash = `#/run/${r.id}`; };
              return (
                <rect key={c} className="mark cell" x={L + j * S + 1} y={top + i * S + 1} width={S - 2} height={S - 2} rx={4}
                  fill={o.color} tabIndex={0} role="link" aria-label={`${r.task} seed ${r.seed}: ${o.name}`}
                  onPointerMove={(e) => show(e, body)} onPointerLeave={hide} onFocus={(e) => show(e, body)} onBlur={hide}
                  onClick={open} onKeyDown={(e) => e.key === "Enter" && open()} />
              );
            })}
          </g>
        ))}
      </svg>
      {node}
    </div>
  );
}

/** Spend per run: tokens (x) against model calls (y), one dot per run, coloured by outcome. */
export function CostScatter({ runs }: { runs: RunRow[] }) {
  const { frame, show, hide, node } = useTip();
  const pts = runs.filter((r) => r.tokens != null && r.steps != null);
  if (!pts.length) return null;
  const W = 640, H = 260, L = 44, B = 40, T = 26, R = 16;
  const maxT = Math.max(...pts.map((r) => r.tokens!)) || 1, maxS = Math.max(...pts.map((r) => r.steps!)) || 1;
  const x = (v: number) => L + (v / maxT) * (W - L - R), y = (v: number) => H - B - (v / maxS) * (H - B - T);
  const ticks = (m: number) => [0, 0.5, 1].map((f) => Math.round(f * m));
  const jitter = (id: string) => ((id.length * 7 + id.charCodeAt(id.length - 1)) % 7) - 3; // stable, keeps ties visible
  return (
    <div className="viz" ref={frame}>
      <svg viewBox={`0 0 ${W} ${H}`} style={{ width: W }} role="img" aria-label="Tokens and model calls per run">
        {ticks(maxS).map((v) => <g key={"y" + v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="grid" />
          <text x={L - 8} y={y(v) + 4} className="tick" textAnchor="end">{v}</text></g>)}
        {ticks(maxT).map((v) => <text key={"x" + v} x={x(v)} y={H - B + 16} className="tick" textAnchor="middle">{v.toLocaleString()}</text>)}
        <text x={(L + W - R) / 2} y={H - 2} className="axis" textAnchor="middle">tokens per run →</text>
        <text x={L - 8} y={12} className="axis" textAnchor="end">model calls</text>
        {pts.map((r) => {
          const o = OUTCOME[r.outcome ?? ""] ?? { name: r.status, color: "#c9d1d8" };
          const body = <><b>{r.tokens!.toLocaleString()} tokens</b> <span>{r.steps} model calls · {o.name}</span><small>{r.task} · seed {r.seed}</small></>;
          const cx = x(r.tokens!), cy = y(r.steps!) + jitter(r.id);
          return (
            <g key={r.id} className="mark dot" tabIndex={0} role="link" aria-label={`${r.task} seed ${r.seed}: ${r.tokens} tokens`}
              onPointerMove={(e) => show(e, body)} onPointerLeave={hide} onFocus={(e) => show(e, body)} onBlur={hide}
              onClick={() => { if (r.trace !== false) location.hash = `#/run/${r.id}`; }}>
              <circle cx={cx} cy={cy} r={12} fill="transparent" />
              <circle cx={cx} cy={cy} r={5} fill={o.color} />
            </g>
          );
        })}
      </svg>
      {node}
    </div>
  );
}

const KINDS = [
  { key: "model", name: "Model call", color: SERIES[0] },
  { key: "tool", name: "Tool call", color: SERIES[1] },
  { key: "answer", name: "Final answer", color: SERIES[2] },
  { key: "fault", name: "Injected fault", color: SERIES[3] },
] as const;
const kindOf = (e: Ev) => e.type === "llm_response" ? "model" : e.type === "tool_call" ? "tool"
  : e.type === "final_answer" ? "answer" : e.type === "fault_injected" || e.payload.injected === true ? "fault" : null;

/** The run as a strip of steps. Hover for detail, click to jump to that event in the trace. */
export function Timeline({ events }: { events: Ev[] }) {
  const { frame, show, hide, node } = useTip();
  const steps = events.map((e) => ({ e, k: kindOf(e) })).filter((s) => s.k);
  if (!steps.length) return null;
  const W = 1000, H = 64, gap = 2, w = Math.min(28, (W - gap * steps.length) / steps.length);
  const tokens = steps.map((s) => (s.k === "model" ? Number(s.e.payload.usage?.total_tokens ?? 0) : 0));
  const maxTok = Math.max(...tokens, 1);
  return (
    <div>
      <Legend items={KINDS} />
      <div className="viz" ref={frame}>
        <svg viewBox={`0 0 ${W} ${H}`} style={{ width: W }} role="img" aria-label="Steps of this run in order">
          <line x1={0} x2={W} y1={H - 12} y2={H - 12} className="base" />
          {steps.map(({ e, k }, i) => {
            const kind = KINDS.find((x) => x.key === k)!;
            // model calls are as tall as their token count, so long prompts stand out
            const bh = k === "model" ? 10 + (tokens[i] / maxTok) * 38 : 14;
            const p = e.payload;
            const detail = k === "model" ? `${p.usage?.total_tokens ?? "?"} tokens` : k === "tool" ? `${p.tool}(${String(p.request?.query ?? p.request?.doc_id ?? "").slice(0, 60)})`
              : k === "answer" ? String(p.answer ?? "").slice(0, 80) : String(p.type ?? p.error ?? "fault");
            const body = <><b>{kind.name}</b> <span>{detail}</span><small>event {e.seq} · click to jump</small></>;
            const jump = () => document.getElementById(`ev-${e.seq}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
            return (
              <rect key={e.seq} className="mark seg" x={i * (w + gap)} y={H - 12 - bh} width={w} height={bh} rx={3} fill={kind.color}
                tabIndex={0} role="button" aria-label={`Event ${e.seq}: ${kind.name}`}
                onPointerMove={(ev) => show(ev, body)} onPointerLeave={hide} onFocus={(ev) => show(ev, body)} onBlur={hide}
                onClick={jump} onKeyDown={(ev) => ev.key === "Enter" && jump()} />
            );
          })}
        </svg>
        {node}
      </div>
    </div>
  );
}
