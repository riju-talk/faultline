## Implementation (ADR-023)

React app in `web/`: Overview, Experiment comparison (heatmap, metrics, run filter, report download) and Trace (counterfactual diff). Data comes from `/data/*.json`.

# Dashboard & CLI

## Dashboard (clarity, traceability, comparison — not a generic admin panel)

1. **Experiment Overview** — total experiments/runs, valid completed runs, overall pass rate, runs by status, recent experiments, available suites.
2. **Experiment Comparison** — agents × conditions: clean vs faulted success, degradation, recovery rate, silent failure rate, tool calls, latency, cost (if available). Grouped charts + tables.
3. **Trace Explorer (hero feature)** — chronological timeline of a run, e.g.:
   ```text
   10:00:04  Tool request
   10:00:04  Fault injected: HTTP 429
   10:00:05  Agent received rate-limit error
   10:00:07  Retry initiated
   10:00:09  Tool returned successful response
   10:00:12  Agent verified evidence
   10:00:15  Final answer generated
   ```
   Inspect tool requests/responses, **original vs transformed** results, fault metadata, agent messages, verification actions, final answer, evaluation, attribution explanation.
4. **Benchmark Report** — config, tasks, agent versions, model config, fault conditions, sample sizes, methodology, metrics, failure distributions, important traces, limitations, reproduction instructions. **Real stored data only.**

Design: restrained technical look; dark/neutral; clear typography; high-contrast event labels; consistent fault indicators; minimal animation; readable tables; responsive. Sanitize rendered content (tool responses are untrusted).

## CLI (Typer)

```bash
faultline doctor                                   # env + integration readiness
faultline tasks validate
faultline cassettes verify                         # integrity + checksums
faultline run --suite smoke --replay --seed 42
faultline run --suite full  --replay --seed 42
faultline report <experiment_id>
faultline serve
```
