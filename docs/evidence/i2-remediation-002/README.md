# I2 independent review remediation 002 · 2026-12-13

**Review only. I2 unaccepted.** Branch `feat/i2-persistent-control-plane`,
base `e44f9bd17ffdc4761c0c7a0312a627b1418e8bb3` plus the captured working tree.
[Handoff](../../HANDOFF.md) and [replay instructions](../../development.md#i2-independent-verification)
define the next review. No worker, campaign, provider or acceptance path ran.

## Independent baseline and local change claims

Antigravity's [unaltered report](original/i2-independent-review.md) recommended
against integration of **001**. It found the original five fixes correct on tested
paths, confirmed F-1, raised F-2 as ambiguous and observed the F-3 write.
[Probe source](original/scratch/probe/zz_independent_probe_test.go.txt) and
[original execution](original/scratch/probe/probe-run-1.txt) concern 001.
The owner clarified [DD-E10](../../requirements-2026-12-08.md#dd-e10--i2-attempt-lifecycle-inspection-and-schema-compatibility).
No independent verdict exists on **002**. The [Go delta](implementation.patch)
compares the pre-002 working files with this tree, including fixture changes.

| Requirement and root cause | Implementation claim | Permanent tests and observed local behavior |
| --- | --- | --- |
| F-1 · DD-E09/10 · B3–B6. Only explicit starts were counted. Existing references checked identity without liveness. | Storage requires a funded start or live same-session continuation bound to task, revision and policy. Only read-only evidence review may omit it. Normal completion checks activity, exit closes the attempt and recovery blocks interrupted work. Controller delegates writes and cannot dispatch. | `Test002ProbeAttemptLimitBypassWithoutStartAttempt`, `Test002Lifecycle`, `Test002ControllerNoAttempt` rejected missing and terminal authority, mismatches, foreign sessions and current-as-late completion. Two attempts and two consumed tool calls remained after denial. |
| F-1 · DD-E09/10 · prior consumption survives loss of authority | Superseded and recovered operations retain the existing late accounting path. A current intent must close normally. | `Test002ProbeLateThenReconcileChargedOnce` observed one tool call. `TestFocusedReconcileBeforeLate`, `TestReconciledUsageConflictAndConcurrentLateCompletion`, `TestAttemptReconciliationIgnoresZeroSettlement`, `TestB6CrashRecoveryScenarios` and `TestB9HistoryLineageAndSecondProfileSurviveRestart` passed. |
| F-2 · DD-E09/10 · B7. Completion flags previously supplied their own proof. | Separate recorder freezes observations against a current inspection. Completion checks the record digest, each required exit and output reference, scope result, profile, task, revision and verified patch. Evidence review must reference the latest normally successful inspection with identical evidence. | `Test002ProbeReviewEvidenceSelfAttestation` and `Test002IndependentObservations` rejected self-claims, absent, missing, failed, duplicated or mismatched observations. `TestReviewEvidenceBindings`, `TestUnknownSettlementReviewAndSpendingGates` and `TestBoundReviewWithUnknownUsageThroughController` passed, including read-only reuse with spending blocked. |
| F-3 · DD-E10 · B8. SQLite WAL setup preceded schema validation. | Validate a private main/WAL copy before configuring SQLite on the original or writing owner diagnostics. Reject rollback journals and orphan sidecars. Current v2 only. No migration, reset or export. | `Test002ProbeSchemaV1Rejected` found unchanged v1 bytes. `Test002UnsupportedEvidence` compared directory entries and contents through Open, OpenOwned and OpenReadOnly for v1, future version only in WAL, opaque input and rollback journal. |

## Local observations

Go 1.24.5 darwin/arm64, macOS 27.2.1 (26B131), local toolchain, proxy
and checksum database off, temporary cache and disposable databases. Each
log records argv, combined output and exit. Temporary absolute paths describe
the run. [Replay helper](verify.py.txt) creates fresh locations and aggregates exits.

| Execution | Result |
| --- | --- |
| [Contract, storage, controller](current.txt) | Exit 0, 36 top-level passes including eight Test002 cases and crash helper entry point |
| [Unmodified Antigravity probes](probes.txt) | Exit 0, four passes. Original observational probes are supplemented by explicit rejection and preservation assertions in permanent tests. |
| [Preserved independent adversarial suite](preserved.txt) | **Exit 1, 11 passes and eight failures.** Seven storage cases and one controller case request intent without an attempt. |
| [Adjusted companion overlay](adapted.txt) | Exit 0, 19 passes. This does not clear the unchanged failures. |
| [Race detection](race.txt) and [vet](vet.txt) | Exit 0 for each across all three packages |
| [Repeated concurrency](repeat.txt) | Exit 0, 20 race-enabled runs each of the adjusted competing handles case and permanent concurrent late settlement case |

The failing TestIndependent cases are Accounting, ResumeAmbiguity,
ReplaceImmutableIntent, LateCompletionAfterRecovery, CrossAttemptEvent,
OldRevisionCompletion, ConcurrentHandles and ReviewGateOnIntent. They encounter
`active authorized attempt required` before their intended checks. Compare
[storage](adapted.go.txt) and [controller](adapted-controller.go.txt) with
[originals](../i2-remediation-001/README.md). The companion starts attempts,
closes A before starting B under the serial constraint and checks both the added
attempt reservation and the original one-wall-reservation invariant. The
legacy replacement SQL can fail on missing v2 fields. The permanent v2
replacement test covers that distinction. Owner and reviewer disposition of
fixture compatibility remains open. Do not relax DD-E10 to make old setups pass.

## Integrity and remaining review

[Status](working-tree.txt) includes prior changes. [Candidate hashes](candidate.sha256)
are repository-relative for tracked and nonignored untracked files except the
[four prior exclusions](../i2-review-preparation-001/excluded-files.json) and both
002 hash lists. [Packet manifest](manifest.sha256) is relative to this directory
and covers all packet files except itself, including the candidate list.
[Integrity comparison](integrity.json) records the nine closed manifests,
the unchanged PRD, 14 byte-identical originals from Antigravity brain
`140f9853-f65f-4b1f-bb1b-522f6ba35d9f` (source suffix .txt added), and
intentional differences against earlier live-tree snapshots. The 197-entry
001 candidate matched before this round. Its historical source comparison
already documented a requirements wording difference. New differences reflect
002 implementation, fixtures and documentation. No historical list was rewritten.

Review the trust boundary independently. I2 trusts the seeded controller and
inspector capability holder. It cannot establish real check execution, isolation
or worker provenance. Test continuation on the last funded attempt, stale and
cross-revision requests, late usage, review after failed inspection, and schema
rejection under WAL. Preflight requires temporary space and stable local paths.
File-byte checks do not prove preservation of metadata, protection against
concurrent replacement, or every SQLite constraint. Existing ownership and
admission concerns remain outside scope. Linux, power loss, full B1–B9,
independent verification and owner acceptance remain open.
