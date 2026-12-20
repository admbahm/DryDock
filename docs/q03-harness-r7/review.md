# Independent Codex Delta-Review Prompt — Q03 Gate B Harness Revision 007

Perform an independent, read-only delta review of Antigravity's Q03 Gate B Harness Revision 007 (`docs/q03-harness-r7/`) and its isolated Python harness component unit-test suite and evidence.

## Baseline & Frozen Identities

- Repository: `/Users/adam/dev/cross/DryDock`, branch `feat/i2-persistent-control-plane`
- Implementation candidate: `ecfc0e5004d780156f4c25be1798c59a1641cd08` (`source.sha256`: 23/23)
- Administrative baseline (`HEAD`): `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (`candidate.sha256`: 36/36)
- Preserved R1–R6 frozen manifests (must remain byte-for-byte untouched):
  - R1: `6c194d1621f7af3938e6ce78418e502807e42bc03e2aaf5d708801be92c0baaf`
  - R2: `6c14b5c95ad9a14730e33ecbfd1ac520e6f0e0b64c320d50d6c9deaad58bba42`
  - R3: `ef887994fb318a7f63b4238cc56fcbe19002f062b4bafd2e77a078550461f47a`
  - R4: `83affb2b01882423ba19cc8ddf87268d53ed912ba0244416e3fa7bda037a747c`
  - R5: `7e45d66bbfd001c14f994d35eea66977873db8c6be463e806f4d7e28f5783334`
  - R6: `4164be3112d2a43dc72c332b6a34c62c7ad8a427a22319f6f40ec9c5cc6ee1c9`
- Revised package: `docs/q03-harness-r7/` (verify `docs/q03-harness-r7/frozen.sha256` and all 30 entries)

## Required Independent Review Objectives

1. **Baseline & preservation (`R6-01`, `R6-06`):** Independently verify `HEAD`, clean tracked tree, R1–R6 byte-for-byte integrity, 4 unrelated Issue #1 untracked files, `source.sha256` (23/23 vs `ecfc0e5`), `candidate.sha256` (36/36 vs `37ccbc10`), the 9-file administrative reconciliation in `revision.md`, and the R6-06 procedural deviation record.
2. **Disposition of `R6-01`–`R6-06`:** Independently verify each fix across `checks.py`, `launch.py`, `runner.py`, `reconcile.py`, `overlay.go.txt`, `cases.json`, and `matrix.json`.
3. **Unit-test suite & evidence evaluation:** Independently inspect `tests/synthetic_builder.py`, `tests/test_a_b_provenance_calibration.py`, `tests/test_c_cleanup_ownership.py`, `tests/test_d_e_h_runner_preservation_processes.py`, `tests/test_f_g_attribution_reconciliation.py`, `unit-test-matrix.md`, `dev-history.md`, `unit-test.log`, and `formal-verification.log`. Confirm tests exercise real R7 component logic, include positive controls, assert intended failure reasons, remain strictly synthetic/isolated, and do not conflate harness component unit tests with Go compilation or Q03 qualification.
4. **Obligation preservation:** Confirm all 173 cells, 15 parity cells, 102 Row B denials, 46 snapshots (`37 + 9`), 30 barriers, 44 helpers (`24 + 18 + 2`), 6 checkpoints, 9 WAL-residency, 20 SHM attribution, 18 exhaustion + 18 copy-obs, 2 regression groups (6 selections), and unchanged 4-hook Option B patch (`ce2e5503...`) remain intact.
5. **Compile-only checkpoint readiness:** Assess `compile-only-checkpoint.md` for readiness to execute the separately authorized 4-combination offline `go test -c` checkpoint.

Return one overall verdict (`PASS`, `PASS WITH NON-BLOCKING FINDINGS`, `FAIL`, or `INCONCLUSIVE`) and stop at the independent review gate.
