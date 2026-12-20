# Independent Codex Delta-Review Prompt — Q03 Gate B Harness Revision 008

Perform an independent, read-only delta review of Antigravity's Q03 Gate B Harness Revision 008 (`docs/q03-harness-r8/`), its targeted regression unit-test suite, and its external post-seal verification record (`docs/q03-harness-r8-post-seal.log`).

## Baseline & Frozen Identities

- Repository: `/Users/adam/dev/cross/DryDock`, branch `feat/i2-persistent-control-plane`
- Implementation candidate: `ecfc0e5004d780156f4c25be1798c59a1641cd08` (`source.sha256`: 23/23)
- Administrative baseline (`HEAD`): `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (`candidate.sha256`: 36/36)
- Preserved R1–R7 frozen manifests (byte-for-byte untouched):
  - R1: `6c194d1621f7af3938e6ce78418e502807e42bc03e2aaf5d708801be92c0baaf`
  - R2: `6c14b5c95ad9a14730e33ecbfd1ac520e6f0e0b64c320d50d6c9deaad58bba42`
  - R3: `ef887994fb318a7f63b4238cc56fcbe19002f062b4bafd2e77a078550461f47a`
  - R4: `83affb2b01882423ba19cc8ddf87268d53ed912ba0244416e3fa7bda037a747c`
  - R5: `7e45d66bbfd001c14f994d35eea66977873db8c6be463e806f4d7e28f5783334`
  - R6: `4164be3112d2a43dc72c332b6a34c62c7ad8a427a22319f6f40ec9c5cc6ee1c9`
  - R7: `3f3770c940218d61e699ec71148925a30ebce2af6793df6816f74d240af68b2e`
- Revised package: `docs/q03-harness-r8/` (verify `frozen.sha256`, all 31 entries, and external `docs/q03-harness-r8-post-seal.log`)

## Required Independent Review Objectives

1. **Baseline & preservation:** Independently verify `HEAD`, clean tracked tree, R1–R7 byte-for-byte integrity, 4 unrelated Issue #1 untracked files, `source.sha256` (23/23 vs `ecfc0e5`), and `candidate.sha256` (36/36 vs `37ccbc10`).
2. **Disposition of `R7-01`–`R7-04`:**
   - `R7-01`: Verify `helper-groups.jsonl` mandatory reconciliation (44 registrations, mandatory fields, `pgid == pid`, independent PID derivation from `helper-groups.jsonl`, 1:1 registration↔completion PID check, `cleanup.json["helper_groups"]` agreement).
   - `R7-02`: Verify `overlay.go.txt` registers `t.Cleanup` immediately after `cmd.Start()` BEFORE `q03RegisterHelperGroup`, and handles every registration error with immediate `SIGKILL` + `Wait` + `q03Inconclusive`.
   - `R7-03`: Verify `runner.evaluate_command_evidence` stops immediately before dispatching the next command on empty log, skipped test, non-executed test, malformed/missing/unexpected helper registration, missing helper-wait completion, or cleanup/survival error while preserving earlier substantive `FAIL`.
   - `R7-04`: Verify `FV-01`..`FV-12` in `formal-verification.log` and external `FV-13` in `docs/q03-harness-r8-post-seal.log` reconcile exactly with reported totals.
3. **Targeted regression testing:** Inspect all 131 test methods (137 behavioral cases), confirm all 102 R7 test assertions remain intact, verify documented fixture alignments, and verify `UT-G01` + `UT-R8-A01..A17`, `UT-R8-B01..B09`, `UT-R8-C01..C03`.
4. **Compile-only checkpoint readiness:** Assess `compile-only-checkpoint.md` for readiness to execute the separately authorized 4-combination offline `go test -c` checkpoint.

Return one overall verdict (`PASS`, `PASS WITH NON-BLOCKING FINDINGS`, `FAIL`, or `INCONCLUSIVE`) and stop at the independent review gate.
