# I2 Remediation 005 — Diagnostic Sidecar Integrity (Approved Engineering Assignment)

**AUTHORIZED IMPLEMENTATION & LOCAL VERIFICATION ASSIGNMENT (UNCOMMITTED).**
Original proposal SHA-256: `78abfdfc8f2b03dd7b5bf6e16379947c7ed9ec89d57e636784aa523a0c5a6b75`
(independently reviewed by Codex: `APPROVE WITH REFINEMENTS` `F-01`–`F-05`). This revised
assignment incorporates `F-01`–`F-05` and the owner's authorization for bounded defensive
implementation, permanent regression coverage, local macOS verification (offline), and
offline Linux amd64 compile-only cross-compilation. Formal Q02, Linux runtime execution,
host contact, commits, pushes, and issue closures remain unauthorized.

**Tracking issue:** [#23 — I2 Remediation 005 — Diagnostic Sidecar Integrity (Q02 Schedule 5)](https://github.com/admbahm/DryDock/issues/23)
**Related issues:** [#11 (Q02)](https://github.com/admbahm/DryDock/issues/11),
[#22 (pre-opened unleased store defect)](https://github.com/admbahm/DryDock/issues/22),
[#9 (I2 qualification tracker)](https://github.com/admbahm/DryDock/issues/9).

**Status:**
- Remediation 004 — **ACCEPTED WITHIN IMPLEMENTATION SCOPE**.
- Q01 — **ACCEPTED** ([#10](https://github.com/admbahm/DryDock/issues/10), [#20](https://github.com/admbahm/DryDock/issues/20) closed).
- Q02 — **SUSPENDED** (historical [Q02 macOS 001](evidence/i2-macos-q02-001/README.md) `INCONCLUSIVE`, [Q02 macOS 002](evidence/i2-macos-q02-002/README.md) `FAIL` preserved unchanged).
- Schedule 5 — **NO FORMAL QUALIFICATION RESULT**.
- I2 — **UNACCEPTED**.
- M0 — **UNQUALIFIED**.

---

## 1. Problem statement and requirement references

- **Governing requirements:**
  - **DD-E05** ([docs/requirements-2026-12-08.md](requirements-2026-12-08.md)) — protected-state integrity and fail-closed atomicity boundaries.
  - **Q02 Schedule 5** ([#11](https://github.com/admbahm/DryDock/issues/11), [docs/q02-assignment.md](q02-assignment.md)) — `<dbPath>.owner.lock` is non-authoritative diagnostic output; hard-linking `<dbPath>.owner.lock` to a sentinel file or directly to the ledger itself must never truncate or corrupt protected targets.
  - **Approved Alternative 3 ownership architecture** ([docs/decisions.md](decisions.md#i2-remediation-004)) — exclusive ownership is enforced by the inode-keyed OFD lock on the database file itself, not by the diagnostic sidecar.
- **Previously documented concern:**
  - Noted outside `#20` in [docs/evidence/i2-remediation-003/README.md](evidence/i2-remediation-003/README.md), documented in [docs/q02-assignment.md](q02-assignment.md), and recorded in [docs/evidence/i2-remediation-004-disposition.md](evidence/i2-remediation-004-disposition.md).
  - Existing code inspection observed that `internal/storage/ownership.go:108` opens `<dbPath>.owner.lock` using `os.OpenFile(sidecarPath, os.O_CREATE|os.O_WRONLY|os.O_TRUNC|syscall.O_NOFOLLOW, 0o600)`. While `O_NOFOLLOW` prevents symlink traversal (`syscall.ELOOP`), it does not prevent truncation of a pre-existing hard-linked regular file (`Nlink > 1`) or a sidecar path hard-linked directly to the database inode itself.
  - Existing unit coverage tests planted symlinks only; no hard-linked sidecar regression currently exists, and no formal Schedule 5 execution has been performed.

---

## 2. Exact committed Remediation 004 baseline

- **Repository:** `admbahm/DryDock`
- **Branch:** `feat/i2-persistent-control-plane`
- **Committed baseline SHA (local unpushed):** `381993d0f6e026738cec5c05a833669e838a8751`
- **Parent SHA:** `5102d99b7a88d806c5bd24af25f88aacdfae3c22`
- **Reviewed Remediation 004 implementation diff SHA-256 (`git diff --binary 5102d99b..381993d0 -- internal/`):** `0b52ada8eebe6444f2ca4da64c0719ab29b3b78be2199870d5ed50b0f62bbf7b`
- **Accepted implementation verification:** [Verification 003](evidence/i2-remediation-004-verification-003/README.md) (manifest SHA-256 `99f3d83fe97f31538e0ee319bbeb6cc78223aef790a66213e6a3889ea7144bd2`, 89 entries) and [disposition](evidence/i2-remediation-004-disposition.md).

---

## 3. Owner decision (Option B — pre-Q02 engineering disposition)

On 19 December 2026 the owner selected **Option B**: an explicit bounded engineering
disposition must precede formal Q02 resumption. This decision:

1. Preserves the approved Q02 Schedule 5 acceptance requirement unchanged (no relaxation of criteria).
2. Records **Schedule 5 — NO FORMAL QUALIFICATION RESULT** (no unexecuted schedule is characterized as a formal FAIL).
3. Preserves Remediation 004 acceptance within its bounded implementation scope without reopening or invalidating Verification 003 or Q01 acceptance.
4. Keeps formal Q02 **SUSPENDED** until Remediation 005 completes separate authorization, implementation, local verification, independent review, and owner disposition.

---

## 4. Scope boundaries and non-goals

### In scope (when separately authorized)
- Bounded diagnostic-sidecar write/update/removal hardening in `internal/storage/ownership.go` (and any directly coupled helper in `internal/storage/`).
- Deterministic permanent unit regression tests in `internal/storage/ownership_test.go` covering hard-linked sentinel and hard-linked ledger targets alongside normal sidecar operation and symlink rejection.
- Local macOS implementation verification evidence under a fresh, non-Q02 remediation packet identifier (e.g. `docs/evidence/i2-remediation-005-verification-001/`, subject to pre-execution inventory confirmation).

### Out of scope / non-goals
- Formal Q02 qualification execution (Schedules 1–5); do **not** consume `i2-macos-q02-003` or any formal Q02 packet ID.
- Reopening Alternative 3 ownership design, `Open`/`OpenReadOnly` observer semantics, or `withImmediateTx` transaction fencing.
- Expanding individual direct observer-denial tests across the remaining 8 mutation paths (already dispositioned in Remediation 004).
- Injecting SQL rollback-command failures (carried to Q04B `#14`) or addressing Q03 (`#12`), Q04A/B (`#13`/`#14`), Q05–Q09 (`#15`–`#19`), or I1/M0 (`#3`).
- Linux execution, host contact, worker/provider execution, dependency installation, pushes, merges, or issue closures.

---

## 5. Required diagnostic-sidecar integrity properties

1. **No truncation or modification of hard-linked targets:** Invoking `AcquireControllerOwnership` / `OpenOwned` when `<dbPath>.owner.lock` is hard-linked to any other path (`Nlink > 1`), including an unrelated sentinel file or the database file itself (`(dev, ino)` matching the ledger), must never truncate, overwrite, or modify the linked target's bytes or metadata.
2. **Symlink protection preserved:** A planted symlink at `<dbPath>.owner.lock` must continue to be rejected without following or modifying its target (`ELOOP` / fail-closed).
3. **Non-regular file protection:** Non-regular files (directories, FIFOs, sockets, devices) at `<dbPath>.owner.lock` must not cause blocking hangs or silent corruption.
4. **Fail-closed error behavior (owner-approved policy, F-02):** When an unsafe sidecar target (symlink, hard link `Nlink > 1`, ledger-inode alias `(dev, ino) == db (dev, ino)`, or non-regular file such as a directory or FIFO) is detected, ownership acquisition must fail closed, release the acquired database OFD lock cleanly before returning, and return a clear, attributable error (`ErrUnsafeDiagnosticSidecar`). This fail-closed rule is explicitly distinguished from ordinary non-authoritative diagnostic-output compatibility behavior (for example, non-unsafe permission or I/O errors when writing diagnostic text), which remains non-blocking to preserve existing compatibility.
5. **Safe normal operation (F-01):** When `<dbPath>.owner.lock` is absent or is a normal single-link regular diagnostic file (`Nlink == 1`, distinct inode from the ledger), `OpenOwned` continues to write diagnostic metadata (`owner_id`, `session_id`, `pid`, `acquired_at`) with `0600` permissions without altering the ledger. The committed `OwnershipLease.Release()` lifecycle—which closes the ownership lockfile descriptor to drop the OFD lock and does **not** remove `<dbPath>.owner.lock`—is preserved unchanged.

---

## 6. Preserved ownership and ledger integrity invariants

All previously verified invariants must remain unchanged:

- **Q01 inode-keyed OFD lock identity (`#10`, `#20`):** Exclusion continues to key exclusively on the database file's regular inode via platform `F_OFD_SETLK` / `F_OFD_GETLK` across distinct `TMPDIR` roots, symlinks, and hard-linked database paths.
- **Alternative 3 observer & transaction fencing (`#22`):** `Open` and `OpenReadOnly` remain read-only (`mode=ro`) observers; `OpenOwned` remains the sole creation/initialization/mutation path; `OwnershipLease` `RWMutex` read guard continues to span `withImmediateTx` through `COMMIT`/`ROLLBACK` and connection close.
- **DD-E09 and DD-E10:** Active-attempt authority, independent inspection recording, unknown-settlement gates, late accounting, and fail-closed schema-v2 preflight remain unchanged.
- **SQLite integrity:** `PRAGMA integrity_check` and `PRAGMA foreign_key_check` remain clean before and after every acquisition, rejection, and release path.

---

## 7. Compatibility considerations

- **Platform boundary (F-03):** Local implementation verification is authorized on **macOS** using offline cached dependencies, plus **offline Linux amd64 cross-compilation** (`GOOS=linux GOARCH=amd64 CGO_ENABLED=0`) performed locally on macOS as compile-only evidence (do not execute the Linux binary). Linux runtime qualification remains separately authorized.
- **Platform semantics (macOS APFS & Linux ext4):** Filesystem inspection (`os.Lstat`, `sf.Stat()`, `syscall.Stat_t` `Dev`/`Ino`/`Nlink`) and non-truncating open (`os.O_CREATE|os.O_WRONLY|syscall.O_NOFOLLOW|syscall.O_NONBLOCK`, without `os.O_TRUNC`, followed by `sf.Truncate(0)` only after descriptor verification) use portable POSIX/Go `syscall` primitives supported on both `darwin/arm64` and `linux/amd64` with `CGO_ENABLED=0` and zero new dependencies.
- **Release lifecycle preservation (F-01):** The committed `OwnershipLease.Release()` implementation closes the ownership lockfile descriptor (releasing the kernel OFD lock) and does **not** remove `<dbPath>.owner.lock`. This assignment preserves that existing release lifecycle unchanged and does not introduce sidecar-removal redesign.
- **Go toolchain:** Must remain compatible with offline Go 1.24.5 and pinned `modernc.org/sqlite v1.38.2`.

---

## 8. Preservation of historical evidence

The following artifacts are strictly immutable and must remain byte-for-byte unchanged (verified before and after any future work):

- All `docs/evidence/m0-*` specimens and manifests.
- `docs/evidence/i2-remediation-001/` through `i2-remediation-003/`, `i2-review-preparation-001/`, `i2-independent-verification-003/`.
- Accepted Q01 evidence: `docs/evidence/i2-linux-q01-001/` and `docs/evidence/i2-linux-q01-001-disposition.md`.
- Historical Q02 packets: `docs/evidence/i2-macos-q02-001/` (`INCONCLUSIVE`), `docs/evidence/i2-macos-q02-002/` (`FAIL`), and `docs/evidence/i2-macos-q02-disposition.md`.
- Remediation 004 packets: `docs/evidence/i2-remediation-004-local/`, `i2-remediation-004-verification-001/` (including its untouched empty nested directory), `i2-remediation-004-verification-002/`, `i2-remediation-004-verification-003/`, and `docs/evidence/i2-remediation-004-disposition.md`.
- The four pre-existing unrelated Issue #1 untracked files (`docs/investigations/issue-1/*`, `tools/m0probe/reproduce_backpressure.py`).

---

## 9. Acceptance criteria (observable engineering outcomes, F-05)

**Evidence precision rule (F-05):** Each integrity claim below is supported strictly by its
directly observed properties (exact file bytes, byte length, SHA-256, `(dev, ino)`, `Nlink`,
error classification, `probeOwnershipHeld`, subsequent `OpenOwned`, SQLite `PRAGMA integrity_check`
and `PRAGMA foreign_key_check`, and logical protected-state rows across all 11 schema-v2 tables).
Protected application state is explicitly distinguished from incidental operating-system
bookkeeping (such as parent directory mtime, file atime/ctime, or SQLite WAL/SHM housekeeping).
No claim is made for properties that are not directly verified.

| ID | Criterion | Observable pass evidence |
| --- | --- | --- |
| R5-AC1 | Hard-linked sentinel protection | With `<db>.owner.lock` hard-linked (`Nlink == 2`) to a disposable sentinel file of known bytes/SHA-256, `OpenOwned` and `AcquireControllerOwnership` fail closed with `ErrUnsafeDiagnosticSidecar`; `probeOwnershipHeld` reports `false` (no leaked OFD lock); sentinel `(dev, ino)`, `Nlink`, byte length, and exact bytes/SHA-256 are identical before and after; removing only the hard-linked sidecar path allows subsequent normal `OpenOwned` to succeed while sentinel bytes/SHA-256 remain unchanged. |
| R5-AC2 | Hard-linked ledger protection | With `<db>.owner.lock` hard-linked (`Nlink == 2`) directly to a disposable seeded v2 ledger (`sidecar (dev,ino) == db (dev,ino)`), `OpenOwned` and `AcquireControllerOwnership` fail closed with `ErrUnsafeDiagnosticSidecar`; `probeOwnershipHeld` reports `false` (no leaked OFD lock); ledger `(dev, ino)`, `Nlink`, byte length, and exact bytes/SHA-256 are identical before and after; after unlinking only the sidecar alias, reopening confirms SQLite `integrity_check`, `foreign_key_check`, and all 11 schema-v2 logical table rows match the pre-call snapshot. |
| R5-AC3 | Symlink and non-regular file protection | Planted symlink at `<db>.owner.lock` continues to fail closed (`ErrUnsafeDiagnosticSidecar`) with target bytes/SHA-256 unchanged and `probeOwnershipHeld == false`; directory and FIFO entries at `<db>.owner.lock` fail closed (`ErrUnsafeDiagnosticSidecar`) without hanging, modifying targets, or leaking the OFD lock. |
| R5-AC4 | Normal sidecar lifecycle preserved | Normal `OpenOwned` on a fresh or existing single-link (`Nlink == 1`, distinct inode) sidecar succeeds, writes `0600` diagnostic metadata (`owner_id`, `session_id`, `pid`, `acquired_at`), preserves ledger integrity, and `Release()` / `Close()` drops the OFD lock (without removing `<db>.owner.lock`, preserving the committed release lifecycle) so a successor can acquire immediately. |
| R5-AC5 | No regression in Q01 or Remediation 004 invariants | Preserved `TestOwnershipIdentity` (Q01), Alternative 3 observer and Schedule 1–3 tests (`ownership_test.go`), full + `-race` `contract`/`storage`/`controller` suites, compatible independent regression assertions, `gofmt`, `go vet ./...`, and `go mod verify` all pass with zero skips and clean teardown. |
| R5-AC6 | Cross-platform build hygiene | Offline `GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go test -c ./internal/storage` compiles cleanly on macOS (compile-only evidence; binary is hashed and **not** executed; does not establish Linux runtime verification). |

---

## 10. Required regression and independent review categories

1. **Permanent unit regressions:** Add deterministic tests in `internal/storage/ownership_test.go` covering R5-AC1 through R5-AC4 using disposable `t.TempDir()` fixtures only, verifying `(dev, ino)`, `Nlink`, pre-/post-SHA-256, error return, OFD lock non-leakage (confirming a subsequent `OpenOwned` succeeds after removing the unsafe sidecar), and SQLite `integrity_check`/`foreign_key_check`.
2. **Existing regression preservation:** Re-run `TestOwnershipIdentity`, Remediation 004 observer and Schedule 1–3 tests, full and race-enabled `contract`/`storage`/`controller` suites, and compatible independent assertions.
3. **Mandatory independent review:** Because Antigravity is the primary implementation agent, Antigravity **cannot** independently accept its own Remediation 005 implementation or verification evidence. A separate independent reviewer (e.g. Codex) or explicit owner review must audit the diff, tests, and evidence packet before owner disposition.

---

## 11. Evidence and provenance requirements

When separately authorized, Remediation 005 local verification must follow the
Verification 003 provenance standard:

- Fresh, flat evidence directory under `docs/evidence/` (not a Q02 packet ID).
- Frozen `acceptance.md`, `expected.json`, and runner scripts bound in `frozen.sha256` before execution.
- Exact environment/toolchain record (OS, kernel, filesystem, Go version, `modernc.org/sqlite` version, offline `go mod verify`).
- Complete `source.sha256` (`internal/**/*.go`, `go.mod`, `go.sum`), transitive dependency inventory, and binary SHA-256 at build, before use, and after use.
- Exact expected/started/passed test-selection reconciliation rejecting `--- SKIP:` and `no tests to run`.
- Raw command logs, exit codes, cleanup proof, historical manifest verification, and final `manifest.sha256`.

---

## 12. Stop conditions

Immediately stop execution, clean up disposable fixtures safely, preserve the stopped
evidence packet, and return to the owner without retrying or editing code if any of
the following occur:

- Any required compilation, `go vet`, formatting, or `go mod verify` gate fails.
- Any required R5-AC1–R5-AC6 test fails, skips, or produces ambiguous/inconclusive observations.
- Any historical manifest, frozen manifest, or pre-existing Issue #1 file hash mismatches.
- Any unexpected modification outside authorized files or any requirement conflict surfaces.

---

## 13. Owner decisions recorded and remaining gates

**Resolved by owner authorization (2026-12-19):**
1. **Unsafe-sidecar failure policy (F-02):** **Fail closed** approved (abort `AcquireControllerOwnership`, release the OFD lock, return attributable `ErrUnsafeDiagnosticSidecar`), explicitly distinguished from ordinary non-authoritative diagnostic-output compatibility behavior.
2. **Platform verification boundary (F-03):** Local macOS verification (offline) plus offline Linux amd64 cross-compilation (compile-only, not executed) approved; Linux runtime qualification remains separately authorized.
3. **Implementation & verification authorization:** Approved against committed baseline `381993d0f6e026738cec5c05a833669e838a8751`.

**Remaining owner decisions (after independent review of Remediation 005):**
- Independent review and owner acceptance of Remediation 005 within implementation scope.
- Authorization for selective local closeout commit of Remediation 005.
- Separate authorization for Q02 harness preparation, macOS Q02 requalification (`i2-macos-q02-003`), and later Linux Q02 qualification.

---

## 14. Relationship to the eventual Q02 qualification candidate and issue closure boundaries (F-04)

- Remediation 005 does **not** execute formal Q02 and does **not** consume `i2-macos-q02-003` or any formal qualification identifier.
- After Remediation 005 completes implementation, local verification, independent review, owner disposition, and a separate local closeout commit, formal Q02 macOS requalification ([docs/q02-assignment.md](q02-assignment.md)) will target the **exact resulting committed, reviewed candidate SHA** (incorporating both Remediation 004 and Remediation 005), rather than the Remediation 004 commit `381993d0f6e026738cec5c05a833669e838a8751` alone.
- **Separate issue closure boundaries (F-04 — no issue is closed by this assignment):**
  - **#22:** Applicable formal Q02 Schedules 1–3 confirmation and explicit owner disposition.
  - **#23:** Applicable formal Schedule 5 confirmation and explicit owner disposition.
  - **#11:** Completion and owner acceptance of required formal Q02 platform qualification.
  - **#9:** Applicable I2 acceptance requirements.
