# Q03 Gate B Harness Revision 009 — Requirements-to-Unit-Test Traceability Matrix

**Scope notice:** Isolated local Python component unit testing using synthetic data and mocked OS/process interfaces ONLY. Does NOT establish operational runtime correctness or Q03 qualification.

## 1. Original 131 R8 Test Preservation Assessment

- **Preserved R8 test methods:** All **131** R8 test methods (`137` behavioral cases) are preserved verbatim with their original assertions intact (verified programmatically in `FV-10`).
- **Documented fixture alignment (zero assertion weakening):** Replaced the legacy generic `TestSynthetic` stdout fixture in `tests/test_d_e_h_runner_preservation_processes.py` (and `tests/test_r8_targeted_regressions.py` import) with `pass_log_for_cmd(cmd_id)` returning exact command-appropriate top-level pass lines (`TestOne` for `CMD1`, `TestTwo` for `CMD2`).

## 2. Combined R9 Unit-Test Totals

- **Total test methods:** `166` (`131` preserved R8 + `35` new R9 targeted methods)
- **Total parameterized behavioral cases:** `181` (`137` preserved R8 + `44` new R9, counting 10 subtests in `UT-R9-A03`)
- **Classification:** `30` positive controls (`15` R8 + `15` R9 including 10 matrix patterns) · `12` boundary cases · `107` negative cases · `32` exceptional cases

## 3. Traceability Matrix

| Suite / Category | Module | Test IDs | Requirement / Finding | Methods / Behavioral | Positive Control(s) |
|---|---|---|---|---|---|
| **Preserved R7/R8 Suite** | `tests/test_a_b_*`, `test_c_*`, `test_d_e_h_*`, `test_f_g_*`, `test_r8_*` | `UT-A01`–`UT-R8-C03` | `R5-01`–`R7-04` | `131` / `137` | `UT-G01`, `UT-R8-A01`, `UT-R8-B09`, etc. (`15`) |
| **R9 New 6A. Selected-Test Identity** | `tests/test_r9_runner_identity_regressions.py` | `UT-R9-A01`–`UT-R9-A13` | `R8-01` | `13` / `22` | `UT-R9-A01`, `UT-R9-A02`, `UT-R9-A03` (10 patterns) |
| **R9 New 6B. Helper Identity Agreement** | `tests/test_r9_runner_identity_regressions.py` | `UT-R9-B01`–`UT-R9-B16` | `R8-02` | `16` / `16` | `UT-R9-B01`, `UT-R9-B15` |
| **R9 New 6C. First-Stop Integration** | `tests/test_r9_runner_identity_regressions.py` | `UT-R9-C01`–`UT-R9-C06` | `R8-01`, `R8-02` | `6` / `6` | `UT-R9-C01` |
| **Total** | `6` test modules + `synthetic_builder.py` | `166` unique IDs | `R5-01`–`R8-02` | **`166` / `181`** | `30` positive controls |

## 4. Explicitly Untested Behavior

- Operational execution of compiled Go test binaries, real macOS APFS / Linux ext4 3-device storage calibration & exhaustion, real `Setpgid`/`SIGKILL`/`t.Cleanup` process-group behavior, and real DryDock `internal/storage` runtime execution.
