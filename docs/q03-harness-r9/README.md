# Q03 Gate B Harness Revision 009 (`docs/q03-harness-r9/`)

**Authorization status:** Narrowly bounded Python orchestration corrections (`R8-01`, `R8-02`) + isolated local Python harness component regression testing ONLY. No Go compilation, no Go test execution, no operational harness execution, no qualification binary execution, no storage provisioning, no Linux contact, no production/test/R1–R8 edits.

## Inherited Compiled R8 Go Materials (Byte-for-Byte Unchanged)

R9 inherits the four compiled & accepted Go materials from R8 (`q03-r8-compile-checkpoint-002`, manifest `3b8d1019...`, 4/4 `PASS`) without modifying a single byte:
- `overlay.go.txt`: `9b1dd1b2669f5b96f6661d1b2885860b768ffdbf35e8fe2315baa46bf5481c81`
- `hooks_uninstrumented.go.txt`: `b4ff2f564f0486086877f2661dcbbe3bb72aeeb5c88068ff5af02d3c13392d75`
- `hooks_instrumented.go.txt`: `52ddffd159e87fd6e8076bfbacd28e5f2a93027ae78521e8ed0f58ff8ccee109`
- `open.go.patch`: `ce2e55034d368fd8668e9562f7ea140788e38cb4b77cc75862e061216ea98ceb`

Also preserved byte-for-byte from R8: `cases.json`, `matrix.json`, `source.sha256`, `candidate.sha256`, `checks.py`, `launch.py`, and `reconcile.py`.

## Baseline & Status

- **Branch:** `feat/i2-persistent-control-plane`
- **Implementation candidate:** `ecfc0e5004d780156f4c25be1798c59a1641cd08` (`source.sha256`: 23/23)
- **Administrative baseline (`HEAD`):** `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (`candidate.sha256`: 36/36)
- **Status preserved:** `Q01` ACCEPTED · `Q02` ACCEPTED · `Q03` UNQUALIFIED · `I2` UNACCEPTED · `M0` UNQUALIFIED.
