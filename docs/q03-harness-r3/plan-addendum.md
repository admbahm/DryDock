# Q03 Plan Addendum — Gate A to Gate B (Revision 003)

Preserves the original sealed Q03 proposal (`cd774f3e...`) and incorporates `QP-01`–`QP-06`, `HB-01`–`HB-08`, and `R2-01`–`R2-08`.

- **Candidate & platform order:** `ecfc0e5004d780156f4c25be1798c59a1641cd08` (admin `1d986c50`, closeout `37ccbc10`). macOS local APFS first, independent review before Linux `x86_64` local ext4.
- **Option 2 instrumentation:** Unchanged 3-hook `open.go.patch` (`d6ad354a...` -> `59fc53e1...`); optional 4th Row E observation hook proposed separately in [instrumentation-extension-proposal.md](instrumentation-extension-proposal.md) for owner disposition without implementation.
- **Single-source obligations:** [cases.json](cases.json) is the sole authoritative source for all 173 required cells, 15 parity cells, 37 ordinary + 9 parity = 46 snapshots, 30 per-cell barriers, 24 per-cell helpers, 6 checkpoints, 9 WAL-residency proofs, 20 SHM attributions, and 18 exhaustion cells.
- **Optional Stage 4:** Deferred by owner decision; zero `#14` (Q04B) credit.
- **Preserved watch item:** `OpenOwned` (`open.go:59-76, 110-155`) post-preflight unsupported transition remains a strict QP-05 `FAIL` if forbidden mutation occurs; no production remediation or assertion weakening.
