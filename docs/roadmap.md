# Commercial milestone and implementation increments

Requirements sequence: 2026-12-08; status reconciled 2026-12-13. Authority: [December amendment](requirements-2026-12-08.md),
[PRD](DryDock_PRD_v0.1.1.docx) and [decisions](decisions.md).
This replaces November's sequencing recommendation, not its historical evidence.
GitHub Issues remain the actionable backlog; no issues or remote states were
changed or freshly verified. The previous review recorded #1/#2 closed and
#3/#4/#5 open. Those observations are historical, not current API results.

## Current boundary

M0 runtime UNQUALIFIED; the isolated I2 remediation candidate is implemented but
UNACCEPTED, awaiting independent verification. Contract/controller/SQLite APIs and
synthetic tests exist; the CLI still reports prerequisites and no task dispatch
or independent check executor exists. [HANDOFF](HANDOFF.md) identifies the exact
uncommitted candidate and current scope.
CM1 means one bounded serial task accepted, delegated, persisted, independently
verified and presented for human approval. Fake-worker proof precedes one qualified
live-worker reference demonstration. Neither is full v0.1 release proof.

The current phase is documentation reconciliation and independent review
preparation only. The earlier local-commit grant was session-specific; no current
commit/push/merge/tag is authorized. Each implementation, qualification campaign
and live integration requires its own scoped authorization.
No automatic transition between increments grants execution or publication rights.

## Narrow increments and acceptance

| ID | Scope and dependencies | Observable acceptance criteria | Relative complexity |
| --- | --- | --- | --- |
| I0 requirements and fixture contract | Current documentation; preserve timeout-parser target and add reference target now | DD-E01–09 traced; conflicts explicit; CR-A01–08 and missing admission fields documented; owner reviews concrete fixture/schema choices | Small documentation task; executable fixture still missing |
| I1 runtime qualification | Next executable work is a separately authorized new M0 campaign; first select exact Linux host/image/profile and finite limits | All required boundaries in runtime-qualification pass for the identified configuration; stop on FAIL/INCONCLUSIVE, collect cleanup and manifest; no task dispatch on incomplete proof | Medium–high environmental uncertainty |
| I2 persistent contract/ledger | Candidate and bounded remediation exist, unaccepted; independent review pending. Isolated development may precede I1 under scoped authorization; no workers/providers | Reject invalid contracts; freeze hashes; atomically persist state, intent, completion, budgets and verification reserve; fault injection proves committed IDs never replay, unknown outcomes block, restart preserves completed decisions and unresolved findings | Medium–high |
| I3 bounded fake-worker execution | I1 qualification + I2; one active task, protected baseline and qualified sandbox, argv broker | Protocol/lease validation; authorized tool/path/network limits; deterministic known candidates; client disconnect survives; cancellation barrier and entire tree stop within ten seconds; late events ignored; cleanup precedes explicit resume | High |
| I4 independent verification/capsules | I3; protected external Python timeout-parser profile is sufficient; reference profile separate | Fresh exact-candidate timeout-parser inspection; bad/scope-changing candidates denied; timeout/missing evidence inconclusive; change each validity input to invalidate dependent evidence; capsules retain unresolved gates; reference CR-A01–08/scratch rollback apply when the separate reference target runs | High |
| I5 CLI human review | I4 timeout-parser fake proof is sufficient; bring minimal acceptance recording forward from M4 | Packet shows provenance, inclusion/exclusion and ambiguity; explicit actor-bound decision references contract/candidate/manifest; stale or duplicate acceptance rejected; acceptance performs no external effects | Medium |
| I6 one live worker/reference proof | I5 plus explicit live integration authorization; resolve deferred M0 provider prerequisites; Ollama on Reactor remains first choice | Same frozen contract and protected tests pass with real delegated work; record failures and usage provenance; bounded unavailable/malformed/cancel cases; applicable provider cooldown/backoff and negative-cache behavior; raw commercial metrics plus equivalent manual-baseline protocol | Medium–high, adapter suitability unknown |
| I7 resource-aware selection/additional adapters | Proven need for another worker, explicit provider/data/spend authorization | Deterministic scripts/local/frontier eligibility; durable cooldown/backoff, request and spend reservations, typed outcomes, negative-cache expiry/invalidation; worker changes cannot reset limits or weaken checks | Scope depends on observed need |

I1 and I2 are independently authorizable work packages.
[I1](work-package-i1.md) remains a proposed, separately authorized qualification
campaign. [I2](work-package-i2.md) has an unaccepted implementation/remediation
candidate with local test observations. The current phase prepares independent
review, not more implementation. Isolated I2 tests do not qualify a runtime or
launch engineering workers. I3 requires both qualified I1 execution and accepted
I2 control-plane proof, plus its own scoped execution authorization.
Prepare protected fixtures during separately authorized development. Python
timeout-parser alone is sufficient for I4/I5 fake proof; ClassicalRemediate's
schema/bytes/checks remain separately reviewed reference work.

## Runtime qualification still required

Use [runtime-qualification](runtime-qualification.md) as the complete checklist.
Minimum remaining proof is an attributable complete result for one selected
configuration: host/controller/credential/device/socket denial, IPv4/IPv6 and
host-service denial, filesystem/path/symlink isolation, CPU/memory/disk/PID limits,
bounded output/deadlines, ten-second tree cancellation and orphan reconciliation.

The bounded Issue #2 result e8a097595a56 demonstrates output cancellation and
scoped cleanup only. It cannot be combined casually with old partial probes to
claim qualification of a current configuration. Historical m0-001–004 remain
INCONCLUSIVE. Reuse any observation only with explicit unchanged-configuration
and scope justification; every required boundary still needs valid evidence.
No historical script is a reusable runtime API. Provider-related M0 selection,
connectivity, data policy and enforceable budgets remain deferred until separately
authorized; runtime qualification alone is not full M0 completion.

## Later scope and review decisions

M2's AC02 still requires Ollama/Reactor evidence; another agent success is not AC02.
M3's authorized live escalation and M4's TUI/CLI parity and all AC01–AC12 gates remain
required for v0.1 release. CLI-first CM1 does not declare them satisfied or remove them.
Antigravity and Junie require supported automation interfaces, cancellation and
usage/limit evidence; subscriptions are not API authorization. Reactor inference
and Reactor/Foundry execution are separate qualification decisions.

Before concurrency, separately review serial graph state and deterministic
integration, then qualify aggregate limits and cross-workspace isolation. November's
P1–P6 remain design options in the proposal/history, not adopted implementation work.
Distributed scheduling, general plugin systems, marketplaces and elaborate UI wait
for demonstrated demand. No savings claim precedes measured comparison.

## Existing issue mapping and unresolved evidence

Mappings preserve the repository's historical backlog, not current issue status.
No GitHub query or mutation was performed for this remediation.

| Existing issue | Increment relationship | Evidence boundary |
| --- | --- | --- |
| [#1 output backpressure](https://github.com/admbahm/DryDock/issues/1) | I1 prerequisite history and transfer safeguards | Harness repair history does not resolve the generic-path transfer incident below. |
| [#2 cancellation regressions](https://github.com/admbahm/DryDock/issues/2) | I1 cancellation evidence input; I3 regression design | e8a097595a56 proves its bounded regression only. |
| [#3 runtime qualification](https://github.com/admbahm/DryDock/issues/3) | I1 | Separate campaign authorization and complete proof required. |
| [#4 fake-worker vertical slice](https://github.com/admbahm/DryDock/issues/4) | I2–I4; I5 is related extended CLI review scope | I2 preparation can precede I1; no issue-scope expansion or status change is implied. |
| [#5 Reactor adapter](https://github.com/admbahm/DryDock/issues/5) | I6 Ollama integration | Live authorization and provider-specific prerequisites remain required. |

I5 review expansion, I7 and M4 evaluation coverage have no separately verified issue
mapping here; update/create issues only under later authorization, without inventing IDs.
The [Issue #1 transfer incident](investigations/issue-1/README.md#remote-transfer-exception)
remains unresolved: an scp destination of generic /tmp may have overwritten prior
files; prior contents cannot be established. Authorized hash-guarded deletion and
later absence checks do not establish that no overwrite occurred. I1 must use
unique prechecked destinations, hash checks and recorded ownership; it cannot
retroactively resolve this incident.

## Original PRD evaluation fixture coverage — M4

| Target ID | PRD §6 fixture | Required M4 evidence |
| --- | --- | --- |
| EF01 | Localized bug fix | Pinned base and protected checks; Python negative-timeout fix may supply this case after full required evidence is demonstrated. |
| EF02 | Missing regression test | Separate bounded fixture, pinned expected behavior and protected independent checks; a worker-added test alone is not verification. |
| EF03 | Behavior-preserving refactor | Pinned base, protected equivalence/regression checks and adversarial candidates. |

All three remain required, explicitly deferred to M4 evaluation coverage. Early
EF01-like timeout-parser proof does not satisfy EF02/EF03 or all release gates.
ClassicalRemediate supplements rather than replaces this original fixture set.
