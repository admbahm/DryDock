# Q03 Acceptance Criteria and Single-Source Evidence Obligations (R4)

All counts below are derived directly from [cases.json](cases.json) and cross-verified against [matrix.json](matrix.json).

| Obligation | Exact Count | Independent Enforcement (`reconcile.py`) |
|---|---|---|
| Matrix commands | **10** | Exact order, binary, `instrumented`, `hooks_nil`, argv flags, `TZ=UTC`/`LC_ALL=C`/`DD_Q03_CMD_ID` env, and pre-verified SHA-256 for `REG1`, `REG2`, `ROW_A`, `ROW_A_PARITY`, `ROW_B`, `ROW_C`, `ROW_D_OBS`, `ROW_D_OWN`, `ROW_E`, `ROW_E_COPY_OBS` |
| Preserved regressions | **2** (**6** Go selections) | `Test002UnsupportedEvidence` (parent + 4 subtests) & `Test002ProbeSchemaV1Rejected` on `storage.uninstrumented.test` |
| Required Q03 cells | **173** | Row A (15) + Row B (102) + Row C (18) + Row D (14) + Row E (24); exact multiplicity `== 1` and exact `expected_outcome` per cell |
| Disabled-hook parity | **15** cells + **9** snapshots | `ROW_A_PARITY` (`hooks_nil=true`) matched against `ROW_A` outcomes AND normalized 11-table logical state |
| Required 11-table snapshots | **46** (**37** ordinary + **9** parity) | Exact multiplicity `== 1` per required cell; all 11 v2 tables, `integrity_check==[["ok"]]`, `foreign_key_check==[]` |
| Per-cell barriers | **30** | Exact hook identity & multiplicity `== 1` (`q03HookAfterMainCopy` 18, `beforeConnect` 6, `q03HookAfterOwnerPreflight` 3, `q03HookAfterOwnerAcquire` 3), causally before `cell-result` |
| Per-cell helpers | **42** (`24` + `18` Option B) | Exact role & multiplicity `== 1` (`row_d_owner_hold` 3, `row_d_contender` 3, `row_e_opener` 18, `row_e_copy_obs` 18), `exit==0`, `gone==true`, `err==""` |
| Per-cell checkpoints | **6** | Row C `TRUNCATE` (3) & `RESTART` (3), multiplicity `== 1`, `busy==0` |
| Per-cell WAL residency | **9** (`3` A + `6` E Stage 3) | Fixture-specific readback: `valid_v2_wal` / Row A (`main_schema_ver==2, wal_schema_ver==2, main_gen != wal_gen`); `wal_dependent_future_v99` (`main_schema_ver==2, wal_schema_ver==99`) |
| Per-cell SHM attribution | **20** | Independent raw-map comparison of separate-directory `exam_before`/`exam_after` vs `ctrl_before`/`ctrl_after` (zero reliance on self-attested booleans) |
| Row E uninstrumented exhaustion | **18** (`ROW_E`) | `*os.PathError` (`fail_op`, `fail_path_suffix`), `errno in {ENOSPC,EDQUOT}`, `device_isolated`, `scratch_clean`, `avail_before_open`/`avail_after_open` |
| Row E Option B direct copy bytes | **18** (`ROW_E_COPY_OBS`) | Direct `q03HookPreflightCopyResult` evidence: Stage 1 (`0` copies + `mkdir`), Stage 2 (`0 < main_bytes_copied < main_source_size`), Stage 3 (`main_bytes_copied == main_source_size` & `0 < wal_bytes_copied < wal_source_size`) |
| Optional Stage 4 | **DEFERRED** | Deferred by owner decision; zero `#14` (Q04B) credit |
