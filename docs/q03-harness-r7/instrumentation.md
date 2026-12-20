# Q03 Instrumentation Overlay Specification — 4-Hook Option B (`r6`)

Byte-identical to R4 and R5 (`open.go.patch` unchanged; no instrumentation expansion):

- **Original `internal/storage/open.go`:** `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` (untouched in repository).
- **4-hook `open.go.patch` (68 lines, 3 hunks):** `ce2e55034d368fd8668e9562f7ea140788e38cb4b77cc75862e061216ea98ceb`.
- **Expected patched `open.go` (disposable clone only):** `eb258e5f744a4fd9b3b7bfe4c492b843c7626a708d4f7f2bbc0b794a64a56fb8`.
- **Four nil-default `void` hooks:** `q03HookAfterOwnerPreflight`, `q03HookAfterOwnerAcquire`, `q03HookPreflightCopyResult`, `q03HookAfterMainCopy`.
- **Dual-binary split:** `storage.uninstrumented.test` (`REG1`, `REG2`, `ROW_A`, `ROW_B`, `ROW_D_OBS`, `ROW_E`) vs `storage.instrumented.test` (`ROW_A_PARITY`, `ROW_C`, `ROW_D_OWN`, `ROW_E_COPY_OBS`).
