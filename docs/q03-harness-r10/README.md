# Q03 Harness Revision 010 (`docs/q03-harness-r10/`)

- **Scope:** Bounded Python-only harness revision implementing Owner-approved Option A (`C1A3-02` through `C1A3-06`) following completion of the mandatory Gate C1-A3 Administrative Reconciliation checkpoint (`docs/q03-gate-c1a3-reconciliation/`, `C1A3-01`).
- **Baseline:**
  - Repository: `/Users/adam/dev/cross/DryDock`, branch `feat/i2-persistent-control-plane`
  - Administrative `HEAD`: `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`
  - Implementation candidate: `ecfc0e5004d780156f4c25be1798c59a1641cd08`
  - Inherited frozen R9 manifest: `e44fc80ef00946cbb43e77f3523f1b2fd50465499b1970604d47608104424f53`
  - Inherited R8 Compile-Only Checkpoint 002 manifest: `3b8d101931cdd5b63d4748118978328ead6b368042fd4e50e1dc465c960bc449`
  - Preserved C1-A3 frozen manifest: `4eb9e7b88c9fde58ecf4f2ea0fd798f23928920734e62be5ec0c4c5d6f123316`
  - Preserved C1-A3 reconciliation manifest: `e88088df5011a4d8227086920c25dd131eace1f8cf8fc4a6f64c123b3d14f22e`
- **Compile-Only Inheritance:** Zero Go source, Go template, patch, or production changes. All inherited Go compilation inputs (`overlay.go.txt`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`, `open.go.patch`, `source.sha256`, `candidate.sha256`) match R9 and accepted R8 Compile-Only Checkpoint 002 byte-for-byte.
- **Standing Status:** `Q01` ACCEPTED · `Q02` ACCEPTED · `Q03` UNQUALIFIED · `Gate C1-B` UNAUTHORIZED · `I2` UNACCEPTED · `M0` UNQUALIFIED.
- **Remaining Limitations:** R10 verification is strictly static and synthetic (Python stdlib unit & deterministic property checks). No operational launcher execution, no live APFS disk image creation/mounting, no calibration filler creation, no storage exhaustion, no Go compilation, and no Linux runtime execution occurred during R10 preparation.
