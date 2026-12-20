# Q03 Acceptance Criteria and Single-Source Evidence Obligations (R6)

All counts below are derived directly from [cases.json](cases.json) and cross-verified against [matrix.json](matrix.json).

| Obligation | Exact Count | Independent Enforcement (`reconcile.py`) |
|---|---|---|
| Matrix commands | **10** | Exact order, `argv[0]`, full `argv`, full effective `env`, binary SHA-256, `instrumented`, `hooks_nil` |
| Preserved regressions | **2** (**6** Go selections) | `Test002UnsupportedEvidence` (parent + 4 subtests) & `Test002ProbeSchemaV1Rejected` on `storage.uninstrumented.test` |
| Required Q03 cells | **173** | Row A (15) + Row B (102) + Row C (18) + Row D (14) + Row E (24); exact `cmd_id` binding, multiplicity `== 1`, exact `expected_outcome` |
| Row B denials (R5-04) | **102** | Exact multiplicity `== 1` per Row B cell, `cmd_id == "ROW_B"`, `expected_substr == per_cell_denials[cid]`, `expected_substr in err` |
| Disabled-hook parity | **15** cells + **9** snapshots | `ROW_A_PARITY` (`hooks_nil=true`) matched against `ROW_A` outcomes AND normalized 11-table logical state |
| Required 11-table snapshots | **46** (**37** ordinary + **9** parity) | Multiplicity `== 1` per required cell, exact `cmd_id`, all 11 v2 tables, `integrity_check==[["ok"]]`, `foreign_key_check==[]` |
| Per-cell barriers | **30** | Exact hook identity, `cmd_id`, multiplicity `== 1`, causally before `cell-result` |
| Per-cell helpers | **44** (**42** core + **2** control) | Exact role, cell, `cmd_id`, multiplicity `== 1`, `exit==0`, `gone==true`, `err==""` |
| Per-cell checkpoints | **6** | Row C `TRUNCATE` (3) & `RESTART` (3), `cmd_id == "ROW_C"`, multiplicity `== 1`, `busy==0` |
| Per-cell WAL residency | **9** (`3` A + `6` E Stage 3) | Fixture-specific readback (`2/2` distinct gen on `valid_v2_wal`/Row A; `2/99` on `wal_dependent_future_v99`), exact `cmd_id` |
| Per-cell SHM attribution | **20** | Raw `exam_before`/`exam_after` vs `ctrl_before`/`ctrl_after` (separate dirs, matched actor histories, all 10 file metadata fields, SHM `size>=32768` & `mode=="0600"` if changed) |
| Row E uninstrumented exhaustion | **18** (`ROW_E`) | Immediate typed JSON cell-local check + offline check + `fixture-sizes.json` tolerance check |
| Row E Option B direct copy bytes | **18** (`ROW_E_COPY_OBS`) | Immediate typed JSON cell-local check + offline cross-check vs `ROW_E` (`api`, `stage`, `fail_op`, `fail_path`, `errno`, sizes within tolerance, `copy_events`) |
| Calibration & fixture sizing (R5-01) | **3** distinct non-host devices | Substantive `calibration.json` + `fixture-sizes.json` validation: 3 distinct `stage_devs`, post-calibration `avail_after` bounds, `stage1_mkdir_errno in {ENOSPC,EDQUOT}` |
| Optional Stage 4 | **DEFERRED** | Deferred by owner decision; zero `#14` (Q04B) credit |
