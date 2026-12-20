# Q03 · Gate B Harness Proposal Revision 002 (`r2`)

**Dormant. Independent static delta review only.** No execution authority, host access, build output, scratch provisioning, or formal qualification evidence identifier is included.

- **Status preserved:** `Q01` ACCEPTED · `Q02` ACCEPTED · `I2` UNACCEPTED · `M0` UNQUALIFIED.
- **Supersedes:** [docs/q03-harness-r1/](../q03-harness-r1/) (preserved byte-for-byte, `frozen.sha256` = `6c194d1621f7af3938e6ce78418e502807e42bc03e2aaf5d708801be92c0baaf`, which received Codex Gate B Review 001 verdict `FAIL — HARNESS CORRECTIONS REQUIRED`).
- **Scope:** Resolves HB-01 through HB-08 while preserving all original Q03 requirements (`#12`, DD-E05, DD-E09, DD-E10, B8), Option 2 instrumentation (`open.go.patch`), all 5 schedule rows (173 required cells), both preserved regressions, 15 disabled-hook parity checks, and deferred Optional Stage 4 (zero Q04B credit).

## Baseline Pins

| Artifact | Identity / SHA-256 |
|---|---|
| Implementation candidate | `ecfc0e5004d780156f4c25be1798c59a1641cd08` |
| Administrative child (Q02 macOS) | `1d986c5019a88cc60b31a583e6fc3b72ca669e85` |
| Q02 administrative closeout (`HEAD`) | `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` |
| Preserved R1 `frozen.sha256` | `6c194d1621f7af3938e6ce78418e502807e42bc03e2aaf5d708801be92c0baaf` |
| Approved Q03 proposal manifest | `cd774f3e867587caac195f2f6267d1a2c3800a3694b23de5c93918b3715ac378` |
| `internal/storage/open.go` (unmodified) | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` |
| `open.go.patch` (Option 2 overlay diff) | `d6ad354a173e504fccef926bd192c06624d510cf25b23c4e3892573500288423` |
| `internal/storage/open.go` (expected patched) | `59fc53e1e6c9f46307cc176b9359e1d60c4664edb2fece5724e00259caf00c1c` |

## Package Inventory (20 entries + `frozen.sha256`)

- **Governance & delta records:** `README.md`, `revision.md`, `plan-addendum.md`, `instrumentation.md`, `acceptance.md`, `operations.md`, `static.md`, `review.md`.
- **Machine-readable specifications & pins:** `cases.json`, `matrix.json`, `source.sha256`, `candidate.sha256`, `open.go.patch`.
- **Inert Go harness source overlays:** `overlay.go.txt`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`.
- **Dormant Python control scripts:** `launch.py`, `checks.py`, `runner.py`, `reconcile.py`.
- **Package seal:** `frozen.sha256` (covers all 20 entries relative to `docs/q03-harness-r2/`).

See [revision.md](revision.md) for the exact R1-to-R2 delta and HB-01 through HB-08 dispositions.
