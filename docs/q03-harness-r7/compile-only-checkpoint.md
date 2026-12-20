# Revised Compile-Only Readiness Checkpoint (Post-R7 Independent Review)

**PROPOSAL ONLY — NOT EXECUTED.** For owner consideration *only after* Codex completes an independent delta review of `docs/q03-harness-r7/` with a passing verdict.

## 1. Objective & Untracked R7 Proposal Supply

Verify offline Go 1.24.5 (`GOTOOLCHAIN=local`, `CGO_ENABLED=0`, `GOPROXY=off`, `GOSUMDB=off`, explicit `GOOS` and `GOARCH` selection) compilation and type-checking across all **4 combinations** without running any test, contacting Linux, provisioning scratch storage, or allocating a formal qualification attempt ID.

Because `docs/q03-harness-r7/` is an untracked local proposal directory:
1. Verify `docs/q03-harness-r7/frozen.sha256` against the owner-approved R7 manifest SHA-256 and verify all 30 entries before copying.
2. Create a clean disposable clone of `/Users/adam/dev/cross/DryDock` at administrative baseline `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (verifying `candidate.sha256` 36/36 against `37ccbc10`), then detach `HEAD` to implementation candidate `ecfc0e5004d780156f4c25be1798c59a1641cd08` and verify `source.sha256` (23/23 against `ecfc0e5`).
3. Supply ONLY the verified overlay files from `docs/q03-harness-r7/` into the disposable clone for each isolated variant (never modifying the primary working repository).

## 2. Four Required Offline Compilation Combinations

| # | `GOOS/GOARCH` | Variant | Materialized Files in Disposable Clone | `open.go` SHA-256 | Command |
|---|---|---|---|---|---|
| 1 | `darwin/arm64` | Uninstrumented | `zz_q03_qual_test.go` (`overlay.go.txt`) + `zz_q03_hooks_test.go` (`hooks_uninstrumented.go.txt`) | `b05e4f12...` | `go test -c -o /dev/null ./internal/storage` |
| 2 | `linux/amd64` | Uninstrumented cross-build | Same as #1 | `b05e4f12...` | `GOOS=linux GOARCH=amd64 go test -c -o /dev/null ./internal/storage` |
| 3 | `darwin/arm64` | 4-hook Instrumented | Apply `open.go.patch` (`ce2e5503...`), verify `open.go` == `eb258e5f...`, replace `zz_q03_hooks_test.go` with `hooks_instrumented.go.txt` | `eb258e5f...` | `go test -c -o /dev/null ./internal/storage` |
| 4 | `linux/amd64` | 4-hook Instrumented cross-build | Same as #3 | `eb258e5f...` | `GOOS=linux GOARCH=amd64 go test -c -o /dev/null ./internal/storage` |

## 3. Provenance, Output Capture, and Cleanup

- Capture exact argv, environment, `go version`, `go env`, `source.sha256` verification, pre/post-patch `open.go` SHA-256, raw stdout/stderr, and exit code for every command in a separate external administrative directory.
- Execute **zero** tests; discard compiled output (`-o /dev/null`); remove the disposable clone and verify absence; seal external logs with `manifest.sha256`; return for owner disposition before Gate C1.
