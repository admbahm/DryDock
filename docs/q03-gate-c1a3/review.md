# Independent Codex Review Assignment — Gate C1-A3

Perform an independent, read-only review of `docs/q03-gate-c1a3/` and its external post-seal record `docs/q03-gate-c1a3-post-seal.log`.

1. Verify Git baseline (`37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` / `ecfc0e5004d780156f4c25be1798c59a1641cd08`), clean tracked tree, and `frozen.sha256` against `docs/q03-gate-c1a3-post-seal.log`.
2. Independently verify `historical-comparisons.json` (982 records, 0 mismatches) and preservation of R1–R9, C1-A, C1-A2, Attempts 001–002, and all 4 Issue #1 files.
3. Verify Phase A freeze integrity (`phase-a-freeze.json` matches final frozen SHA-256 of every Phase A file) and `C1A2-01` through `C1A2-05` dispositions.
4. Review `preflight.py`, `zz_q03_measure_test.go.txt`, `apfs_capability_procedure.py`, and `tests/test_c1a3_components.py` + `component-unit-tests.log` (30 methods).
5. Independently verify Phase B raw records (`capability/apfs-capability.json`, `capability/apfs-capability.log`) for 3 distinct simultaneous APFS devices, canonical `/private/tmp` resolution, emptiness before benign write, and complete cleanup.
6. Independently verify Phase C raw records (`measurement/build-provenance.json`, `measurement/measurement-provenance.json`, `measurement/fixture-sizes.json`, `measurement/measure-exec.log`) for offline Go 1.24.5 build, unmodified `open.go`, anchored `^TestQ03MeasureRowEFixtures$`, and R9 `validate_fixture_sizes` compliance.
7. Independently verify Phase D numerical proof (`calibration-feasibility.json`) and evaluate the bounded R10 proposal (`r10-proposal.md`).
