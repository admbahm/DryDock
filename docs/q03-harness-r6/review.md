# Independent Gate B Delta Review Prompt — `docs/q03-harness-r6/`

Perform an independent, strictly **READ-ONLY** static delta review of Antigravity's Q03 Gate B Harness Revision 006 under `docs/q03-harness-r6/`.

Do not compile, type-check, execute or import harness code, apply `open.go.patch`, run tests, provision storage, contact the Linux guest, modify files, update GitHub, commit, push, merge, or change acceptance status.

## Baseline & Preservation to Verify

- Repository: `/Users/adam/dev/cross/DryDock`, branch `feat/i2-persistent-control-plane`, `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (candidate `ecfc0e5004d780156f4c25be1798c59a1641cd08`).
- Clean tracked tree, empty index, zero production/existing-test changes, four Issue #1 untracked files unchanged.
- R1 (`6c194d16...`), R2 (`6c14b5c9...`), R3 (`ef887994...`), R4 (`83affb2b...`), and R5 (`7e45d66b...`) preserved byte-for-byte.
- `open.go.patch` (`ce2e5503...` -> `eb258e5f...`) unchanged from R4/R5.
- R6 (`docs/q03-harness-r6/frozen.sha256`) digest and exact 22-entry membership.

## Required Delta Checks (`R5-01` through `R5-04`)

1. **R5-01:** Verify `serial_recalibration` is completely removed; verify 3 distinct non-host `st_dev` mounts (`<= 16 MiB` each) + host reserve `>= 2 GiB`, explicit post-calibration `avail_after` bounds per stage, authenticated `fixture-sizes.json` provenance, and tolerance comparison against actual generated `main_size`/`wal_size`.
2. **R5-02:** Verify in-memory `owned_resources` inventory populated only after successful calibration on a verified-empty mount; verify refused mounts and surviving production `drydock-schema-*` dirs are NEVER deleted and recorded in `unresolved_ownership`; verify cleanup exceptions cannot bypass sealing or overwrite an earlier direct `FAIL`.
3. **R5-03:** Verify unchecked `strings.Index` slicing and `fmt.Sscanf` are eliminated in `overlay.go.txt`, replaced by strict `RESULT_JSON` `json.Unmarshal` + `q03ValidateStageResult` with controlled `Q03_VERDICT=INCONCLUSIVE` and immediate cell-local validation before advancing (`-test.failfast`).
4. **R5-04:** Verify `reconcile.py` enforces all 102 Row B `denial` records, all 44 helpers (42 core + 2 control), exact `cmd_id` binding on every mandatory record, complete paired `ROW_E` vs `ROW_E_COPY_OBS` reconciliation, and substantive `calibration.json`/`fixture-sizes.json` validation; audit the updated Producer-Consumer Compatibility Matrix (Mandatory / Conditional / Optional) and 13-row Static Decision Table in `static.md`, plus `compile-only-checkpoint.md`.

Return one verdict (`PASS`, `PASS WITH NON-BLOCKING FINDINGS`, `FAIL`, or `INCONCLUSIVE`), `R5-01`–`R5-04` dispositions, any new findings with file/line references, and a recommendation on authorizing the 4-combination compile-only readiness checkpoint.
