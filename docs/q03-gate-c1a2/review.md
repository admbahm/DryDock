# Independent Codex Review Prompt — Q03 Gate C1-A2

Perform an independent, read-only review of Antigravity's Q03 Gate C1-A2 administrative package at `docs/q03-gate-c1a2/` and its external post-seal record `docs/q03-gate-c1a2-post-seal.log`.

## Required Independent Review Objectives

1. **Preservation:** Confirm R1–R9, original Gate C1-A (`59b932e8...`, post-seal `2e426e65...`), Compile-Only Attempts 001 & 002, all 4 Issue #1 files, and all 28 historical manifests / 614 entries remain byte-for-byte unchanged (`historical-comparisons.json`).
2. **Disposition of `C1A-02`–`C1A-04`:** Inspect `preflight.py`, `tests/test_c1a2_preflight.py`, `preflight-unit-tests.log` (26 methods / 37 behavioral cases), `gate-c1b-contract.md`, and `approval.example.json`. Verify strict boolean `execution_authorized`, `validate_only` vs `execute`, 8-path non-overlap isolation, `verify_handoff_continuity`, and `classify_operational_outcome`.
3. **Disposition of `C1A-05`:** Inspect inert `zz_q03_measure_test.go.txt` (`35030cc7...`) and `measurement-plan.md`. Confirm reuse of `q03PrepareRowEFixture`, measurement of both `valid_v2_wal` and `wal_dependent_future_v99` before WAL discard, tolerance `<= 65536`, and compatibility with `checks.validate_fixture_sizes`.
4. **Disposition of `C1A-01` & `C1A-06`:** Inspect `apfs_capability_procedure.py`, `apfs-capability.json`, and `apfs-capability.log` (including pre/post `/sbin/mount` and `hdiutil info` inventories, actual observed capacities/devices, and complete cleanup).
5. **Gate C1-B readiness:** Recommend whether to authorize the measurement-only compilation/execution step and/or Gate C1-B operational validation.

Return `PASS`, `PASS WITH NON-BLOCKING FINDINGS`, `FAIL`, or `INCONCLUSIVE` and stop at the independent review gate.
