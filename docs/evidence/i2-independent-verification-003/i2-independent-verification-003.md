# DryDock I2 — Independent Verification 003 (Antigravity, 2026-12-13)

**I2 remains UNACCEPTED. M0/Linux runtime remains UNQUALIFIED. Stopping at the independent-review gate.**

## 1. Candidate identity and integrity

| Item | Observed |
|---|---|
| Branch / Base SHA | `feat/i2-persistent-control-plane` / `2228ca70c26f9e9cf4a7ed44f2d417c6bdd1fd53` |
| Uncommitted candidate | `internal/storage/ownership.go` (modified), `internal/storage/ownership_test.go` (new), `docs/evidence/i2-remediation-003/` (evidence packet) |
| Pre-review & post-review `candidate.sha256` | **0 mismatches** |
| Pre-review & post-review `i2-remediation-003/manifest.sha256` | **0 mismatches** |
| Historical manifests (`m0-001`–`004`, `i2-review-preparation-001`, `i2-remediation-001/002`) | **0 mismatches** |
| Environment | macOS 27.2.1 (26B131), Darwin 27.2.0 `arm64`, Go 1.24.5 `darwin/arm64`, `GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off` |

## 2. Classification of assertions

### Original defect #20 correction — **VERIFIED** (on `darwin/arm64`)
- **Original defect & Q01 reproduction:** Confirmed in `docs/evidence/i2-remediation-003/baseline-run.txt` (L60–81). The prior `inodeLockPath` used `os.TempDir()` (`TMPDIR`), so two processes with distinct `TMPDIR` roots (`shared` vs `distinct`) created distinct lock files (inodes `176101313` vs `176101344`) and simultaneously held writable `OpenOwned` sessions on the same database inode.
- **Independent Q01 replay on 003:** Replaying the archived `docs/evidence/i2-remediation-003/harness/{q01_test.go.txt,run.py}` against the 003 tree (`scratch/run-003/q01-replay.txt`, exit `0`) passed all 13 child-process cases across shared and distinct `TMPDIR` roots, including `absolute`, `relative`, `symlink`, and `hardlink` aliases, clean release, and `SIGKILL` recovery.

### Ownership invariant (TMPDIR & alias independence, same-process & multiprocess exclusion) — **VERIFIED** (on `darwin/arm64`)
- `AcquireControllerOwnership` (`internal/storage/ownership.go` L58–127) opens `absDB` directly (`O_CREATE|O_RDWR|O_NONBLOCK`, mode `0600`) and acquires a non-blocking OFD write lock (`F_OFD_SETLK` = `90` on darwin, `37` on linux; `F_WRLCK`, `Start: 0, Len: 1`) on that open file description.
- `probeOwnershipHeld` (`ownership.go` L131–148) queries contention on byte 0 via `F_OFD_GETLK` (`92` on darwin, `36` on linux) without taking a competing lock.
- Because the kernel binds the OFD lock to the underlying inode and open file description (not a path or `TMPDIR`), `TMPDIR` differences and path aliases (`absolute`, `relative`, `symlink`, `hardlink`) contend on the exact same lock.
- Because OFD locks are per-open-file-description rather than per-PID (`F_SETLK`), same-process contenders on distinct descriptors also exclude each other (`TestOwnershipIdentity`, `Test003IndependentSQLiteCompatAndDescriptorLifetime`).

### Lock lifetime, error paths, and recovery — **VERIFIED**
- **Acquisition & error paths:** `AcquireControllerOwnership` refuses non-empty `ownerID` omissions, refuses planted symlinks at `<dbPath>.owner.lock` (`os.Lstat` + `O_NOFOLLOW`/`ELOOP`), verifies `fi.Mode().IsRegular()` (rejecting directories/non-regular targets as confirmed by `Test003IndependentFailClosedTargetsAndInodeReplacement`), and closes `lf` on every error path (`Stat`, `databaseLock`, `newSessionID`, `ELOOP`).
- **Release & process death:** `Release()` locks `l.mu`, sets `l.active = false`, and closes `l.lockFile` (dropping the OFD lock). `SIGKILL` causes kernel descriptor closure and immediate lock release, verified in both `TestOwnershipIdentity/kill` (20x `-race`) and Q01 replay (`pid 15055` reaped with `-9`, successor `15056` acquired and verified `integrity=ok`).
- **Inode replacement:** `Active(dbPath)` checks `os.Stat(dbPath)` `(dev, ino)` against `(l.dev, l.ino)` and returns `false` if replaced (`Test003IndependentFailClosedTargetsAndInodeReplacement`).
- **Unsupported platform / filesystem fail-closed:** `databaseLock` rejects unknown `GOOS` with `"unsupported ownership lock platform"` and only maps `EAGAIN`/`EACCES` (when `acquire == true`) to contention; any other `fcntl` error (`ENOTSUP`, `EINVAL`, `ENOSYS`) fails closed rather than falling back to `F_SETLK`.

### SQLite byte-range compatibility — **VERIFIED** (on `darwin/arm64`)
- Verified `F_OFD_SETLK = 90` and `F_OFD_GETLK = 92` in `/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk/usr/include/sys/fcntl.h`.
- `ownership.go` locks byte `0` (`Start: 0, Len: 1`) without writing any bytes; SQLite's main-file locking range starts at `0x40000000`.
- `Test003IndependentSQLiteCompatAndDescriptorLifetime` confirmed `AdmitContract`, `CommitIntent`, `CommitCompletion`, `PRAGMA wal_checkpoint(TRUNCATE)`, and `CheckIntegrity` all succeed while the OFD lock is held, and opening/closing an observer `Store` in the same process does not drop the OFD lease lock.

### Existing accounting, controller, and recovery guarantees — **VERIFIED**
- `go test -count=1 -v ./internal/contract ./internal/storage ./internal/controller`: exit `0` (140 `--- PASS`, 0 FAIL).
- `go test -race -count=1 ./internal/contract ./internal/storage ./internal/controller`: exit `0`.
- `go test -race -count=20 -run ^TestOwnershipIdentity$ ./internal/storage`: exit `0`.
- `go test -race -count=20 -run ^TestAmendment2ControllerOwnershipRejectsSecondController$ ./internal/controller`: exit `0`.
- `go vet ./internal/contract ./internal/storage ./internal/controller`: exit `0`.

### Platform coverage (Linux) — **INCONCLUSIVE (Outstanding)**
- Checked local environment: `docker`, `colima`, `lima`, and `orb` are not installed; no local Linux runtime environment is available.
- Linux `F_OFD_GETLK`/`F_OFD_SETLK` (`36`/`37`) and Linux filesystem/SQLite interaction remain **unverified at runtime** and are explicitly recorded as outstanding (no cross-compilation substitution claimed).

## 3. New correctness defects and remaining qualification gaps

- **New confirmed correctness defects:** None.
- **Remaining qualification gaps (outside #20 / Q01):**
  1. **Linux runtime verification** of OFD locking (`F_OFD_GETLK=36`, `F_OFD_SETLK=37`) and Linux filesystem behavior.
  2. **Q02 / Q03** remain explicitly out of scope and open per `docs/evidence/i2-remediation-003/README.md` (`Open` observer sampling TOCTOU, unleased writable handles, diagnostic sidecar hard-link concern, and `preflightSchema` before `AcquireControllerOwnership` in `OpenOwned`).
  3. **B8 disk-full / commit-fault** and **power-loss durability** remain unexercised.

## 4. Recommendation

**READY FOR REMAINING QUALIFICATION** (pending Linux runtime verification of OFD locking and Q02/Q03/M0 qualification gates). Stopping at the independent-review gate.
