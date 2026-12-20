# Approved M0/M1 decisions

Authority: `docs/DryDock_PRD_v0.1.1.docx`, supplied by the operator, SHA-256
`a80aba5eabc20f8a1f41c0b5d42cc0e62eabe95bf9989adc6d99b9c2c7c326e7`.
Its internal title says v0.1; the filename says v0.1.1. The supplied bytes are
the original planning authority, with the operator's approved scope restrictions
below and the explicit [December amendment](requirements-2026-12-08.md).

- Go; standard library where practical; module path `drydock` until a canonical
  repository path is selected.
- SQLite through database/sql, using modernc.org/sqlite. Isolated I2 development
  and dependency installation may precede qualification only after explicit I2/M1
  authorization. Current scope is recorded in `HANDOFF.md`; historical grants
  below are not standing permissions.
- One headless service, one active task, durable local queue, CLI over a versioned
  owner-restricted Unix socket. No TUI implementation yet.
- Linux execution host. Rootless Docker is a candidate requiring behavioral
  qualification; worktrees and container metadata do not establish isolation.
- Reactor is the future Ollama inference endpoint. It is not presumed to host
  the controller or execution sandbox. Qualify the execution host independently.
- A deterministic fake is a bounded helper process crossing the worker protocol
  and execution boundary. No live providers or external disclosure during M1.
- Defer router until multiple selectable workers exist. No empty packages.
- Frozen contracts; controller-owned state and evidence; protected verification
  profiles; independent fresh-candidate inspection; passing means AWAITING_REVIEW.
- No operator-checkout writes, automatic acceptance, push, merge or deployment.
- Finite enforceable execution budgets; unsupported isolation fails closed.
- M0 live inference/connectivity/provider selection work remains deferred by
  explicit operator instruction. Full M0 completion must not be claimed.

Implementation dependencies: isolated contract/storage/state development may proceed
independently of runtime qualification after explicit authorization. Qualified
runtime plus control-plane proof are both prerequisites for fake-worker execution.
The first fixture will be a small Python timeout parser with a negative-value bug,
pinned protected checks, and known good and bad patches.

Planned package boundaries are api, contract, controller, worker, sandbox,
inspector, evidence and storage. Create each only when its responsibility is
implemented. Minimal CLI digest-bound human review now precedes the live CM1 proof
under the December amendment; full TUI/parity and release acceptance gates remain in M4.

Current gate: M0 runtime UNQUALIFIED; isolated I2 remediation is implemented but
UNACCEPTED, pending remaining qualification. This does not authorize general M1
implementation, workers or campaigns. Public GitHub ownership/administration
remains with admbahm. [HANDOFF](HANDOFF.md) is the current continuation record.

## I2 schema compatibility — current schema only

The owner resolved the earlier compatibility question in remediation 002
(2026-12-13, DD-E10). Initialize new v2 databases and reopen compatible v2.
Reject v1, future and unrecognized schemas unchanged. Keep original ledgers,
WAL and related evidence intact. No migration was implemented or performed.
Backward migration and export are deferred. Never relabel, reset, infer missing
bindings or silently replace a ledger. The [conditional backup and restore
safeguards](work-package-i2.md#transactions-and-recovery-semantics) still apply
to any separately authorized future destructive migration.

## I2 authorization and review status — 2026-12-13

The operator explicitly authorized five-defect bounded remediation and permanent
regressions, then documentation reconciliation and Antigravity review preparation.
[DD-E09](requirements-2026-12-08.md#dd-e09--i2-correctness-and-unknown-resource-settlements)
clarifies unknown-settlement gates. The remediation's local test observations are
recorded in [its trace](i2-correctness-remediation.md); independent verification of
001 found the five paths correct as tested and raised three further issues.
The owner authorized only those issues and associated verification in 002.
Verification 002 recommended further qualification. Q01 then exposed #20.
The owner authorized bounded correction and a local 003 checkpoint.
[Verification 003](evidence/i2-independent-verification-003/README.md) supports
the tested macOS correction. On 2026-12-19 the owner accepted
[Q01 on Linux](evidence/i2-linux-q01-001-disposition.md) and the F-01 rerun
as a one-time exception. Future attempts require separate authorization after
a required FAIL or INCONCLUSIVE. No I2 acceptance, worker dispatch,
campaign, provider, production, commit, push, merge or tag authority follows.

The dated entries below retain earlier decision/authorization context. Their
M1-not-started and documentation-only statements describe those sessions, not the
current implementation. The original I2 authorization/numbered ownership amendment
mentioned by the earlier review was not recovered; this update does not invent it.

## I2 Remediation 004

**Approved direction, 19 December 2026 — Alternative 3.** The owner accepted
the [Q02 failure review](evidence/i2-macos-q02-disposition.md). The following
contract supersedes any earlier allowance for unleased writes in DryDock.
It is a requirement for the next candidate. The reviewed implementation fails it.

1. Unleased handles are read-only observers of compatible existing ledgers.
   Neither Open nor OpenReadOnly may initialize a database. Creation and
   initialization require explicit exclusive ownership through OpenOwned.
2. Every protected mutation requires valid exclusive authority for the same
   ledger and session throughout the transaction, including commit or rollback.
   Release and transfer must fence stale handles and cannot expose an unresolved
   transaction to a successor. Preserve Q01 ownership identity and exclusion.
3. DD-E09 and DD-E10 remain mandatory, including late accounting, unknown usage,
   active attempt authority, independent inspection and schema compatibility.
4. Preserve historical evidence and independent regression assertions. Adapt
   legitimate live fixtures only with a documented old-to-new mapping and
   equivalent or stronger assertions. Keep incompatible historical results distinct.

The [assignment](i2-remediation-004-assignment.md) is a proposal. This decision
grants no implementation, execution, integration or acceptance authority.

*Status update (2026-12-19):* Following Junie's implementation, Codex's bounded
test-helper cleanup correction, [Verification 003](evidence/i2-remediation-004-verification-003/README.md),
and Antigravity's Independent Review 003 (**PASS**), the owner accepted Remediation 004
within its bounded implementation scope, recorded limitation dispositions in
[i2-remediation-004-disposition.md](evidence/i2-remediation-004-disposition.md), and
authorized one selective local closeout commit (unpushed). For Q02 Schedule 5 (diagnostic
sidecar hard-link concern; no formal qualification result), the owner selected Option B
(pre-Q02 engineering disposition under separate work package **I2 Remediation 005 —
Diagnostic Sidecar Integrity**). Formal Q02 requalification, Linux confirmation, #22
closure, I2 acceptance, and M0 qualification remain open.

## I2 Remediation 005 — Diagnostic Sidecar Integrity

**Approved direction & implementation disposition (2026-12-19, [#23](https://github.com/admbahm/DryDock/issues/23)).**
Under Option B (pre-Q02 engineering disposition for Q02 Schedule 5), the owner approved a
fail-closed policy for unsafe diagnostic sidecar conditions (`<dbPath>.owner.lock` symlink,
hard link `Nlink > 1`, ledger-inode alias, or non-regular file -> release OFD lock and
return `ErrUnsafeDiagnosticSidecar`), explicitly distinguished from ordinary non-authoritative
diagnostic-output compatibility errors, with `0600` permissions enforced on valid fresh and
independently pre-existing diagnostic files and the committed `OwnershipLease.Release()`
lifecycle preserved unchanged ([assignment](i2-remediation-005-assignment.md)).

Following Antigravity's implementation, bounded corrections,
[Verification 002](evidence/i2-remediation-005-verification-002/README.md) (local macOS
implementation verification + offline Linux amd64 compile-only cross-compile), and Codex
Independent Review 002 (**PASS WITH NON-BLOCKING OBSERVATIONS** `OBS-01`–`OBS-03`), the
owner accepted Remediation 005 within bounded implementation scope
([disposition](evidence/i2-remediation-005-disposition.md)).

## Q02 macOS 003 disposition

The owner accepted [Q02 macOS 003](evidence/i2-macos-q02-003-disposition.md) on `ecfc0e5` for all five macOS schedules.
The original 001 INCONCLUSIVE and 002 FAIL outcomes stand. Linux planning only is
authorized. Linux confirmation, #23/#22/#11/#9 disposition, I2 acceptance and M0
qualification remain open.

## Historical scope interpretation (2026-11-08)

The following records the November decision state. The December deltas below
supersede its statements about product-direction approval and milestone ordering;
the detailed graph proposal is still not adopted.

The decisions above remain approved. Single-active-task operation applies to the
current v0.1 baseline, including M0/M1; absence of live providers and TUI is an M1
restriction, not a permanent product prohibition. The PRD already schedules local
models in M2, frontier escalation in M3, and TUI/acceptance recording in M4.

The requested long-term direction makes DryDock the engineering orchestration
control plane. [The proposed amendment](orchestration-proposal.md) would extend
the PRD’s explicit exclusions of planning, parallel tasks and multi-agent
collaboration with bounded controller-owned task graphs and asynchronous workers.
These capabilities are proposed, not approved or implemented. Stable provider
interfaces do not authorize a plugin system, peer orchestration or distributed
scheduling. All existing trust boundaries and M0/M1 gates remain in force.

Owner decisions outstanding: approve/version the amendment, settle its listed
schema and policy choices, then separately authorize incremental implementation.
The November roadmap recommended preserving M0–M4 before those increments;
this review creates no new runtime, provider, campaign or publication authority.

## Commercial development authorization (2026-12-08)

The operator designated DryDock the primary commercial project and ClassicalRemediate
its separate reference workload. [Amendment, then revision 2](requirements-2026-12-08.md)
records DD-E01–DD-E08 and resolves authority conflicts without editing the original
PRD. [Traceability](requirement-traceability.md) distinguishes requirements from proof.
The supplied session text is the addendum source; no separate log was retrieved.

The serial CM1 lifecycle takes priority. Introduce the reference acceptance contract
now alongside the approved timeout-parser target; neither executable fixture was
found in the inspected baseline. Retain runtime qualification before task execution,
explicit M1 authorization, no M1 live providers/TUI, and all PRD release gates.
Bring minimal CLI digest-bound review forward before live reference demonstration.
Multi-agent orchestration is authorized direction, while concurrency, distributed
scheduling and November graph details remain deferred/unapproved for implementation.

The session authorizes documentation only. No campaign, dependency installation,
runtime implementation, external provider contact, production access, commit or
push is authorized. All-or-nothing scratch ingestion is now accepted by the operator; review the
remaining fixture/schema/check specifics, choose host/profile and finite limits, and separately
authorize implementation. The existing Ollama-first decision remains unless revised.

## Independent review remediation (2026-12-08)

Operator reports READY FOR HUMAN APPROVAL, zero blocking and eight non-blocking
findings. This session applies the supplied corrections; no separate review report
was retrieved. Amendment revision 2 separates isolated I2 development authorization
from qualified worker execution, live-provider access and production effects.
M0 remains UNQUALIFIED and M1 NOT STARTED until explicitly authorized.

Standardize the timeout-parser fixture on Python, consistent with PRD §2; this
supersedes the earlier Go-fixture decision, not DryDock's Go implementation language.
Timeout-parser alone may satisfy I4/I5 fake proof. The three original evaluation
fixtures remain required at M4; ClassicalRemediate is a separate acceptance target.
Provider cooldown/backoff and negative-cache behavior belong in I6/I7 as applicable,
not I2. Classical identity/validation rules remain external workload-profile policy.
Accepted ingestion semantics: reject the entire malformed batch, report every
invalid ordinal in deterministic order, preserve duplicate source occurrences,
and do not duplicate committed occurrences on reimport of the same frozen input.
Schema, fixture bytes, protected expected results and verification argv need review.
See [I1 proposal](work-package-i1.md) and [I2 proposal](work-package-i2.md); neither
work package is authorized for execution by this remediation session.

## Documentation baseline closeout (2026-12-08)

The operator subsequently authorized verifying and committing the documentation
baseline locally with message `docs: establish commercial requirements and reference workload`.
This supersedes the earlier session-specific commit prohibition only. No push,
implementation, dependency installation, qualification campaign, provider contact
or production access is authorized. I1/I2 remain unexecuted proposals. The closeout
verifies the supplied DD-E01–DD-E08 and enumerated operator corrections; the original
eight-item independent report was not supplied, so its complete count remains
unverified. Original PRD and historical evidence remain unchanged.

## Q02 owner acceptance · macOS 003 and Linux 001

Superseding the earlier Linux pending status, the owner accepted [overall Q02](evidence/i2-linux-q02-001/README.md) on ecfc0e5.
Each platform passed all five schedules and thirteen subtests. S1–3 confirm Remediation 004,
S4 covers live and confirmed-death recovery with single settlement, and S5 confirms Remediation 005.
Gate 5 manifest 87f8b41c892dcfe3a2e9a69da3ca930fb51f3075c5a7e7c9f4c201b6ccb51df0.
Q01 remains accepted. macOS 001 remains INCONCLUSIVE and 002 remains FAIL.
Q03 planning only. Q07 remains outstanding. I2 UNACCEPTED · M0 UNQUALIFIED.
