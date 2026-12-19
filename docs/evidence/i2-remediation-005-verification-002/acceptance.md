# I2 Remediation 005 — Frozen Verification Plan (Verification 002)

Frozen before the first Verification 002 build or test execution.

- **Baseline commit:** `381993d0f6e026738cec5c05a833669e838a8751` (parent `5102d99b7a88d806c5bd24af25f88aacdfae3c22`, branch `feat/i2-persistent-control-plane`)
- **Prior stopped attempt (preserved immutable):** `docs/evidence/i2-remediation-005-verification-001/` (`INCONCLUSIVE` at sandbox `pgrep` teardown; manifest `205843023527439a86479bdec4e74c9eba56cbf3111e15ac667c6096e7375588`, frozen `89b2cee06f17747aec5304587cd4cd8b0b4b1a029759a4981deff235e4390a91`, pre-correction diff `530f516248ed5de0b0fa4adfe8b021adb2675bd2febae48e2f064e965fb452cd`).
- **Original proposal SHA-256:** `78abfdfc8f2b03dd7b5bf6e16379947c7ed9ec89d57e636784aa523a0c5a6b75`
- **Revised approved assignment SHA-256:** `abf81959bc3765021325addf784ddb3a75b38f8ee121b6b39d64d81426710998`
- **Authorized scope:** `internal/storage/ownership.go` (`F-02` `sf.Chmod(0o600)` on verified descriptor) and `internal/storage/ownership_test.go` (`F-02`/`F-03` fresh + pre-existing `0644` -> `0600` normal lifecycle + all 4 metadata fields).
- **Verification boundary:** Offline local macOS verification + offline Linux amd64 compile-only cross-compilation (Linux binary is hashed and never executed). Formal Q02 remains suspended; `i2-macos-q02-003` is not consumed.

## Cleanup verification design (F-01)
Inside macOS Standard Sandbox Mode, host-wide `pgrep` (`sysmond service not found`) and `ps` (`EPERM`) are unavailable without disabling sandbox protections. Without disabling the sandbox:
1. Every runner-spawned command runs in its own POSIX session (`start_new_session=True`, `pgid == proc.pid`).
2. `internal/` contains zero `Setsid`/`Setpgid` calls (verified in `identity.log`), so all subordinate helper processes inherit the parent command's `pgid`.
3. Immediately after `proc.wait()`, `runner.py` probes `os.killpg(pgid, 0)` and requires `ESRCH` (zero live processes in `pgid`), recording every `pid`, `pgid`, `exit`, and `post_wait_pgid_esrch` in `processes.jsonl`.
4. At final teardown, `runner.py` re-probes `os.killpg(pgid, 0)` across all recorded `pgid`s, verifies `fixtures == []`, removes the temporary scratch directory, and verifies `scratch_removed == True` in `cleanup.txt`.

## Frozen acceptance criteria (R5-AC1 through R5-AC6)
- **R5-AC1:** `TestDiagnosticSidecarIntegrity/hardlink_sentinel` — fail-closed `ErrUnsafeDiagnosticSidecar`, `probeOwnershipHeld == false`, unchanged sentinel `(dev, ino)`, `Nlink`, byte length, and exact bytes/SHA-256, plus clean recovery after unlinking sidecar.
- **R5-AC2:** `TestDiagnosticSidecarIntegrity/hardlink_ledger` — fail-closed `ErrUnsafeDiagnosticSidecar`, `probeOwnershipHeld == false`, unchanged ledger `(dev, ino)`, `Nlink`, byte length, and exact bytes/SHA-256, plus clean SQLite `integrity_check`/`foreign_key_check` and 11-table logical row equality after unlinking sidecar.
- **R5-AC3:** `TestDiagnosticSidecarIntegrity/{symlink,non_regular_directory,non_regular_fifo}` — fail-closed `ErrUnsafeDiagnosticSidecar` (`ELOOP`/`EISDIR`/`ENXIO` on direct descriptor write), unchanged symlink target bytes/SHA-256, non-blocking FIFO rejection, and `probeOwnershipHeld == false`.
- **R5-AC4:** `TestDiagnosticSidecarIntegrity/normal_lifecycle` — fresh and independently pre-existing (`0644` -> `0600`) valid diagnostic files achieve `0600` regular `Nlink == 1` mode, all 4 metadata fields (`owner_id`, `session_id`, `pid`, `acquired_at` RFC3339Nano) validated for initial and successor owners, committed `Release()`/`Close()` preserves sidecar while dropping OFD lock, and ledger integrity holds.
- **R5-AC5:** Focused Q01 (`TestOwnershipIdentity`), Remediation 004 observers & Schedules 1–3, 10 compatible independent assertions via overlay, full + `-race -cover` `contract`/`storage`/`controller` suites, `gofmt`, `go vet ./...`, `go mod verify`, and process-group/fixture/scratch teardown all pass with zero skips and independent raw-log reconciliation (`F-04`).
- **R5-AC6:** Offline `GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go test -mod=readonly -c ./internal/storage` compiles cleanly on macOS (compile-only; binary hashed and never executed).

## Stop rule
Stop immediately on the first required FAIL or INCONCLUSIVE, clean up safely, preserve the stopped packet, and return to the owner without retry.
