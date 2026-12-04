# Open Questions & Risks

## A. Needs the maintainer

1. Which non-Claude model should the agents use through Bifrost (provider and model id)?
2. Spend cap for the first real grid (earlier assumption: $30, enforced with Bifrost virtual keys).
3. External framework adapter, when we get to it: LangGraph or OpenAI Agents SDK?

## B. Technical

1. Bifrost and Tavily paths are tested only against mocks; the live contract is documented in [integrations.md](integrations.md) from their docs.
2. The `fallbacks` request field is not yet sent: F5 recovery is a plain retry.
3. `--llm bifrost` records model id but not provider sampling settings or prompt version.
4. Counterfactual confirmation uses one control per seed; repeated controls would be stronger.
6. `forbidden_claims` is a substring match: on T06, mentioning 403 for a *different* error fails the run. Review before real-model runs.
7. F5 is not applied to bring-your-own agents (it relies on agent cooperation); a gateway-side outage proxy would fix this. Their step and token counts are self-reported.
5. The pre-registration still needs F5/F6 hypotheses before freezing.

## C. Risks

| Risk | Mitigation |
|---|---|
| Model nondeterminism | Record config; paired seeds; intervals; no overclaiming |
| Oracles reject valid phrasings from real models | Inspect traces in the pilot before the full grid |
| Closed-world corpus is tiny | State it; add tasks |
| Cost overrun | Virtual-key budgets; pilot first |
