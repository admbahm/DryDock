# Linux Q01 001 acceptance plan
Scope is one ordinary account, trusted processes and disposable local ext4 files on the designated x86_64 guest. Use Go 1.24.5 offline on macOS to build and execute the verified static test binary on Linux. Only test overlays may differ from the committed package. No dependency installation.

| Check | Required observation |
|---|---|
| Identity | Known SSH host, expected guest/account, Linux amd64, local writable ext4, non-root, assertions on, matching transfer hashes and test names |
| Original replay | All 10 synchronized contests denied, unchanged main/WAL snapshots and active writable owner with one QUEUED v1 event, integrity and foreign keys OK, close and killed-owner successors, children accounted for |
| Permanent regression | 16 passing subtests across two roots, four aliases including cross-directory hard links, close and SIGKILL. Both lease and store reject, observer read-only, main preserved, successor reads and writes, same-process contention and integrity checks pass |
| Independent probes | Both 003 tests pass. Require intent and completion, checkpoint invocation, observer and contender close without losing exclusion, rejection of directory, invalidation on replacement |
| Supplemental | New ledger and diagnostic sidecar private, actual Linux OFD write lock on byte zero observed on ledger descriptor, nonempty WAL truncated with zero busy result, lease still held, integrity passes |
| Cleanup | Reap children, no matching binary processes or temporary fixtures, remove only isolated guest directory, verify absence |

Stop on first required failure or inconclusive result. Contradictory behavior is FAIL. Missing prerequisites, skipped assertions, ambiguous results or incomplete cleanup are INCONCLUSIVE. PASS requires every check. No claims about WAL name equivalence, Q02 fencing, Q03, full Linux qualification or runtime isolation.
