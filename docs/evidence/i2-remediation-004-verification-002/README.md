# Remediation 004 • macOS Verification 002 • STOPPED

**FAIL at Schedule 3, release/commit, during subprocess cleanup.** One Codex
implementation-side verification on 19 December 2026. No retry. This was a
test-helper failure. It does not establish a production ownership defect or
a successful handoff suite. Remediation 004 remains unaccepted, #22 open,
Q02 suspended, I2 UNACCEPTED and M0 UNQUALIFIED.

## Identity and procedure

HEAD 5102d99b7a88d806c5bd24af25f88aacdfae3c22, branch feat/i2-persistent-control-plane.
Initial tracked diff SHA-256 51319b2c4683547de0bd85dd927411086551299eac46b05569bab51d41cfa5f2.
Corrected tracked diff SHA-256 09fbdf55dbcfaf71cd7ee715a9d8fde38a32108b51c225d2e1b08e26930c074d.
Only internal/storage/ownership_test.go changed in this follow-up. See
[incremental.diff](incremental.diff), the starting file and both full diffs.
Production and all unrelated inputs in before.sha256 were checked again at stop,
excluding the intentionally changed test. Original packets are untouched.

The runner was invoked once via python3 -B from the repository root with
the packet staged in the local DryDockUpdate workspace. See frozen.sha256,
acceptance.md, expected.json, executions.jsonl, selection.jsonl and binaries.tsv.
The raw log of each command has its own digest in the execution ledger.
The working location was copied into the repository after cleanup. Scratch paths
in raw records are historical. Verify manifest.sha256 and frozen.sha256 here,
source.sha256 from the candidate root. Do not execute the runner again.

## Outcomes and finding disposition

| Check | Result | Evidence and limits |
|---|---|---|
| F-05 provenance, F-06 compile | PASS for this build | Offline Go 1.24.5 darwin/arm64, APFS. Module verification, inventory, formatting and diff checks passed. The corrected exact private-error text check compiled. The close cases did not execute. |
| Observer and Schedule 1 | PASS | observers.log and focused-1.log. Four observer cases and the pre-opened observer regression passed. F-04 absolute helper invocation exercised. |
| Schedule 2 | PASS | focused-2.log and focused-3.log. Separate-process and same-process checks passed. |
| Schedule 3 | FAIL | focused-4.log. Only release/commit started. The transfer barrier and post-successor stale-handle denial were logged. The state comparison passed before cleanup failed at ownership_test.go:917. F-02 and F-03 have partial evidence only. |
| F-07 and F-08 | Applied | The runner recorded exact expected, started and passed sets. First four invocations matched, fifth failed. No nested output directory. |
| F-01 | Partial | Raw results retained through first failure. Q01, 20 repetitions, ten compatible independent assertions, full suites, race, coverage and vet NOT RUN. The copied independent-assertions.md describes planned compatibility, not observed results. The eleven incompatible cases remain excluded. |
| Cleanup | Child exit failed, outer cleanup verified | Wait reported signal killed. No matching process or fixture remained at final check. Scratch removed. See cleanup.txt. |

The harness uses exec.CommandContext at line 894 with a context whose cancel
is deferred at line 976. The helper sends close and waits in t.Cleanup at
lines 913–921. The deferred cancellation runs before that cleanup, and Go
also cancels t.Context before test cleanups. This is consistent with the
killed child. The signal sender was not independently recorded. A later
authorized test-only correction should provide bounded graceful shutdown
and reap the helper before cancellation without weakening the exit check.

Rollback command failure, exhaustive individual observer denial, Linux,
formal qualification, later schedules, infrastructure, workers and providers
were outside this run. No correction after the stop. Return for owner review.
