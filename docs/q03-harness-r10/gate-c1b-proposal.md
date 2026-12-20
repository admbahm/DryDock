# Proposed Gate C1-B Operational Validation Assignment (FOR REVIEW ONLY — UNAUTHORIZED)

> **Status:** PROPOSAL ONLY. Gate C1-B remains **UNAUTHORIZED** until Codex completes independent R10 review and the owner issues explicit separate authorization. Formal Q03 qualification identifier `i2-macos-q03-001` remains UNUSED.

## Proposed Scope (Conditional on Owner Acceptance of C1-A3 Reconciliation & R10)
1. **Operational Namespace:** Single attempt under `opval-macos-c1b-001` (distinct from formal Q03 namespace `i2-macos-q03-001`).
2. **Inputs:**
   - Accepted frozen `docs/q03-harness-r10/` (external manifest digest pinned in `approval.json`).
   - Staged copy of immutable C1-A3 `fixture-sizes.json` (`67d2a514...`) with verified staging record and `measurement_provenance.json` (`provenance_kind="measurement_only"`).
   - Fresh disposable local clone of `ecfc0e5` building the two operational `darwin/arm64` binaries (`storage.uninstrumented.test` and `storage.instrumented.test`) offline (`Go 1.24.5`, `CGO_ENABLED=0`, `GOTOOLCHAIN=local`, `GOPROXY=off`, `GOSUMDB=off`) with independent `build-provenance.json` (`provenance_kind="operational_binaries"`).
   - Three fresh `16 MiB` disposable APFS volumes managed via R10 `apfs_lifecycle.py` (strictly distinct `st_dev`, empty pre-calibration, reverse-order verified cleanup).
3. **Execution:** Single fail-fast authorized handoff via R10 `preflight.py` (`--mode execute`) -> `OperationalHandoff` -> `launch.py` -> `runner.py` across all 10 matrix commands (173 cells, 44 helpers, 6 preserved regressions, 15 parity controls), followed by independent `reconcile.py` verification and bounded cleanup.
4. **Stop Conditions:** First-stop on any `FAIL` or `INCONCLUSIVE`; zero retries; preserve partial evidence and seal.
