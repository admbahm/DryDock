# I2 Remediation 004 — independent review and owner disposition

**19 December 2026 · Implementation accepted within bounded scope; Q02 remains suspended.**
On `feat/i2-persistent-control-plane` at base `5102d99b7a88d806c5bd24af25f88aacdfae3c22`
(parent `db741204176f5ef0f8bdec17152531152bf897b5`), the owner accepted Antigravity's
*Independent I2 Remediation 004 Review 003* (**PASS**), Codex's bounded test-helper
cleanup correction, [Verification 003](i2-remediation-004-verification-003/README.md)
as valid macOS implementation verification, and I2 Remediation 004 within its approved
implementation scope.

**This acceptance is implementation-level only.** It does **not** constitute formal Q02
qualification, Linux verification, I2 acceptance, or M0 qualification.
**I2 remains UNACCEPTED. M0 remains UNQUALIFIED.** [Defect #22](https://github.com/admbahm/DryDock/issues/22),
[Q02 #11](https://github.com/admbahm/DryDock/issues/11), and
[tracker #9](https://github.com/admbahm/DryDock/issues/9) remain **OPEN**.
[Q01 #10](https://github.com/admbahm/DryDock/issues/10) and
[defect #20](https://github.com/admbahm/DryDock/issues/20) remain **CLOSED**;
[Q01 acceptance](i2-linux-q01-001-disposition.md) stands.

---

## 1. Original defect, historical Q02 outcomes, and approved architecture

- **Defect #22:** On `db741204176f5ef0f8bdec17152531152bf897b5`, a previously opened
  unleased `storage.Open` handle committed a protected `CommitIntent` (`QUEUED v1 -> RUNNING v2`,
  new active attempt, intent, two reservations, and an event under the competing store
  session) while another process held exclusive ownership via `OpenOwned`.
- **Preserved historical Q02 records (unchanged):**
  - [Q02 macOS 001](i2-macos-q02-001/README.md) — **INCONCLUSIVE** (control occupied
    the single global active-attempt slot; manifest SHA-256
    `5da232b7af91e925699162d562ead3910c50a1e8adc78295baf88a82b06bd742`).
  - [Q02 macOS 002](i2-macos-q02-002/README.md) — **FAIL** at Schedule 1 (manifest SHA-256
    `88301461d4ad97efab0bc8ba8f9c8243a458b159d2038419e57a82c5819155fd`).
  - See [Q02 disposition](i2-macos-q02-disposition.md).
- **Approved architecture ([Alternative 3](../decisions.md#i2-remediation-004)):**
  1. Unleased handles (`Open`, `OpenReadOnly`) are read-only observers (`mode=ro`) of
     compatible existing v2 ledgers and never create or initialize databases.
  2. Creation, initialization, and every protected mutation require explicit exclusive
     ownership (`OpenOwned`).
  3. Exclusive ownership is held via `OwnershipLease` `RWMutex` read guard across
     `withImmediateTx` through `COMMIT`/`ROLLBACK` and connection closure; `Release()`
     and `Store.Close()` serialize with pending transactions before handoff.
  4. DD-E09, DD-E10, Q01 inode-keyed OFD identity, and immutable historical evidence
     remain mandatory.

---

## 2. Implementation, verification attempts, and review history

- **Junie implementation (`4a7a23cf...`):** Implemented Alternative 3 in
  `internal/storage/open.go` (`b05e4f12...`) and `internal/storage/ownership.go`
  (`3362d0cd...`), added permanent observer and Schedule 1–3 regressions in
  `internal/storage/ownership_test.go`, and adapted mutating fixtures in
  `store_test.go`, `review002_test.go`, and `correctness_test.go` without weakening
  assertions. Recorded summary in [i2-remediation-004-local](i2-remediation-004-local/README.md)
  (manifest SHA-256 `012e1478b112724259050a9e3d3fd9eb038b01815b50a72a9f76ac375557ea6d`).
- **Independent Review 001 (Antigravity):** Returned **ADDITIONAL VERIFICATION REQUIRED**
  — production code sound; raised `F-01` (BLOCKER: missing raw logs/independent assertions),
  `F-02` (MAJOR: vacuous post-successor stale-handle check in Schedule 3), and
  `F-03`–`F-05` (MINOR).
- **Verification 001 (Junie, stopped historical record):**
  [i2-remediation-004-verification-001](i2-remediation-004-verification-001/README.md)
  (manifest SHA-256 `98af3889eb64355e5169e9974bfe4292a2e60910a7bb3811e75324a1a0d0e07d`).
  Stopped at the first required compilation gate (`undefined: sql.ErrDBClosed` at
  `ownership_test.go:954`). Independent Review 002 returned
  **READY FOR NEW TEST-ONLY CORRECTION AND VERIFICATION** and added `F-06` (BLOCKER,
  test-source only), `F-07` (MINOR, runner skip/empty guard), and `F-08` (MINOR, nested
  empty directory in `verification-001`).
- **Verification 002 (Codex, stopped historical record):**
  [i2-remediation-004-verification-002](i2-remediation-004-verification-002/README.md)
  (manifest SHA-256 `eb6c970ee7588b0ad423dca6a4be1b5d6beaed8aeccbdea670283f4cef386007`,
  diff SHA-256 `09fbdf55dbcfaf71cd7ee715a9d8fde38a32108b51c225d2e1b08e26930c074d`).
  Compiled and passed observer/Schedule 1/Schedule 2 checks, then stopped at Schedule 3
  `release/commit` when the child contender exited via `signal: killed` during cleanup.
  Deferred `cancel()` running before `t.Cleanup` (with Go also canceling `t.Context()`
  before test cleanups) is the strongly supported explanation for the killed child,
  distinguished from directly observed signal-sender telemetry (which was not recorded).
- **Codex test-helper cleanup correction & Verification 003:**
  Under separate owner authorization, Codex modified only `internal/storage/ownership_test.go`
  (11 net lines in `incremental.diff`, returning `(probe, stop)` from
  `startOwnershipTransferContender` and deferring `stopContender()` after `defer cancel()`
  so graceful `"close"` and `cmd.Wait()` run before context cancellation, with `stop()`
  also invoked on readiness failure). Production files remained byte-identical.
  [Verification 003](i2-remediation-004-verification-003/README.md) ran once on
  macOS 27.2.1 (`Darwin 27.2.0 arm64`, APFS, Go 1.24.5, offline): 59/59 commands exit 0,
  35/35 exact test selections with zero skips, 10/10 binaries verified at build/before/after,
  32/32 clean Schedule 3 child exits, 20/20 scheduled repetitions, 10 compatible independent
  assertions via overlay, full + race suites (`75.5%` contract, `72.5%` storage, `78.3%`
  controller, zero data races), `go vet`, and clean teardown.
- **Independent Review 003 (Antigravity):** Returned **PASS** with zero new findings.

---

## 3. Reviewed candidate and evidence identities

The independently reviewed candidate was verified over base `5102d99b7a88d806c5bd24af25f88aacdfae3c22`
(`feat/i2-persistent-control-plane`, implementation diff SHA-256 `0b52ada8...`) before the
authorized selective local closeout commit. Resolve the resulting local closeout commit
reproducibly with `git log -1 --format=%H -- docs/evidence/i2-remediation-004-disposition.md`
(distinct from the historical uncommitted candidate reviewed in Verification 003).

| Artifact | SHA-256 |
| --- | --- |
| Pre-administration implementation diff (`git diff --binary HEAD`) | `0b52ada8eebe6444f2ca4da64c0719ab29b3b78be2199870d5ed50b0f62bbf7b` |
| `internal/storage/open.go` | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` |
| `internal/storage/ownership.go` | `3362d0cd07ee635d58a314de22ab39238b256b22c0248d7768d4b067a331a23d` |
| `internal/storage/ownership_test.go` | `6e9f747218261b8834ffd88ace5cc3e0af62effb78515f557a120683f3c39b07` |
| `internal/storage/store_test.go` | `de3f6653d0d14b408e267b1d81229a2437ec55b15293a73bbe9d25777de06c69` |
| `internal/storage/review002_test.go` | `737670ef3d3b169d4aa4bcecde7729b3f83915c2c1a4fc11f83e53d512e3f953` |
| `internal/storage/correctness_test.go` | `79eef2ac64ef6a4fe875dec38c76432d35740729b0c3e1b528247083574596c3` |
| `i2-remediation-004-verification-003/manifest.sha256` (89 entries) | `99f3d83fe97f31538e0ee319bbeb6cc78223aef790a66213e6a3889ea7144bd2` |
| `i2-remediation-004-verification-003/frozen.sha256` (15 entries) | `cafa25c2996ede682c90222f1695558be2e01b8f5bd7f032fe2ee8d590604263` |

---

## 4. Independent review finding dispositions (F-01 through F-08)

| ID | Severity | Disposition (Review 003 / Owner Accepted) |
| --- | --- | --- |
| F-01 | BLOCKER | **RESOLVED** — Complete 89-file packet with raw logs, selections, binaries, dependencies, coverage, and 10 compatible independent assertions; stopped 001/002 preserved separately. |
| F-02 | MAJOR | **RESOLVED** — Schedule 3 snapshots successor before/after stale-handle call (`ErrOwnershipRequired`, unchanged state) across all 4 `{release,close} x {commit,rollback}` cases. |
| F-03 | MINOR | **RESOLVED WITH DOCUMENTED LIMITATION** — Deterministic `waitForQueuedLeaseWriter`/`waitForStoreClosed` + separate-process contender (32/32 clean exits); `close` barrier observes pool-closed state rather than internal `db.Close` wait. |
| F-04 | MINOR | **RESOLVED** — `ownershipTestExecutable(t)` resolves and verifies absolute `os.Executable()` across Q01 and Schedules 1–3. |
| F-05 | MINOR | **RESOLVED** — Full 21-file `source.sha256` (incl. `preflight_test.go`), module/dependency inventories, and build/before/after binary hashes. |
| F-06 | BLOCKER | **RESOLVED WITH DOCUMENTED LIMITATION** — Closed-pool check matches Go 1.24.5 private `"sql: database is closed"` error with `ctx.Err() == nil`; review on Go upgrades. |
| F-07 | MINOR | **RESOLVED** — `runner.py` and `reconcile.py` enforce exact `expected == starts == passes` and reject skips/empty runs across all 35 invocations. |
| F-08 | MINOR | **RESOLVED** — `verification-003` is flat (0 subdirectories, 89/89 manifested); `verification-001`'s empty nested directory is left untouched per owner decision. |

---

## 5. Owner disposition of remaining limitations

- **A. Excluded historical independent assertions:** Eleven incompatible tests from `i2-remediation-001` (DD-E10 missing `StartAttempt` and Alternative 3 unleased-writer/double-lease assumptions) remain preserved byte-for-byte, excluded from Verification 003, and given zero verification credit. Permanent candidate equivalents are mapped in [independent-assertions.md](i2-remediation-004-verification-003/independent-assertions.md).
- **B. Go 1.24.5 private error text:** Accepted as a compatibility limitation (`ownership_test.go:959`) requiring review whenever the supported Go toolchain version changes.
- **C. Un-injected SQL rollback-command-failure branch (`open.go:470-478`):** Accepted as unverified in Remediation 004; carried forward to **Q04B (#14)** (actual SQLite commit/rollback faults and storage exhaustion, coordinated with Q04A #13 if a deterministic driver seam is approved). Not represented as verified.
- **D. Individual protected mutation coverage:** Shared `withImmediateTx` gate
  coverage is accepted within the bounded scope of Remediation 004. Reconciled
  against current source (`open.go`, `store.go`, `inspection.go`) and tests
  (`ownership_test.go`, `store_test.go`, `correctness_test.go`, `review002_test.go`,
  `controller/*_test.go`) without inferring direct coverage from suite names:
  - All **12** production write paths converge on `withImmediateTx` (with
    `ensureSchema` taking a read-only `verifyExistingSchemaV2` branch for observers
    and `Open`/`OpenReadOnly` preventing initialization via `mode=ro`).
  - **Three paths with direct observer-denial assertions:** `AdmitContract`,
    `CommitIntent`, and `ReconcileInterrupted`.
  - **One separately tested schema observation and initialization-prevention path:**
    `ensureSchema` (`TestOpenObserversDoNotCreateOrMutate`; `observer.withImmediateTx`
    is also directly tested before callback execution at `ownership_test.go:474-479`).
  - **Eight remaining paths without individual direct observer-denial assertions:**
    `recordInspection` (architecturally restricted to `OpenOwned` via
    `OpenWithInspectionRecorder` + `activeAttempt`, not counted as a directly executed
    denial assertion) and 7 mutators covered via the shared `withImmediateTx` gate
    (`CommitCompletion`, `RecordLateCompletion`, `ReconcileBudgetReservation`,
    `RecordCleanupReconciliation`, `ExplicitResume`, `RecordFinding`,
    `RecordArtifactRef`).

| Production Path | Source | Authorized-Operation Evidence | Direct Observer Denial | Shared Gate, Schema & Architectural Controls | Remaining Individual Gap |
| --- | --- | --- | --- | --- | --- |
| `ensureSchema` | `open.go:258` | Indirect via `OpenOwned` schema v2 init (`ownership_test.go:442-448`); no direct call to unexported `ensureSchema` | None (distinct from mutation denial) | Schema observation & init-prevention (`TestOpenObserversDoNotCreateOrMutate`, `ownership_test.go:420-485`); `mode=ro` + `withImmediateTx` on owned init | No direct unit call to `ensureSchema` |
| `AdmitContract` | `store.go:368` | Direct (`ownership_test.go:115,239,449,1121`; `correctness_test.go:186,191`) | Direct (`ownership_test.go:872`; `store_test.go:766`) | Shared `withImmediateTx` gate | None |
| `CommitIntent` | `store.go:579` | Direct (`ownership_test.go:598,633,845,1026`; `correctness_test.go:89,121`) | Direct (`ownership_test.go:470,520,613,689,1104`; `store_test.go:320,336`; `review002_test.go:188`) | Shared `withImmediateTx` gate + `activeAttempt` | None |
| `ReconcileInterrupted` | `store.go:1316` | Direct (`correctness_test.go:127,516`; `store_test.go:803`) | Direct (`store_test.go:753`; `controller_test.go:337`, nil lease on observer) | Explicit `lease.Active` + shared `withImmediateTx` gate | Foreign non-nil lease on observer untested |
| `recordInspection` | `inspection.go:42` | Direct (`correctness_test.go:260`; `review002_test.go:222,224`; via `OpenWithInspectionRecorder` at `controller/correctness_test.go:15`) | None | Architectural restriction (`OpenWithInspectionRecorder` requires `OpenOwned`) + `activeAttempt` + shared `withImmediateTx` gate | No direct observer-denial assertion |
| `CommitCompletion` | `store.go:865` | Direct (`correctness_test.go:61,66,102,210`; `store_test.go:808`) | None | Shared `withImmediateTx` gate + `activeAttempt` | No direct observer-denial assertion |
| `RecordLateCompletion` | `store.go:1151` | Direct (`store_test.go:824,835,845`; `correctness_test.go:139,143`; `controller/crash_test.go:256`) | None | Shared `withImmediateTx` gate | No direct observer-denial assertion |
| `ReconcileBudgetReservation` | `store.go:1509` | Direct (`store_test.go:491`; `correctness_test.go:135,157`) | None | Shared `withImmediateTx` gate | No direct observer-denial assertion |
| `RecordCleanupReconciliation` | `store.go:1634` | Direct (`correctness_test.go:129`; `controller/crash_test.go:241`) | None | Shared `withImmediateTx` gate | No direct observer-denial assertion |
| `ExplicitResume` | `store.go:1700` | Direct (`correctness_test.go:163,377`; `controller/crash_test.go:233,248,270`) | None | Shared `withImmediateTx` gate | No direct observer-denial assertion |
| `RecordFinding` | `store.go:1791` | Direct (`store_test.go:177,180`; `controller/controller_test.go:282`) | None | Shared `withImmediateTx` gate | No direct observer-denial assertion |
| `RecordArtifactRef` | `store.go:1814` | Direct (`store_test.go:590`; `correctness_test.go:271,277,304`; `controller/controller_test.go:142`) | None | Shared `withImmediateTx` gate | No direct observer-denial assertion |

- **E. Linux verification:** Outstanding. No Linux execution or host access was authorized or performed.
- **F. `verification-001` empty nested directory:** Left untouched without deletion or placeholder files (Git does not track empty directories).
- **G. Retrospective provenance:** Accepted within local checksum/timestamp limits; local hashes do not establish the absence of unrecorded off-runner activity.

---

## 6. Separate issue closure boundaries and Schedule 5 owner decision

Issue closure boundaries are governed independently by their respective requirements:

- **#22 (pre-opened unleased store defect):** Formal confirmation of the applicable
  remediation requirements (Q02 Schedules 1–3 on the committed candidate) and explicit
  owner disposition.
- **#11 (Q02 — exclusive ownership and recovery fencing):** Completion and owner
  acceptance of applicable formal Q02 platform qualification (macOS first, then
  separately authorized Linux confirmation across Schedules 1–5; see
  [docs/q02-assignment.md](../q02-assignment.md)).
- **#9 (I2 qualification tracker):** Completion and owner acceptance of the applicable
  I2 acceptance requirements (Q01–Q08, plus Q09 disposition, per #9 and
  `docs/work-package-i2.md`).
- **#3 (I1/M0 runtime qualification):** Independently governed M0/I1 Linux execution-runtime
  qualification requirements (separate from I2 control-plane qualification per
  `docs/requirements-2026-12-08.md#development-dependency-amendment--independent-review-remediation`;
  both I1 and I2 remain prerequisites for I3 worker execution).

**Schedule 5 owner decision (Option B — pre-Q02 engineering disposition):**
The diagnostic sidecar hard-link concern (`ownership.go:108` opening `<dbPath>.owner.lock`
with `O_TRUNC|O_NOFOLLOW`) was previously noted outside #20 (`i2-remediation-003/README.md`)
and is tracked as a Q02 acceptance criterion in #11. On 19 December 2026 the owner selected
**Option B**: an explicit engineering disposition must precede formal Q02 resumption via a
separate bounded engineering work package (**I2 Remediation 005 — Diagnostic Sidecar
Integrity**). The approved Schedule 5 acceptance requirement remains preserved unchanged,
**no formal Schedule 5 qualification result has been established**, and this decision does
not reopen or invalidate accepted Remediation 004. Formal Q02 remains **SUSPENDED** pending
independent review and owner disposition of Remediation 005.
