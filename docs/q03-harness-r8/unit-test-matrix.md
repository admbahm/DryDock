# Q03 Gate B Harness Revision 008 — Requirements-to-Unit-Test Traceability Matrix

**Scope notice:** Isolated local Python unit testing of R8 harness components using synthetic fixtures and mocked OS/process interfaces ONLY. Does NOT establish Go compilation, production correctness, or Q03 qualification.

## 1. Existing R7 Test Preservation Assessment

- **Preserved R7 test methods:** All **102** R7 test methods (`108` parameterized behavioral cases) are preserved verbatim with their original assertions intact.
- **Documented fixture-only alignments to newly enforced R8 obligations (zero assertion weakening):**
  1. `tests/synthetic_builder.py`: added complete 44-entry `helper-groups.jsonl` matching `helper-wait` completions and `cleanup.json["helper_groups"]` (`R7-01`).
  2. `tests/test_d_e_h_runner_preservation_processes.py`: updated mock passing `FakeProc` stdout from `b"PASS\n"` to `b"--- PASS: TestSynthetic (0.00s)\nPASS\n"` to match real `go test -v` output (`R7-03`), and set `expected_helpers: 1` with matching `helper-wait` trace in `UT-H01`.

## 2. Combined R8 Unit-Test Totals

- **Total test methods:** `131` (`102` preserved R7 + `29` new R8 targeted regression methods)
- **Total parameterized behavioral cases:** `137` (`108` preserved R7 + `29` new R8)
- **Classification:** `15` positive controls · `12` boundary cases · `80` negative cases · `30` exceptional cases

## 3. Traceability Matrix

| Suite / Category | Module | Test IDs | Requirement / Finding | Methods / Behavioral | Positive Control(s) |
|---|---|---|---|---|---|
| **R7 Preserved A. Baseline & Provenance** | `tests/test_a_b_provenance_calibration.py` | `UT-A01`–`UT-A12` | `R6-01`, `R6-02` | `12` / `14` | `UT-A01`, `UT-A02` |
| **R7 Preserved B. Calibration & Capacity** | `tests/test_a_b_provenance_calibration.py` | `UT-B01`–`UT-B18` | `R5-01`, `R6-02` | `18` / `22` | `UT-B01`, `UT-B06`, `UT-B08`, `UT-B11`, `UT-B16` |
| **R7 Preserved C. Cleanup Ownership** | `tests/test_c_cleanup_ownership.py` | `UT-C01`–`UT-C16` | `R5-02`, `R6-05` | `16` / `16` | `UT-C01`, `UT-C06`, `UT-C12` |
| **R7 Preserved D. Verdict & First-Stop** | `tests/test_d_e_h_runner_preservation_processes.py` | `UT-D01`–`UT-D14` | `R5-03`, `R6-03` | `14` / `14` | `UT-D01` |
| **R7 Preserved E. Evidence Preservation** | `tests/test_d_e_h_runner_preservation_processes.py` | `UT-E01`–`UT-E10` | `R6-03` | `10` / `10` | `UT-E07` |
| **R7 Preserved F/G/H. Attribution & Synthetic Recon** | `tests/test_f_g_attribution_reconciliation.py`, `tests/test_d_e_h_runner_preservation_processes.py` | `UT-F01`–`UT-F23`, `UT-G01`, `UT-H01`–`UT-H08` | `R6-04`, `R6-05`, `R7-01` | `32` / `32` | `UT-G01` (44 regs + 44 waits + 173 cells), `UT-H01` |
| **R8 New 7A. Helper Registration Reconciliation** | `tests/test_r8_targeted_regressions.py` | `UT-R8-A01`–`UT-R8-A17` | `R7-01` | `17` / `17` | `UT-R8-A01` |
| **R8 New 7B. Immediate First-Stop Enforcement** | `tests/test_r8_targeted_regressions.py` | `UT-R8-B01`–`UT-R8-B09` | `R7-03` | `9` / `9` | `UT-R8-B09` |
| **R8 New 7C. Exceptional Preservation** | `tests/test_r8_targeted_regressions.py` | `UT-R8-C01`–`UT-R8-C03` | `R7-01`–`R7-03` | `3` / `3` | *(negative/exceptional)* |
| **Total** | `5` test modules + `synthetic_builder.py` | `131` unique IDs | `R5-01`..`R7-04` | **`131` / `137`** | `15` positive controls |

## 4. Explicitly Untested Behavior

- Go compilation, type-checking, and runtime execution of `overlay.go.txt` (including `R7-02` `t.Cleanup` ordering under real `os/exec` + `syscall.Kill`), `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`, and `open.go.patch`.
- Real OS `Popen`, `killpg`, `statvfs`, 3-device disk-image mounts, actual `ENOSPC`/`EDQUOT`, and DryDock `internal/storage` runtime behavior.
