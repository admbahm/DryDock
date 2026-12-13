# DryDock I2 — Independent Correctness Review (Antigravity, 2026-12-13)

**I2 remains UNACCEPTED. M0/Linux runtime remains UNQUALIFIED. This report is a recommendation, not acceptance.**

## 1. Executive verdict

**NOT READY.** One new **CONFIRMED DEFECT** (F-1, attempt limit bypass) at the same trusted-internal-API level as the original five. All five original defects are **VERIFIED CORRECT FOR TESTED PATHS**. All existing suites pass. Two other findings need an owner decision (F-2, F-3).

## 2. Candidate identity and evidence integrity

| Item | Observed |
|---|---|
| Branch / HEAD | `feat/i2-persistent-control-plane` / `e44f9bd17ffdc4761c0c7a0312a627b1418e8bb3` |
| Review target | HEAD plus working tree (18 modified, 9 untracked paths), as stated in `docs/HANDOFF.md` |
| `candidate.sha256` (197 entries, root-relative) | 0 mismatches, before and after review |
| `i2-review-preparation-001/manifest.sha256` | 0 mismatches, before and after |
| `m0-001`–`m0-004` manifests | 0 mismatches, before and after |
| `original-focused/manifest.sha256` | `focused_review_test.go` maps to byte-identical `.go.txt` (`1b129bcb…`), as the record documents |
| `i2-remediation-001/source.sha256` | 1 mismatch: `docs/requirements-2026-12-08.md`. The review-prep record documents this as an intentional wording change; all runtime source and test files match |
| PRD SHA-256 | `a80aba5e…c326e7`, matches the authority hash |
| Working tree at end | Same as `working-tree.txt` (only difference: untracked directories are shown collapsed rather than with `--untracked-files=all`). No `zz*` overlay file exists in the tree |

**Requirement hierarchy:** the unchanged PRD, then amendment rev 3 with DD-E09 (whose explicit deltas control), then decisions. Traceability and the remediation report are claims, not authority. I found no conflict between authorities.

**Environment:** macOS 27.2.1 (26B131), darwin/arm64, Go 1.24.5, `GOTOOLCHAIN=local GOPROXY=off`. **Linux was not run.**

## 3. Requirement → verification matrix

| Requirement | Source | Verification | Disposition |
|---|---|---|---|
| Older intent cannot overwrite newer state or checkpoint | DD-E09 ¶1 | Code (`store.go` L939, intent `state_version` binding); `TestFocusedIntentOrdering`; late path leaves state unchanged | VERIFIED CORRECT FOR TESTED PATHS |
| Attempt count independent of settlements; resets impossible | DD-E09 ¶2, PRD §protocol/§finite execution | `TestFocusedZeroAttemptSettlement`, `TestAttemptReconciliationIgnoresZeroSettlement`; **PROBE-1 fails** | **CONFIRMED DEFECT (F-1)** |
| Overrun blocks task-wide reservations, execution and resume | DD-E09 ¶3 | `hasBudgetOverrunConn` in CommitIntent, ExplicitResume and the review gate; `TestFocusedOverrunResume` | VERIFIED CORRECT FOR TESTED PATHS |
| Reconciliation + completion charged once; conflicts fail closed | DD-E09 ¶4 | `TestFocusedReconcileBeforeLate`, `TestReconciledUsageConflictAndConcurrentLateCompletion` ×20 with race detector; PROBE-3 (reverse order: late then reconcile) | VERIFIED CORRECT FOR TESTED PATHS |
| Review needs inspection evidence bound to operation, candidate, task, revision and profile | DD-E09 ¶5 | `TestFocusedReviewBinding` (5 modes), `TestFocusedReviewOperationIdentity`, `TestReviewEvidenceBindings`; PROBE-2 | Binding: VERIFIED. Source of the evidence: **REQUIREMENT AMBIGUITY (F-2)** |
| Unknown usage: read-only review only; no reservations, resume or acceptance | DD-E09 ¶6 | `TestUnknownSettlementReviewAndSpendingGates`; code L648–663, L1665–1698; no ACCEPTED path exists | VERIFIED CORRECT FOR TESTED PATHS |
| Cross-task / old-revision rejection | DD-E09 ¶5, PRD | `TestFocusedReviewBinding` other_task, old_revision, completion_* | VERIFIED CORRECT FOR TESTED PATHS |
| Crash recovery: interrupted work marked inconclusive and blocked, explicit resume required | PRD §state | `crash_test.go`, preserved adversarial suite, PROBE-3 reopen and ReconcileInterrupted | VERIFIED CORRECT FOR TESTED PATHS |
| Schema v2 only; v1 rejected | decisions.md (owner pending) | PROBE-4 | Rejection VERIFIED; side effect: **F-3** |
| Power loss, disk full, full B1–B9 | PRD, WP-I2 | Not exercised | QUALIFICATION GAP |

## 4. The five original defects

All five permanent tests exercise the actual invariant: they assert persisted state, not just error return values. The suite results below were observed directly.

1. **Intent ordering:** completing A while supplying B's current version returns `ErrStaleState`. State and checkpoint remain B's. A late record leaves them unchanged. Structural: the intent stores the version it produced (L745), and completion requires it to equal the current version (L939). **Verified.**
2. **Zero-settlement attempts:** eligibility is `COUNT(*) FROM attempts` task-wide (L669), and attempt settlements are forced to 1 (L2200, L1472). **Verified for StartAttempt paths only. See F-1.**
3. **Overrun reconciliation:** overrun is derived from persisted `overrun_blocked` on any account. No API clears it. **Verified.**
4. **Exactly-once:** SETTLED reservations are skipped, and a differing late amount raises `ErrCompletionConflict` (L2190). Reconcile requires HELD_AMBIGUOUS. PROBE-3 confirms the reverse order also charges exactly once. **Verified.**
5. **Review binding:** the evidence must match operation, task, revision, the intent's `candidate_digest`, the profile digest and exactly one VERIFIED patch artifact (L2388–2410). **Verified.**

## 5. DD-E09 unknown settlement

Observed: unknown or omitted settlements are held as HELD_AMBIGUOUS with a USAGE_UNKNOWN finding, never treated as zero, and kept visible through `EvaluateDispatchGate`. Reservations, attempts and RUNNING are refused (`!readOnlyReview`). `review_evidence` cannot reserve resources or carry settlements (L649, L942). ExplicitResume is refused. ACCEPTED is rejected everywhere. **Verified for tested paths.** Unknown *inspection* outcomes: the gate requires `OutcomeSucceeded` plus `AllChecksPassed`, so anything else cannot pass.

## 6. Independent architectural findings

- **Transactions:** every mutator runs in `withImmediateTx` (a SQLite BEGIN IMMEDIATE transaction), so writers are serialized. Fault-injection rollback tests pass.
- **Structural vs. by convention:** version binding, overrun and attempt counting are structural. **Attempt *creation* depends on the caller following convention (F-1).** Purpose derivation trusts the caller-supplied `OperationType` string (L2135). Inspection evidence is caller-attested (F-2).
- **Liveness, not safety (UNVERIFIED CONCERN, fails closed):** USAGE_UNKNOWN findings on unreserved kinds (`amb-unres-*`) and findings from late held settlements have no resolution path in the API. ReconcileBudgetReservation resolves only `amb-<op>-<kind>`. A task could stay blocked permanently. I did not reproduce this.
- **Unverified concern:** `RecordLateCompletion` accepts a *current*, still-active operation. It records completion and settles, leaving the task RUNNING with an ACTIVE attempt that can no longer be completed normally. Not reproduced.
- Prior static concerns in HANDOFF (lease ordering, TMPDIR lock identity, hard-link sidecar, direct ParsedContract admission) were not re-examined: **UNVERIFIED**.

## 7. Regression and concurrency results (observed)

Run directory archived at `scratch/suite-run-1/`. I used the portable procedure from `docs/development.md` unchanged.

| Suite | Exit | Notes |
|---|---|---|
| current (contract, storage, controller, `-v`) | 0 | 101 `--- PASS`, 0 FAIL |
| preserved `TestIndependent*` via overlay | 0 | 29 PASS |
| `-race` on all three packages | 0 | ok ×3 |
| concurrency `-race -count=20` | 0 | ok |
| `go vet` | 0 | — |

## 8. Schema compatibility

v2-only behavior is observed. PROBE-4: a synthetic v1-labelled file gives `unsupported schema version 1 (supported: 2)`. **F-3: the rejected file's main bytes changed** (`main_file_unchanged=false`), most likely from the journal-mode setup that runs before validation. The decisions doc already says opening is "not promised side-effect-free". Even so, opening a real v1 ledger would modify the very evidence the owner asked to retain. There is no migration, and no requirement explicitly mandates one. **REQUIREMENT AMBIGUITY / owner decision**: new-database-only versus a migration or export design, and whether rejection must open the file read-only.

## 9. New findings and reproducible evidence

The probe source is [zz_independent_probe_test.go](file:///Users/adam/.gemini/antigravity-cli/brain/140f9853-f65f-4b1f-bb1b-522f6ba35d9f/scratch/probe/zz_independent_probe_test.go), applied via the overlay `scratch/probe/overlay.json`. Logs: `probe-run-2.txt` and `probe-run-3.txt` (run 1 failed only because of my fixture's invalid outcome class; I corrected the fixture and did not change any assertion's intent).

Reproduce:
```sh
GOTOOLCHAIN=local GOPROXY=off go test -count=1 -v -overlay <scratch>/probe/overlay.json -run '^TestProbe' ./internal/storage
```

### F-1 — CONFIRMED DEFECT: attempt limit bypass via attempt-less or terminated-attempt execution
- **Governing requirements:** DD-E09 ¶2 ("A started attempt counts against the authorized attempt limit"). PRD protocol: every message carries an `attempt_id`, and the controller issues an attempt lease. PRD finite execution: retry counts terminate work.
- **Expected:** once `max_local_attempts=2` is exhausted, no further resource-consuming RUNNING execution can be committed.
- **Observed:** after two FAILED attempts (control: a third `StartAttempt` returns `ErrBudgetExceeded`):
  - (a) `CommitIntent(NextState=RUNNING, worker_step, tool_calls reservation, StartAttempt=nil, AttemptID="")` succeeds. The completion also succeeds, and `tool_calls` worker_consumed goes 2→3.
  - (b) The same request with `AttemptID="a2"` (already FAILED) commits the task into RUNNING and holds a reservation. Its completion is rejected afterwards.
- **Root cause (code):** `store.go` L665–733 enforces the limit only when `StartAttempt != nil`. Nothing requires an attempt for a RUNNING or worker-purpose intent, and nothing requires an existing attempt to be ACTIVE. The controller's `CommitSeededIntent` (controller.go L98–107) checks only the state transition.
- **Scope:** synthetic trusted-API transition. I2 has no dispatch, so this is not a worker exploit. It is the same class as original defect 2.

### F-2 — REQUIREMENT AMBIGUITY: `review_evidence` self-attests passing checks
PROBE-2: with no inspection-typed operation anywhere in the history, a read-only `review_evidence` intent plus a completion carrying `AllChecksPassed=true` reaches **AWAITING_REVIEW** (L2390 explicitly allows `review_evidence`). The remediation report says this operation "does not execute checks", yet its own completion supplies the passing-check evidence, which is not linked to any persisted prior inspection. Whether this conflicts with DD-E09 ¶5–6 depends on the trusted-attestation model the owner intends. It is not inflated to a defect.

### F-3 — see §8.

## 10. Remaining risks and qualification gaps
- No Linux run, no runtime or image qualification, no workers, no inspector or check executor. Power-loss and disk-full faults are not exercised. B1–B9 coverage is not established. The liveness concerns in §6 are unreproduced. The Issue #1 transfer uncertainty is unchanged.
- The original separate I2 authorization amendment is still unavailable.

## 11. Final repository integrity
All candidate, review-prep and m0 manifests: 0 mismatches after review. Working-tree status matches the recorded inventory. I made no edits to source, tests, docs or evidence, and made no commits. All probes and logs exist only under the artifact `scratch/` directory, plus disposable `t.TempDir()` databases.

## 12. Recommended disposition
**NOT READY — a confirmed correctness defect remains (F-1).** The owner decisions F-2 (attestation source for review readiness) and F-3 (schema policy and side-effect-free rejection) should be resolved before the next review. Remediating these is outside this review's authority. Stopping at the review gate.
