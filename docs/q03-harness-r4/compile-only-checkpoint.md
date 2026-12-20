# Revised Compile-Only Readiness Checkpoint (Post-R4 Static Review)

**PROPOSAL ONLY — NOT EXECUTED.** For owner consideration *only after* Codex completes an independent static delta review of `docs/q03-harness-r4/` with a passing verdict.

## 1. Objective

Eliminate Go compilation/type-checking uncertainty across all four target/instrumentation combinations before Gate C1 scratch provisioning or Gate C2 qualification execution, without running any test, contacting Linux, provisioning storage, or allocating a formal qualification attempt identifier.

## 2. Four Required Offline Compilation Combinations (Go 1.24.5, `GOPROXY=off`, `GOSUMDB=off`, `CGO_ENABLED=0`)

| # | Target (`GOOS/GOARCH`) | Variant | `internal/storage/open.go` SHA-256 | Overlay Shims |
|---|---|---|---|---|
| 1 | `darwin/arm64` | Uninstrumented | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` | `overlay.go.txt` + `hooks_uninstrumented.go.txt` |
| 2 | `darwin/arm64` | Instrumented (4-hook Option B) | `eb258e5f744a4fd9b3b7bfe4c492b843c7626a708d4f7f2bbc0b794a64a56fb8` | `overlay.go.txt` + `hooks_instrumented.go.txt` |
| 3 | `linux/amd64` | Uninstrumented cross-build | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` | `overlay.go.txt` + `hooks_uninstrumented.go.txt` |
| 4 | `linux/amd64` | Instrumented cross-build (4-hook Option B) | `eb258e5f744a4fd9b3b7bfe4c492b843c7626a708d4f7f2bbc0b794a64a56fb8` | `overlay.go.txt` + `hooks_instrumented.go.txt` |

## 3. Bounded Procedure & Provenance (If Separately Authorized)

1. Materialize a clean disposable clone of `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`, detached checkout at `ecfc0e5004d780156f4c25be1798c59a1641cd08`, and verify `source.sha256` (23/23) and R4 `frozen.sha256`.
2. Run combinations 1 & 3 via `go test -c -o /dev/null ./internal/storage` (capturing exact argv, Go version, `go env`, stdout, stderr, exit code).
3. Apply `docs/q03-harness-r4/open.go.patch` (`ce2e5503...`), verify resultant `open.go` SHA-256 == `eb258e5f...`, swap `hooks_instrumented.go.txt`, and run combinations 2 & 4 via `go test -c -o /dev/null ./internal/storage`.
4. Execute **zero** tests; remove the disposable clone and confirm absence; seal all raw compiler logs, exit records, and provenance pins in a separate external administrative directory with a relative `manifest.sha256`; return for owner disposition before Gate C1.
