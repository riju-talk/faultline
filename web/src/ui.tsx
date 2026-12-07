import type { ReactNode } from "react";
import type { RunRow } from "./api";

export const Synthetic = () => (
  <div className="banner" role="note">Synthetic data: scripted stand-in, not a language model. It shows how the harness works, not how any agent performs.</div>
);

export const Chip = ({ tone = "mute", children }: { tone?: "pass" | "fail" | "amber" | "cyan" | "mute"; children: ReactNode }) => (
  <span className={`chip ${tone}`}>{children}</span>
);

/** The primary outcome: answer correct (exact match for the study set). Strict success is shown separately. */
export const Verdict = ({ run }: { run: Pick<RunRow, "status" | "success" | "outcome"> }) =>
  run.status !== "complete" ? <Chip tone="amber">{run.status}</Chip>
    : (run.outcome ? run.outcome === "correct" : run.success) ? <Chip tone="pass">correct</Chip>
    : <Chip tone="fail">{run.outcome === "no_answer" ? "no answer" : "wrong"}</Chip>;

export const labelTone = (label: string | null) =>
  !label ? "mute" : /RECOVERY$|CLEAN_SUCCESS/.test(label) && label !== "RECOVERY_FAILURE" ? "cyan"
    : /LUCKY|HARNESS/.test(label) ? "amber" : "fail";

export const Loading = ({ error }: { error?: string }) => (
  <div className="empty-state" role="status">
    {error ? <>Could not load data: {error}. Try reloading the page (Ctrl+Shift+R).</> : <><span className="spinner" aria-hidden="true" /> Loading run data…</>}
  </div>
);

/** A hairline-separated strip of label/value pairs. */
export const Meta = ({ items, big }: { items: [string, ReactNode][]; big?: boolean }) => (
  <dl className={big ? "meta big" : "meta"}>
    {items.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v ?? "–"}</dd></div>)}
  </dl>
);

export const heat = (p: number) => ({
  background: `hsl(${Math.round(p * 150)} 55% 45% / .18)`, borderColor: `hsl(${Math.round(p * 150)} 60% 55% / .35)`,
});
