# Q03 Acceptance Criteria and Evidence Contract

Applies `docs/requirements-2026-12-08.md` (DD-E05, DD-E09, DD-E10), `docs/decisions.md` (current-schema-only, Alternative 3 ownership), `docs/work-package-i2.md` (B8 schema/open portion), Issue `#12`, the approved Q03 proposal (`cd774f3e...`), and [plan-addendum.md](plan-addendum.md).

## 1. Verdict Definitions

- **PASS:** Every required cell, matched control, preserved regression, disabled-hook parity check, file/sidecar comparison, logical 11-table check, integrity/foreign-key check, cleanup check, and independent reconciliation passes on the exact pinned candidate and platform.
- **FAIL:** Any unsupported schema/target acceptance; any prohibited opener-induced file or sidecar modification (including `-shm` or `.owner.lock` on a rejected open, even when an error is returned); any mixed or stale main/WAL generation acceptance; any dual ownership or observer write/initialization; any live fallback on scratch exhaustion; any integrity or foreign-key violation; or any DD-E09/DD-E10 accounting/binding corruption.
- **INCONCLUSIVE:** Any unhit barrier, missed interleaving, unreached exhaustion stage, non-exhaustion OS error (`EACCES`/`EROFS`) substituted for `ENOSPC`/`EDQUOT`, ambiguous actor-vs-opener attribution, missing paired control, process leak, cleanup failure, or manifest/provenance gap.

**First-stop discipline:** Execution stops serially on the first required `FAIL` or `INCONCLUSIVE` (including preflight), writes `STOP.json`, preserves all partial evidence and unrun cases, and performs bounded cleanup only. Direct `FAIL` contradictions are never downgraded to `INCONCLUSIVE`.

## 2. Row-by-Row Acceptance Criteria

### Preserved Regressions (Uninstrumented)
- `Test002UnsupportedEvidence` (`v1`, `future-wal`, `unknown`, `hot-journal`) and `Test002ProbeSchemaV1Rejected` execute unchanged and must pass with exact original assertions.

### Row A — Positive Controls (15 cells × uninstrumented + 15 disabled-hook parity cells)
- `absent` (`Open`, `OpenReadOnly`, `OpenOwned`): observers reject without creating `main` or any sidecar; `OpenOwned` initializes valid v2 WAL ledger + `0600` `.owner.lock`, passes 11-table and pragma checks.
- `zero_byte` (`Open`, `OpenReadOnly`, `OpenOwned`): observers reject (`journal_mode` mismatch) without modifying the 0-byte file or creating sidecars; `OpenOwned` initializes valid v2 WAL ledger + `0600` `.owner.lock`.
- `v2_wal_checkpointed` (`Open`, `OpenReadOnly`, `OpenOwned`): all three open and read the committed checkpointed marker; observers reject writes (`ErrOwnershipRequired`); owner permits authorized write and readback.
- `v2_wal_uncheckpointed_marker` (`Open`, `OpenReadOnly`, `OpenOwned`): all three open and read the WAL-only committed marker; observers reject writes; owner permits authorized write.
- `v2_delete_mode` (`Open`, `OpenReadOnly`, `OpenOwned`): observers reject without modifying the file or creating sidecars; `OpenOwned` converts to WAL, writes `0600` `.owner.lock`, and reads the marker.

### Row B — Stable Rejection (34 isolated fixtures × 3 APIs = 102 cells, uninstrumented)
- Fixtures: 8 original (`v1_main`, `future_main`, `future_wal_only`, `unknown_bytes`, `rollback_journal_present`, `absent_main_orphan_wal`, `empty_main_orphan_wal`, `empty_main_orphan_shm`), 11 missing tables, 1 missing index (`idx_attempts_one_active`), 8 missing immutability triggers, 3 missing v2 columns (`operation_intents.state_version`, `operation_intents.candidate_digest`, `operation_completions.inspection_json`), 3 special targets (`target_directory`, `target_fifo`, `target_dangling_symlink`).
- Every fixture carries a pre-existing `.owner.lock` sentinel (except `target_directory`/`target_fifo`/`target_dangling_symlink` where applicable sentinel checks verify parent directory stability).
- Every cell must return a non-nil error and produce **zero** changes to `main`, `-wal`, `-shm`, `-journal`, `.owner.lock`, or directory entries. Special files are inspected safely via `Lstat` without blocking reads or following dangling symlinks.

### Row C — WAL Transitions at Main-Copy Completion (6 transitions × 3 APIs = 18 cells, instrumented + paired controls)
- Transitions paused via `q03HookAfterMainCopy` (with pipe-acknowledged barriers, zero sleeps): `control_before_copy`, `control_after_copy`, `supported_wal_commit`, `future_schema_wal_commit`, `wal_checkpoint_passive_truncate`, `wal_truncate_restart`.
- Must prove actual committed frames, checkpoint status, and file generations via trace records.
- Supported open must read one predeclared coherent committed generation (no mixed main/WAL state). Incompatible `future_schema_wal_commit` must reject with zero opener-induced mutation. Unhit barrier or missed transition is `INCONCLUSIVE`.

### Row D — Validation-to-Open Transitions (14 cells: 8 uninstrumented [6 observer via `beforeConnect` + 2 successor controls], 6 instrumented owner via `q03HookAfterOwnerPreflight` / `q03HookAfterOwnerAcquire`)
- Post-preflight, cooperating separate-process owner acquires & holds (`Open`, `OpenReadOnly`, `OpenOwned`): `OpenOwned` fails closed (`ErrControllerOwned`) with zero dual ownership; observers open read-only without initializing or mutating.
- Post-preflight, cooperating owner commits supported marker & releases (`Open`, `OpenReadOnly`, `OpenOwned`): observers and owner open cleanly and read the committed generation.
- Post-preflight, cooperating owner commits supported-to-unsupported v99 & releases (`Open`, `OpenReadOnly`, `OpenOwned`): **all three must reject without opener-induced mutation of `main`, `-wal`, `-shm`, `-journal`, or `.owner.lock`** (QP-05 strict rule; exposes any post-preflight mutation in `OpenOwned`).
- Post-acquisition before connection (`OpenOwned` paused at `q03HookAfterOwnerAcquire`): separate-process contender `OpenOwned` fails closed (`ErrControllerOwned`); observers `Open` and `OpenReadOnly` cannot write or initialize.
- Legitimate successor access controls (2 cells): separate supported fixture opened cleanly by successor `OpenOwned` after a rejected owner and after a rejected observer.

### Row E — Bounded Scratch Exhaustion (4 stages × 2 sources × 3 APIs = 24 required cells + 6 optional Stage 4 cells, uninstrumented)
- Sources: `valid_v2_wal` (nonempty valid v2 + WAL) and `wal_dependent_future_v99` (valid v2 main + v99 only in WAL).
- Stages: `ample_control`, `stage1_scratch_mkdir`, `stage2_partial_main_copy`, `stage3_partial_wal_copy` (plus optional `stage4_post_copy_wal_replay` if separately enabled by owner).
- Opener child runs with `TMPDIR` pointing to the isolated capped scratch volume; fixtures, Go `t.TempDir()`, binaries, and evidence remain outside the cap.
- Exhaustion stages must record actual `ENOSPC` or `EDQUOT`, exact stage, and exact bytes written (`0` for Stage 1; `0 < b < len(main)` for Stage 2; `len(main)` + `0 < b < len(wal)` for Stage 3). Zero live fallback, zero source/sidecar mutation, zero leaked lease/child/temp directory.

## 3. Evidence Schema

Every parent and helper process emits JSONL records to `trace-<pid>.jsonl` containing:
- `fixture`, `database`, `owner`, `observer`, `barrier`, `spawn`, `ack`, `send`, `wait`, `denial`, `error-chain`, `exhaustion` (`stage`, `errno`, `bytes_main`, `bytes_wal`), `snapshot` (all 11 v2 tables + columns/rows for valid ledgers), `pragma` (`integrity_check`, `foreign_key_check`), and `files` (`phase` in `{"live", "quiescent"}`, resolved path, `dev`, `ino`, `type`, `links`, `mode`, `size`, `mtime_ns`, `sha256` for `main`, `-wal`, `-shm`, `-journal`, `.owner.lock`, and full directory listing).
- Logical reads on original evidence that could trigger WAL recovery or `-shm` creation are performed on frozen disposable duplicates after raw byte hashing; raw uncontrolled sequential live copies are never used as ground truth.
