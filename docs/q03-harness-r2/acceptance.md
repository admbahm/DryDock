# Q03 Acceptance Criteria and Frozen Evidence Obligations (R2)

Applies `#12`, DD-E05, DD-E09, DD-E10, B8 (schema/open portion), `docs/decisions.md`, the approved Q03 proposal (`cd774f3e...`), and [plan-addendum.md](plan-addendum.md).

## 1. Exact Frozen Obligation Counts (`cases.json["obligations"]`)

| Obligation | Exact Count | Scope / Enforcement |
|---|---|---|
| Matrix commands | **9** | `REG1`, `REG2`, `ROW_A`, `ROW_A_PARITY`, `ROW_B`, `ROW_C`, `ROW_D_OBS`, `ROW_D_OWN`, `ROW_E` |
| Preserved regressions | **2** (6 Go selections) | `Test002UnsupportedEvidence` (parent + 4 subtests) & `Test002ProbeSchemaV1Rejected` (uninstrumented) |
| Required Q03 cells | **173** | Row A (15) + Row B (102) + Row C (18) + Row D (14) + Row E (24) |
| Disabled-hook parity cells | **15** | All 15 Row A cells on `storage.instrumented.test` with `hooks_nil=true`, compared against `ROW_A` |
| Required 11-table snapshots | **46** | 34 across A/C/D/E + 12 parity snapshots; every snapshot requires all 11 v2 tables + `integrity_check==[["ok"]]` + `foreign_key_check==[]` |
| Required barrier hits | **30** | `q03HookAfterMainCopy` (18), `beforeConnect` (6), `q03HookAfterOwnerPreflight` (3), `q03HookAfterOwnerAcquire` (3) |
| Required helper waits | **24** | `row_d_owner_hold` (3), `row_d_contender` (3), `row_e_opener` (18); all must exit `0` with `gone=true` |
| Required checkpoint records | **6** | Row C `wal_checkpoint_passive_truncate` (3) + `wal_truncate_restart` (3); `(busy==0, log, checkpointed)` |
| Required WAL-residency proofs | **3** | Row A `v2_wal_uncheckpointed_marker` × 3 APIs (main-only sees `gen-a`, main+WAL sees `gen-b`) |
| Required Row E exhaustion cells | **18** | 2 sources × 3 stages (`stage1_scratch_mkdir`, `stage2_partial_main_copy`, `stage3_partial_wal_copy`) × 3 APIs; `ENOSPC`/`EDQUOT`, `device_isolated=true`, valid byte counts |
| Optional Stage 4 | **0 (DEFERRED)** | Deferred by owner decision; zero `#14` (Q04B) credit |

## 2. Verdict and First-Stop Rules

- **PASS:** Every single obligation above, exact approved binary SHA-256s (`uninstrumented` != `instrumented`), full 10-attribute file preservation (`Exists`, `Type`, `Dev`, `Ino`, `Links`, `Mode`, `Size`, `MtimeNS`, `SHA256`, `Target`), affirmative `shm-attribution` on accepted observers, cleanup (`cleanup.json`), and outer launch/exit records reconcile with zero errors.
- **FAIL:** Any unsupported acceptance, wrong rejection category, prohibited opener-induced file/sidecar mutation (including `-shm` or `.owner.lock` on rejected opens), mixed main/WAL generation, dual ownership, observer write/init, live fallback on scratch exhaustion, or integrity/FK violation.
- **INCONCLUSIVE:** Empty trace, zero snapshots, missing/duplicate/unexpected cell or subtest, unhit barrier, unreached exhaustion stage, non-exhaustion OS error (`EACCES`/`EROFS`), unverified helper exit, surviving process group, failed cleanup, or missing launch/provenance record.
- **First-stop (`STOP.json`):** Runner stops serially on the first failing command, classifies `verdict` as `FAIL` (if log contains direct test failure) vs `INCONCLUSIVE`, never downgrades an earlier `FAIL` to `INCONCLUSIVE`, preserves partial evidence, and performs bounded cleanup only.
