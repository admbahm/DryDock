# R10-to-R11 Change Inventory & `R10-01`..`R10-06` Disposition Matrix

## 1. Unchanged Inherited Files from Frozen R10
- All Go inputs & specs: `overlay.go.txt`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`, `open.go.patch`, `source.sha256`, `candidate.sha256`, `cases.json`, `matrix.json`
- Python harness core: `checks.py`, `launch.py`, `runner.py`, `reconcile.py`, `apfs_lifecycle.py`
- All 7 inherited unit/property test suites + `tests/synthetic_builder.py` (184 methods)

## 2. Modified & New R11 Files
- **Modified:** `preflight.py` — corrected `build_launcher_argv` to emit exact 13-element consumer-verified vector (`--evidence-dir <evidence_dir> -- <py> -B runner.py run <approval.json>`), added `validate_launcher_argv_contract`, and added `validate_measurement_staging` (`R10-01`, `R10-03`, `R10-04`).
- **New:** `attempt_ledger.py` — persistent atomic (`O_CREAT|O_EXCL`) 6-state single-attempt accounting ledger (`R10-05`).
- **New:** `coordinator.py` — complete 14-step default-disabled `OperationalCoordinator` + CLI connecting preflight, immutable measurement staging, persistent attempt ledger, 7-state APFS lifecycle, launcher handoff, external evidence verification, reconciliation, reverse-order cleanup, and final sealing (`R10-02`, `R10-03`, Section 9).
- **New:** `tests/test_r11_integration_and_fault_injection.py` — consumer argv contract tests (proving frozen R10 vector is rejected), complete 24 end-to-end synthetic scenarios A–X, and 12 targeted fault-injection tests (`R10-06`).
- **New:** `assertion-traceability.json` (220 machine-verified entries), `coordinator-contract.md`, `verify_r11_formal.py` (frozen reviewable verification driver), `formal-freeze.json`, `formal-verification.log`, `formal-summary.json`, `historical-comparisons.json`, `compile-inheritance.json`.

## 3. `R10-01` through `R10-06` Disposition Matrix
| Finding | Severity | Disposition in R11 |
|---|---|---|
| `R10-01` | BLOCKER | **Resolved.** `preflight.build_launcher_argv` emits `"run"` at `argv[11]`; `validate_launcher_argv_contract` & inert consumer-boundary test prove frozen R10 vector is rejected and R11 vector is accepted. |
| `R10-02` | BLOCKER | **Resolved.** `coordinator.py` (`OperationalCoordinator`) implements the complete 14-step default-disabled lifecycle with full dependency injection and reviewed production-facing default handlers. |
| `R10-03` | MAJOR | **Resolved.** `build_launcher_argv` supplies `--evidence-dir <evidence_dir>` at `argv[5:7]`; `determine_terminal_disposition` distinguishes all 9 outcomes and never treats zero process exit alone as PASS. |
| `R10-04` | MAJOR | **Resolved.** `preflight.validate_measurement_staging` binds staged copies byte-for-byte to immutable C1-A3 `fixture-sizes.json` (`67d2a514...`), refuses mutually consistent overrides that disagree with the immutable original, and re-verifies at final handoff. |
| `R10-05` | MAJOR | **Resolved.** `attempt_ledger.py` enforces atomic `O_CREAT|O_EXCL` reservation across independent coordinator instances with 6 explicit states (`UNUSED`, `RESERVED`, `CONSUMED`, `INTERRUPTED`, `COMPLETED`, `UNRESOLVED_REQUIRES_OWNER`). |
| `R10-06` | MAJOR | **Resolved.** `assertion-traceability.json` maps 220 entries (166 R9 + 30 C1-A3 + 18 R10 + 6 R11 findings); `test_r11_integration_and_fault_injection.py` covers all 24 scenarios A–X and 12 targeted fault injections. |
