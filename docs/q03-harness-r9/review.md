# Independent Codex Delta-Review Prompt — Q03 Gate B Harness Revision 009

Perform an independent, read-only delta review of Antigravity's Q03 Gate B Harness Revision 009 (`docs/q03-harness-r9/`) and its external post-seal verification record (`docs/q03-harness-r9-post-seal.log`).

## Baseline & Frozen Identities

- Repository: `/Users/adam/dev/cross/DryDock`, branch `feat/i2-persistent-control-plane`
- Implementation candidate: `ecfc0e5004d780156f4c25be1798c59a1641cd08` (`source.sha256`: 23/23)
- Administrative baseline (`HEAD`): `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (`candidate.sha256`: 36/36)
- Preserved R8 frozen manifest: `96ffc0249f91ab07707d5aa3584f5530bea50412d4ef5af557857a3dd6e4c8ed` (external post-seal: `d4a463b4cc5a2cad08cdcf4237c7ee3d8127bac346d59451e80e95338f6645fe`)
- Accepted Attempt 002 manifest: `3b8d101931cdd5b63d4748118978328ead6b368042fd4e50e1dc465c960bc449` (external post-seal: `5eeb7ab54c0f0f67fd5858189d26597817bca4725771b7b0aa33dee611dec861`, procedure: `055a837997d3f2f358137b31cd86a5c4b8385aea47cdeaea3672a9ece541de45`)
- Revised package: `docs/q03-harness-r9/` (verify `frozen.sha256`, all 33 entries, `comparison-records.json`, and external `docs/q03-harness-r9-post-seal.log`)

## Required Independent Review Objectives

1. **Compiled-input & spec inheritance:** Verify `overlay.go.txt` (`9b1dd1b2...`), `hooks_uninstrumented.go.txt` (`b4ff2f56...`), `hooks_instrumented.go.txt` (`52ddffd1...`), `open.go.patch` (`ce2e5503...`), `cases.json`, `matrix.json`, `source.sha256`, `candidate.sha256`, `checks.py`, `launch.py`, and `reconcile.py` are byte-for-byte identical to R8.
2. **Disposition of `R8-01` and `R8-02`:** Inspect `runner.py` (`expected_top_level_test`, `derive_command_obligations`, `evaluate_command_evidence`, `run_matrix`) and verify exact top-level test matching, required regression selections, exact per-command `(case, role, pid)` registration↔completion reconciliation, duplicate rejection, cross-command isolation, and preservation of substantive `FAIL`.
3. **Regression test suite & preservation:** Verify all 131 R8 test methods (137 cases) remain intact, inspect fixture alignments and the 35 new R9 test methods (44 cases) in `tests/test_r9_runner_identity_regressions.py`, and verify `unit-test.log` (`166` methods / `181` cases, `0` failures/errors/skips).
4. **Historical & formal verification provenance:** Inspect `formal-verification.log` (`FV-01`–`FV-13`), `comparison-records.json` (all 28 historical manifests / 614 entries + 4 Issue #1 files + R1–R8 + Attempt 001/002), and external `docs/q03-harness-r9-post-seal.log` (`FV-14`).
5. **Operational validation proposal:** Assess `operational-validation-proposal.md` for readiness to proceed to a separately authorized Gate C1 operational harness validation on macOS APFS.

Return one overall verdict (`PASS`, `PASS WITH NON-BLOCKING FINDINGS`, `FAIL`, or `INCONCLUSIVE`) and stop at the independent review gate.
