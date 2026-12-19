## Preserved independent assertion compatibility

This matrix is frozen before behavioral execution. Preserved source files are
never edited. The selected tests are injected only through a Go test overlay
which maps the original `.txt` source bytes to virtual test-file names. No fixture
adaptation is planned or used.

### Selected unchanged assertions

| Source / test | Compatibility and original objective | Planned result evidence |
| --- | --- | --- |
| `docs/evidence/i2-remediation-001/contract_adversarial_test.go.txt` · `TestIndependentStrictJSON` | Compatible parser-only rejection assertions; no storage/ownership fixture. | Test binary output, source hash, overlay identity, exit code. |
| `docs/evidence/i2-remediation-001/storage_adversarial_test.go.txt` · `TestIndependentOwnership` | Compatible inode-alias and planted sidecar-symlink assertions using disposable regular files. | All four named subtests and output; file-only ownership operation. |
| same · `TestIndependentDigestBinding` | Compatible digest mismatch at the `AdmitContract` boundary; fixture uses the current owned `openTempStore`. | Explicit test selection and rejection result. |
| same · `TestIndependentAttemptsAndReserve` | Compatible funded starts and attempt-limit negative control. Its preserved assertion accepts any error for the third attempt, so the existing stronger B4 tests remain the oracle for error classification. | Test selection and raw output; report assertion limitation. |
| same · `TestIndependentUnexpectedSchema` | Compatible fail-closed open of a synthetic malformed/version-1 database. | Test selection and raw output. |
| same · `TestIndependentOwnershipPositiveControls` | Compatible same-path/relative-alias contention and release/successor controls on a synthetic regular file. | Test selection and raw output. |
| same · `TestIndependentConnectionPragmas` | Compatible SQLite connection pragma assertions on a disposable ledger while trusted test connections are used. | Test selection and raw output. |
| `docs/evidence/i2-remediation-001/controller_adversarial_test.go.txt` · `TestIndependentLiveOwnerRecovery` | Compatible controller-owned active attempt; verifies its current live session cannot recover its own running work. | Controller test binary output, source hash, overlay identity, exit code. |
| `docs/evidence/i2-independent-verification-003/scratch/probe003/zz_independent_003_probe_test.go.txt` · `Test003IndependentSQLiteCompatAndDescriptorLifetime` | Compatible Q01 SQLite writes, completion, WAL checkpoint, integrity, observer close and held-lease positive control. | All assertions, executable identity and raw output. |
| same · `Test003IndependentFailClosedTargetsAndInodeReplacement` | Compatible synthetic non-regular target and inode replacement fail-closed assertions. | All assertions, executable identity and raw output. |

### Preserved assertions not selected

| Source / test | Exact incompatibility or limitation | Original objective | Equivalent candidate evidence / disposition |
| --- | --- | --- | --- |
| remediation-001 storage · `TestIndependentAccounting` | Starts a `worker_step` without `StartAttempt`; DD-E10 now rejects before settlement accounting. | Unreserved usage settlement and replay conflict. | Current B4/B5 suites run separately, but no exact equivalent is claimed for unreserved usage in this source test. |
| same · `TestIndependentResumeAmbiguity` | `independentSetup` returns an `OpenOwned` store; the fixture then tries to acquire a second lease for the same database. Its intended recovery setup also assumes the old unleased writer model. | Ambiguous recovery blocks resume. | Current crash/recovery and budget suites are exercised through explicit successor owners; original assertion remains unrun. |
| same · `TestIndependentReplaceImmutableIntent` | Creates `worker_step` without a funded `StartAttempt`; DD-E10 rejects before SQL replacement is reached. | `INSERT OR REPLACE` cannot alter immutable intent. | Current `TestB5ImmutableOperationsAndIdentityIntegrity` and unchanged schema triggers run in full storage suite; original SQL assertion not claimed passed. |
| same · `TestIndependentWorkerReservePurpose` | Missing `StartAttempt` causes early authorization rejection, so the test cannot isolate reserve-purpose policy. | Worker operation cannot consume verification reserve. | Current B4 owner-authorized reserve assertions run; original assertion is not claimed passed. |
| same · `TestIndependentLateCompletionAfterRecovery` | The owner returned by `openTempStore` is retained, then the fixture attempts a second owner and calls recovery through a separate unleased store. | Late usage after recovery is accounted without overwriting state. | Current storage/controller recovery suites exercise explicit owner handoff; original assertion not claimed passed. |
| same · `TestIndependentObserverMutation` | `independentSetup` already holds ownership, so its subsequent `AcquireControllerOwnership` conflicts before the observer assertion. | A live observer cannot mutate protected state. | `TestPreopenedObserversCannotMutateDuringOwnership` is the authorized permanent equivalent with a pre-open observer, process barrier, authority-specific denial and state snapshot. |
| same · `TestIndependentCrossAttemptEvent` | Task B's worker operation has no `StartAttempt`, so the new attempt authorization gate precedes cross-task attempt identity validation. | Completion cannot reference another task's attempt. | `TestB5ImmutableOperationsAndIdentityIntegrity` checks cross-task operation and artifact identities, but not the exact cross-attempt completion sequence; no exact equivalent is claimed. |
| same · `TestIndependentAtomicMultiResource` | The over-budget worker intent omits `StartAttempt`, so rejection can occur before the intended budget-atomicity check. | Multi-resource failure rolls back every protected write. | Current `TestB4BudgetsMultiResourceReserveUnknownAndOverrun` runs; original assertion not claimed passed. |
| same · `TestIndependentOldRevisionCompletion` | The fixture attempts a second owner while `independentSetup`'s owner remains live; its operation also omits a funded attempt. | Old-revision completion cannot change current task state. | Current B2/B5 tests run, but no equivalence claim is made for this exact historical sequence. |
| same · `TestIndependentConcurrentHandles` | It assumes two writable same-process stores; Alternative 3 requires the second handle to be an observer and deny mutation. | Concurrent same-version writes serialize with one success and one stale rejection. | Current `TestB3AtomicTransitionsAndFaultInjection/independent_observer_and_owner_invariants` asserts observer denial plus owner stale-version enforcement. The historical two-writer schedule is incompatible. |
| remediation-001 controller · `TestIndependentReviewGateOnIntent` | The first seeded worker/inspection intent omits a funded `StartAttempt`; DD-E10 rejects before the second intent reaches the review gate. | An intent cannot bypass review gating without a candidate or verified artifact. | Storage `TestRegressionAllReviewFindings/storage_blocks_direct_intent_to_awaiting_review` runs in the full suite; it is a storage-level equivalent, not the original controller assertion. |

The selected tests are the compatible preserved assertions only. All other
historical tests remain unchanged and are not represented as passing. Any
incompatibility is reported separately from current candidate suite results.