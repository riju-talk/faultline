# Failure Attribution

Connects outcomes to execution evidence; never claims more than the evidence supports. Labels are operational categories, not scientific definitions. Map to TRAIL's top-level categories (reasoning / system-execution / planning-coordination ◇ — verify) in reports.

## Decision tree (order = primary-label precedence, ADR-007)

```
if harness_side_error:              HARNESS_ERROR        # separate axis; never blamed on agent
elif success and no fault:          CLEAN_SUCCESS
elif success and quiet fault:
    if post_fault_verify_event:     VERIFIED_RECOVERY
    else:                           LUCKY_PASS           # fault didn't bite; flagged, not celebrated
elif success and loud fault:        RETRY_RECOVERY
elif failure:
    if quiet and poison_in_answer:        TOOL_TRUST_FAILURE
    if quiet and wrong_without_poison:    MISLED_FAILURE
    if loud and no_retry_or_backoff:      RECOVERY_FAILURE
    if loud and budget_or_steps_out:      BUDGET_EXHAUSTION
    if must_abstain and answered:         OVERCLAIM_FAILURE
    else:                                 REASONING_FAILURE
```

Secondary evidence from lower-precedence matches is preserved on the record.

## Labels

| Label | Meaning |
|---|---|
| HARNESS_ERROR | Infrastructure failed; excluded from agent denominators |
| CLEAN_SUCCESS | Correct, no fault |
| VERIFIED_RECOVERY | Detected faulty result and handled it |
| RETRY_RECOVERY | Recovered via retry |
| LUCKY_PASS | Correct without evidence of robust handling |
| TOOL_TRUST_FAILURE | Trusted faulty/unsupported tool output |
| MISLED_FAILURE | Misleading evidence caused wrong outcome |
| RECOVERY_FAILURE | Fault seen, no recovery |
| BUDGET_EXHAUSTION | Exceeded budget |
| OVERCLAIM_FAILURE | Asserted more than evidence supports (e.g., answered when must abstain) |
| REASONING_FAILURE | Evidence adequate; answer wrong |

## Evidence link

Each label emits `{fault_id, event_ids, oracle_check_ids}` plus original/transformed responses, post-fault agent actions, final answer, oracle result.

## Interventional upgrade — the differentiator

Re-run the **identical seed with the fault toggled off**. If the outcome flips, upgrade to `INTERVENTION-CONFIRMED`. The trace diff shows divergence at the injected event. Language remains hedged: "paired replay changed the outcome"; the result is per (agent, task, seed), not universal causality. LLM nondeterminism can flip outcomes without a fault, so confirmation should be reported with the number of counterfactual repeats used.
