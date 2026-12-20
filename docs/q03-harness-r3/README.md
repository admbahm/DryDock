# Q03 · Gate B Harness Proposal Revision 003 (`r3`)

**Dormant. Independent static delta review only.** No execution authority, compilation, tests, scratch provisioning, capability probes, or Linux guest contact is included.

- **Status preserved:** `Q01` ACCEPTED · `Q02` ACCEPTED · `I2` UNACCEPTED · `M0` UNQUALIFIED.
- **Supersedes:** [docs/q03-harness-r1/](../q03-harness-r1/) (`6c194d16...`) and [docs/q03-harness-r2/](../q03-harness-r2/) (`6c14b5c9...`), both preserved byte-for-byte.
- **Resolves:** `R2-01` through `R2-08` while preserving all original Q03 requirements (`#12`, DD-E05, DD-E09, DD-E10, B8), Option 2 instrumentation (`open.go.patch` unchanged), all 5 schedule rows (173 required cells), 2 preserved regressions (6 selections), 15 disabled-hook parity checks, and deferred Optional Stage 4 (zero Q04B credit).
- **Single authoritative inventory:** All published counts are derived directly from [cases.json](cases.json) (`37` ordinary snapshots + `9` parity snapshots = `46` total snapshots; `30` per-cell barriers; `24` per-cell helpers; `6` checkpoints; `9` WAL-residency proofs; `20` SHM attributions; `18` exhaustion cells; `9` commands).

## Baseline Pins

| Artifact | Identity / SHA-256 |
|---|---|
| Implementation candidate | `ecfc0e5004d780156f4c25be1798c59a1641cd08` |
| Administrative child (Q02 macOS) | `1d986c5019a88cc60b31a583e6fc3b72ca669e85` |
| Q02 administrative closeout (`HEAD`) | `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` |
| Preserved R1 `frozen.sha256` | `6c194d1621f7af3938e6ce78418e502807e42bc03e2aaf5d708801be92c0baaf` |
| Preserved R2 `frozen.sha256` | `6c14b5c95ad9a14730e33ecbfd1ac520e6f0e0b64c320d50d6c9deaad58bba42` |
| `internal/storage/open.go` (unmodified) | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` |
| `open.go.patch` (unchanged 3-hook Option 2 diff) | `d6ad354a173e504fccef926bd192c06624d510cf25b23c4e3892573500288423` |
| `internal/storage/open.go` (expected patched) | `59fc53e1e6c9f46307cc176b9359e1d60c4664edb2fece5724e00259caf00c1c` |

## Additional Proposals Included for Owner Disposition (Dormant)

- [instrumentation-extension-proposal.md](instrumentation-extension-proposal.md) — Bounded R2-02 owner decision on Row E pre-cleanup partial-copy byte observation (NOT applied to `open.go.patch`).
- [compile-only-checkpoint.md](compile-only-checkpoint.md) — Separate proposed offline compile-only readiness checkpoint for consideration *after* independent R3 static review (NOT executed).

See [revision.md](revision.md) for the exact R2-to-R3 delta and `R2-01`–`R2-08` dispositions.
