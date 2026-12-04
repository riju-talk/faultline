# Testing Strategy

> **Superseded 2026-12-04** by [experiments.md](experiments.md) section 12.

An evaluation platform must itself be trustworthy.

## Unit

Task parsing/validation · agent I/O validation · fault transformations · cassette matching & checksums · metric calculations (match hand-calculated cases) · failure-label rules · event ordering · oracle scoring.

## Integration (mock external services in ordinary CI)

Bifrost client · Tavily adapter · live recording · replay execution · fault injection via tool gateway · DB persistence · API endpoints · dashboard rendering.

## End-to-end

Create experiment → load task → load cassette → run agent → inject fault → record events → final answer → evaluate → assign label → persist → show in dashboard.

## Invariants (each should have a test)

- Clean control never receives a fault.
- Injected faults are always recorded.
- Original cassettes unchanged.
- Every completed run has a final status.
- Harness failures are not counted as agent failures.
- Missing evidence is never scored as a successful citation.
- Incomplete experiments never appear complete.
- Metrics use the correct denominator.
- Repeated executions preserve configuration metadata.
