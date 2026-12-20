# Q03 Instrumentation Overlay Specification (QP-01 Option 2)

## 1. Purpose and Governance

Under Owner Decision 1 (`QP-01`, Option 2), `internal/storage/open.go` in the repository remains byte-for-byte identical to candidate `ecfc0e5004d780156f4c25be1798c59a1641cd08`. Deterministic synchronization for Row C (`preflightSchema` main-to-WAL window) and Row D (`OpenOwned` preflight-to-acquire and acquire-to-connect windows) is supplied exclusively by a hash-pinned, test-only patch ([open.go.patch](open.go.patch)) applied only inside a later owner-authorized disposable build clone.

Observer Row D uses the existing `openObserver(ctx, dbPath, beforeConnect)` seam already present in unmodified `internal/storage/open.go:95-117` and executes on the **uninstrumented** binary.

## 2. Exact File and Digest Inventory

| Artifact | Role | SHA-256 |
|---|---|---|
| `internal/storage/open.go` (at `ecfc0e50`) | Original unmodified source | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` |
| `docs/q03-harness-r1/open.go.patch` | Unified diff (49 lines, 3 hunks) | `d6ad354a173e504fccef926bd192c06624d510cf25b23c4e3892573500288423` |
| `internal/storage/open.go` (in disposable clone) | Expected resultant patched source | `59fc53e1e6c9f46307cc176b9359e1d60c4664edb2fece5724e00259caf00c1c` |
| `hooks_uninstrumented.go.txt` | Virtual `zz_q03_hooks_test.go` for uninstrumented build | Recorded in `frozen.sha256` |
| `hooks_instrumented.go.txt` | Virtual `zz_q03_hooks_test.go` for instrumented build | Recorded in `frozen.sha256` |
| `overlay.go.txt` | Virtual `zz_q03_qual_test.go` (shared by both builds) | Recorded in `frozen.sha256` |

## 3. Exact Instrumentation Points

`open.go.patch` inserts only three nil-default package-internal callback variables guarded by `q03HooksMu sync.RWMutex` and one helper `invokeQ03Hook(get func() func(string), dbPath string)`:

1. **`q03HookAfterOwnerPreflight`** — `OpenOwned`, immediately after `preflightSchema(ctx, dbPath)` returns `nil` (original line 65) and immediately before `AcquireControllerOwnership(dbPath, ownerID)` (original line 66).
2. **`q03HookAfterOwnerAcquire`** — `OpenOwned`, immediately after `AcquireControllerOwnership(dbPath, ownerID)` returns `nil` (original line 69) and immediately before `openInternal(ctx, dbPath, false, lease, true)` (original line 70).
3. **`q03HookAfterMainCopy`** — `preflightSchema`, inside the `for _, suffix := range []string{"", "-wal"}` loop, only when `suffix == ""`, immediately after `io.Copy(dst, src)` and `dst.Close()` both return `nil` (original line 568) and before the loop advances to `suffix == "-wal"`.

## 4. Equivalence Analysis (Static — Not Runtime Proof)

When all three hook variables are `nil` (the default state):
- **Validation logic:** Untouched (`preflightSchema`, `verifyExistingSchemaV2`, `ensureSchema` execute identical statements and branches).
- **Lease lifetime & ownership:** Untouched (`AcquireControllerOwnership`, `lease.Release()`, `ownsLease`, `beginMutation` are unaltered).
- **Error propagation:** `invokeQ03Hook` has return type `void`; it cannot inject, suppress, wrap, or reorder any error.
- **SQLite configuration & pragmas:** `buildDSN`, `buildReadOnlyDSN`, `configureAndVerifyConnection` are untouched.
- **Copy behavior & cleanup:** `os.MkdirTemp`, `defer os.RemoveAll(dir)`, `os.Open`, `os.OpenFile`, `io.Copy`, `dst.Close()` are untouched.
- **Thread safety:** Hook reads acquire `q03HooksMu.RLock()` / `RUnlock()`; test installation acquires `q03HooksMu.Lock()` / `Unlock()`.

**Explicit static-analysis limitation:** Static inspection establishes structural non-interference only. It does **not** prove runtime equivalence (e.g., timing shifts or scheduler effects under contention).

## 5. Dual-Binary Control Strategy and Result Labeling

Every Gate C/D execution builds two distinct binaries from the exact same disposable `ecfc0e50` checkout:

1. **`storage.uninstrumented.test`** (`ecfc0e50` unmodified + `zz_q03_qual_test.go` + `hooks_uninstrumented.go.txt`):
   - Runs `Test002UnsupportedEvidence`, `Test002ProbeSchemaV1Rejected`, Row A (15 cells), Row B (102 cells), uninstrumented Row D (6 observer cells via existing `beforeConnect` + 2 successor controls = 8 cells), and Row E (24 cells).
   - If any test erroneously requests Q03 overlay hooks on this binary, `q03HooksAvailable()` returns `false` and the test fails closed immediately.
2. **`storage.instrumented.test`** (`ecfc0e50` + verified `open.go.patch` + `zz_q03_qual_test.go` + `hooks_instrumented.go.txt`):
   - Runs Row A **disabled-hook parity** (all 15 Row A cells with all three hooks explicitly `nil`, compared against uninstrumented Row A results).
   - Runs Row C (18 cells) and instrumented owner Row D (6 cells).
   - All results from `storage.instrumented.test` are labeled `instrumented: true` in `executions.jsonl` and `reconciliation.json` and reported separately from uninstrumented results.
