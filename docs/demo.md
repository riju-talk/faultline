# Demo walkthrough

**Live:** https://faultline-demo-beta.vercel.app

Everything below comes from a **scripted stand-in, not a language model**. It shows that the harness works, not how real agents perform. The stand-in fails 2 of the 5 tasks even with no fault, which is why the clean column reads 60%.

The hosted demo is a static, read-only export of the dashboard. Running experiments happens on your machine.

## 1. Start page
![Start page](screenshots/01-home.png)

## 2. Agent × fault comparison
![Comparison heatmap](screenshots/02-comparison.png)

## 3. A silently corrupted value fools the baseline
The search result says 403 instead of 402. The right-hand trace marks where it diverges from the fault-off run.
![Baseline trusts corrupted output](screenshots/03-trace-baseline-fooled.png)

## 4. The verifying agent recovers
![Verify agent recovers](screenshots/04-trace-verify-recovers.png)

## 5. Run it yourself
Real output from the commands, captured when this page was generated.

```console
$ uv run faultline corpus verify
corpus OK
```

```console
$ uv run faultline tasks validate
OK    T01  Multi-hop numeric synthesis
OK    T02  Contradiction resolution across dated documents
OK    T04  Evidence absence and abstention
OK    T06  Bifrost documentation: budget exhaustion
OK    T08  Structured entity comparison
5 valid, 0 invalid
```

```console
$ uv run pytest -q -p no:warnings
.............................................................            [100%]
61 passed in 8.23s
```

```console
$ uv run faultline run --suite pilot --llm simulated
NOTE: simulated model => results are SYNTHETIC (harness validation only).
experiment exp-20261204-113826 finished. `faultline report exp-20261204-113826` or `faultline serve`.
```

```console
$ uv run faultline run --suite pilot --llm simulated --agent-cmd "python examples/byo_agent.py"
NOTE: simulated model => results are SYNTHETIC (harness validation only).
experiment exp-20261204-113835 finished. `faultline report exp-20261204-113835` or `faultline serve`.
```
