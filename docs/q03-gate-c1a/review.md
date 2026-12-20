# Independent Codex Review Prompt — Q03 Gate C1-A

Perform an independent, read-only review of Antigravity's Q03 Gate C1-A administrative preparation and macOS APFS capability verification package at `docs/q03-gate-c1a/` and its external post-seal record `docs/q03-gate-c1a-post-seal.log`.

## Baseline & Preserved Identities

- Repository: `/Users/adam/dev/cross/DryDock`, branch `feat/i2-persistent-control-plane`, `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`, candidate `ecfc0e5004d780156f4c25be1798c59a1641cd08`.
- Frozen R9 (`e44fc80e...`, post-seal `733c74cc...`), R1–R8, and Compile-Only Attempts 001 & 002 must remain byte-for-byte unchanged.
- Verify `docs/q03-gate-c1a/frozen.sha256`, complete membership, and `docs/q03-gate-c1a-post-seal.log`.

## Required Independent Review Objectives

1. **R9-01 (`preflight.py` & `tests/test_preflight.py`):** Verify mandatory R9 freeze verification, `cases.json`/`matrix.json` binding, exact 44-helper per-command distribution (`0,0,0,0,0,0,4,4,18,18`), 6 regression selections, approval/path validation, preservation provenance, and 18/18 isolated unit tests (`preflight-unit-tests.log`).
2. **R9-02 (`gate-c1b-contract.md`, `approval.example.json`, `fixture-measurement-design.md`):** Verify exact CLI invocations (`launch.py`, `runner.py`, `reconcile.py`), inert `execution_authorized: false`, separate operational namespace (`opval-macos-c1b-001`), and honest Row E measurement adapter proposal.
3. **macOS APFS Capability Verification (`apfs-capability.json`, `apfs-capability.log`):** Independently evaluate the observed macOS 27.2.1 APFS image creation/attachment/capacity/isolation/cleanup evidence, any platform or sandbox constraints encountered, and complete disposable-resource cleanup.
4. **R9-03 (`historical-comparisons.json`):** Verify individual machine-generated comparison records covering R1–R9, R8/R9 post-seal, Attempts 001 & 002, all 4 Issue #1 files, all 28 historical manifests & 614 individual entries (with documented filename mapping), 23 source pins, and 36 administrative pins.
5. **Gate C1-B readiness:** Recommend whether to proceed to Gate C1-B (and any prerequisites such as measurement adapter review or APFS constraint disposition).

Return one overall verdict (`PASS`, `PASS WITH NON-BLOCKING FINDINGS`, `FAIL`, or `INCONCLUSIVE`) and stop at the independent review gate.
