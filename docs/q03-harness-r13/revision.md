# R11-to-R12 Change Inventory & `R11-01`..`R11-07` Disposition Matrix

## 1. Unchanged Inherited Files from Frozen R11
- All Go inputs & specs: `overlay.go.txt`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`, `open.go.patch`, `source.sha256`, `candidate.sha256`, `cases.json`, `matrix.json`
- Python harness modules: `checks.py`, `launch.py`, `runner.py`, `reconcile.py`, `preflight.py`, `apfs_lifecycle.py`, `attempt_ledger.py`
- All 8 inherited test suites + `tests/synthetic_builder.py` (198 methods)

## 2. Modified & New R12 Files
- **Modified:** `coordinator.py` — complete CLI-to-handler binding (`build_coordinator_for_cli`, `default_apfs_prepare`, `default_apfs_cleanup`), immutable inner vs outer evidence sealing (`verify_inner_manifest`, `default_outer_seal`), authoritative runner behavioral outcome extraction (`extract_authoritative_runner_outcome`, `default_launcher_exec` without fabricated fields), incremental resource ownership (`owned_sink`), and exception-safe phase boundaries with emergency disposition preservation (`R11-01`..`R11-04`).
- **New:** `verify_traceability.py` — AST + `unittest -v` execution-verified assertion-level traceability checker (`R11-05`).
- **Updated:** `assertion-traceability.json` — 234 concrete assertion-level entries (166 R9 + 30 C1-A3 individually reconciled + 18 R10 + 14 R11 + 6 R12 findings) (`R11-05`).
- **New:** `tests/test_r12_actual_adapters_and_faults.py` — actual default Python adapter end-to-end integration test + all 26 targeted defects A–Z (`R11-06`, Section 9).
- **New:** `evidence-and-outcome-contract.md`, `verify_r12_formal.py`, `formal-freeze.json`, `formal-verification.log`, `formal-summary.json`, `historical-comparisons.json`, `compile-inheritance.json`.

## 3. `R11-01` through `R11-07` Disposition Matrix
| Finding | Severity | Disposition in R12 |
|---|---|---|
| `R11-01` | BLOCKER | **Resolved.** `coordinator.build_coordinator_for_cli(ns)` binds all 6 reviewed production-facing handlers (`default_apfs_prepare`, `default_apfs_cleanup`, `default_launcher_exec`, `default_external_verify`, `default_reconcile`, `default_outer_seal`) when `--mode execute --enable-operational-handlers` is passed; `validate_only` never binds operational handlers. |
| `R11-02` | BLOCKER | **Resolved.** Inner `evidence_dir` is strictly immutable; coordinator records (`PRELIMINARY_UNSEALED`), `outer-manifest.sha256`, and external `<op_root>/<attempt_id>-outer-post-seal.json` live strictly outside `evidence_dir`. Inner `evidence_dir/manifest.sha256` is verified both immediately after runner completion and after outer sealing. |
| `R11-03` | BLOCKER | **Resolved.** `default_launcher_exec` returns only actual process fields; `extract_authoritative_runner_outcome` derives `runner_exit` & `runner_verdict` from `outer_dir/<attempt_id>-exit.json`, `evidence_dir/STOP.json`, and `evidence_dir/executions.jsonl`. Affirmative verified `PASS` is required; demonstrated behavioral `FAIL` takes precedence over wrapper/cleanup/sealing errors. |
| `R11-04` | MAJOR | **Resolved.** Incremental `owned_sink` registers each APFS resource BEFORE `diskutil image create`; every phase boundary catches exceptions without bypassing cleanup, terminal disposition, or best-effort emergency preservation (`<op_root>/<attempt_id>-emergency-disposition.json`). |
| `R11-05` | MAJOR | **Resolved.** `verify_traceability.py` verifies exact AST existence AND actual `unittest -v` execution of all 234 concrete entries across all 205 R12 test methods, detecting nonexistent, unexecuted, and duplicate mappings. |
| `R11-06` | MAJOR | **Resolved.** `test_r12_actual_adapters_and_faults.py` executes a complete successful synthetic lifecycle through the actual default Python adapter chain (mocking only lowest-level OS/subprocess boundaries). |
| `R11-07` | MINOR | **Recorded separately without modifying frozen R11.** R11 `formal-freeze.json` contains **42** matching frozen source identities (previous narrative report stated 41). R12 source counts are machine-generated directly from `formal-freeze.json`. |
