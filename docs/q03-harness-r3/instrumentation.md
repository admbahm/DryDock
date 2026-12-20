# Q03 Instrumentation Overlay Specification (QP-01 Option 2, R3)

`open.go.patch` is byte-identical to R1 and R2 (`d6ad354a173e504fccef926bd192c06624d510cf25b23c4e3892573500288423`), transforming unmodified `internal/storage/open.go` (`b05e4f12...`) into `59fc53e1...` ONLY inside a later authorized disposable build clone.

- **Three approved nil-default hooks:** `q03HookAfterOwnerPreflight` (`open.go:65`), `q03HookAfterOwnerAcquire` (`open.go:69`), `q03HookAfterMainCopy` (`open.go:568`).
- **Dual-binary split:** `storage.uninstrumented.test` runs `REG1`, `REG2`, `ROW_A`, `ROW_B`, `ROW_D_OBS`, `ROW_E`; `storage.instrumented.test` runs `ROW_A_PARITY` (`hooks_nil=true`, 15 cells + 9 parity snapshots), `ROW_C`, and `ROW_D_OWN`.
- **Bounded extension proposal (NOT applied):** See [instrumentation-extension-proposal.md](instrumentation-extension-proposal.md) for the R2-02 owner decision on Row E pre-cleanup partial byte counts.
