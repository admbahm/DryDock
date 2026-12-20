# Independent Gate B Delta Review Prompt — `docs/q03-harness-r4/`

Perform an independent, strictly **READ-ONLY** static delta review of Antigravity's Q03 Gate B Harness Revision 004 under `docs/q03-harness-r4/`.

Do not execute or import harness code, apply `open.go.patch`, build binaries, run tests, provision storage, contact the Linux guest, modify files, update GitHub, commit, push, merge, or change acceptance status.

## Baseline & Preservation to Verify

- Repository: `/Users/adam/dev/cross/DryDock`, branch `feat/i2-persistent-control-plane`, `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (candidate `ecfc0e5004d780156f4c25be1798c59a1641cd08`).
- Clean tracked tree, empty index, zero production/existing-test changes, four Issue #1 untracked files unchanged.
- R1 (`6c194d16...`), R2 (`6c14b5c9...`), and R3 (`ef887994...`) preserved byte-for-byte.
- R4 (`docs/q03-harness-r4/frozen.sha256`) digest and exact membership.

## Required Delta Checks (`R3-01` through `R3-08` + Option B)

1. **R3-01 & R3-02:** Verify zero hardcoded verification booleans across `overlay.go.txt` and `reconcile.py`; verify separate `examined/` and `control/` directories in `q03PairedFixtureDirs` with matched actor histories and independent raw-map reconciliation.
2. **R3-03 & Option B:** Audit 4-hook `open.go.patch` (`ce2e5503...` -> `eb258e5f...`), `hooks_*.go.txt`, `ROW_E_COPY_OBS` (`TestQ03RowECopyObservation` + `row_e_copy_obs` helper), and `reconcile.py` enforcement of Stage 1 (`0` copies + `mkdir`), Stage 2 (`0 < main_bytes_copied < main_source_size`), and Stage 3 (`main_bytes_copied == main_source_size` & `0 < wal_bytes_copied < wal_source_size`), alongside uninstrumented `ROW_E`.
3. **R3-04:** Verify fixture-specific WAL schema/generation readback (`q03ReadSchemaAndGen`) for `valid_v2_wal` (`2/2`, distinct gen) and `wal_dependent_future_v99` (`2/99`) on disposable copies.
4. **R3-05:** Audit `reconcile.py` loading `matrix.json`, exact argv/env/binary/mode/order, exact multiplicity `== 1`, 64-hex SHA-256 validation on regular files, normalized 11-table logical parity comparison, causal `elapsed_ns` ordering, and zero reliance on self-attested booleans.
5. **R3-06 & R3-07:** Audit pre-launch binary hash verification, measured fixture size binding, attempt-owned calibration markers (`q03-attempt-<id>.owner`), real Stage 1 control `mkdir` check, bounded exception handling, partial evidence sealing, and preservation of earlier direct `FAIL`.
6. **R3-08 & Compile-Only Checkpoint:** Audit `static.md` (R3 procedural disposition, 6-column evidence-obligation audit, static vs predicted vs unknown separation) and `compile-only-checkpoint.md` (all 4 combinations).

Return one verdict (`PASS`, `PASS WITH NON-BLOCKING FINDINGS`, `FAIL`, or `INCONCLUSIVE`), `R3-01`–`R3-08` dispositions, any new findings with file/line references, and a recommendation on authorizing the 4-combination compile-only readiness checkpoint.
