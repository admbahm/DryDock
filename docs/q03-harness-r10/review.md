# Independent Codex Review Instructions — Q03 Harness Revision 010

Perform a strictly read-only independent review of:
1. `docs/q03-gate-c1a3-reconciliation/` (`frozen.sha256` + `docs/q03-gate-c1a3-reconciliation-post-seal.log`)
2. `docs/q03-harness-r10/` (`frozen.sha256` + `docs/q03-harness-r10-post-seal.log`)

Verify:
- Phase A administrative reconciliation (`C1A3-01`) recovered all four failed C1-A3 invocations verbatim, established single-attempt compliance, and left `docs/q03-gate-c1a3/` unmodified.
- Clean tracked Git tree (`HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`, candidate `ecfc0e5004d780156f4c25be1798c59a1641cd08`).
- `compile-inheritance.json`: byte-for-byte equality of all inherited Go inputs against R9 and accepted R8 Compile-Only Checkpoint 002.
- `historical-comparisons.json`: 0 mismatches across all preserved revisions (R1–R9, C1-A, C1-A2, C1-A3, C1-A3 reconciliation, Attempts 001–002, 4 Issue #1 files, all historical manifests/entries, 23 source pins, 36 admin pins).
- `C1A3-02` through `C1A3-06` implementation in `checks.py`, `reconcile.py`, `preflight.py`, `apfs_lifecycle.py`, and Section 9 unit + independent-oracle property tests (`formal-verification.log`, `formal-summary.json`).
- `formal-freeze.json` continuity (every frozen source file matches its final `frozen.sha256` digest).
- Readiness of `gate-c1b-proposal.md` for separate owner authorization.
