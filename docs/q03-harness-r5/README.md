# Q03 · Gate B Harness Proposal Revision 005 (`r5`)

**Dormant. Independent static delta review only.** No execution authority, compilation, tests, scratch provisioning, capability probes, or Linux guest contact is included.

- **Status preserved:** `Q01` ACCEPTED · `Q02` ACCEPTED · `I2` UNACCEPTED · `M0` UNQUALIFIED.
- **Supersedes:** [R1](../q03-harness-r1/) (`6c194d16...`), [R2](../q03-harness-r2/) (`6c14b5c9...`), [R3](../q03-harness-r3/) (`ef887994...`), and [R4](../q03-harness-r4/) (`83affb2b...`), all preserved byte-for-byte.
- **Retains approved 4-hook Option B overlay:** `open.go.patch` (`ce2e5503...` -> `eb258e5f...`) is byte-identical to R4; no instrumentation expansion.
- **Resolves:** `R4-01` through `R4-07` while preserving all 173 required cells, 2 preserved regressions (6 selections), 15 disabled-hook parity checks, `37` ordinary + `9` parity = `46` snapshots, `42` core helper obligations (+ `2` matched control-side live-owner helpers = `44` total), and deferred Optional Stage 4 (zero Q04B credit).

## Baseline Pins

| Artifact | Identity / SHA-256 |
|---|---|
| Implementation candidate | `ecfc0e5004d780156f4c25be1798c59a1641cd08` |
| Administrative child (Q02 macOS) | `1d986c5019a88cc60b31a583e6fc3b72ca669e85` |
| Q02 administrative closeout (`HEAD`) | `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` |
| `internal/storage/open.go` (unmodified) | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` |
| `open.go.patch` (4-hook Option B, unchanged from R4) | `ce2e55034d368fd8668e9562f7ea140788e38cb4b77cc75862e061216ea98ceb` |
| `internal/storage/open.go` (expected patched) | `eb258e5f744a4fd9b3b7bfe4c492b843c7626a708d4f7f2bbc0b794a64a56fb8` |

See [revision.md](revision.md) for the R4-to-R5 delta, [compile-only-checkpoint.md](compile-only-checkpoint.md) for the 4-combination compile-only assignment (including untracked R5 supply to a clean disposable clone), and [static.md](static.md) for the full Producer-Consumer Compatibility Matrix.
