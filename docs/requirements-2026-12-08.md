# Commercial requirements amendment — revision 4

Baseline date: 2026-12-08. Source: the operator's “DryDock — Commercial Development
Authorization” instruction in the December 8 session, including the supplied
DD-E01–DD-E08 addendum. The separate development log was not retrieved. The
subsequent baseline closeout authorized documentation verification and one local
commit only. This document records product requirements; execution permissions
remain scoped to the operator's applicable instructions, not inferred from a
requirement or historical grant.

Revision 3 clarification (2026-12-13): the operator authorized bounded I2
correctness remediation and local verification on the existing feature branch.
No workers, campaigns, commit, push, merge or tag are authorized. Earlier
session-specific authorization statements below describe the December 8 baseline.
I2 remains unaccepted; DD-E09 remains in force.

Revision 4 (2026-12-13) records the owner's Independent Review Remediation 002
instruction. DD-E10 clarifies DD-E09 and the I2 compatibility boundary. It
grants no standing execution or integration authority.

## Authority and milestone

The requirements baseline is the unchanged [PRD](DryDock_PRD_v0.1.1.docx), SHA-256
`a80aba5eabc20f8a1f41c0b5d42cc0e62eabe95bf9989adc6d99b9c2c7c326e7`, as narrowed by
[approved decisions](decisions.md) and explicitly amended here. This amendment
controls only the deltas below; unchanged PRD safety and release gates remain.
The November [orchestration proposal](orchestration-proposal.md) is design input,
not wholesale adopted architecture. Requirements are not evidence of capability.

DryDock is the primary commercial engineering project: resource-aware,
evidence-driven orchestration for independent developers and small engineering
teams with constrained inference budgets. ClassicalRemediate remains separate
and is the first reference workload.

Commercial milestone CM1: **DryDock can accept, delegate, persist, independently
verify and present one bounded engineering task for human approval.** Prove the
serial lifecycle with a bounded fake first; qualify one live worker and demonstrate
the reference task before claiming live delegation. Include CLI digest-bound human
review before that live proof. CM1 is not commercial launch or v0.1 release proof.
No TUI is needed for CM1; PRD AC01/AC10 TUI portions and all other release gates
remain outstanding until separately demonstrated.

## Development dependency amendment — independent review remediation

Historical source: the operator's December 8 independent-review remediation
instruction. Revision 2 superseded the qualification-before-I2-development
dependency only. At that baseline M1 had not started. Isolated I2 remediation was
subsequently authorized as recorded above; current scope/status live in
[HANDOFF](HANDOFF.md). M0 remains UNQUALIFIED and I2 remains UNACCEPTED.

| Authorization boundary | Rule |
| --- | --- |
| Develop/test isolated I2 control plane | May be authorized before I1 completes: contract admission, SQLite, transactions, immutable operation records, budgets and deterministic recovery tests on disposable local state. The December 8 baseline did not grant development authorization; later bounded I2 authorization does not grant worker execution. |
| Execute engineering workers | Requires explicit task/execution authorization and a qualified exact runtime/image/profile; no worker, including the bounded fake, may run in an unqualified runtime. Trusted control-plane unit tests are not engineering workers. |
| Contact live providers | Separate adapter/data/budget authorization; no subscription implies automation access. Not part of I2 or M1. |
| Mutate production | Separate explicit effect authorization and applicable safety proof; excluded from CM1 and these packages. |

Timeout-parser is Python as in PRD §2. Its protected profile alone can establish
I4/I5 fake proof; ClassicalRemediate remains a separate target. The three original
PRD evaluation fixtures are explicitly deferred to M4, not deleted. Provider
cooldown/backoff and negative-cache implementation is deferred to I6/I7 as applicable.

## Normative requirements

### DD-E01 — Durable execution ledger and evidence capsules

Persist frozen task contracts, input/artifact hashes, worker and attempt lineage,
tool/policy versions, completed decisions, unresolved findings, budgets and
checkpoints. Commit operation intent before dispatch and completion durably after
observation, using stable operation IDs. Resume must not replay committed
operations. Unknown outcomes require reconciliation, not an exactly-once claim
or automatic redispatch. Restarted execution/inspection is inconclusive; reap
identified jobs, block, then require explicit resume under the original scope.

An evidence capsule is a bounded, controller-owned view over the full evidence
bundle: contract/input/candidate/profile/manifest references, applicable scope,
lineage, decisions, unresolved gates, checkpoint, remaining budgets and next
permitted action. Supply the smallest sufficient context for the next worker or
verifier, with retrievable hashed evidence references. Summarization must not drop
unresolved findings or authorization limits. Missing or truncated required context
blocks handoff; a capsule cannot replace protected verification or grant authority.

### DD-E02 — Resource-aware routing

Use deterministic scripts for deterministic work; eligible local models for
suitable bounded work; authorized frontier models for difficult reasoning or
independent review. Suitability must be supported by task-specific evidence.
Model review remains advisory to required independent checks and human acceptance.
Initially use one configured worker; defer selection machinery until alternatives
exist. Workers receive the same frozen contract and verification requirements.

Track reported actual and estimated tokens separately, monetary cost where
available, wall time, request counts and quota availability with source/timestamp.
Unknown values remain unknown, never zero. Reserve verification capacity within
hard task budgets before worker dispatch; workers cannot spend that reserve.
The admission policy must bound each applicable resource and charge, including
retries and inspection; inability to enforce a required bound denies dispatch.
Do not evade provider limits or infer a supported automation API from a subscription.

### DD-E03 — Evidence reuse and invalidation

Reuse evidence only when artifact/input digests, verification scope, invariants,
policy, tools, environment/profile and relevant assumptions still match. Persist
dependencies and the reuse decision. Changed inputs or invariants invalidate the
affected evidence and dependent review/approval; preserve prior records as history.
Unknown validity requires reinspection. Reuse does not authorize skipping the
PRD's fresh candidate inspection: initially reuse only still-valid completed
records/context; skipping a required check requires separately reviewed policy.

### DD-E04 — Scoped authorization

Distinguish discovery, dry run, approval, execution and acceptance. Discovery and
dry run do not authorize effects. Freeze approval manifests binding actor, contract
revision, candidate identity, allowed effects, preconditions and relevant input,
protected-state and artifact hashes. Check validity immediately before effects.
Reject stale approvals, scope expansion and retries outside explicitly authorized
attempt/budget limits. Permission changes require a new revision and invalidate
prior approval. Privileged actions remain explicit operator handoffs.
Task execution authorization and final human acceptance are separate records.

### DD-E05 — Transaction safety

Require backups where applicable, staged writes, protected-state checks, durable
journals, atomic local commits where supported, and independently verified rollback.
Bound batches and fail closed. Record unsupported atomicity and block if required;
never describe cross-system operations as inherently atomic. For CM1, exercise
these rules only on ledger/artifact storage and disposable scratch state: preserve
the prior valid state under faults and retain diagnostic evidence. Production
access/mutation remains excluded; this requirement grants no production permission.
An inapplicable backup/rollback step needs an explicit reason, not silent omission.

### DD-E06 — Provider-aware scheduling

Persist cooldowns, bounded retries/backoff, request budgets and candidate outcomes
across attempts and worker changes. Distinguish transient failure, permanent miss,
invalid evidence, ambiguity and budget exhaustion. Provider transport retries
require an authorized transient classification and remaining limits. Separately authorized repair attempts after failed checks retain
the PRD attempt limits and unchanged scope; ambiguity blocks for review,
invalid evidence cannot pass, and exhausted budgets end work without escalation.
Negative cache entries bind input/provider/tool/policy context and carry an expiry
or explicit invalidation rule. Restart or changing workers cannot reset budgets,
cooldowns or negative outcomes. Provider-specific behavior waits for a supported,
qualified adapter in I6/I7 as applicable. I2 covers generic immutable outcomes and
request/attempt budgets only; no provider cooldown/backoff or negative-cache schema
or implementation is required there.

### DD-E07 — Human review and downstream acceptance

Consolidate ambiguous decisions into review packets with provenance, explicit
inclusion/exclusion, unresolved findings and required actions. Passing inspection
means AWAITING_REVIEW only. Human acceptance binds the unchanged contract revision,
candidate and evidence manifest; it authorizes no publication or deployment.
Verify downstream state independently of execution claims. For timeout-parser fake
proof this means independently checking candidate behavior; for the separate reference
task it means inspecting the scratch catalog from a fresh candidate. Production
downstream acceptance remains an unresolved, out-of-scope gate. Never hide unresolved gates
by describing task acceptance as acceptance of the whole reference project.

### DD-E08 — Domain-specific policy adapters

Keep orchestration contracts generic; version and pin domain-owned identity,
validation and acceptance rules in the separate workload/verification profile.
ClassicalRemediate must distinguish composer, work, movement, performer, ensemble,
conductor, recording and release identities. Missing identities are not inferred;
recordings are not automatically split. DryDock contains no classical-music
business logic. Start with protected external checks, not a plugin framework.

### DD-E09 — I2 correctness and unknown resource settlements

Source: the operator's “I2 — Bounded Correctness Remediation” instruction,
2026-12-13. This clarification resolves the independent review's settlement
readiness ambiguity without changing the original PRD bytes.

- A completion is bound to its intent's authoritative task version. An older
  intent cannot overwrite newer task state or checkpoints, even when its caller
  supplies the current version. Late evidence may be recorded without advancing
  or replacing newer decisions.
- Attempt consumption and eligibility are independent of caller-supplied resource
  settlement amounts. A started attempt counts against the authorized attempt
  limit, including zero-cost, interrupted and failed attempts; changing worker,
  revision or reopening storage cannot reset the count.
- A confirmed budget overrun prevents subsequent resource reservations and
  resource-consuming execution across the whole task, including other resources.
  Cleanup, reconciliation, late completion and explicit resume cannot erase it.
- Reconciliation and completion refer to the same operation/resource consumption.
  Record that consumption once; conflicting amounts must fail closed rather than
  silently add another charge or overwrite the established observation.
- Review readiness requires successful inspection evidence bound to the correct
  operation, candidate, task and revision, with the frozen verification profile
  and passing required checks plus scope/policy result. An unrelated completion
  or verified artifact cannot stand in for this evidence.
- Unknown resource settlements may permit read-only inspection of recorded
  evidence and human review. They must prevent additional resource reservations,
  resumption of resource-consuming execution, and final candidate acceptance.
  Keep unknown amounts, held capacity, provenance and unresolved findings visible;
  never reinterpret unknown as zero. Read-only review does not authorize running
  new checks, workers or tools. Unknown inspection outcomes remain inconclusive
  and cannot satisfy passing-check requirements.

I2 has no final acceptance transition or worker dispatch path. Its trusted
synthetic inspection records exercise binding and storage only. Independent
candidate materialization and check execution remain later inspector work.

### DD-E10 — I2 attempt lifecycle, inspection and schema compatibility

- Every resource-consuming operation, including verification and reservations,
  requires an authorized active attempt for the same task and frozen revision.
  Task state alone conveys no authority. Start within the durable attempt limit
  or continue the valid active attempt. Reject missing, invalid, exhausted,
  terminal, stale or mismatched authority at intent and execution boundaries.
  Completion and restart must never renew it. Preserve accounting for previously
  authorized work, including reconciliation and late usage under DD-E09.
- Mandatory inspection requires an independent record of the actual required
  checks and scope results bound to the inspection operation, exact candidate,
  task, revision and frozen profile. A completion's assertion cannot establish
  these facts. Read-only `review_evidence` may reference existing successful
  inspection evidence but cannot supply its own inspection. Missing evidence
  blocks readiness. DD-E09's unknown-usage restrictions still apply.
- I2 supports initialization and reopening of current-schema databases only.
  Reject unsupported schemas without changing database contents or associated
  persistent evidence. Backward migration and export tooling are deferred.
  Preserve original ledgers. No reset or retrospective reconstruction is authorized.

## Explicit reconciliation

| Existing requirement/decision | December resolution |
| --- | --- |
| PRD non-goals exclude multi-agent collaboration | Multi-agent orchestration is authorized product direction; current delivery remains serial, one active task. No concurrency, distributed scheduling or autonomous planner is authorized now. November graph/schema choices remain proposed. |
| M4 contains acceptance recording | Bring minimal CLI digest-bound review forward into CM1 after independent inspection. M4 retains TUI/parity and complete release proof. No M1 live-provider or TUI exception. |
| Roadmap requires full M0–M4 before new work | Define the reference acceptance target now and prioritize the serial CM1 increments. Allow isolated I2 development before I1 on explicit authorization; preserve M0 qualification before worker dispatch and explicit M1 authorization; full v0.1 gates are not waived. |
| PRD local-first routing | Deterministic work may use scripts; eligibility, budgets and authorization govern model choice. A script worker has no extra authority. Ollama remains the planned first live worker unless the owner revises that decision. |
| Recovery blocks after interruption | Preserve that rule. Reuse committed facts without replay; unknown effects require reconciliation and explicit resume, not automatic retry. |
| PRD fresh candidate inspection | Retain it; evidence validity is explicit and prior evidence remains historical when invalidated. |
| Patch/summary deliverables, no production access | Reference task delivers an engineering patch/summary; scratch catalog is an inspection artifact. Production mutation and broader deliverable schemas require separate approval. |
| Timeout-parser fixture first | Standardize on Python per PRD §2, superseding the earlier Go-fixture decision. Timeout-parser alone satisfies I4/I5 fake proof; ClassicalRemediate remains separate. Neither executable fixture was found in this baseline. |

## Commercial measurement

Record per-run raw samples and provenance: inference cost, frontier input/output
tokens, elapsed wall time, human interventions (count/type and duration where
measured), replayed operations/work, verification failures and recovery outcomes.
Cost per accepted change is total attributable inference cost of the cohort,
including unsuccessful attempts, divided by digest-bound accepted changes; zero
acceptances makes it undefined. Report unknown cost coverage and estimates
separately, and local resource use separately from monetary provider cost.

Compare against a manually orchestrated run of the same frozen task/input/base,
checks, worker/model versions and budget envelope. Record operator effort,
environment differences, cache/warm-up conditions and all failed attempts; do not
compare a fake-worker demonstration with live manual engineering. Define the
comparison protocol before collecting results. No cost-saving or general model
capability claim is supported yet.

See [traceability](requirement-traceability.md), the [reference contract](reference-workload.md)
and [increments](roadmap.md). Broad plugin ecosystems, marketplaces, elaborate UI
and distributed scheduling remain deferred pending demonstrated demand and approval.
