# Gate C1-A3 Administrative & Evidence Package (`docs/q03-gate-c1a3/`)

- **Baseline:** `feat/i2-persistent-control-plane`, Administrative `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`, Implementation Candidate `ecfc0e5004d780156f4c25be1798c59a1641cd08`.
- **Preserved Prior Packages:** R1–R9, Compile-Only Attempts 001–002, Gate C1-A, Gate C1-A2 (all unchanged; 982 individual historical comparisons, 0 mismatches).
- **Phase Verdicts:**
  - **Phase A (Administrative Corrections, Unit Tests, Static Analysis & Freeze):** `PASS` (30 test methods, 0 failures/errors/skips; `gofmt -e` OK; 982/982 historical preservation comparisons matched).
  - **Phase B (Single Formal Three-Device APFS Capability Attempt):** `PASS` (3 distinct `16 MiB` APFS filesystems mounted simultaneously, `total=16,736,256` B, `avail=16,359,424` B, `f_frsize=4096`, `f_bsize=2,097,152`, empty before benign write, `cleanup.ok=True`, identical pre/post mount and attachment inventories).
  - **Phase C (Single Measurement-Only Offline Build & Execution):** `PASS` (`storage.measure.test` SHA-256 `ead38e48...`; `valid_v2_wal` `main=458,752`, `wal=362,592`; `wal_dependent_future_v99` `main=458,752`, `wal=350,232`; midpoint `main=458,752`, `wal=356,412`, `block_size=4096`, `tolerance_bytes=16,384`; passed frozen R9 `checks.validate_fixture_sizes`; disposable clone/binary/cache removed and verified absent).
  - **Phase D (Calibration Feasibility Reconciliation Against Unchanged Frozen R9):** `INCONCLUSIVE` for operational readiness on unchanged R9 (`B_R9 = max(4096, 2097152, 4096) = 2,097,152` renders Stage 2 `[2097152, -1638400]` and Stage 3 `[2555904, -1281988]` mathematically empty; bounded R10 proposal provided in `r10-proposal.md`).
- **Standing Status:** `Q01` ACCEPTED · `Q02` ACCEPTED · `Q03` UNQUALIFIED · `I2` UNACCEPTED · `M0` UNQUALIFIED · `Gate C1-B` UNAUTHORIZED.
