# R9-to-R10 Change Inventory & `C1A3-01`..`C1A3-06` Disposition Matrix

## 1. Unchanged Inherited R9 Files (Byte-for-Byte Identical)
- `overlay.go.txt` (`9b1dd1b2669f5b96f6661d1b2885860b768ffdbf35e8fe2315baa46bf5481c81`)
- `hooks_uninstrumented.go.txt` (`b4ff2f564f0486086877f2661dcbbe3bb72aeeb5c88068ff5af02d3c13392d75`)
- `hooks_instrumented.go.txt` (`52ddffd159e87fd6e8076bfbacd28e5f2a93027ae78521e8ed0f58ff8ccee109`)
- `open.go.patch` (`ce2e55034d368fd8668e9562f7ea140788e38cb4b77cc75862e061216ea98ceb`)
- `source.sha256`, `candidate.sha256`, `cases.json`, `matrix.json`, `launch.py`, `runner.py`
- `acceptance.md`, `instrumentation.md`, `operational-validation-proposal.md`, `operations.md`, `plan-addendum.md`, `static.md`, `unit-test-matrix.md`
- Inherited R9 unit test files: `tests/test_a_b_provenance_calibration.py`, `tests/test_c_cleanup_ownership.py`, `tests/test_d_e_h_runner_preservation_processes.py`, `tests/test_f_g_attribution_reconciliation.py`, `tests/test_r8_targeted_regressions.py`, `tests/test_r9_runner_identity_regressions.py`

## 2. Modified R10 Python & Synthetic Test Files
- `checks.py`: Implemented Option A (`C1A3-02`) — `validate_allocation_block_size` (`allocation_block_size = statvfs.f_frsize`, `preferred_io_size = statvfs.f_bsize` recorded separately, strict `(0, 65536]` validation, no silent `4096` fallback), `first_aligned_in_interval`, `aligned_target_in_interval`, fail-closed `stage_capacity_bounds` (rejecting empty intervals or intervals without an aligned value), and pre-mutation capacity check + raw observation recording in `calibrate_stage_dir`.
- `reconcile.py`: Strengthened `verify_calibration_and_sizes` (`C1A3-02`, `C1A3-06`) to independently reconstruct bounds from policy, fixture sizes, and raw `f_frsize`/`f_bsize` observations; rejects wrong allocation units, missing raw observations, negative/inconsistent before/after capacities, contradictory bounds, duplicate/missing/out-of-order/unknown stages, device mismatches, and `cleanup.json` `outstanding_obligations`.
- `tests/synthetic_builder.py`: Populated mandatory R10 raw filesystem observation fields (`cap_dev`, `f_frsize`, `f_bsize`, `allocation_block_size`, `preferred_io_size`, `avail_before`, `bound_min`, `bound_max`) in the valid synthetic fixture.

## 3. New R10 Files
- `preflight.py`: Operational preflight & single-use `OperationalHandoff` connecting verified preflight to `launch.py` (`C1A3-03`, `C1A3-04`).
- `apfs_lifecycle.py`: Explicit 7-state APFS resource lifecycle & cleanup state machine (`C1A3-05`).
- `tests/test_r10_c1a3_corrections_and_properties.py`: Expanded Section 9 Groups A–F unit & deterministic independent-oracle property tests (18 methods, 1,344+ property combinations).
- Documentation & formal verification records: `README.md`, `revision.md`, `operational-preflight-contract.md`, `calibration-math.md`, `gate-c1b-proposal.md`, `dev-history.md`, `review.md`, `formal-freeze.json`, `formal-verification.log`, `formal-summary.json`, `historical-comparisons.json`, `compile-inheritance.json`.

## 4. `C1A3-01` through `C1A3-06` Disposition Matrix
| Finding | Scope | Disposition |
|---|---|---|
| `C1A3-01` | C1-A3 execution-history reconciliation | **Resolved (Phase A Checkpoint PASS).** Sealed separately at `docs/q03-gate-c1a3-reconciliation/` (`e88088df...`, post-seal `a2363edd...`); all 4 failed invocations recovered verbatim from `transcript_full.jsonl` and proven outside formal execution (draft checks or CPython parse-time `SyntaxError` before statement 1). |
| `C1A3-02` | Option A calibration block-size correction | **Resolved in R10 `checks.py` & `reconcile.py`.** Uses `statvfs.f_frsize` as allocation unit, records `f_bsize` separately, fails closed on invalid/oversized/contradictory observations or empty/unalignable intervals. |
| `C1A3-03` | Complete operational handoff | **Resolved in R10 `preflight.py`.** `OperationalHandoff` + `build_launcher_argv` connects verified preflight to `launch.py`, enforces default-disabled execution, single handoff per attempt, zero automatic retries, and distinct launcher/runner/exception status. |
| `C1A3-04` | Provenance & approval consistency | **Resolved in R10 `preflight.py`.** Authoritative `approval.json`; CLI expected-digest flags must match (never override); distinguishes `measurement_only` vs `operational_binaries` provenance; refuses measurement binary as operational binary; non-self-referential R10 manifest verification. |
| `C1A3-05` | APFS 7-state lifecycle & cleanup | **Resolved in R10 `apfs_lifecycle.py`.** Nonzero `attach` enters `UNKNOWN_ATTACHMENT_STATE` and requires independent `/sbin/mount` + `hdiutil info` confirmation before `.dmg` disposal; preserves images and blocks PASS on any outstanding obligation. |
| `C1A3-06` | Cross-variant calibration & reconciler | **Resolved in R10 `reconcile.py` & `tests/test_r10_c1a3_corrections_and_properties.py`.** Verified against preserved C1-A3 variants (`458752/362592`, `458752/350232`) and midpoint (`458752/356412`); independent bound reconstruction rejects all listed defect classes. |
