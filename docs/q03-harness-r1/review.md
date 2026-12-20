# Independent Gate B Static Review Prompt — `docs/q03-harness-r1/`

You are acting as the independent static reviewer of Antigravity's Gate B Q03 harness proposal under `docs/q03-harness-r1/`.

This is a **strictly READ-ONLY static review**. Do not execute or import harness code, apply `open.go.patch`, build binaries, run tests, provision scratch storage, contact the Linux guest, modify files, update GitHub, commit, push, merge, or change acceptance status.

## Baseline to Verify Independently

- Repository: `/Users/adam/dev/cross/DryDock`, branch `feat/i2-persistent-control-plane`.
- Implementation candidate: `ecfc0e5004d780156f4c25be1798c59a1641cd08`.
- Administrative child: `1d986c5019a88cc60b31a583e6fc3b72ca669e85`.
- Q02 administrative closeout (`HEAD`): `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`.
- Approved Q03 proposal manifest: `cd774f3e867587caac195f2f6267d1a2c3800a3694b23de5c93918b3715ac378`.
- Handoff manifest: `4563b0c297f1e83a3b4b6eefb0dd729b79658462e6f858975345e86badf3392a`.
- `docs/q03-harness-r1/frozen.sha256` (verify exact membership, digest, and all 19 entries).
- Confirm zero modifications to production source (`internal/`, `cmd/`, `go.mod`, `go.sum`), existing tests, historical evidence, Q02 archives, or the four unrelated Issue #1 untracked files.

## Required Independent Checks

1. **QP-01 (Option 2 instrumentation overlay):** Inspect `open.go.patch` (`d6ad354a...`), `instrumentation.md`, `hooks_uninstrumented.go.txt`, and `hooks_instrumented.go.txt` against unmodified `internal/storage/open.go` (`b05e4f12...`). Verify in-memory patch application produces `59fc53e1...`, check nil-hook structural non-interference, and verify uninstrumented vs. instrumented result separation and disabled-hook parity.
2. **QP-02 (Isolated capped scratch):** Review `operations.md`, `checks.py`, `cases.json`, `matrix.json`, and `overlay.go.txt` Row E. Verify strict `TMPDIR` isolation for the opener child alone, `ENOSPC`/`EDQUOT`-only enforcement, Stage 1–3 reachability, and separate optional Stage 4 treatment with zero Q04B credit.
3. **QP-03 (Row B negative fixtures):** Verify every required table (11), index (1), immutability trigger (8), v2 column (3), special target (directory, FIFO, dangling symlink), and original negative fixture (8) is isolated and safely inspected (`Lstat` before read).
4. **QP-04 (Row A positive controls):** Verify `absent`, `zero_byte`, `v2_wal_checkpointed`, `v2_wal_uncheckpointed_marker`, and `v2_delete_mode` across `Open`, `OpenReadOnly`, and `OpenOwned`.
5. **QP-05 (Sidecar attribution):** Verify strict zero-opener-mutation on all rejected opens (including `-shm` and `.owner.lock`, especially in Row D `OpenOwned` post-preflight unsupported transition), observer `-shm`-only allowance on accepted opens, and explicit owner effects.
6. **QP-06 (API separation & preserved regressions):** Verify `Open`, `OpenReadOnly`, and `OpenOwned` are listed separately and `Test002UnsupportedEvidence` / `Test002ProbeSchemaV1Rejected` are preserved unmodified.
7. **Harness completeness & static quality:** Inspect `overlay.go.txt`, `runner.py`, `reconcile.py`, `checks.py`, `launch.py`, `cases.json`, `matrix.json`, and `static.md` for missing cases, weakened assertions, hidden sleeps, unimplemented Row D/E subcases in `overlay.go.txt`, or reconciliation gaps.

## Required Return

Return one verdict (`PASS`, `PASS WITH NON-BLOCKING FINDINGS`, `FAIL`, or `INCONCLUSIVE`), severity-ranked findings with exact file/line references, QP-01–QP-06 disposition matrix, remaining uncertainties requiring Gate C/D runtime observation, and an explicit recommendation on advancing to Gate C1 (macOS capability & scratch preflight).
