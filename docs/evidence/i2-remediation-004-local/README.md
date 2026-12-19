# I2 Remediation 004 — local implementation evidence

**Disposition: implementation candidate ready for independent review. This is not a Q02 qualification result.** Formal Q02 remains suspended; I2 remains **UNACCEPTED** and M0 remains **UNQUALIFIED**. No owner acceptance, integration, or Q02 resumption is implied.

## Candidate and scope

- Repository: `admbahm/DryDock`; branch `feat/i2-persistent-control-plane`.
- Baseline `HEAD`: `5102d99b7a88d806c5bd24af25f88aacdfae3c22`; parent `db741204176f5ef0f8bdec17152531152bf897b5`.
- The implementation under review is that baseline plus the six uncommitted tracked-file changes listed in the final tree status. No commit was created.
- Approved decision: Alternative 3 in `docs/decisions.md`, section **I2 Remediation 004**. Primary defect #22 blocks #11 and #9.
- Scope was storage authority, fixture compatibility, focused local macOS regression tests, and this new evidence record. No runtime worker, provider, container, migration, infrastructure, Linux, or formal campaign work occurred.

The Q02 disposition states the failure candidate was `db741204176f5ef0f8bdec17152531152bf897b5`. Both preserved failure packets were checked without modification: Q02 001 manifest SHA-256 `5da232b7af91e925699162d562ead3910c50a1e8adc78295baf88a82b06bd742`; Q02 002 manifest SHA-256 `88301461d4ad97efab0bc8ba8f9c8243a458b159d2038419e57a82c5819155fd`. Their `manifest.sha256` and `frozen.sha256` checks passed, and every `source.sha256` entry matched the `db741204` Git tree. The original Q02 overlays and failure reports were not run or edited. No new overlay was used; the permanent test additions are included in this record's `source.sha256`.

## Implementation

- `Open` and `OpenReadOnly` are now always read-only observers. They use SQLite URI `mode=ro`, do not infer authority from an ownership snapshot, and do not create or initialize missing ledgers. `OpenOwned` is the explicit exclusive-owner path and the only supported initialization path.
- Every protected transaction begins by taking a lease read guard, rechecking active ownership against the current database inode, and holding the guard across connection acquisition, `BEGIN IMMEDIATE`, callback execution, and commit or rollback. The guard is released only after the pinned connection is closed. If SQL rollback fails, the connection is marked bad so it is discarded rather than returned to the pool unresolved.
- Lease release takes the exclusive side of the same RW mutex. `Store.Close` first closes the database pool, then releases its lease; a successor cannot acquire while a guarded transaction is pending. The Q01 inode-keyed OFD protocol is unchanged. The ownership probe is diagnostic only.
- Production write paths were enumerated: schema initialization in `open.go`; the inspection recorder in `inspection.go`; and admission, intent, completion, late completion, recovery, reservation reconciliation, resume, cleanup reconciliation, finding, and artifact recording in `store.go`. All 12 production call sites converge on `withImmediateTx`. Connection-local/WAL configuration during `OpenOwned` occurs while its exclusive lease is active and before the Store/lease is returned to callers.
- The optional `openObserver` barrier is private and used only to establish deterministic test ordering. Public `Open` passes no barrier; the shared observer path and the unchanged storage behavior after the barrier are what the overlap tests exercise.

## Fixture compatibility mapping

- The shared mutating storage fixture now opens with `OpenOwned`; its ordinary reads and mutations remain under one explicit owner.
- Tests that need a second handle now open an observer. The former independent-writer assertions are split: the observer reads current owner state and is denied with `ErrOwnershipRequired`; the owner still demonstrates stale-version rejection and the global single-active-attempt invariant.
- Recovery fixtures now close the synthetic-work seeder and open a new `OpenOwned` successor before `ReconcileInterrupted`. This preserves the prior-session recovery assertion without an unleased writer or a second lease over a live store.
- Unsupported-schema setup that legitimately mutates a synthetic ledger uses an owner; observer-specific and unsupported-file checks remain observers and preserve the original bytes/sidecars.
- The preserved Q02 002 overlay assumed `Open` produced a writable unleased handle. It was left unchanged and not run against the new contract. The permanent replacement performs the same otherwise-valid `CommitIntent` through a pre-opened same-process observer and a separate-process observer, expects `ErrOwnershipRequired`, compares every application table before and after, then proves the same request succeeds through the legitimate owner.
- No assertion was removed or weakened. The changed expectation for an unleased handle is now ownership denial; the owner path retains the underlying attempt/state invariant assertions.

## Frozen acceptance results

The matrix in `acceptance.md` was recorded before behavioral test execution. Results below apply only to the observed local macOS/APFS environment and these test schedules.

| Criterion | Result | Evidence |
|---|---|---|
| Observer creation and read-only behavior | **Pass** | Missing `Open` and `OpenReadOnly` paths and their `-wal`, `-shm`, and lock sidecars remained absent. Explicit `OpenOwned` initialized schema v2; both observer APIs read a closed ledger and rejected a valid `CommitIntent` with `ErrOwnershipRequired`. The central transaction helper rejected observers before running its callback. |
| Schedule 1 — pre-opened observer and exclusive owner | **Pass** | A queued v1 target had no attempts, intents, completions, reservations, or findings. Same-process and synchronized child-process observers were opened before ownership; after acquisition they observed the lock and were denied. Full application-table snapshots compared equal. A separate-inode authorized control succeeded, the owner remained active, and the same target intent succeeded through the owner as `RUNNING` v2. |
| Schedule 2 — ownership acquired during observer `Open` | **Pass** | Same-process and separate-process barriers acknowledged the observer after schema preflight and before SQLite connection setup. The owner acquired ownership and committed a separate matched write while the observer was paused. After resuming, each observer was read-only, saw current data, and could not mutate an otherwise eligible queued target; target snapshots remained equal. |
| Schedule 3 — transaction, release, close, and successor | **Pass** | Four synchronized cases covered pending commit and injected rollback with both `OwnershipLease.Release` and `Store.Close`. Contenders received `ErrControllerOwned` while transfer was pending. Commit persisted atomically; rollback left no intent, attempt, completion, or reservation. Release/close completed after resolution; the stale handle was denied; the successor acquired and performed an authorized admission. Integrity and foreign-key checks passed. |
| Q01 ownership identity regression | **Pass (macOS only)** | Preserved `TestOwnershipIdentity` ran all 16 subtests: shared/distinct `TMPDIR`, absolute/relative paths, symlink/hard-link aliases, and normal close/process death. Contention was rejected and successors acquired after release/death. This is not Linux locking evidence. |
| Existing contract, storage, controller and DD-E09/DD-E10 regressions | **Pass (local suites)** | Full non-race suites and race-enabled coverage suites passed. Controller B6 crash-helper unit tests ran; these are trusted test-binary helpers, not workers or a campaign. |

Each synchronized Remediation 004 schedule (`TestPreopenedObserversCannotMutateDuringOwnership`, `TestOwnershipAcquiredDuringObserverOpenInOtherProcess`, `TestOwnershipAcquiredDuringObserverOpen`, and all four subtests of `TestOwnershipLeaseSpansTransactionResolution`) then passed **five additional fresh-process/fresh-ledger repetitions**. The first verbose runs confirmed each intended test and subtest executed.

## Environment and exact checks

- Local environment: macOS `27.2.1` (build `26B131`), Darwin kernel `27.2.0`, `arm64`; 14 logical CPUs and 36 GiB memory. The repository volume is APFS on the local Data volume, mounted journaled and not read-only; `df` reported about 332 GiB available for the test filesystem at inspection. This says nothing about the supported Linux environment.
- Go `1.24.5 darwin/arm64`; dependency `modernc.org/sqlite v1.38.2`. Existing modules verified with `GOPROXY=off GOSUMDB=off go mod verify`; no dependency installation or network resolution was used. `GOCACHE` was isolated under the session's disposable scratch directory.
- Compile-only: `GOPROXY=off GOSUMDB=off GOCACHE=$SCRATCH/go-build-remediation-004 go test -run '^$' ./internal/contract ./internal/storage ./internal/controller` — exit 0.
- Non-race test binaries were built offline with `go test -c`, then invoked directly with `-test.failfast -test.count=1`. The full `contract`, `storage`, and `controller` suites each exited 0. Targeted verbose invocations exercised observer open, schedules 1–3, and Q01 identity. Binary SHA-256 before/after use was identical:

| Test binary | SHA-256 |
|---|---|
| `contract.test` | `2fd0af7ca2afe42345522317042a9c3f4837f78e0bddfc91df81bae23dcebd80` |
| `storage.test` | `ec84d935493c7d83c268da8ab13b97f88d93ba87e54fc2d20b602996adcbd988` |
| `controller.test` | `272230e14f74fd1e3652a383c2f38d242d951c072462d9ec26826ef368e9ae79` |

- Synchronized repetitions used those same binaries, each test invoked sequentially five times with `-test.failfast -test.count=1`; the shell stopped on any nonzero result. All 20 invocations exited 0.
- Race/coverage binaries were built with `go test -race -cover -c`, verified by SHA-256 before and after use, and run sequentially with `-test.failfast -test.count=1`. Results: contract `75.5%`, storage `72.5%`, controller `78.3%`; exit 0 for each and no race report.

| Race/coverage binary | SHA-256 | Coverage profile SHA-256 |
|---|---|---|
| `contract.test` | `6b64add6d4ea80684cd38cf994ad096ea47204344426326e265aa78a3e0a9b04` | `acf60f7fbd84a59d8b30197c1c07951da2073d090964f689f190d2cadf62dac9` |
| `storage.test` | `25cb5841fffdba06c52314d59445b7f7f3d09d82a91720af45472cc8ec27eae7` | `78c535dfa5a94c3beaa8914dc56d8694881e66e849774ff46e9d5eb95392fffd` |
| `controller.test` | `cf585e9ee23120fb734c2ab6ff59e9cd3a5519c5fa563856a7369f348a5dd14f` | `573ca59aa16afed0a2e8d3fcacd597c9bd1835d0cde8981d2eb10e3b5b5481eb` |

- `GOPROXY=off GOSUMDB=off GOCACHE=$SCRATCH/go-build-remediation-004 go vet ./...` — exit 0. `gofmt -d` on all six changed Go files was empty. `git diff --check` and staged-diff check passed.
- Both Q02 packet `manifest.sha256` and `frozen.sha256` checks passed after testing; source hashes matched `db741204`. No historical evidence, packet, `AGENTS.md`, or `HANDOFF.md` was modified.

## Cleanup, limitations, and disposition

All ledgers and filesystem fixtures used `t.TempDir`; subprocess tests used explicit pipes and `Wait`/reap paths. No worker, provider, external host, container, or persistent infrastructure resource was started. Test binaries, coverage profiles, and the isolated build cache were kept only in the session's disposable scratch directory, not in this evidence directory. Terminal process status showed no remaining session process.

Not verified by this work: Linux behavior; formal Q02 resumption or schedules 4–5; Q03/Q07; power-loss durability; owner acceptance; provider/worker execution; independent inspector behavior outside existing unit tests; and individual observer-denial calls for every mutator (all 12 production transaction call sites were statically mapped to the common gate, while direct denial tests cover `CommitIntent`, `AdmitContract`, and the central helper). The SQL rollback-command-failure/connection-discard branch was not fault-injected. APFS/macOS results cannot establish Linux OFD locking or filesystem behavior.

The first compile-only attempt found a test-source assignment typo before any behavioral test executed; it was corrected, and the compile-only gate then passed. This is disclosed as an implementation build correction, not a behavioral test result. The current `HANDOFF.md` still contains its pre-authorization wording; the latest scoped owner authorization supersedes it for this implementation, and this task did not alter the handoff.

**Recommendation:** ready for independent Antigravity implementation review. Do not resume Q02 or treat #11/#9 as cleared until independent review and a separate owner disposition/authorization. The prior Q02 001 INCONCLUSIVE and 002 FAIL remain historical outcomes; this local report does not replace them.