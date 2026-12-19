## Test-only correction summary

Only `internal/storage/ownership_test.go` is authorized for source changes. The
two production files remain outside this diff. The raw
`ownership_test-from-head.diff` records the final file diff against `HEAD`; it
includes the previously existing Remediation 004 candidate changes as well as
this follow-up. At task start, the candidate's initial file hash was
`cb542ea02630497f824a64e7bf28d77ea64285bcad80fa0ebeaf0d068936dbc3` as recorded
in the original local packet's `source.sha256`. The final file hash is recorded
in `source-hashes.txt`.

Follow-up corrections made:

1. Replaced the Schedule 3 tautological post-successor check. After a new owner
   opens, the test snapshots the successor's task, all protected table rows,
   event/intent/completion/attempt/reservation/finding counts and budget totals;
   calls `CommitIntent` through the stale old handle; requires
   `ErrOwnershipRequired`; and compares the same successor snapshot afterward.
   It then requires a valid successor admission and database integrity. This is
   exercised for release/close and transaction commit/rollback combinations.
2. Removed the 100 ms delay as ordering evidence. The release case acknowledges
   a queued exclusive lease writer by a failed `TryRLock` while the test
   transaction is paused at `before_commit`. The close case observes
   `sql.ErrDBClosed` on the closed database pool before releasing the transaction
   barrier. A synchronized child process probes ownership before and during the
   pending transfer, and probes acquisition after transfer. Short polling
   intervals and contexts only bound waits. The test does not claim that a child
   transaction or cross-process transfer queue was exercised.
3. Added a reusable helper that resolves `os.Executable`, requires an absolute
   path, and uses that path for the ownership test-binary subprocesses, including
   the Schedule 1 helper.
4. Added a child contender protocol with explicit ready, request and result
   messages; the test checks and logs clean child termination.

Directly observed versus inferred synchronization is separately recorded in
`acceptance.md`. No production implementation change was made.