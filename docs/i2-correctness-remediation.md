# I2 bounded correctness remediation — review record

Historical record for 001. Antigravity later reviewed it. See the
[current handoff](HANDOFF.md) for 002, DD-E10 and the compatibility decision.

Status at capture: **AWAITING INDEPENDENT REVIEW; I2 UNACCEPTED**. Base candidate
`e44f9bd17ffdc4761c0c7a0312a627b1418e8bb3`, branch
`feat/i2-persistent-control-plane`. The operator authorized this bounded remediation
and local synthetic verification on 2026-12-13, with no commit, push, merge, tag,
workers or campaigns. M0 remains UNQUALIFIED. This record makes no Linux runtime,
worker-facing exploit, live inspector or acceptance claim. The subsequent phase
reconciles documentation and preserves a new candidate inventory only; it changes
no implementation/tests and runs no new runtime verification. Antigravity's review
of the resulting working tree is outstanding; [HANDOFF](HANDOFF.md) is its entry point.

## Requirement-to-test trace

The authority is the unchanged PRD §§3–4, I2 B3–B7, and
[DD-E09 in requirements revision 3](requirements-2026-12-08.md#dd-e09--i2-correctness-and-unknown-resource-settlements).
All pre-existing test files/assertions are unchanged. The five confirmed
reproductions were promoted into [permanent storage tests](../internal/storage/correctness_test.go),
with success expectations changed to the required rejection/preservation behavior.
The original failing tests and logs remain preserved separately.

| Requirement | Implemented correction (pending independent verification) | Permanent tests | Prior local test observation |
| --- | --- | --- | --- |
| Intent-specific ordering | Persist the task version produced by each immutable intent. Normal completion must match that version as well as caller state/revision. Late completion retains evidence without overwriting newer decisions. | `TestFocusedIntentOrdering`, `TestFocusedReviewOperationIdentity`, `TestV2IntentBindingCannotBeReplaced` | Older A cannot complete against B's current version; B's checkpoint/version survive normal rejection and late evidence. Complete-column replacement cannot change the intent binding. |
| Mandatory attempts independent of settlement prices | Eligibility counts durable attempt rows across the task; an automatic one-attempt reservation remains held until settlement/reconciliation, whose charge is controller-owned and always one. | `TestFocusedZeroAttemptSettlement`, `TestAttemptReconciliationIgnoresZeroSettlement` | Omitted and zero settlements both consume 1 then 2; a third attempt is rejected. Recovery/reconciliation plus zero late settlement leaves one attempt charged. |
| Task-wide overrun barrier | Check all persisted overrun flags before intent/reservation, explicit resume and review readiness. Completion cannot clear an established overrun. | `TestFocusedOverrunResume`; existing `TestB4BudgetsMultiResourceReserveUnknownAndOverrun` | 101 against limit 100 remains blocked; resume and direct reservation of a different resource fail. |
| Exactly-once reconciliation/completion accounting | Settled reservations remain associated with their operation/resource. Matching late usage adds no charge; conflicting/unknown replacement of known consumption fails atomically. | `TestFocusedReconcileBeforeLate`, `TestReconciledUsageConflictAndConcurrentLateCompletion` | 7 remains 7 after reconciliation, late completion and replay; conflicting 8 leaves no completion and no added charge. Racing callers leave one completion and consumption 7. |
| Operation/candidate/task/revision review binding | Freeze candidate digest in intent; persist trusted inspection attestation in immutable completion. Match operation, task, revision, exact patch artifact/digest and frozen profile, plus successful required checks/scope-policy outcome. Gate validation is in the same storage transaction as completion. | `TestFocusedReviewBinding`, `TestFocusedReviewOperationIdentity`, `TestReviewEvidenceBindings`, `TestCurrentNonInspectionCannotEstablishReview`, `TestInspectionCompletionRollback`; controller `TestBoundReviewWithUnknownUsageThroughController` | Unrelated summary/operation, wrong task/revision/candidate/profile/artifact, and failed checks/policy are rejected. Valid bound evidence reaches review, replay is idempotent, changed attestation conflicts, and injected completion failure rolls back evidence/state. |
| Unknown settlements permit read-only review, never spending/resume/acceptance | Separate resource-usage uncertainty (`USAGE_UNKNOWN`) from unknown operation/inspection outcomes. Preserve held amounts and blocking gate. `review_evidence` is a trusted evidence-reading operation with no attempts, reservations or resource settlements; it does not execute checks. | `TestUnknownSettlementReviewAndSpendingGates`; [controller test](../internal/controller/correctness_test.go) `TestBoundReviewWithUnknownUsageThroughController` | Unknown usage survives reopen as held/unsettled, permits bound review, and prevents additional reservations, RUNNING progress, resume and final acceptance. Read-only review cannot reserve resources. Dispatch remains unavailable. |

The cross-task/revision cases include both envelope mismatches and real artifacts
from another task or an older revision. These use an otherwise valid inspection
fixture so a missing-attestation rejection does not mask the identity assertions.
The preserved suite still runs unchanged. Its old SQL replacement statement omits
new schema columns; the additional v2 replacement test supplies every column so
NOT NULL validation cannot substitute for testing immutability.

## Scope and architecture

Schema version 2 adds immutable intent state/candidate bindings and completion
inspection JSON, and distinguishes unknown resource usage from generic ambiguity.
New disposable databases use v2. Existing v1 databases are rejected; no migration,
backup/restore implementation or alteration of historical databases is performed.
A future migration requires separately reviewed handling of prior evidence; missing
intent/candidate bindings must not be fabricated. The authoritative requirements
specify conditional backup/restore safeguards but no explicit v1-to-v2 migration
promise was found. The [owner compatibility decision](decisions.md#i2-schema-compatibility--current-schema-only)
is unresolved; version rejection is not approval to abandon an existing ledger.

The persisted inspection attestation is input from a trusted internal inspector
boundary, tested here using synthetic facts. It is not worker testimony or a new
implementation of candidate materialization/check execution. `ResultDigest` binds
the referenced inspection result; the attestation binds that result's operation,
candidate and profile. Actual independent inspection remains later work. Unknown
usage does not excuse missing/failing inspection results or unresolved cleanup.
Final acceptance remains unavailable in I2, even with fully known usage.

No ownership, admission-policy or other unrelated findings were remediated. Earlier
static ownership/admission concerns remain outside this authorization and are not
disposed of by these test results. Current documentation now distinguishes the
implemented but unaccepted isolated I2 candidate from dated M1-not-started baseline
statements. Neither remediation nor housekeeping grants general M1 implementation
or any worker execution authorization.

## Verification and evidence

Observed on Go 1.24.5, darwin/arm64, against the uncommitted branch changes:

- Current contract/storage/controller suites: PASS, including all five promoted
  reproductions, cross-task/revision binding and clarified unknown-settlement tests.
- Full preserved `TestIndependent*` suite through a temporary overlay: PASS.
- Race detection on contract/storage/controller: PASS.
- Preserved independent-handle concurrency plus reconciliation/late-completion
  concurrency under `-race -count=20`: PASS.
- Relevant `go vet`: PASS.
- Additional complete-column v2 immutability regression under `-race`: PASS.

[Original verification bundle](evidence/i2-remediation-001/README.md) contains exact commands,
exit codes, logs, test snapshots, source hashes and the preservation record. No
result is substituted for I2 human acceptance or supported Linux runtime proof.
No pre-existing regression assertion was removed or weakened. No original
historical evidence, original PRD or prior independent review bundle was edited.

Review gate: inspect the diff and evidence, independently verify the correction,
and decide the next authorization. Changes remain uncommitted and I2 unaccepted.

## Documentation reconciliation evidence

The [new candidate record](evidence/i2-review-preparation-001/README.md) covers
current source and reconciled documentation. The original remediation manifest,
source manifest and focused failure report were not rewritten. A documentation
hash difference from that older source manifest is explicitly recorded as a
superseding documentation change, not a new code-test result. No Antigravity
verification or owner acceptance is claimed. See the central
[requirement traceability](requirement-traceability.md) for the remaining PRD gates.
