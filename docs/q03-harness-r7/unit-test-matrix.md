# Q03 Gate B Harness Revision 007 — Requirements-to-Unit-Test Traceability Matrix

**Scope notice:** Isolated local Python unit testing of R7 harness components using synthetic fixtures and mocked OS/process interfaces ONLY. Passing harness unit tests does NOT prove Go compilation, DryDock production correctness, or Q03 qualification.

## Summary Counts (Expected & Independently Classified)

- **Test methods:** `102` (`108` parameterized behavioral cases counting 3 subtests in `UT-A10`, 3 in `UT-B09`, and 3 in `UT-B10` as 9 distinct behavioral cases instead of 3)
- **Positive controls:** `11` (`UT-A01`, `UT-A02`, `UT-B01`, `UT-B06`, `UT-B08`, `UT-B11`, `UT-B16`, `UT-C01`, `UT-C06`, `UT-D01`, `UT-E07`, `UT-H01`, `UT-G01` -> `13` positive controls)
- **Boundary cases:** `12` (`UT-B05`..`UT-B18` boundary checks, `UT-F16`, `UT-F18`)
- **Negative cases:** `56` (manifest/provenance, capacity, cleanup refusal, verdict refusal, attribution & reconciliation single-obligation variants)
- **Exceptional cases:** `27` (partial calibration rollback, Stage 1 control `mkdir` success, cleanup unlink exception, `STOP.json`/`cleanup.json`/`manifest.sha256` write & readback failures, outer timeout + helper termination, surviving helper/outer PGIDs, `EPERM` killpg)

## Category-by-Category Matrix

| Category | Module | Test IDs | Requirement / Finding | Case Count (Methods / Behavioral) | Key Positive Control(s) |
|---|---|---|---|---|---|
| **A. Baseline & Provenance** | `tests/test_a_b_provenance_calibration.py` | `UT-A01`–`UT-A12` | `R6-01`, `R6-02` | `12` / `14` | `UT-A01`, `UT-A02` |
| **B. Calibration & Capacity** | `tests/test_a_b_provenance_calibration.py` | `UT-B01`–`UT-B18` | `R5-01`, `R6-02` | `18` / `22` | `UT-B01`, `UT-B06`, `UT-B08`, `UT-B11`, `UT-B16` |
| **C. Cleanup Ownership** | `tests/test_c_cleanup_ownership.py` | `UT-C01`–`UT-C16` | `R5-02`, `R6-05` | `16` / `16` | `UT-C01`, `UT-C06`, `UT-C12` |
| **D. Verdict & First-Stop** | `tests/test_d_e_h_runner_preservation_processes.py` | `UT-D01`–`UT-D14` | `R5-03`, `R6-03` | `14` / `14` | `UT-D01` |
| **E. Evidence Preservation** | `tests/test_d_e_h_runner_preservation_processes.py` | `UT-E01`–`UT-E10` | `R6-03` | `10` / `10` | `UT-E07` |
| **F. Trace Attribution** | `tests/test_f_g_attribution_reconciliation.py` | `UT-F01`–`UT-F23` | `R6-04`, `R5-04` | `23` / `23` | `UT-G01` |
| **G. Complete Synthetic Reconciliation** | `tests/test_f_g_attribution_reconciliation.py` | `UT-G01` + 25 isolated single-obligation variants (`UT-F01..F23`, `UT-H07..H08`) | `R6-02`..`R6-05` | `1` positive + `25` variants | `UT-G01` (full 10-cmd, 173-cell, 102-denial, 44-helper, 46-snap, 30-barrier, 6-ckpt, 9-wal, 20-shm, 18+18 Row E) |
| **H. Exceptional Process Accounting** | `tests/test_d_e_h_runner_preservation_processes.py`, `tests/test_f_g_attribution_reconciliation.py` | `UT-H01`–`UT-H08` | `R6-05` | `8` / `8` | `UT-H01` |
| **Total** | `4` test modules + `synthetic_builder.py` | `UT-A01`..`UT-H08` | `R6-01`–`R6-06`, `R5-01`–`R5-04` | **`102` methods / `108` behavioral cases** | `13` positive controls |

## Explicitly Untested Behavior (Out of Gate B Scope)

- Go compilation, type-checking, and runtime execution of `overlay.go.txt`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`, and `open.go.patch`.
- Real OS `subprocess.Popen`, real `os.killpg` process-group signaling, real macOS APFS / Linux ext4 `statvfs` block-alignment, real 3-device disk image mounting, and actual `ENOSPC`/`EDQUOT` exhaustion.
- Real SQLite WAL/SHM behavior and real DryDock `internal/storage` production execution.
