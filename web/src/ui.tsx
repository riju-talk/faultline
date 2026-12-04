import type { ReactNode } from "react";
import type { RunRow } from "./api";

export const Synthetic = () => (
  <div className="synthetic" role="note">
    <span className="dot" /> <b>Synthetic data.</b> A scripted stand-in drove these runs, not a language model.
    They show how the harness works, not how any real agent performs.
  </div>
);

export const Chip = ({ tone = "mute", children }: { tone?: "pass" | "fail" | "amber" | "cyan" | "mute"; children: ReactNode }) => (
  <span className={`chip ${tone}`}>{children}</span>
);

export const Verdict = ({ run }: { run: Pick<RunRow, "status" | "success"> }) =>
  run.status !== "complete" ? <Chip tone="amber">{run.status}</Chip>
    : run.success ? <Chip tone="pass">pass</Chip> : <Chip tone="fail">fail</Chip>;

export const labelTone = (label: string | null) =>
  !label ? "mute" : /RECOVERY$|CLEAN_SUCCESS/.test(label) && label !== "RECOVERY_FAILURE" ? "cyan"
    : /LUCKY|HARNESS/.test(label) ? "amber" : "fail";

export const Loading = ({ error }: { error?: string }) => (
  <div className="panel center" role="status">
    {error ? <>Could not load data: {error}. Locally, run <code>uv run faultline serve</code>.</> : "Loading…"}
  </div>
);

export const Stat = ({ value, label, tone }: { value: ReactNode; label: string; tone?: string }) => (
  <div className={`stat ${tone ?? ""}`}><b>{value}</b><span>{label}</span></div>
);
