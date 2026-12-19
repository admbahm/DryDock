# Q02 macOS requalification • plan review 1

**Suspended. No execution authorized.** Codex prepared this proposal for Antigravity. The [committed assignment](../q02-assignment.md) governs all five schedules. This package adds proposed selections and evidence rules. Any unresolved conflict goes to the owner before a build.

| Baseline | Pin |
| --- | --- |
| Branch | `feat/i2-persistent-control-plane` |
| Commit | `ecfc0e5004d780156f4c25be1798c59a1641cd08` |
| Tree | `cf0cef6039ac9cb0ff062deecfc6cd9eac29bc13` |
| Parent | `381993d0f6e026738cec5c05a833669e838a8751` |
| Assignment SHA-256 | `a31910d4c9206653d04c5dded6dfcb31388d8f6b34733e7e9468f1544b81fbf5` |

The owner accepted the Remediation 005 administrative closeout. The accepted implementation work in [004](../evidence/i2-remediation-004-disposition.md) and [005](../evidence/i2-remediation-005-disposition.md) earns no formal Q02 credit. Q01 remains accepted on its own candidate. [Q02 macOS 001](../evidence/i2-macos-q02-001/README.md) remains INCONCLUSIVE and [002](../evidence/i2-macos-q02-002/README.md) remains FAIL. Schedule 5 has no formal result. I2 remains UNACCEPTED and M0 UNQUALIFIED.

## Decision sequence

1. Antigravity reviews this plan, [proposed selections](expected.json), [evidence rules](evidence.md) and candidate pins. The names are proposed for a future test-only overlay. There is no harness or execution evidence in this package.
2. Obtain separate owner authority to prepare the actual harness. Reconcile any revisions against this plan. Freeze the exact harness, overlay, commands, expected results, helper roles, controls, timeouts and evidence checklist. Require independent review of those actual artifacts and resolution of findings.
3. Only a separate owner authorization tied to the candidate and reviewed inputs may start one macOS attempt. Reconfirm the next unused identifier then. Create no attempt directory at planning time. No Linux activity, infrastructure, providers, workers, live data, migration, production changes or issue changes.
4. Review resulting evidence independently before owner disposition. Linux confirmation requires separate authority after macOS disposition. #22 concerns S1–3, #23 concerns S5, #11 requires the full platform campaign and #9 retains its I2 gates. No automatic closure.

## Proposed case matrix

Follow the assignment's schedule-specific criteria in full. Run serially in the order in expected.json. Five parents and thirteen subtests are proposed. Each case gets fresh synthetic v2 ledgers on local APFS. Use acknowledged events and bounded waits. A deadline protects liveness and cannot prove ordering. Capture the [common evidence](evidence.md) per case.

### S1 · Pre-existing observers

Exercise both same-process and separate-process observers, each opened before acquisition. Use the same eligible request on a matched control ledger with a **different inode**. Never occupy the contested ledger's only active-attempt slot with a control. Record the actual request, revision, expected state/version, attempt authority and explicit two-resource reservations. Require QUEUED v1, zero active attempts, intents and reservations before contention.

Record READY with identity before the owner acquires, confirm the live lease and held probe, then acknowledge the write request. Require ErrOwnershipRequired and identical pre/post rows for each observer. Verify the matched control and the contested owner's later authorized write both reach RUNNING v2 with one active attempt, one intent and two reservations. Confirm no competing event. A failed control or unrelated rejection cannot demonstrate fencing.

### S2 · Observer open overlap

Prove both process arrangements using the existing observer hook after preflight and before connection. Require PRECONNECT, then acknowledged owner acquisition and valid write, then continue. The resumed observer must read the new state, report read-only and have no lease. Use a distinct eligible admission for the denied operation with a positive control on a matched fixture. Baseline the denial **after** the owner's authorized change. Require ErrOwnershipRequired, no initialization by the observer and identical rows across denial. No Q03 credit.

### S3 · Mutation and ownership transfer

Cross Release and Store.Close with commit and controlled rollback. Pause at before_commit. Retain the separate contender's first ownership denial, the transfer request, the release writer or closed-pool observation with live context, a pending-transfer check and the second denial. Require ErrControllerOwned for both. Distinguish failed TryRLock and the pinned Go closed-pool error from inference about internal waiting. Do not infer ordering from the order in which two result channels are read.

Record resolution, transfer completion and the contender's subsequent successful acquisition and release. Establish a distinct successor session before the stale call. Require ErrOwnershipRequired and unchanged full successor snapshots, then a valid successor admission. Commit must persist exactly the intended RUNNING v2 transition and funded records. Rollback must retain QUEUED v1 with no partial writes. Record associated errors and ledger deltas. This does not exercise SQL rollback-command failure. Gracefully close and reap helpers before context cancellation.

### S4 · Live work and confirmed death

Use two distinct fixtures with identical funded RUNNING work, an active attempt, open intent and active reservations. No worker runs. In the live case require owner readiness and unchanged state separately across competitor acquisition (ErrControllerOwned), observer recovery (ErrOwnershipRequired) and live owner self-recovery (ErrLiveWorkActive). Retain evidence that the same owner remained active throughout.

In the death case the only expected abnormal exit is the designated disposable owner helper in the committed assignment. Require its recorded readiness, committed state and OS wait status confirming SIGKILL before successor acquisition. A timeout, missing child or generic exit code cannot substitute. Preserve original and successor session IDs. Require the interrupted attempt to become INCONCLUSIVE, the task BLOCKED with cleanup required, and active reservations HELD_AMBIGUOUS. Retain the report, cleanup finding and recovery event. The attempt's domain state is distinct from the qualification verdict.

Proposed allowed accounting branch: late settlement. Repeat recovery to check stable effects, then record known usage for the original operation and repeat the identical settlement. Compare each resource's balances and reservations before and after. Require one effective charge, no duplicate completion, event, finding or replay, and no unauthorized task advance. A repeated report may still list unfinished work. Judge persisted effects. Freeze exact expected per-resource amounts and events during harness review. These predeclared idempotence checks never authorize a retry after a failed observation.

### S5 · Diagnostic integrity

Retain the assignment's normal control and two independent disposable target cases, sentinel and ledger. Require the normal 0600 diagnostic record and valid ledger. For each protected target retain identity, link count, length, digest, returned error, ledger rows and SQLite checks at the committed checkpoints. Record both public acquisition outcomes against the accepted #23 fail-closed policy. Preserve the byte comparison before fixture cleanup or subsequent ledger access can confound it. Compare SQLite results on the fixture ledger only. Any target damage is FAIL. Missing identity, baseline or comparison evidence is INCONCLUSIVE. Existing implementation tests cannot satisfy this schedule.

## Verdict and stopping

PASS requires every stipulated observation, valid controls, exact selections, evidence reconciliation and verified cleanup. Direct contradiction of an invariant is FAIL. Setup failure, unsuccessful control, missing or ambiguous proof, skipped check, unexplained drift or incomplete cleanup is INCONCLUSIVE unless a FAIL has already been established. Stop at the first required FAIL or INCONCLUSIVE, preserve its raw record, perform safe cleanup only, seal what exists and return to the owner. Mark all remaining cases NOT RUN. Never mask an earlier FAIL with cleanup uncertainty. No repair, fallback, retry or later schedule without fresh owner authority.
