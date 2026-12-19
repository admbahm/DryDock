# Architecture and trust boundaries

This section records the approved v0.1 direction as amended by the
[December requirements](requirements-2026-12-08.md), not implemented task execution.
DryDock owns the control plane; worker selection is only one internal responsibility.
The [post-v0.1 proposal](orchestration-proposal.md) specifies durable task graphs,
asynchronous workers, deterministic integration and aggregate regression inspection.
Its detailed graph design remains proposed. The December amendment authorizes
multi-agent product direction while prioritizing the serial CM1 lifecycle.
The current unaccepted I2 candidate adds isolated contract, controller and SQLite
storage APIs to CLI prerequisite reporting and experimental M0 tooling. The
following end-to-end flow remains the target; I2 does not dispatch a worker or
run independent checks. [HANDOFF](HANDOFF.md) identifies the review candidate.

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

Go and SQLite through database/sql are implemented in the isolated I2 candidate.
CLI-first; no TUI yet. Stable
worker boundaries should support later providers without changing authorization
or inspection. Routing, retries, live models and escalation are not implemented.
See the PRD and decisions for milestone scope. I2 remains unaccepted; broader
M1 work and all worker execution require their own authorization.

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
Execution authorization and final acceptance must be separate immutable bindings;
the final human-acceptance path is not implemented in I2.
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

## Current I2 candidate semantics

These describe inspected implementation and the prior local test record, not an
independently accepted architecture. The [remediation trace](i2-correctness-remediation.md)
maps each claim to regression assertions; DD-E09 and DD-E10 control the normative rules.

- Intents persist the task version they create and the candidate digest. Normal
  completion checks that version; late evidence does not replace newer decisions.
- Every seeded intent except read-only evidence review starts an attempt or
  continues an active one in the same writer session with matching task,
  revision, policy and attempt reservation. State alone cannot authorize work.
  Completion checks liveness and closes attempts on exit from execution.
  Recovery fences interrupted attempts. Late evidence cannot reopen them.
  Durable attempt rows determine attempt eligibility. The automatic attempt
  reservation is held until settlement/reconciliation and then charged as one,
  independent of caller-supplied zero resource cost.
- Reconciliation and late completion use the same operation/resource reservation.
  An already-settled matching amount is not charged again; a conflicting amount
  is rejected. Persisted task-wide overruns block new reservations and resume.
- The owner retains a separate inspector recorder capability. It freezes
  per-check exit codes and output digests plus scope evidence in an immutable
  event for the current inspection. Completion verifies its digest, frozen
  checks, profile and exact verified patch. Read-only review must cite the latest
  normally completed successful inspection and match its stored evidence.
- `USAGE_UNKNOWN` is distinct from an unknown inspection outcome. Unknown usage
  keeps held capacity and a non-dispatchable ambiguity gate. Bound review may
  proceed. The normal `review_evidence` intent/completion path rejects attempts,
  reservations and resource settlements; it does not run checks. Independent
  review must also assess late-result/replay paths against DD-E09. Final acceptance
  is unavailable in I2.

I2 seeds observations and trusts the recorder holder. It runs no real checks.
Before writable setup or ownership diagnostics, schema validation uses a private
copy of the main file and WAL. Rollback journals block opening. This assumes
stable local files and temporary space. It is neither a backup nor protection
against concurrent path substitution.
Schema v2 is not backward compatible with v1; see the
[compatibility decision](decisions.md#i2-schema-compatibility--current-schema-only).

## Protected ledger writes — approved target for Remediation 004

The owner selected [Alternative 3](decisions.md#i2-remediation-004) following
[Q02 schedule 1](evidence/i2-macos-q02-disposition.md). Unleased handles may
observe existing compatible ledgers only. An explicit owner must initialize
the ledger and hold authority through each protected transaction and its
resolution. Transfer must exclude stale writers. The current candidate does
not satisfy this contract. Q01 established lease identity within its tested scope.
