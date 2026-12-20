# Independent Gate B Delta Review Prompt — `docs/q03-harness-r2/`

Perform an independent, strictly **READ-ONLY** static delta review of Antigravity's Q03 Gate B Harness Revision 002 under `docs/q03-harness-r2/`.

Do not execute or import harness code, apply `open.go.patch`, build binaries, run tests, provision storage, contact the Linux guest, modify files, update GitHub, commit, push, merge, or change acceptance status.

## Baseline & Preservation to Verify

- Repository: `/Users/adam/dev/cross/DryDock`, branch `feat/i2-persistent-control-plane`, `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (implementation `ecfc0e5004d780156f4c25be1798c59a1641cd08`).
- Clean tracked working tree and empty index; zero production or existing test changes; four unrelated Issue #1 untracked files preserved unchanged.
- Original R1 (`docs/q03-harness-r1/`) preserved byte-for-byte (`frozen.sha256` = `6c194d1621f7af3938e6ce78418e502807e42bc03e2aaf5d708801be92c0baaf`).
- New R2 (`docs/q03-harness-r2/`) `frozen.sha256` digest and exact 20-entry membership.

## Required Delta Checks

1. **HB-01 (Row E scratch isolation & calibration):** Verify `q03SpawnHelper` sets deduplicated `TMPDIR` in `cmd.Env` *before* `cmd.Start()`, `row_e_opener` emits `scratch-env` proving `capDev != fixtureDev` and `capDev != traceDev`, `checks.py` implements inert stage calibration, and shared host exhaustion is forbidden.
2. **HB-02 (Real WAL generation markers):** Verify `overlay.go.txt` uses real `contract_revisions` + `tasks` + append-only `events` rows (checking `RowsAffected() == 1` and all SQL errors), proves WAL-only residency on `v2_wal_uncheckpointed_marker`, and scans `(busy, log, checkpointed)` on checkpoints.
3. **HB-03 (Fail-closed reconciler):** Verify `cases.json["obligations"]` and `reconcile.py` enforce all 173 cells, 15 parity comparisons, 2 regressions (6 selections), 46 snapshots, 24 helpers, 30 barriers, 6 checkpoints, 18 exhaustion cells, 9 commands, approved binary SHA-256s, cleanup, and outer launch/exit records, and reject empty traces / zero snapshots / duplicates / extras.
4. **HB-04 (Rows C & D completeness):** Verify distinct before/after copy controls, real checkpoints, paired no-opener controls, full post-rejection preservation, observer write denials, contender/observer outcomes, and real rejection-before-successor controls.
5. **HB-05 (Negative fixture isolation):** Verify each `missing_column_*` fixture preserves all 11 tables, 1 index, and all 8 immutability triggers so `verifyExistingSchemaV2` reaches the intended column check (`open.go:355`), and every Row B cell asserts exact `expected_err_substr`.
6. **HB-06 (Process lifecycle, cleanup & first-stop):** Verify checked `emit`/`cmd.Wait()`, `Setpgid: true` helper cleanup, fresh `evidence_dir` enforcement, `cleanup.json` / `before-removal.json`, and `STOP.json` `FAIL` vs `INCONCLUSIVE` classification.
7. **HB-07 (File preservation & SHM attribution):** Verify fail-closed `q03StatSafe`, full 10-attribute `q03FilesEqualStrict`, and affirmative `shm-attribution` (no blanket exemption).
8. **HB-08 (Static report):** Verify `static.md` documents the historical R1 `gofmt` PATH failure, preserves R1 unchanged, and includes the 9-scenario adversarial static evaluation of `reconcile.py`.

Return one verdict (`PASS`, `PASS WITH NON-BLOCKING FINDINGS`, `FAIL`, or `INCONCLUSIVE`), HB-01–HB-08 and QP-01–QP-06 dispositions, any new findings with file/line references, remaining runtime uncertainties, and a recommendation on advancing to Gate C1.
