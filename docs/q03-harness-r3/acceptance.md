# Q03 Acceptance Criteria and Single-Source Evidence Obligations (R3)

All counts below are derived directly from [cases.json](cases.json) (`37` ordinary snapshots + `9` parity snapshots = `46` total).

| Obligation | Exact Count | Per-Cell / Per-Command Enforcement (`reconcile.py`) |
|---|---|---|
| Matrix commands | **9** | Exact order, binary (`uninstrumented`/`instrumented`), `hooks_nil`, and argv `-test.run=` regex for `REG1`, `REG2`, `ROW_A`, `ROW_A_PARITY`, `ROW_B`, `ROW_C`, `ROW_D_OBS`, `ROW_D_OWN`, `ROW_E` |
| Preserved regressions | **2** (**6** Go selections) | `Test002UnsupportedEvidence` (parent + 4 subtests) & `Test002ProbeSchemaV1Rejected` on `storage.uninstrumented.test` |
| Required Q03 cells | **173** | Row A (15) + Row B (102) + Row C (18) + Row D (14) + Row E (24); exact multiplicity == 1 and exact `expected_outcome` per cell |
| Disabled-hook parity cells | **15** | Exactly 1 parity result per Row A cell on `storage.instrumented.test` (`hooks_nil=true`), matching `ROW_A` outcomes + exact 9 parity snapshots |
| Required 11-table snapshots | **46** (**37** ordinary + **9** parity) | Row A (9) + Row C (15) + Row D (10) + Row E (3) + Parity (9); exact multiplicity == 1 per required cell, all 11 v2 tables, `integrity_check==[["ok"]]`, `foreign_key_check==[]` |
| Required barriers | **30** | Per-cell exact hook identity (`per_cell_barriers`): `q03HookAfterMainCopy` (18), `beforeConnect` (6), `q03HookAfterOwnerPreflight` (3), `q03HookAfterOwnerAcquire` (3) |
| Required helpers | **24** | Per-cell exact role (`per_cell_helpers`), spawn, wait, `exit==0`, `gone==true`, `err==""`: `row_d_owner_hold` (3), `row_d_contender` (3), `row_e_opener` (18) |
| Required checkpoints | **6** | Per-cell `checkpoint` records on Row C `wal_checkpoint_passive_truncate` (3) and `wal_truncate_restart` (3) with `busy==0` |
| Required WAL-residency proofs | **9** | Row A `v2_wal_uncheckpointed_marker` (3) + Row E `stage3_partial_wal_copy` (6): `main_only_gen != wal_gen` and `wal_bytes > 0` |
| Required SHM attributions | **20** | All 20 accepted observer opens (`per_cell_shm_attribution`): paired no-opener control comparison, non-SHM strict equality, affirmative attribution |
| Required exhaustion cells | **18** | Per-cell `stage`, `fail_op` (`mkdir`/`write`), `fail_path_suffix` (`/check.db`/`/check.db-wal`), `errno in {ENOSPC,EDQUOT}`, `device_isolated==true`, `scratch_clean==true`, valid `avail_before_open`/`avail_after_open` |
| Optional Stage 4 | **DEFERRED** | Deferred by owner decision; zero `#14` (Q04B) credit |

## Verdict & First-Stop Classification (R2-05)

- Tests emit structured `Q03_VERDICT=FAIL` vs `Q03_VERDICT=INCONCLUSIVE` lines.
- `runner.py` parses structured `Q03_VERDICT=` lines first: a Go framework `--- FAIL:` marker alone **never** upgrades `Q03_VERDICT=INCONCLUSIVE` to `FAIL`.
- Earlier direct `FAIL` is always preserved over later cleanup uncertainty.
