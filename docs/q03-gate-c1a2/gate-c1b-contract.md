# Revised Gate C1-B Operational Execution Contract (C1A-02, C1A-03, C1A-04 — Proposal Only)

**Status:** Proposal for owner review. NOT authorized and NOT executed during Gate C1-A2.

## 1. Two-Mode Preflight & Verified Input Continuity (`C1A-02`, `C1A-04`)

1. **Validation-only mode (`validate_only`):** Validates R9 freeze (`e44fc80e...`), `cases.json`/`matrix.json`, 44-helper per-command distribution, 6 regression selections, `approval.json` schema (`execution_authorized` may be `false`), 8-path non-overlap inside `op_root`, and `preserve.sha256` (`d4e8791b...`). **NEVER** dispatches.
2. **Execute mode (`execute`):** Requires `execution_authorized === true` (JSON bool), `serial_recalibration === false`, approved `^opval-macos-c1b-...` namespace, and immediately before dispatch rechecks `verify_handoff_continuity` against `r9_manifest_sha256`, `cases.json`, `matrix.json`, `approval.json`, `fixture-sizes.json`, and both built binaries (`uninstrumented`, `instrumented`) against independent build provenance records.
3. **Launcher & Runner CLI:**
   - Preflight: `/opt/homebrew/bin/python3 -B /Users/adam/dev/cross/DryDock/docs/q03-gate-c1a2/preflight.py execute /Users/adam/dev/cross/DryDock/docs/q03-harness-r9 /tmp/drydock-opval-c1b-001/approval.json /tmp/drydock-opval-c1b-001/outer /tmp/drydock-opval-c1b-001 /tmp/drydock-opval-c1b-001/preserve.sha256`
   - Launcher: `/opt/homebrew/bin/python3 -B /Users/adam/dev/cross/DryDock/docs/q03-harness-r9/launch.py /tmp/drydock-opval-c1b-001/outer/q03 2100 --evidence-dir /tmp/drydock-opval-c1b-001/evidence -- /opt/homebrew/bin/python3 -B /Users/adam/dev/cross/DryDock/docs/q03-harness-r9/runner.py run /tmp/drydock-opval-c1b-001/approval.json`
   - Reconciler: `/opt/homebrew/bin/python3 -B /Users/adam/dev/cross/DryDock/docs/q03-harness-r9/reconcile.py /Users/adam/dev/cross/DryDock/docs/q03-harness-r9/cases.json /Users/adam/dev/cross/DryDock/docs/q03-harness-r9/matrix.json /tmp/drydock-opval-c1b-001/evidence /tmp/drydock-opval-c1b-001/outer`

## 2. Explicit Outcome Classification (`preflight.classify_operational_outcome`)

- `PREFLIGHT_REFUSAL` (`INCONCLUSIVE`) · `LAUNCHER_REFUSAL` (`launcher_exit == 2`, `INCONCLUSIVE`) · `RUNNER_REFUSAL` (`child_exit == 2`, `INCONCLUSIVE`) · `COMMAND_FAIL` (`stop_verdict == "FAIL"`, `FAIL` — preserved over cleanup/sealing errors) · `LAUNCHER_TIMEOUT` (`INCONCLUSIVE`) · `COMMAND_INCONCLUSIVE` (`INCONCLUSIVE`) · `SEALING_FAILURE` (`INCONCLUSIVE`) · `CLEANUP_FAILURE` (`INCONCLUSIVE`) · `NONZERO_EXIT` (`INCONCLUSIVE`) · `RECONCILIATION_FAILURE` (`FAIL`) · `OPERATIONAL_VALIDATION_PASS` (`PASS`).
