# Work package B — isolated I2 control plane proposal, revision 1

Status updated 2026-12-13: this work package retains the I2 scope and B1–B9
review criteria. An isolated implementation and bounded correctness remediation
now exist, but **I2 is UNACCEPTED** and independent verification is outstanding.
[HANDOFF](HANDOFF.md) identifies the current candidate and authorization;
[DD-E09](requirements-2026-12-08.md#dd-e09--i2-correctness-and-unknown-resource-settlements)
clarifies the five correctness rules and unknown-settlement boundary.
DD-E10 adds active attempt checks (B3–B6), independent inspection records
(B7) and unchanged rejection of incompatible ledgers (B8). Broader M1
work is not authorized by this document. M0 remains UNQUALIFIED.

This package has no dependency on a running Docker daemon, remote host, live
provider, audio, ClassicalRemediate schema or completed I1 campaign. It executes
no engineering worker, including fake workers; deterministic test doubles only
return data. Implementation descriptions below remain requirements where not
supported by the [remediation trace](i2-correctness-remediation.md).

Authority: [development amendment](requirements-2026-12-08.md#development-dependency-amendment--independent-review-remediation).
Traceability: DD-E01/02/04/05; DD-E06 generic outcome/budget substrate only;
PRD §§2–4 and eventual AC06/07/09. I2 alone satisfies no full runtime release gate.

## Scope and dependencies

Package boundaries: `internal/contract/` validation/digest logic,
`internal/storage/` SQLite schema/migrations/transactions, and
`internal/controller/` serial transition/recovery logic with associated tests.
Create only packages implementing exercised behavior. The candidate's `go.mod`
pins `modernc.org/sqlite v1.38.2` with transitive versions in `go.mod`/`go.sum`.
This records the existing dependency; no installation or dependency change is
authorized by documentation reconciliation.
Use database/sql and Go 1.24-compatible APIs; no ORM, service bus or provider SDK.

Tests call internal APIs; leave `cmd/drydock`, `internal/sandbox`, `tools/m0probe`,
worker/inspector/provider packages and domain profiles unchanged. No production
CLI submission/dispatch command, socket server, scheduler, subprocess worker,
network client or fake-worker helper is included. Unit tests may use trusted test
binary subprocesses solely to crash/reopen disposable databases; these are not
engineering workers and receive no task execution capability.

## Contract admission and authorization

Implement versioned JSON first (PRD permits JSON or YAML); reject duplicate/unknown
keys, malformed fields and unsupported versions. Preserve immutable original bytes
and a digest of those exact bytes, avoiding undocumented JSON canonicalization.
Same task ID/revision plus same digest is idempotent; different bytes require a new
revision or rejection. A formatting change therefore changes the digest explicitly.

Require PRD §2 groups: identity/objective; repository ID/full base commit;
allowed/forbidden paths; patch/summary deliverables and positive file/diff bounds;
criterion-to-check mapping with nonempty argv, cwd, timeout and expected status;
verification-profile/digest; low risk/capabilities; configured worker reference and
finite attempt policy; task/attempt/tool/output/CPU/memory/disk limits; authorization
actor/time/policy, tool/network/data grants; sandbox/image/environment/input refs.
Validate hash shapes and finite integer limits, deny traversal/absolute paths and
forbidden overlaps, and refuse missing criteria/checks. Exact repository/profile
resolution uses injected trusted fixtures in I2; syntax validation alone is not
proof of real revision existence, symlink safety or enforceable runtime limits.

Persist a validated contract as QUEUED with a non-dispatchable execution gate.
Admission is not execution approval. The actual host/profile/image qualification
reference and later broker checks are mandatory at dispatch in I3; there is no
I2 dispatch entry point. Do not forge a qualification receipt in normal admission.
Provider grants remain disabled; costs/tokens/quota may be unknown with provenance,
not zero by default. Domain identity or catalog schema fields never enter this API.

## Minimal persistence invariants

- Immutable contract revisions and operation intent/completion records, unique
  IDs, digest binding, parent attempt/lineage, policy/tool references and checkpoints.
  Events are append-only; derived current-state rows are mutable only transactionally.
- One active attempt globally when later execution is enabled; enforce with a
  database constraint/transaction, not an in-memory flag. I2 tests seed trusted
  transitions; they never dispatch a worker.
- Transitions use expected prior state/revision; concurrent or stale writes cannot
  silently overwrite a decision. Completed decisions and unresolved findings survive
  reopening; unresolved cleanup is an explicit gate.
- Persist budget limits, reservations, consumed amounts and provenance separately.
  Use integer accounting units (including currency micros when known), checked
  arithmetic and nonnegative balances. Verification reserve is unavailable to worker
  reservations; total consumed plus active reservations cannot exceed each hard limit.
- Generic attempts, request counts and typed outcomes are durable. Provider-specific
  cooldowns, backoff, negative-cache tables/policies and rate-limit clients are
  excluded until applicable I6/I7 integration. No empty extension tables now.
- Worker identity change cannot erase history, spent budgets or attempt counts.
  No transition to ACCEPTED is supplied by I2; digest-bound review arrives in I5.

Implemented candidate tables: contract_revisions, tasks, attempts, operation_intents,
operation_completions, events, budget_accounts/reservations, findings and artifact_refs.
These remain an unaccepted internal schema, not a frozen public API. Store small
bounded ledger records in SQLite; capsule formatting and general artifact storage
remain I4. References must carry digests/status; an unverified reference cannot
establish a candidate verdict.

## Transactions and recovery semantics

Configure and verify foreign_keys=ON, journal_mode=WAL, synchronous=FULL and a
bounded 1000 ms busy timeout on each applicable connection. Use a serialized writer
initially; independent connections in tests must still uphold constraints. Keep all
transactional state on a supported local filesystem. Record actual SQLite version
and settings; unsupported durability requirements fail closed.

One transaction atomically commits task transition, operation intent, attempt/lease
identity, audit event and budget reservation. A separate completion transaction
inserts the immutable outcome and updates consumption/state/events together.
Repeated identical completion returns the existing result without double charging;
a conflicting completion under the same ID is rejected. Never mutate an intent to
pretend an uncertain action completed. Transaction rollback leaves prior state intact.

Crash before commit: no committed effect and no authorization to dispatch. Crash
after intent but before completion: outcome unknown, task BLOCKED, reservation
retained; no automatic retry. Crash after completion: retain committed outcome and
budget exactly once, never replay it. On reopening interrupted RUNNING/INSPECTING
records, mark interrupted work inconclusive and require reconciliation/cleanup plus
explicit resume. I2 records this obligation but cannot perform or claim sandbox
cleanup. Only trusted reconciliation evidence can release a later execution gate.

Use only disposable test databases for initial migrations; reject unknown/newer
schema versions. Back up a nonempty supported database through a consistent SQLite
backup before any later destructive migration; verify restore in a separate path
before authorizing such a migration. Raw copying of an active WAL database is not
a sufficient backup. No destructive migration is in I2. Database/file or remote
operations are not one atomic transaction; artifact-reference failures remain
explicit and block progress. No unproven cross-system atomicity claims.

## Acceptance tests (all local and deterministic)

| ID | Observable acceptance |
| --- | --- |
| B1 contract validation | Unknown/duplicate fields, traversal, malformed digests, unresolved trusted references, missing checks and unenforceable/missing bounds rejected; valid synthetic contract persists immutably with exact-byte digest. |
| B2 idempotent admission | Identical ID/revision/digest returns same task; conflicting bytes rejected; new revision retains history and invalidates earlier authorization linkage. |
| B3 atomic transitions | Fault injection before/after each SQL boundary yields either all transition/event/reservation writes or none; stale expected-state and conflicting writers rejected. |
| B4 finite budgets | Competing reservations cannot overspend or consume verification reserve; overflow/negative values rejected; retry/worker change/reopen does not reset consumption. Unknown usage remains explicitly unknown. |
| B5 immutable operations | Duplicate identical completion is idempotent with one charge/event outcome; conflicting completion rejected; immutable records cannot be updated through repository APIs. |
| B6 crash recovery | Trusted crash harness covers before intent commit, after intent, during completion and after completion; reopen preserves committed facts, blocks ambiguous outcomes and never calls an executor. |
| B7 gates | Unqualified runtime, unverified artifact/preconditions, stale revision, unresolved cleanup and absent provider/effect grants cannot lead to dispatch/acceptance; I2 has no dispatch/provider/production path. |
| B8 persistence failures | Locked DB returns within bounded timeout, transaction error/disk-full injection rolls back, unsupported schema/settings fail closed; integrity and foreign-key checks pass after recovery. Tests describe process-crash limits, not power-loss proof. |
| B9 neutrality/history | Python timeout-parser-shaped synthetic contract validates generically; arbitrary second domain profile works without domain fields; findings, decisions, checkpoints, usage provenance and lineage survive restart. |

The table states criteria, not acceptance results. See the detailed
[DD-E09 regression mapping](i2-correctness-remediation.md#requirement-to-test-trace)
and [portable verification instructions](development.md#i2-independent-verification).
Run relevant Go tests/vet with disposable local state after authorization; no
qualification campaign, providers or dependency installation is performed now.
Tests must not infer qualified worker execution from passing database assertions.

## Shared interfaces and merge boundaries

I1 owns the qualification record: schema version, observed host/runtime/image/
profile/runner identities, criterion verdicts, evidence manifest digest and cleanup
status. I2 stores opaque identifiers/digests and a blocked execution gate; it need
not implement or consume the I1 report format yet. I3 must validate an exact match
and all required PASS results before dispatch. A manually set qualified boolean
or stale synthetic-image result is insufficient.

Shared contract concepts: immutable input/image/profile hashes; task/attempt/
operation IDs; finite resource units; PASS/FAIL/INCONCLUSIVE semantics; cleanup
obligation and explicit resume. Freeze the small internal mapping at I3 integration,
not a general remote API. I1 needs no I2 database; I2 tests need no I1 runtime.

Potential conflicts: both packages may edit HANDOFF, roadmap, traceability and
qualification documentation. Assign one integrator to those files after reviewing
both outputs. I1 tooling owns `tools/m0probe/`; I2 owns the three internal packages
and dependency files. If either needs CLI/preflight changes or common schema code,
stop and review the scope overlap rather than duplicating schemas. Use separate
checkouts for future parallel work; this plan creates none. Reconcile exact image/
profile binding and cancellation timestamps at I3 before any execution.

Outstanding: independent verification of the remediated candidate, owner review
of schema/API boundaries and budget semantics,
and disposition of other review gaps. The current candidate uses v2 and rejects
v1. Migration and export are deferred under DD-E10. The conditional backup/restore
requirements above do not themselves establish a v1-to-v2 migration obligation.
I1 completion, provider credentials and ClassicalRemediate fixture bytes are not
prerequisites for isolated I2 unit verification. Integration/acceptance and later
worker execution remain separate gates.
