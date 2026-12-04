# Open Questions & Risks

## A. Needs the maintainer

Current decisions D1 to D5 are in [prd.md](prd.md) section 9. Older items:

1. ~~Which non-Claude model through Bifrost?~~ Overtaken by local open models (ADR-025).
2. ~~Spend cap for the first real grid.~~ No paid API is used in the current plan.
3. External framework adapter, when we get to it: LangGraph or OpenAI Agents SDK?

## B. Technical

1. Bifrost and Tavily paths are tested only against mocks; the live contract is documented in [integrations.md](integrations.md) from their docs.
2. The `fallbacks` request field is not yet sent: F5 recovery is a plain retry.
3. `--llm bifrost` records model id but not provider sampling settings or prompt version.
4. Counterfactual confirmation uses one control per seed; repeated controls would be stronger.
5. ~~The pre-registration still needs F5/F6 hypotheses.~~ F5 is dropped from the next study; F6 is under H1.
6. `forbidden_claims` now matches whole tokens, but still fails a run that mentions a forbidden value to reject it
   (for example "not 403"). Decide before phase B.
7. F5 is not applied to bring-your-own agents (it relies on agent cooperation); a gateway-side outage proxy would fix this. Their step and token counts are self-reported.

## C. Risks

| Risk | Mitigation |
|---|---|
| Model nondeterminism | Record config; paired seeds; intervals; no overclaiming |
| Oracles reject valid phrasings from real models | Inspect traces in the pilot before the full grid |
| Closed-world corpus is tiny | State it; add tasks |
| Cost overrun | Virtual-key budgets; pilot first |
