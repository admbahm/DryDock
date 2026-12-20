# Independent Gate B Delta Review Prompt — `docs/q03-harness-r3/`

Perform an independent, strictly **READ-ONLY** static delta review of Antigravity's Q03 Gate B Harness Revision 003 under `docs/q03-harness-r3/`.

Do not execute or import harness code, apply `open.go.patch`, build binaries, run tests, provision storage, contact the Linux guest, modify files, update GitHub, commit, push, merge, or change acceptance status.

## Baseline & Preservation to Verify

- Repository: `/Users/adam/dev/cross/DryDock`, branch `feat/i2-persistent-control-plane`, `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (candidate `ecfc0e5004d780156f4c25be1798c59a1641cd08`).
- Clean tracked tree, empty index, zero production/existing-test changes, four Issue #1 untracked files unchanged.
- R1 (`docs/q03-harness-r1/frozen.sha256` = `6c194d16...`) and R2 (`docs/q03-harness-r2/frozen.sha256` = `6c14b5c9...`) preserved byte-for-byte.
- R3 (`docs/q03-harness-r3/frozen.sha256`) digest and exact 22-entry membership.

## Required Delta Checks (`R2-01` through `R2-08`)

1. **R2-01:** Cross-check every Go symbol, struct, field, and method call in `overlay.go.txt` (especially `makeParsedContract` + `s.AdmitContract`) against `internal/storage/` at `ecfc0e50`.
2. **R2-02:** Audit Row E `*os.PathError` (`Op` + `Path` suffix), `>= 256 KiB` padded `main`/`-wal`, Stage 3 WAL residency, integrated `checks.py` calibration in `runner.py`, and [instrumentation-extension-proposal.md](instrumentation-extension-proposal.md) (confirming `open.go.patch` was NOT extended without authorization).
3. **R2-03:** Audit `reconcile.py` per-command binary/argv, exact per-cell expected outcome, multiplicity == 1, exact 37 ordinary + 9 parity = 46 snapshots, per-cell barriers/helpers/checkpoints/generations/exhaustion/SHM/WAL-residency, and substantive non-empty file checks.
4. **R2-04:** Audit Row C/D permitted generations, writer lifecycle through WAL observation boundaries, genuine before/after copy controls, and paired no-opener controls.
5. **R2-05:** Audit structured `Q03_VERDICT=FAIL|INCONCLUSIVE` classification, actual `scratch_absent` verification, and safe helper PGID teardown (never signaling an already-exited historical PGID).
6. **R2-06:** Audit paired-control `shm-attribution` in `overlay.go.txt` and `reconcile.py`.
7. **R2-07:** Confirm single-source count consistency (`37` ordinary + `9` parity = `46` snapshots) across all R3 files.
8. **R2-08:** Audit all 19 adverse static scenarios in `static.md` against actual enforcing lines in `reconcile.py` and `runner.py`, plus [compile-only-checkpoint.md](compile-only-checkpoint.md).

Return one verdict (`PASS`, `PASS WITH NON-BLOCKING FINDINGS`, `FAIL`, or `INCONCLUSIVE`), `R2-01`–`R2-08` dispositions, any new findings with file/line references, remaining runtime uncertainties, and recommendations on the R2-02 extension proposal and compile-only checkpoint.
