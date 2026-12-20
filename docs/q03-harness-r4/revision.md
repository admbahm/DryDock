# Q03 Gate B Harness Revision 004 — R3-to-R4 Delta Record

Preserves [R1](../q03-harness-r1/) (`6c194d16...`), [R2](../q03-harness-r2/) (`6c14b5c9...`), and [R3](../q03-harness-r3/) (`ef887994...`) byte-for-byte.

## R3-01 through R3-08 Resolution Summary

| ID | Severity | R3 Defect | R4 Resolution |
|---|---|---|---|
| **R3-01** | BLOCKER | Rows C and D emitted hardcoded `paired_control_verified: true` and `non_shm_equal: true` without performing the comparison | Removed ALL hardcoded verification booleans across the entire harness; `overlay.go.txt` performs actual matched comparisons and emits raw `exam_before`, `exam_after`, `ctrl_before`, `ctrl_after` file maps; `reconcile.py` independently computes non-SHM strict equality and paired-control consistency from raw maps. |
| **R3-02** | BLOCKER | Examined and control fixtures shared the same directory, polluting directory snapshots | `q03PairedFixtureDirs(t)` places examined and control fixtures in separate, equivalent disposable directories (`examined/` and `control/`) with matched initial contents and matched actor histories. |
| **R3-03** | BLOCKER | Row E lacked direct pre-cleanup `io.Copy` partial-copy byte evidence | Implemented owner-approved Option B 4th hook `q03HookPreflightCopyResult` in `open.go.patch` (`ce2e5503...` -> `eb258e5f...`) and added `ROW_E_COPY_OBS` (`18` cells on `storage.instrumented.test`) directly observing Stage 1 (`0` copy events + `mkdir`), Stage 2 (`0 < main_bytes_copied < main_source_size`), and Stage 3 (`main_bytes_copied == main_source_size` and `0 < wal_bytes_copied < wal_source_size`), while preserving uninstrumented `ROW_E` (`24` cells). |
| **R3-04** | MAJOR | Row E future-schema Stage 3 emitted hardcoded `{"gen":"e-b"}` despite inserting schema version 99 | Replaced hardcoded WAL observation with actual fixture-specific readback on disposable copies (`q03ReadSchemaAndGen` for main-only vs main+WAL), verifying `main_schema_ver=2, wal_schema_ver=2, main_gen != wal_gen` on `valid_v2_wal` and `main_schema_ver=2, wal_schema_ver=99` on `wal_dependent_future_v99` in `reconcile.py`. |
| **R3-05** | MAJOR | `reconcile.py` did not load `matrix.json`, missed exact argv/env/multiplicity/hash/logical-parity/causal-ordering checks, and trusted self-attested booleans | `reconcile.py` loads and cross-checks `matrix.json` against `cases.json`, enforces exact argv flags & env (`TZ=UTC`, `LC_ALL=C`, `DD_Q03_CMD_ID`), exact multiplicity `== 1` across WAL/SHM/gen/barrier/checkpoint/helper/file/exhaustion/copy-obs records, 64-hex SHA-256 on all regular files, normalized 11-table logical parity comparison (`ROW_A` vs `ROW_A_PARITY`), causal `elapsed_ns` ordering, and independent raw-map verification (zero reliance on self-attested booleans). |
| **R3-06** | MAJOR | Binary hash mismatch only caught after launch; calibration used unverified defaults and unowned filler removal | `runner.py` verifies all approved binary SHA-256s **before** launching any process; `checks.py` binds calibration to actual measured fixture sizes, writes an attempt-owned marker `q03-attempt-<id>.owner`, refuses to delete any filler/scratch without verified current-attempt ownership, and checks real Stage 1 `mkdir` `ENOSPC`/`EDQUOT`. |
| **R3-07** | MAJOR | Calibration, launch, trace write, and cleanup exceptions could abort before sealing partial evidence | `runner.py` wraps calibration, execution, and cleanup in bounded `try/except` blocks that record `STOP.json`, preserve earlier direct `FAIL` over later cleanup/evidence uncertainty, verify process-group absence across all layers, and seal partial evidence on every failure path. |
| **R3-08** | MAJOR | R3 procedural link-check failure undocumented; static report lacked end-to-end evidence-obligation trace | `static.md` documents the exact R3 unsuccessful static verification command (broken link to not-yet-written `static.md`), includes a full 6-column evidence-obligation audit, and reassesses all static claims with explicit separation of static verification, predicted runtime behavior, and unknowns. |

## Unchanged Files from R3 (Byte-Identical)

- `source.sha256` (`737b3340...`)
- `candidate.sha256` (`ef9c02fd...`)
- `launch.py` (`4fe62ca0...`)
