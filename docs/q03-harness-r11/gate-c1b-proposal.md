# Proposed Gate C1-B Operational Validation Assignment (FOR REVIEW ONLY — UNAUTHORIZED)

> **Status:** PROPOSAL ONLY. Gate C1-B remains **UNAUTHORIZED** until Codex completes independent R11 review and the owner issues explicit separate authorization. Neither `opval-macos-c1b-001` nor `i2-macos-q03-001` has been allocated or consumed.

## Proposed Scope (Conditional on Owner Acceptance of `REC-01` & R11)
1. **Single Operational Attempt:** `opval-macos-c1b-001` via `docs/q03-harness-r11/coordinator.py` (`OperationalCoordinator` with persistent `attempt_ledger.py`).
2. **Immutable Inputs:** Accepted frozen `docs/q03-harness-r11/`, staged copy of immutable C1-A3 `fixture-sizes.json` (`67d2a514...`) with verified `measurement-staging.json` and `measurement-provenance.json`, and two offline-built `darwin/arm64` operational binaries (`storage.uninstrumented.test`, `storage.instrumented.test`) from `ecfc0e5` with independent `build-provenance.json`.
3. **Execution & Verification:** Three fresh `16 MiB` APFS mounts managed by `apfs_lifecycle.py` -> single launcher handoff (`launch.py ... --evidence-dir ... -- runner.py run <approval.json>`) -> external evidence verification -> independent `reconcile.py` -> reverse-order verified cleanup -> final sealing.
4. **Stop Conditions:** First-stop on any `FAIL` or `INCONCLUSIVE`; zero automatic retries; preserve partial evidence and attempt ledger state for owner disposition.
