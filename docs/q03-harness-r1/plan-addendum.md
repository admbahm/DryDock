# Q03 Plan Addendum — Gate A to Gate B Refinements

This addendum records the owner-approved refinements from Independent Q03 Qualification Plan Review 001 (`QP-01` through `QP-06`). It supplements — and does not modify — the original sealed Q03 proposal (`q02-final/q03-proposal/assignment.md`, manifest `cd774f3e867587caac195f2f6267d1a2c3800a3694b23de5c93918b3715ac378`).

## 1. Candidate Continuity and Platform Sequence

- **Candidate:** Implementation `ecfc0e5004d780156f4c25be1798c59a1641cd08`, administrative child `1d986c5019a88cc60b31a583e6fc3b72ca669e85`, Q02 administrative closeout `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`.
- **Platform order:** Native macOS on eligible local APFS first (Gate C), followed by independent evidence review and owner disposition before Linux `x86_64` on eligible local `ext4` (Gate D). Both remain subject to separate pre-execution capability verification.

## 2. QP-01 — Option 2 Test-Only Instrumentation Overlay

- Production source (`internal/storage/open.go`) remains unchanged in the repository.
- Only a separately authorized disposable build clone may apply [open.go.patch](open.go.patch), producing a second distinctly hashed binary (`storage.instrumented.test`) alongside the exact uninstrumented binary (`storage.uninstrumented.test`).
- **Scope split:**
  - `storage.uninstrumented.test` executes `Test002UnsupportedEvidence`, `Test002ProbeSchemaV1Rejected`, Row A (15 cells), Row B (102 cells), uninstrumented Row D (6 observer cells via existing `beforeConnect` + 2 successor controls = 8 cells), and Row E (24 cells).
  - `storage.instrumented.test` executes Row A disabled-hook parity (15 cells with all hooks `nil`), Row C (18 cells via `q03HookAfterMainCopy`), and instrumented owner Row D (6 cells via `q03HookAfterOwnerPreflight` / `q03HookAfterOwnerAcquire`).
- Static inspection alone cannot prove runtime equivalence; disabled-hook parity and explicit separation of instrumented vs. uninstrumented verdicts are mandatory.

## 3. QP-02 — Isolated Capped Scratch Exhaustion

- Only the opener child process receives `TMPDIR` pointing to the isolated capped scratch volume. Fixtures, Go `t.TempDir()`, binaries, evidence, and controls live outside the cap.
- Required failure classes are strictly OS storage exhaustion (`ENOSPC` or `EDQUOT`). Permission errors (`EACCES`), read-only mounts (`EROFS`), or synthetic injected errors earn no credit and yield `INCONCLUSIVE`.
- Required stages: Stage 1 (`os.MkdirTemp` directory creation), Stage 2 (partial `main` copy: `0 < written < len(main)`), Stage 3 (partial `-wal` copy: `written_main == len(main)` and `0 < written_wal < len(wal)`), each paired with a matched ample-space control across `valid_v2_wal` and `wal_dependent_future_v99` fixtures.
- **Optional Stage 4 (Owner Decision Required before Gate C):** Post-copy SQLite WAL replay/SHM exhaustion (`open.go:570-581`, `ENOSPC`/`SQLITE_FULL` after full `main` and `-wal` copy). Defined separately in [cases.json](cases.json) (`optional_stage4`, 6 cells) and [operations.md](operations.md); carries **zero** `#14` (Q04B) credit.

## 4. QP-03 — Exhaustive Row B Negative Fixture Enumeration

Row B preserves all 8 original stable negative fixtures (`v1_main`, `future_main`, `future_wal_only`, `unknown_bytes`, `rollback_journal_present`, `absent_main_orphan_wal`, `empty_main_orphan_wal`, `empty_main_orphan_shm`, each with a pre-existing `.owner.lock` sentinel) and adds 26 isolated single-fault fixtures:
- 11 missing required tables (`requiredTablesV2` in `internal/storage/schema.go:9-21`).
- 1 missing required index (`idx_attempts_one_active`, `schema.go:23-25`).
- 8 missing required immutability triggers (`requiredTriggersV2`, `schema.go:27-36`).
- 3 missing v2 columns (`operation_intents.state_version`, `operation_intents.candidate_digest`, `operation_completions.inspection_json`, `open.go:355`).
- 3 non-regular/special targets (`target_directory`, `target_fifo`, `target_dangling_symlink`), inspected safely via `Lstat` without blocking reads or following dangling links.

## 5. QP-04 — Explicit API Outcomes for Row A Fixtures

| Fixture | `Open` / `OpenReadOnly` (predicted) | `OpenOwned` (predicted) |
|---|---|---|
| `absent` | Reject (mode=ro cannot open nonexistent); file remains absent; zero sidecars | Initialize fresh v2 WAL ledger + `0600` `.owner.lock`; verify 11 tables & pragmas |
| `zero_byte` | Reject (`unsupported journal_mode "delete"`); 0-byte file unchanged; zero sidecars | Initialize fresh v2 WAL ledger + `0600` `.owner.lock`; verify 11 tables & pragmas |
| `v2_wal_checkpointed` | Open read-only; read committed marker; reject write (`ErrOwnershipRequired`) | Open owned; read committed marker; permit authorized write; verify readback |
| `v2_wal_uncheckpointed_marker` | Open read-only; read WAL-only marker; reject write (`ErrOwnershipRequired`) | Open owned; read WAL-only marker; permit authorized write; verify readback |
| `v2_delete_mode` | Reject (`unsupported journal_mode "delete"`); file unchanged; zero sidecars | Convert to WAL (`PRAGMA journal_mode = WAL`), open owned, read marker, write `.owner.lock` |

Predicted error classes are distinguished from observed runtime results; no runtime outcome is assumed before Gate C execution.

## 6. QP-05 — Sidecar and File-Mutation Attribution

- **Rejected opens (Row B, Row A rejected observer cases, Row C/D unsupported rejections, Row E exhaustion):** Zero opener-induced persistent changes to `main`, `-wal`, `-shm`, `-journal`, `.owner.lock`, or directory membership. Any opener-induced modification — including `-shm` creation/modification or `.owner.lock` overwrite prior to error return — is a **FAIL**, even when an error is returned.
- **Accepted supported observer opens:** Only demonstrated SQLite WAL read-mark `-shm` effects are permitted; `main`, `-wal`, `-journal`, and `.owner.lock` must remain unchanged.
- **Accepted supported owner opens:** Only explicitly enumerated owner effects (fresh initialization on `absent`/`zero_byte`, WAL conversion on `v2_delete_mode`, authorized test mutations, and valid `0600` `.owner.lock` diagnostic writes) are permitted.
- **Ambiguous attribution** (e.g., missing paired no-opener control or unisolated writer overlap) is **INCONCLUSIVE**.
- **Documented architectural watch item (no prejudgment):** In `internal/storage/open.go:59-76, 110-155`, `OpenOwned` calls `preflightSchema` before `AcquireControllerOwnership`, skips `preflightSchema` when `ownsLease == true`, and executes `PRAGMA journal_mode = WAL` RW before `ensureSchema`. Row D's `owner_post_preflight_unsupported` cell directly tests whether this causes a forbidden `.owner.lock` or SQLite file mutation on a post-preflight unsupported transition. The harness preserves the strict QP-05 FAIL rule without weakening it or remediating production code.

## 7. QP-06 — Separate API Listing and Preserved Regressions

- `Open`, `OpenReadOnly`, and `OpenOwned` are listed and executed as distinct subtests in every applicable cell; no alias is counted as a second execution.
- `Test002UnsupportedEvidence` (4 modes) and `Test002ProbeSchemaV1Rejected` execute unchanged on `storage.uninstrumented.test`.
