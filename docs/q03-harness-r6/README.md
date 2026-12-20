# Q03 · Gate B Harness Proposal Revision 006 (`r6`)

**Dormant. Independent static delta review only.** No compilation, type-checking, harness execution/import, test execution, scratch provisioning, capability probes, or Linux guest contact is authorized.

- **Status preserved:** `Q01` ACCEPTED · `Q02` ACCEPTED · `Q03` UNQUALIFIED · `I2` UNACCEPTED · `M0` UNQUALIFIED.
- **Supersedes:** [R1](../q03-harness-r1/) (`6c194d16...`), [R2](../q03-harness-r2/) (`6c14b5c9...`), [R3](../q03-harness-r3/) (`ef887994...`), [R4](../q03-harness-r4/) (`83affb2b...`), and [R5](../q03-harness-r5/) (`7e45d66b...`), all preserved byte-for-byte.
- **Retains approved 4-hook Option B overlay:** `open.go.patch` (`ce2e5503...` -> `eb258e5f...`) is byte-identical to R4 and R5; no instrumentation expansion.
- **Resolves:** `R5-01` through `R5-04` while preserving all 173 required cells, 15 disabled-hook parity cells, 37 ordinary + 9 parity = 46 snapshots, 30 barriers, 44 helper obligations (42 core + 2 control), 102 Row B denials, 6 checkpoints, 9 WAL-residency proofs, 20 SHM attributions, 18 uninstrumented exhaustion cells, 18 Option B copy-observation cells, both preserved regressions (6 selections), and deferred Optional Stage 4 (zero Q04B credit).

See [revision.md](revision.md) for the exact R5-to-R6 delta, [operations.md](operations.md) for the 3-independent-filesystem calibration & current-run cleanup ownership rules, [compile-only-checkpoint.md](compile-only-checkpoint.md) for the 4-combination compile-only proposal, and [static.md](static.md) for the updated Producer-Consumer Compatibility Matrix and 13-row Static Decision Table.
