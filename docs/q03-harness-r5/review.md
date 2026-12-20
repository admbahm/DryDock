# Independent Gate B Delta Review Prompt — `docs/q03-harness-r5/`

Perform an independent, strictly **READ-ONLY** static delta review of Antigravity's Q03 Gate B Harness Revision 005 under `docs/q03-harness-r5/`.

Do not execute or import harness code, apply `open.go.patch`, build binaries, run tests, provision storage, contact the Linux guest, modify files, update GitHub, commit, push, merge, or change acceptance status.

## Baseline & Preservation to Verify

- Repository: `/Users/adam/dev/cross/DryDock`, branch `feat/i2-persistent-control-plane`, `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (candidate `ecfc0e5004d780156f4c25be1798c59a1641cd08`).
- Clean tracked tree, empty index, zero production/existing-test changes, four Issue #1 untracked files unchanged.
- R1 (`6c194d16...`), R2 (`6c14b5c9...`), R3 (`ef887994...`), and R4 (`83affb2b...`) preserved byte-for-byte.
- `open.go.patch` (`ce2e5503...` -> `eb258e5f...`) unchanged from R4.
- R5 (`docs/q03-harness-r5/frozen.sha256`) digest and exact 22-entry membership.

## Required Delta Checks (`R4-01` through `R4-07`)

1. **R4-01:** Audit non-nil slice initialization in `overlay.go.txt`, strict runtime type checks in `reconcile.py` (no `TypeError` on `None`/malformed fields), and the 13-record Producer-Consumer Compatibility Matrix in `static.md` (including Stage 1/2/3 JSON shapes).
2. **R4-02:** Audit matched `row_d_ctrl_owner_hold` on `ctrlPath` in Row D `post_preflight_owner_holds`, checked control checkpoints in Row C, and tightened SHM validation (`size >= 32768`, `mode == "0600"`, valid SHA-256, non-SHM + control stability).
3. **R4-03:** Audit `copy-obs` fields (`source_path`, `err`, `copy_events`) and `reconcile.py` cross-check against `ROW_E` `exhaustion` records across Stages 1–3.
4. **R4-04 & R4-05:** Audit reproducible `fixture-sizes.json` binding, `checks.py:verify_stage_capacities` (3 distinct `st_dev` OR explicit `serial_recalibration`), empty-mount precondition before ownership marker creation, target-attributed cleanup, and exception-safe sealing in `runner.py`.
5. **R4-06:** Audit immediate cell-local stage/copy-event checks inside `TestQ03RowECopyObservation` and `TestQ03RowEScratchExhaustion`.
6. **R4-07 & Compile-Only Checkpoint:** Audit exact `argv[0]`, full `argv`, full effective `env`, all 10 file metadata fields, unknown event `kind` rejection in `reconcile.py`, and untracked R5 supply rules in `compile-only-checkpoint.md`.

Return one verdict (`PASS`, `PASS WITH NON-BLOCKING FINDINGS`, `FAIL`, or `INCONCLUSIVE`), `R4-01`–`R4-07` dispositions, any new findings with file/line references, and a recommendation on authorizing the 4-combination compile-only readiness checkpoint.
