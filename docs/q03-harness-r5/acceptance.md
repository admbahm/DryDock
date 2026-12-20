# Q03 Acceptance Criteria and Single-Source Evidence Obligations (R5)

All counts below are derived directly from [cases.json](cases.json) and cross-verified against [matrix.json](matrix.json).

| Obligation | Exact Count | Independent Enforcement (`reconcile.py`) |
|---|---|---|
| Matrix commands | **10** | Exact order, `argv[0]` binary path, full `argv[1:]`, full effective `env`, binary SHA-256, `instrumented`, `hooks_nil` |
| Preserved regressions | **2** (**6** Go selections) | `Test002UnsupportedEvidence` (parent + 4 subtests) & `Test002ProbeSchemaV1Rejected` on `storage.uninstrumented.test` |
| Required Q03 cells | **173** | Row A (15) + Row B (102) + Row C (18) + Row D (14) + Row E (24); exact multiplicity `== 1` and exact `expected_outcome` |
| Disabled-hook parity | **15** cells + **9** snapshots | `ROW_A_PARITY` (`hooks_nil=true`) matched against `ROW_A` outcomes AND normalized 11-table logical state |
| Required 11-table snapshots | **46** (**37** ordinary + **9** parity) | Multiplicity `== 1` per required cell; all 11 v2 tables, `integrity_check==[["ok"]]`, `foreign_key_check==[]`, non-null `rows` arrays |
| Per-cell barriers | **30** | Exact hook identity & multiplicity `== 1`, causally before `cell-result` |
| Per-cell helpers | **44** (**42** core + **2** control) | Core: `row_d_owner_hold` (3), `row_d_contender` (3), `row_e_opener` (18), `row_e_copy_obs` (18); Control (R4-02): `row_d_ctrl_owner_hold` (2); all `exit==0`, `gone==true`, `err==""` |
| Per-cell checkpoints | **6** | Row C `TRUNCATE` (3) & `RESTART` (3), multiplicity `== 1`, `busy==0` (control checkpoint also checked for `busy==0`) |
| Per-cell WAL residency | **9** (`3` A + `6` E Stage 3) | Fixture-specific readback (`2/2` distinct gen on `valid_v2_wal`/Row A; `2/99` on `wal_dependent_future_v99`) |
| Per-cell SHM attribution | **20** | Raw `exam_before`/`exam_after` vs `ctrl_before`/`ctrl_after` (separate dirs, matched actor histories, all 10 file metadata fields, SHM `size>=32768` & `mode=="0600"` if changed) |
| Row E uninstrumented exhaustion | **18** (`ROW_E`) | Immediate cell-local check + offline check: `*os.PathError`, `ENOSPC`/`EDQUOT`, isolation, cleanup |
| Row E Option B direct copy bytes | **18** (`ROW_E_COPY_OBS`) | Immediate cell-local check + offline cross-check against `ROW_E`: `copy_events` (non-null JSON array!), `source_path`, `err`, Stage 1 (`[]` + `mkdir`), Stage 2 (`0 < main < main_size`), Stage 3 (`main==main_size` & `0 < wal < wal_size`) |
| Optional Stage 4 | **DEFERRED** | Deferred by owner decision; zero `#14` (Q04B) credit |
