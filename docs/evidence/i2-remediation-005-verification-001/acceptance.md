# I2 Remediation 005 — Frozen Verification Plan (Verification 001)

Frozen before the first verification build or test execution.

- **Baseline commit:** `381993d0f6e026738cec5c05a833669e838a8751` (parent `5102d99b7a88d806c5bd24af25f88aacdfae3c22`, branch `feat/i2-persistent-control-plane`)
- **Original proposal SHA-256:** `78abfdfc8f2b03dd7b5bf6e16379947c7ed9ec89d57e636784aa523a0c5a6b75`
- **Revised approved assignment SHA-256:** `abf81959bc3765021325addf784ddb3a75b38f8ee121b6b39d64d81426710998`
- **Authorized scope:** `internal/storage/ownership.go` and `internal/storage/ownership_test.go` only.
- **Verification boundary:** Offline local macOS verification + offline Linux amd64 compile-only cross-compilation (Linux binary is hashed and never executed). Formal Q02 remains suspended; `i2-macos-q02-003` is not consumed.

## Frozen acceptance criteria

- **R5-AC1 (Hard-linked sentinel):** `TestDiagnosticSidecarIntegrity/hardlink_sentinel` proves fail-closed `ErrUnsafeDiagnosticSidecar`, `probeOwnershipHeld == false`, unchanged sentinel `(dev, ino)`, `Nlink`, byte length, and exact bytes/SHA-256, and clean subsequent acquisition after removing only the sidecar link.
- **R5-AC2 (Hard-linked ledger):** `TestDiagnosticSidecarIntegrity/hardlink_ledger` proves fail-closed `ErrUnsafeDiagnosticSidecar`, `probeOwnershipHeld == false`, unchanged ledger `(dev, ino)`, `Nlink`, byte length, and exact bytes/SHA-256, plus clean SQLite `integrity_check`, `foreign_key_check`, and 11-table logical row equality after removing only the sidecar link.
- **R5-AC3 (Symlink & non-regular files):** `TestDiagnosticSidecarIntegrity/{symlink,non_regular_directory,non_regular_fifo}` prove fail-closed `ErrUnsafeDiagnosticSidecar` (plus `ELOOP`/`EISDIR`/`ENXIO` on direct descriptor write), unchanged symlink target bytes/SHA-256, non-blocking FIFO rejection, and `probeOwnershipHeld == false`.
- **R5-AC4 (Normal lifecycle):** `TestDiagnosticSidecarIntegrity/normal_lifecycle` proves `0600` regular diagnostic sidecar write, ledger integrity, committed `Release()`/`Close()` behavior (drops OFD lock without removing sidecar), and clean successor acquisition/update.
- **R5-AC5 (No regressions):** Focused Q01 (`TestOwnershipIdentity`), Remediation 004 observers & Schedules 1–3 (`TestOpenObserversDoNotCreateOrMutate`, `TestPreopenedObserversCannotMutateDuringOwnership`, `TestOwnershipAcquiredDuringObserverOpenInOtherProcess`, `TestOwnershipAcquiredDuringObserverOpen`, `TestOwnershipLeaseSpansTransactionResolution`), 10 compatible independent assertions via overlay, full + `-race -cover` `contract`/`storage`/`controller` suites, `gofmt`, `go vet ./...`, and `go mod verify` all pass with zero skips and clean teardown.
- **R5-AC6 (Offline Linux amd64 cross-compile):** `GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go test -mod=readonly -c ./internal/storage` compiles cleanly offline on macOS (compile-only; never executed).

## Stop rule
Stop immediately on the first required FAIL or INCONCLUSIVE (compile, format, vet, test failure, skip/empty selection, binary hash mismatch, historical manifest mismatch, or incomplete cleanup), preserve the stopped packet, clean up safely, and return to the owner without retry.
