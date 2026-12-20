# Q03 Harness Revision 012 (`docs/q03-harness-r12/`)

- **Scope:** Bounded Python-only harness revision resolving Codex findings `R11-01` through `R11-07`.
- **Baseline:** `feat/i2-persistent-control-plane`, `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`, candidate `ecfc0e5004d780156f4c25be1798c59a1641cd08`.
- **Preserved Prior Seals:** R1–R11, C1-A, C1-A2, C1-A3, C1-A3 reconciliation, `REC-01` supplement, and R8 Compile-Only Attempts 001–002 (all unchanged).
- **Compile-Only Inheritance:** Zero Go source, Go template, patch, or production changes. All inherited Go compilation inputs match R9, R10, R11, and accepted R8 Compile-Only Checkpoint 002 byte-for-byte.
- **Standing Status:** `Q01` ACCEPTED · `Q02` ACCEPTED · `Q03` UNQUALIFIED · `Gate C1-B` UNAUTHORIZED · `I2` UNACCEPTED · `M0` UNQUALIFIED.
- **Remaining Limitations:** All R12 verification is static and synthetic (unit, property, mocked coordinator, actual-adapter synthetic integration, and fault injection). No live APFS disk image creation/mounting, Go compilation, calibration filler creation, storage exhaustion, or live runner execution occurred.
