# Q03 Instrumentation Overlay Specification (QP-01 Option 2, R2)

Identical Option 2 instrumentation overlay as R1 (`open.go.patch` byte-identical):

| Artifact | Role | SHA-256 |
|---|---|---|
| `internal/storage/open.go` (at `ecfc0e50`) | Original unmodified source | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` |
| `docs/q03-harness-r2/open.go.patch` | Unified diff (49 lines, 3 hunks) | `d6ad354a173e504fccef926bd192c06624d510cf25b23c4e3892573500288423` |
| `internal/storage/open.go` (disposable clone) | Expected patched source | `59fc53e1e6c9f46307cc176b9359e1d60c4664edb2fece5724e00259caf00c1c` |
| `hooks_uninstrumented.go.txt` | Uninstrumented shim (`q03HooksAvailable()==false`) | `963848cd86aacc9c0989d74eb00bbeaf898d51ec805d78e7a974dbd7b414e61a` |
| `hooks_instrumented.go.txt` | Instrumented shim (`q03HooksAvailable()==true`) | `b12a5feb2888c09c4da580b0ccf3629bff5ada113cf4f9d5a86ff06e1996eff6` |

## Instrumentation Points and Nil-Hook Non-Interference

1. `q03HookAfterOwnerPreflight`: `OpenOwned` between `preflightSchema` (line 65) and `AcquireControllerOwnership` (line 66).
2. `q03HookAfterOwnerAcquire`: `OpenOwned` between `AcquireControllerOwnership` (line 69) and `openInternal` (line 70).
3. `q03HookAfterMainCopy`: `preflightSchema` after `suffix == ""` copy+close (line 568) and before `suffix == "-wal"`.

`invokeQ03Hook` is `void`, RLock-protected, and a pure no-op when hooks are `nil`. Static analysis establishes structural non-interference only, not runtime equivalence. Dual-binary execution + 15-cell `ROW_A_PARITY` (comparing uninstrumented `ROW_A` outcomes, snapshots, and file-preservation results against `storage.instrumented.test` with `hooks_nil=true`) are mandatory.
