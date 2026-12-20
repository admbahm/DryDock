# Q03 Gate B Static Verification Report (`r1`)

**Static inspection only.** No Go compilation, test execution, Python import/execution, patch application, scratch provisioning, capability probing, or Linux guest contact occurred.

## 1. Repository and Preservation Checks

| Check | Result |
|---|---|
| Branch & `HEAD` | `feat/i2-persistent-control-plane` at `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (parent `1d986c50...`, grandparent `ecfc0e50...`) |
| Tracked working tree & index | Clean (zero tracked modifications; zero staged changes) |
| Production & test source (`source.sha256`) | **PASS** — 23/23 files verified unchanged against `ecfc0e50` |
| Candidate & governing docs (`candidate.sha256`) | **PASS** — 36/36 files verified unchanged against `37ccbc10` |
| Unrelated Issue #1 untracked files | Preserved unchanged (4 files matching `q02-final/excluded.json`) |
| `internal/storage/open.go` | Unmodified (`b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8`) |

## 2. Static Package Checks

| Check | Scope | Result |
|---|---|---|
| Python AST parse (`ast.parse`, no import/exec) | `launch.py`, `checks.py`, `runner.py`, `reconcile.py` | **PASS** (4/4) |
| Go syntax parse (`/opt/homebrew/bin/gofmt -e` on stdin) | `overlay.go.txt`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt` | **PASS** (3/3) |
| Unified diff dry-run (`patch -s --dry-run -p1`) | `open.go.patch` (`d6ad354a...`) vs unmodified `open.go` (`b05e4f12...`) | **PASS** (0 fuzz, 0 repo writes, expected patched SHA-256 `59fc53e1...`) |
| JSON schema & count reconciliation | `cases.json`, `matrix.json` | **PASS** (`execution_authorized: false`, 173 required cells = 15 A + 102 B + 18 C + 14 D + 24 E, 6 optional Stage 4, 2 preserved regressions, 15 parity checks, 9 commands) |
| Relative Markdown links | All `*.md` in `docs/q03-harness-r1/` | **PASS** (0 broken links) |
| Package seal (`frozen.sha256`) | Exact 19 entries (all files except `frozen.sha256`) | **PASS** (verified after seal generation) |

## 3. Explicit Limitations (Not Verified Statically)

- Go type-checking and compilation of `overlay.go.txt` + `hooks_*.go.txt` against `internal/storage` (requires Gate C/D disposable build authorization).
- Runtime equivalence of `storage.instrumented.test` with nil hooks vs `storage.uninstrumented.test`.
- Actual APFS/ext4 capped-volume creation, filler calibration, and `ENOSPC`/`EDQUOT` reachability across Row E stages.
- Runtime outcome of Row D `post_preflight_unsupported_release/OpenOwned` (documented architectural watch item in `open.go:59-76, 110-155`; preserved as strict FAIL if forbidden mutation occurs).
