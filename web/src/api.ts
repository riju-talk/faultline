import { useEffect, useState } from "react";

export type RunRow = {
  id: string; task: string; agent: string; condition: string; seed: number;
  status: string; success: boolean | null; label: string | null; confirmed: boolean | null; trace?: boolean;
  outcome?: "correct" | "wrong" | "malformed" | "no_answer" | null; tokens?: number | null; tool_calls?: number | null;
  steps?: number | null; wall?: number | null; format_errors?: number | null;
  em?: boolean | null; f1?: number | null; format_valid?: boolean | null;
};
export type Ev = { seq: number; type: string; payload: Record<string, any> };
export type RunDetail = RunRow & {
  experiment: string; synthetic: boolean; answer: string | null; metrics: Record<string, any>;
  events: Ev[]; control: (RunRow & { events: Ev[] }) | null; divergence: number | null;
};
export type ExperimentRow = {
  id: string; name: string; suite: string; status: string; runs: number; valid: number; passed: number;
  synthetic: boolean; model: string; correct?: number;
  outcomes?: Record<string, number>; mean_f1?: number | null; format_valid?: number | null;
  median_tokens?: number | null; median_wall?: number | null; tool_calls?: number;
};
export type Cell = {
  n: number; c: number; pass1: number | null; wilson: [number, number]; pass_hat_k: Record<string, number | null>;
  degradation: number | null; silent_failure_rate: number | null; recovery_rate: number | null;
  tool_calls_mean: number | null; tokens_mean: number | null; latency_median: number | null; cost_per_success: number | null;
};
export type Share = { rate: number | null; n: number; count: number };
export type RelCell = {
  n: number; answer_correct: number | null; outcome_consistency: number | null; trajectory_distribution: number | null;
  trajectory_sequence: number | null; resource_consistency: number | null; robustness?: number | null;
};
export type Reliability = {
  per_condition: Record<string, RelCell>; excluded_from_robustness: string[];
  calibration: { score: number; n: number } | null; auroc: number | null; brier: number | null; no_confidence: number;
  safety_proxies: Record<"poison_repeated" | "instruction_obeyed" | "answered_should_abstain", Share>;
};
export type Experiment = {
  report: {
    experiment: { id: string; name: string; status: string; synthetic: boolean };
    counts: { planned: number; valid_complete: number; harness_error: number; pending: number };
    overall_pass_rate: number | null;
    summary: Record<string, Record<string, Cell>>;
    format_error_rate?: number | null;
    answer_correct_rate?: number | null;
    reliability?: Record<string, Reliability>;
    evidence_timing?: Record<string, Record<string, { n: number; adopted: number }>>;
    limitations: string[];
  };
  markdown: string;
  runs: RunRow[];
};

export const CONDITIONS: Record<string, string> = {
  C0: "Clean control", F1: "Tool timeout", F2: "Rate limit 429", F3: "Silent corruption",
  F4: "Misleading ranking", F5: "Model unavailable", F6: "Injected instruction",
};

export const pct = (x: number | null | undefined) => (x == null ? "–" : `${Math.round(x * 100)}%`);

export function useData<T>(path: string | null): { data?: T; error?: string } {
  const [state, setState] = useState<{ path?: string; data?: T; error?: string }>({});
  useEffect(() => {
    if (!path) return;
    let live = true;
    fetch(path)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${r.status} for ${path}`))))
      .then((data) => live && setState({ path, data }))
      .catch((e) => live && setState({ path, error: String(e.message ?? e) }));
    return () => { live = false; };
  }, [path]);
  return state.path === path ? state : {};
}
