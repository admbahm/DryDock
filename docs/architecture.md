# Architecture and trust boundaries

This section records the approved v0.1 direction as amended by the
[December requirements](requirements-2026-12-08.md), not implemented task execution.
DryDock owns the control plane; worker selection is only one internal responsibility.
The [post-v0.1 proposal](orchestration-proposal.md) specifies durable task graphs,
asynchronous workers, deterministic integration and aggregate regression inspection.
Its detailed graph design remains proposed. The December amendment authorizes
multi-agent product direction while prioritizing the serial CM1 lifecycle.
Implemented today: CLI prerequisite reporting and experimental M0 probe tooling.

```text
CLI (later TUI)
    -> versioned owner-restricted local API
    -> controller + durable SQLite queue/state
    -> leased, bounded worker helper process
    -> frozen candidate patch
    -> independent inspector in fresh isolated execution
    -> controller-owned evidence bundle
    -> AWAITING_REVIEW
    -> explicit human decision on the unchanged bundle
```

One deployable headless service owns contracts, state transitions, leases,
authorization and events. One active task initially. Clients do not own execution
lifetime. Worker messages and repository instructions cannot alter authority.

The execution broker enforces tool/path/network/resource policy. A worktree alone
is not isolation. Workers and checks receive no host credentials, controller
storage, arbitrary mounts or runtime socket. The broker, not the worker, operates
the runtime. Required budgets must be enforceable before dispatch.

The inspector uses pinned checks and protected assets against a fresh candidate
materialized from the pinned base. Worker-authored checks only supplement required
checks. Missing, timed-out or interrupted evidence cannot pass. Evidence artifacts
are independently collected, attributable and bound to contract, base, candidate,
profile and manifest digests. Human acceptance cannot be inferred from test exit
codes and never pushes or merges code.

The future controller adapter may contact an authorized inference endpoint.
Reactor is the future Ollama endpoint, not the assumed controller or execution
host. `drydock-exec` is the current Linux qualification host only. Runtime support
must be qualified independently for the actual image/profile/configuration.

Go and SQLite through database/sql are approved. CLI-first; no TUI yet. Stable
worker boundaries should support later providers without changing authorization
or inspection. Routing, retries, live models and escalation are not implemented.
See the PRD and decisions for milestone scope. M1 needs explicit authorization.

## Evolution without premature implementation

Keep the current single-task loop and qualification gates intact. The future
proposal extends controller state and artifact lineage before adding concurrency;
provider-neutral interfaces do not imply runtime plugins or distributed scheduling.
See the [roadmap](roadmap.md) for dependency-ordered, independently verifiable
increments and the proposal’s explicit conflicts with the authoritative PRD.

## December requirement boundaries

The ledger and controller-owned evidence capsules preserve committed operations,
remaining budgets and unresolved gates across handoffs. Unknown outcomes require
reconciliation; recovery never silently replays effects. Evidence reuse requires
valid digests, scope and assumptions, and does not bypass fresh inspection.
Execution authorization and final acceptance are separate immutable bindings.
Reserve verification capacity before worker dispatch and retain usage provenance.

Domain-specific validation belongs to pinned external workload profiles; DryDock
stores generic contracts, artifacts, policy references and verdicts. The initial
ClassicalRemediate target delivers patch/summary and inspects only a scratch
catalog. It introduces no production mutation authority or plugin framework.
See [traceability](requirement-traceability.md) for planned proof and missing evidence.

Isolated control-plane development/testing may precede runtime qualification under
separate I2/M1 authorization. This permits no engineering worker execution, live
provider contact or production effects. I3 joins qualified I1 execution with I2
ledger proof; I4/I5 can use the Python timeout-parser profile alone. Domain checks
remain external. See the [I1](work-package-i1.md) and [I2](work-package-i2.md) proposals.
