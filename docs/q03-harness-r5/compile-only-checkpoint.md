# Revised Compile-Only Readiness Checkpoint (Post-R5 Static Review)

**PROPOSAL ONLY — NOT EXECUTED.** For owner consideration *only after* Codex completes an independent static delta review of `docs/q03-harness-r5/` with a passing verdict.

## 1. Objective & Untracked Proposal Supply

Verify offline Go 1.24.5 compilation and type-checking across all **4 combinations** without running any test, contacting Linux, provisioning scratch storage, or allocating a formal qualification attempt ID.

Because `docs/q03-harness-r5/` is currently an **untracked local proposal directory** in `/Users/adam/dev/cross/DryDock`, a fresh `git clone` of `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` will **not** contain `docs/q03-harness-r5/`. Therefore, the checkpoint procedure supplies R5 explicitly as a hash-verified external input:
1. Verify `docs/q03-harness-r5/frozen.sha256` against the owner-approved R5 manifest SHA-256 and verify all 22 entries before copying.
2. Create a clean disposable clone of `/Users/adam/dev/cross/DryDock` at `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`, detach HEAD to `ecfc0e5004d780156f4c25be1798c59a1641cd08`, and verify `source.sha256` (23/23).
3. Copy ONLY the verified overlay inputs from `docs/q03-harness-r5/` into the disposable clone for each isolated variant (never modifying the primary working repository).

## 2. Four Required Offline Compilation Combinations

Environment for all 4 commands: `GOPROXY=off`, `GOSUMDB=off`, `CGO_ENABLED=0`, pinned Go `1.24.5`, offline cached modules (`go env` and `go version` recorded).

| # | `GOOS/GOARCH` | Variant | Materialized Files in Disposable Clone | `open.go` SHA-256 | Command |
|---|---|---|---|---|---|
| 1 | `darwin/arm64` | Uninstrumented | `zz_q03_qual_test.go` (`overlay.go.txt`) + `zz_q03_hooks_test.go` (`hooks_uninstrumented.go.txt`) | `b05e4f12...` | `go test -c -o /dev/null ./internal/storage` |
| 2 | `linux/amd64` | Uninstrumented cross-build | Same as #1 | `b05e4f12...` | `GOOS=linux GOARCH=amd64 go test -c -o /dev/null ./internal/storage` |
| 3 | `darwin/arm64` | 4-hook Instrumented | Apply `open.go.patch` (`ce2e5503...`), verify `open.go` == `eb258e5f...`, replace `zz_q03_hooks_test.go` with `hooks_instrumented.go.txt` | `eb258e5f...` | `go test -c -o /dev/null ./internal/storage` |
| 4 | `linux/amd64` | 4-hook Instrumented cross-build | Same as #3 | `eb258e5f...` | `GOOS=linux GOARCH=amd64 go test -c -o /dev/null ./internal/storage` |

## 3. Provenance, Output Capture, and Cleanup

- Capture exact argv, environment, `go version`, `go env`, `source.sha256` verification, pre/post-patch `open.go` SHA-256, raw stdout/stderr, and exit code for every command in a separate external administrative directory (outside the repository).
- Execute **zero** tests; discard compiled output (`-o /dev/null`); remove the disposable clone and verify absence (`clone_absent: true`); seal external logs with `manifest.sha256`; return for owner disposition before Gate C1.
