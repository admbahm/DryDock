# I2 Remediation 005 — independent review and owner disposition

**19 December 2026 · Implementation accepted within bounded scope; Q02 remains suspended.**
On `feat/i2-persistent-control-plane` over committed Remediation 004 baseline
`381993d0f6e026738cec5c05a833669e838a8751` (parent `5102d99b7a88d806c5bd24af25f88aacdfae3c22`),
the owner accepted Codex's *Independent Review 002* (**PASS WITH NON-BLOCKING OBSERVATIONS**),
[Verification 002](i2-remediation-005-verification-002/README.md) as valid local macOS
implementation verification, offline Linux amd64 cross-compilation as compile-only portability
evidence, and **I2 Remediation 005 — Diagnostic Sidecar Integrity** within its approved
implementation scope. No Verification 003 is required.

**This acceptance is implementation-level only.** It does **not** establish Linux runtime
verification, formal Schedule 5 qualification, formal Q02 qualification, I2 acceptance, or
M0 qualification. **Remediation 004 — ACCEPTED WITHIN IMPLEMENTATION SCOPE.
Remediation 005 — ACCEPTED WITHIN IMPLEMENTATION SCOPE. Q01 — ACCEPTED.
Q02 — SUSPENDED. Schedule 5 — NO FORMAL QUALIFICATION RESULT.
I2 — UNACCEPTED. M0 — UNQUALIFIED.**
[#23](https://github.com/admbahm/DryDock/issues/23),
[#22](https://github.com/admbahm/DryDock/issues/22),
[#11](https://github.com/admbahm/DryDock/issues/11), and
[#9](https://github.com/admbahm/DryDock/issues/9) remain **OPEN**.
[#10](https://github.com/admbahm/DryDock/issues/10) and
[#20](https://github.com/admbahm/DryDock/issues/20) remain **CLOSED**.

---

## 1. Governing requirement, #23 scope, and Option B owner decision

- **Requirement:** DD-E05 ([docs/requirements-2026-12-08.md](../requirements-2026-12-08.md))
  and Q02 Schedule 5 ([#11](https://github.com/admbahm/DryDock/issues/11),
  [docs/q02-assignment.md](../q02-assignment.md)): `<dbPath>.owner.lock` is non-authoritative
  diagnostic output; hard-linking `<dbPath>.owner.lock` to a sentinel file or directly to
  the ledger itself must never truncate or corrupt protected targets.
- **Pre-Q02 owner decision (Option B):** Previously noted outside `#20` in
  [i2-remediation-003/README.md](i2-remediation-003/README.md), code inspection during Q02
  preparation observed `internal/storage/ownership.go:108` opening `<dbPath>.owner.lock` with
  `O_TRUNC|O_NOFOLLOW` without guarding against hard links (`Nlink > 1`) or ledger-inode
  aliases. On 19 December 2026 the owner selected **Option B** (pre-Q02 bounded engineering
  disposition under [#23](https://github.com/admbahm/DryDock/issues/23)) while preserving
  approved Schedule 5 acceptance criteria unchanged and keeping Remediation 004 acceptance intact.
- **Approved diagnostic integrity & compatibility policy:**
  - **Fail closed** on unsafe sidecar conditions (symlink, hard link `Nlink > 1`, ledger-inode
    alias `(dev, ino) == db (dev, ino)`, or non-regular file such as a directory or FIFO):
    release the database OFD lock cleanly and return `ErrUnsafeDiagnosticSidecar`.
  - Distinguish unsafe conditions from ordinary non-authoritative diagnostic-output
    compatibility errors (e.g., non-unsafe permission/I/O errors when writing diagnostic text),
    which remain non-blocking.
  - Enforce `0600` permissions on valid fresh and independently pre-existing single-link
    regular diagnostic files.
  - Preserve the committed `OwnershipLease.Release()` lifecycle (closes lockfile descriptor
    to drop the OFD lock; does not remove `<dbPath>.owner.lock`), Q01 OFD inode identity,
    Alternative 3 observer/transaction fencing, and DD-E09/DD-E10.
- **Approved assignment record (preserved unchanged):**
  [docs/i2-remediation-005-assignment.md](../i2-remediation-005-assignment.md)
  (original proposal SHA-256 `78abfdfc8f2b03dd7b5bf6e16379947c7ed9ec89d57e636784aa523a0c5a6b75`;
  revised approved assignment SHA-256 `abf81959bc3765021325addf784ddb3a75b38f8ee121b6b39d64d81426710998`,
  incorporating Codex refinements `F-01`–`F-05`).

---

## 2. Implementation, Verification 001 stop, bounded corrections, and Verification 002

- **Initial Remediation 005 implementation (`530f5162...`):** Antigravity added
  `ErrUnsafeDiagnosticSidecar`, `validateExistingSidecar`, non-truncating
  `writeDiagnosticSidecar` (`O_CREATE|O_WRONLY|O_NOFOLLOW|O_NONBLOCK` + `sf.Stat()` check
  before `sf.Truncate(0)`), and `fileNlink` in `internal/storage/ownership.go`
  (`5fc347c2...`), plus `TestDiagnosticSidecarIntegrity` (6 subtests) in
  `internal/storage/ownership_test.go` (`426fc523...`).
- **Verification 001 (stopped historical record — preserved immutable):**
  [i2-remediation-005-verification-001](i2-remediation-005-verification-001/README.md)
  (manifest SHA-256 `205843023527439a86479bdec4e74c9eba56cbf3111e15ac667c6096e7375588`,
  63 manifested entries; frozen SHA-256 `89b2cee06f17747aec5304587cd4cd8b0b4b1a029759a4981deff235e4390a91`,
  8 entries). All `42/42` verification commands exited `0`, but `runner.py` teardown failed
  closed (**INCONCLUSIVE**) when `pgrep` returned exit `3` inside macOS Standard Sandbox
  Mode (`sysmond service not found`). No process leak was established; leftover scratch
  directory was removed post-stop (`post-stop-cleanup.txt`).
- **Independent Review 001 (Codex):** Returned **INCONCLUSIVE** with four findings:
  `F-01` (BLOCKER: sandbox-blocked `pgrep` cleanup check), `F-02` (MAJOR: `0600` mode not
  enforced/verified on independently pre-existing valid diagnostic files), `F-03` (MINOR:
  normal lifecycle test checked only 2 of 4 metadata fields), `F-04` (MINOR: `reconcile.py`
  relied on generated selection summaries rather than raw logs).
- **Authorized bounded corrections (`incremental.diff` `a24eaf97...`):**
  - `internal/storage/ownership.go`: added `sf.Chmod(0o600)` on the verified descriptor in
    `writeDiagnosticSidecar` (`F-02`).
  - `internal/storage/ownership_test.go`: added `assertSidecar` checking exact `0600` regular
    `Nlink == 1` mode and all 4 fields (`owner_id`, `session_id`, `pid`, RFC3339Nano
    `acquired_at`) across fresh and independently pre-existing `0644 -> 0600` initial and
    successor acquisitions (`F-02`, `F-03`).
  - `Verification 002` harness: replaced sandbox-blocked `pgrep` with per-command and teardown
    POSIX `os.killpg(pgid, 0) == ESRCH` verification (`start_new_session=True`, `pgid == pid`,
    paired with verified zero `Setsid`/`Setpgid` calls in `internal/`) (`F-01`) and independent
    raw-log/binary/process/manifest reconciliation in `reconcile.py` (`F-04`).
- **Verification 002 (accepted local macOS implementation evidence):**
  [i2-remediation-005-verification-002](i2-remediation-005-verification-002/README.md)
  ran once offline on macOS 27.2.1 (`Darwin 27.2.0 arm64`, APFS, Go 1.24.5,
  `modernc.org/sqlite v1.38.2`): `42/42` commands exit `0`, `42/42` raw `.log` digests
  verified, `16/16` raw-log test invocations matched frozen `expected.json` (`52` behavioral
  top-level tests, `126` behavioral subtests, `5` inert helper entrypoints awarded 0 credit,
  zero skips/races), `11` binaries built (`10` executed macOS binaries with identical
  build/before/after SHA-256 + `1` unexecuted offline Linux amd64 cross-compile artifact
  `linux-amd64-storage.test`, SHA-256 `ecacb54b...`), race-enabled coverage `75.5%` contract /
  `73.0%` storage / `78.3%` controller, `gofmt`/`git diff --check`/`go vet ./...`/`go mod verify`
  clean, `42/42` POSIX process groups verified `ESRCH` (`alive_pgids=[]`, `fixtures=[]`,
  `scratch_removed=True`, `runner_exit=0`), and all historical manifests intact.
- **Independent Review 002 (Codex):** Returned **PASS WITH NON-BLOCKING OBSERVATIONS**
  (`OBS-01`–`OBS-03`), confirming resolution of `F-01`–`F-04` and independently confirming
  exact command identities and 1:1 execution/process correspondence for Verification 002.

---

## 3. Reviewed candidate and evidence identities

The independently reviewed candidate was verified over committed Remediation 004 base
`381993d0f6e026738cec5c05a833669e838a8751` (`feat/i2-persistent-control-plane`, corrected
implementation diff SHA-256 `8fd9d14d...`). Once the separately authorized selective local
closeout commit is created, resolve it reproducibly with
`git log -1 --format=%H -- docs/evidence/i2-remediation-005-disposition.md`.

| Artifact | SHA-256 |
| --- | --- |
| Corrected candidate diff (`git diff --binary 381993d0 -- internal/`) | `8fd9d14de3f5ad290fcfbe0ca30c3efaf5aade900f0a34c9a646b1218b7f86eb` |
| Incremental correction diff (`incremental.diff`) | `a24eaf97c89b3de5ce2ec202c8013780af2801f7407011c66cd2a64e5c0530e2` |
| `internal/storage/ownership.go` | `1667f8906b645b959d22170f1124685e7d13a602cae5a499f9d91a872d893d89` |
| `internal/storage/ownership_test.go` | `28f69ee3daa65426af8a2040d63c23ee6cce9ac4f13282e1e02a3834148b892f` |
| `docs/i2-remediation-005-assignment.md` (revised approved) | `abf81959bc3765021325addf784ddb3a75b38f8ee121b6b39d64d81426710998` |
| `i2-remediation-005-verification-001/manifest.sha256` (63 entries) | `205843023527439a86479bdec4e74c9eba56cbf3111e15ac667c6096e7375588` |
| `i2-remediation-005-verification-002/manifest.sha256` (65 entries) | `eb87111e3a2c9785d57c0bbfd8c648d99c4c0c5c208514f9d78387d456100480` |
| `i2-remediation-005-verification-002/frozen.sha256` (10 entries) | `cd299a26dc3cbbad0c5ad560c6c16f554208200697806eb9e745574a74c36408` |

---

## 4. Finding dispositions (`F-01`–`F-04`) and non-blocking observations (`OBS-01`–`OBS-03`)

| ID | Category | Disposition (Review 002 / Owner Accepted) |
| --- | --- | --- |
| F-01 | Review 001 BLOCKER | **RESOLVED** — Sandbox-compatible kernel `os.killpg(pgid, 0) == ESRCH` across all `42/42` process groups + `fixtures=[]` + `scratch_removed=True` (`runner_exit=0`). Scoped to recorded verification processes. |
| F-02 | Review 001 MAJOR | **RESOLVED** — `sf.Chmod(0o600)` on verified descriptor + fresh and pre-existing `0644 -> 0600` initial/successor regression coverage. |
| F-03 | Review 001 MINOR | **RESOLVED** — `assertSidecar` directly validates exact `0600` regular `Nlink == 1` mode and all 4 fields (`owner_id`, `session_id`, `pid`, `acquired_at`). |
| F-04 | Review 001 MINOR | **RESOLVED** — `reconcile.py` independently verifies raw `.log` digests, raw `RUN`/`PASS` selections, binary provenance, `processes.jsonl`, `cleanup.txt`, `frozen.sha256`, and `manifest.sha256`. |
| OBS-01 | Deferred test maintenance | **ACCEPTED (DEFERRED)** — Failure-reporting branch at `internal/storage/ownership_test.go:1570-1572` accesses `preFI.Mode().Perm()` when `err != nil` (nil-deref risk on `Lstat` failure). Recorded as deferred maintenance; reviewed test candidate left unmodified. |
| OBS-02 | Future runner improvement | **ACCEPTED (FUTURE WORK)** — Future reconciliation scripts should explicitly check exact expected command identities and 1:1 `processes.jsonl` / `executions.jsonl` correspondence. Independently confirmed by Codex for Verification 002; existing scripts left unmodified. |
| OBS-03 | Scope boundary | **ACCEPTED** — Preserve explicit distinction between local implementation verification, formal qualification, and milestone acceptance. |

---

## 5. Remaining limitations, historical preservation, and issue closure boundaries

- **Explicit remaining limitations:** No Linux runtime verification (offline Linux amd64 cross-compile is compile-only); no formal Schedule 5 qualification result; no formal Q02 qualification result; existing single-host non-hostile-admin filesystem trust boundary unchanged; process-group cleanup verification is scoped to the recorded verification processes.
- **Preservation:** All historical evidence (`m0-*`, `i2-remediation-001`–`004`, `i2-review-preparation-001`, `i2-independent-verification-003`, `i2-linux-q01-001`, `i2-macos-q02-001/002`, `i2-remediation-005-verification-001/002`) and the four pre-existing untracked Issue #1 files remain immutable.
- **Separate issue closure boundaries (no issue closed by this disposition):**
  - **#22:** Applicable formal Q02 Schedules 1–3 confirmation and explicit owner disposition.
  - **#23:** Applicable formal Q02 Schedule 5 confirmation and explicit owner disposition.
  - **#11:** Completion and owner acceptance of required formal Q02 platform qualification (macOS `i2-macos-q02-003` unused, then separately authorized Linux Q02) against the exact committed candidate incorporating Remediation 004 and Remediation 005.
  - **#9:** Completion and owner acceptance of applicable I2 acceptance requirements.
