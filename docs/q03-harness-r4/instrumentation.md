# Q03 Instrumentation Overlay Specification — 4-Hook Option B (`r4`)

Implements the owner-approved Option B bounded instrumentation extension (`q03HookPreflightCopyResult`) in `docs/q03-harness-r4/open.go.patch` ONLY. Tracked `internal/storage/open.go` remains completely untouched at `ecfc0e50`.

## Exact File and Digest Inventory

| Artifact | Role | SHA-256 |
|---|---|---|
| `internal/storage/open.go` (at `ecfc0e50`) | Original unmodified source | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` |
| `docs/q03-harness-r4/open.go.patch` | 4-hook unified diff (68 lines, 3 hunks) | `ce2e55034d368fd8668e9562f7ea140788e38cb4b77cc75862e061216ea98ceb` |
| `internal/storage/open.go` (disposable clone) | Expected resultant patched source | `eb258e5f744a4fd9b3b7bfe4c492b843c7626a708d4f7f2bbc0b794a64a56fb8` |
| `hooks_uninstrumented.go.txt` | Uninstrumented shim (`q03HooksAvailable()==false`) | Recorded in `frozen.sha256` |
| `hooks_instrumented.go.txt` | 4-hook instrumented shim (`q03HooksAvailable()==true`) | Recorded in `frozen.sha256` |

## Four Nil-Default Package-Internal Hooks

1. **`q03HookAfterOwnerPreflight(dbPath string)`** — `OpenOwned`, after `preflightSchema` (`open.go:65`), before `AcquireControllerOwnership` (`open.go:66`).
2. **`q03HookAfterOwnerAcquire(dbPath string)`** — `OpenOwned`, after `AcquireControllerOwnership` (`open.go:69`), before `openInternal` (`open.go:70`).
3. **`q03HookPreflightCopyResult(dbPath, suffix string, copied int64, err error)`** *(Option B)* — `preflightSchema`, immediately after `n, err := io.Copy(dst, src)` and `closeErr := dst.Close()` (`open.go:561-562`), **before** error returns and **before** `defer os.RemoveAll(dir)` cleans up `dir`. Observes exact `path`, `suffix` (`""` or `"-wal"`), `n`, and `err`.
4. **`q03HookAfterMainCopy(dbPath string)`** — `preflightSchema`, when `suffix == ""` after main copy+close succeed (`open.go:568`), before `"-wal"` open.

## Static Non-Interference and Dual-Binary Separation

- All four hooks are `nil` by default, guarded by `q03HooksMu.RLock()/RUnlock()`, and return `void`. They cannot alter copy operations, error propagation, file lifecycle, transaction behavior, ownership semantics, or `defer os.RemoveAll(dir)` cleanup.
- **`storage.uninstrumented.test` (exact unmodified `ecfc0e50`):** runs `REG1`, `REG2`, `ROW_A` (15), `ROW_B` (102), `ROW_D_OBS` (8), and `ROW_E` (24 uninstrumented controls + uninstrumented exhaustion).
- **`storage.instrumented.test` (`ecfc0e50` + verified `open.go.patch`):** runs `ROW_A_PARITY` (15 cells, `hooks_nil=true`, normalized 11-table logical comparison against `ROW_A`), `ROW_C` (18), `ROW_D_OWN` (6), and `ROW_E_COPY_OBS` (18 direct Option B byte-count observation cells).
- Static inspection cannot prove runtime equivalence; disabled-hook parity and separate `instrumented: true|false` labeling are mandatory.
