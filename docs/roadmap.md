# Roadmap

> **Superseded 2026-12-04** by [prd.md](prd.md) section 6.

One step at a time; each ends with tests and a short report. Requirements: [prd.md](prd.md).

## Done
Foundation, replay tool server, seven fault conditions, subprocess agents (ReAct / retry / verify), resumable runner, oracles, metrics, attribution, dashboard, CLI. Exercised with the simulated test double and mocked gateways only.

## Next
1. Live Bifrost smoke and pilot with a real non-Claude model; fix what breaks.
2. A gateway-side outage proxy so F5 also applies to bring-your-own agents (basic BYO support is done).
3. Claude judge for groundedness, with a human audit.
4. More tasks (T03, T05, T07).
5. Freeze [pre-registration.md](pre-registration.md), run the full grid, publish results.
