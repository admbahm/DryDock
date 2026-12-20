# Q03 · Gate B Harness Proposal Revision 004 (`r4`)

**Dormant. Independent static delta review only.** No execution authority, compilation, tests, scratch provisioning, capability probes, or Linux guest contact is included.

- **Status preserved:** `Q01` ACCEPTED · `Q02` ACCEPTED · `I2` UNACCEPTED · `M0` UNQUALIFIED.
- **Supersedes:** [R1](../q03-harness-r1/) (`6c194d16...`), [R2](../q03-harness-r2/) (`6c14b5c9...`), and [R3](../q03-harness-r3/) (`ef887994...`), all preserved byte-for-byte.
- **Implements owner-approved Option B:** Adds the fourth read-only, nil-default `q03HookPreflightCopyResult` hook in [open.go.patch](open.go.patch) (applied ONLY in a later authorized disposable clone; tracked `internal/storage/open.go` remains unchanged at `b05e4f12...`) to directly observe exact `io.Copy` byte counts before `defer os.RemoveAll(dir)` in `ROW_E_COPY_OBS`, while retaining uninstrumented `ROW_E` controls.
- **Resolves:** `R3-01` through `R3-08` while preserving all 5 schedule rows (173 required cells), 2 preserved regressions (6 selections), 15 disabled-hook parity checks, `37` ordinary + `9` parity = `46` snapshots, and deferred Optional Stage 4 (zero Q04B credit).

## Baseline Pins

| Artifact | Identity / SHA-256 |
|---|---|
| Implementation candidate | `ecfc0e5004d780156f4c25be1798c59a1641cd08` |
| Administrative child (Q02 macOS) | `1d986c5019a88cc60b31a583e6fc3b72ca669e85` |
| Q02 administrative closeout (`HEAD`) | `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` |
| Preserved R1 / R2 / R3 `frozen.sha256` | `6c194d16...` / `6c14b5c9...` / `ef887994...` |
| `internal/storage/open.go` (unmodified) | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` |
| `open.go.patch` (4-hook Option B diff, 68 lines) | `ce2e55034d368fd8668e9562f7ea140788e38cb4b77cc75862e061216ea98ceb` |
| `internal/storage/open.go` (expected patched) | `eb258e5f744a4fd9b3b7bfe4c492b843c7626a708d4f7f2bbc0b794a64a56fb8` |

See [revision.md](revision.md) for the exact R3-to-R4 delta, [instrumentation.md](instrumentation.md) for the 4-hook specification, [compile-only-checkpoint.md](compile-only-checkpoint.md) for the revised 4-combination compile-only proposal, and [static.md](static.md) for the R3 procedural disposition and evidence-obligation audit.
