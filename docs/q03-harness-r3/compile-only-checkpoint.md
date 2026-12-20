# Proposed Compile-Only Readiness Checkpoint (Post-R3 Static Review)

**PROPOSAL ONLY — NOT EXECUTED.** For owner consideration *only after* Codex completes an independent static delta review of `docs/q03-harness-r3/` with a passing verdict.

## 1. Objective

Eliminate Go compilation/type-checking uncertainty before Gate C1 scratch provisioning or Gate C2 qualification execution, without running any test, contacting Linux, provisioning storage, or allocating a formal qualification attempt identifier.

## 2. Bounded Scope (If Separately Authorized by Owner)

1. Materialize a clean disposable clone of `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`, detached checkout at `ecfc0e5004d780156f4c25be1798c59a1641cd08`, and verify `source.sha256` (23/23).
2. **Uninstrumented compile-only check:** Place `overlay.go.txt` -> `internal/storage/zz_q03_qual_test.go` and `hooks_uninstrumented.go.txt` -> `internal/storage/zz_q03_hooks_test.go`; run offline `go test -c -o /dev/null ./internal/storage` (`GOPROXY=off`, `GOSUMDB=off`, `CGO_ENABLED=0`, Go 1.24.5) for both `darwin/arm64` and `linux/amd64`.
3. **Instrumented compile-only check:** Verify `open.go` == `b05e4f12...`, apply `open.go.patch` (`d6ad354a...`), verify resultant `open.go` == `59fc53e1...`, swap `hooks_instrumented.go.txt`, and run offline `go test -c -o /dev/null ./internal/storage` for both `darwin/arm64` and `linux/amd64`.
4. **No execution:** Discard compiled output (`-o /dev/null`), run zero tests, remove the disposable clone, record raw command stdout/stderr/exit codes in an external pre-Gate-C administrative directory, and return for owner disposition before Gate C1.
