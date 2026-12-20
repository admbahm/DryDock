# Q03 Gate B Harness Revision 008 (`docs/q03-harness-r8/`)

**Authorization status:** Narrowly bounded Gate B static harness corrections (`R7-01`–`R7-04`) + isolated local Python harness component regression testing ONLY. No Go compilation, no Go test execution, no operational harness execution, no qualification binary execution, no storage provisioning, no Linux contact, no production/test/R1–R7 edits.

## Baseline & Preservation

- **Branch:** `feat/i2-persistent-control-plane`
- **Implementation candidate:** `ecfc0e5004d780156f4c25be1798c59a1641cd08` (`source.sha256`: 23/23)
- **Administrative baseline (`HEAD`):** `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (`candidate.sha256`: 36/36)
- **Preserved frozen manifests (byte-for-byte untouched):**
  - R1: `6c194d1621f7af3938e6ce78418e502807e42bc03e2aaf5d708801be92c0baaf`
  - R2: `6c14b5c95ad9a14730e33ecbfd1ac520e6f0e0b64c320d50d6c9deaad58bba42`
  - R3: `ef887994fb318a7f63b4238cc56fcbe19002f062b4bafd2e77a078550461f47a`
  - R4: `83affb2b01882423ba19cc8ddf87268d53ed912ba0244416e3fa7bda037a747c`
  - R5: `7e45d66bbfd001c14f994d35eea66977873db8c6be463e806f4d7e28f5783334`
  - R6: `4164be3112d2a43dc72c332b6a34c62c7ad8a427a22319f6f40ec9c5cc6ee1c9`
  - R7: `3f3770c940218d61e699ec71148925a30ebce2af6793df6816f74d240af68b2e`
- **Status preserved:** `Q01` ACCEPTED · `Q02` ACCEPTED · `Q03` UNQUALIFIED · `I2` UNACCEPTED · `M0` UNQUALIFIED.

## Package Inventory (31 frozen entries + `frozen.sha256` = 32 files; plus external `docs/q03-harness-r8-post-seal.log`)

- Preserved pins & unchanged 4-hook patch (5): `source.sha256`, `candidate.sha256`, `open.go.patch` (`ce2e5503...`), `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`
- Single-source JSON specs (2): `cases.json`, `matrix.json`
- Harness & reconciler sources (5): `checks.py`, `launch.py`, `runner.py`, `reconcile.py`, `overlay.go.txt`
- Isolated Python unit-test suite (6): `tests/synthetic_builder.py`, `tests/test_a_b_provenance_calibration.py`, `tests/test_c_cleanup_ownership.py`, `tests/test_d_e_h_runner_preservation_processes.py`, `tests/test_f_g_attribution_reconciliation.py`, `tests/test_r8_targeted_regressions.py`
- Governance & Phase B formal records (13 + `frozen.sha256`): `README.md`, `revision.md`, `dev-history.md`, `unit-test-matrix.md`, `plan-addendum.md`, `instrumentation.md`, `acceptance.md`, `operations.md`, `compile-only-checkpoint.md`, `static.md`, `review.md`, `formal-verification.log`, `unit-test.log`, `frozen.sha256`
- External post-seal verification record (outside immutable frozen package): `../q03-harness-r8-post-seal.log`
