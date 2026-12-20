# Q03 Operating Procedure and Stage-Calibration Contract (R2)

**Gate B static design only.** No provisioning, capability probes, builds, test runs, or Linux guest contact are authorized.

## 1. Fresh Evidence Root and Gate Sequence

- **Fresh evidence directory (HB-06):** `runner.py` fails closed if `evidence_dir` already exists and is non-empty.
- **Gates:** Gate B (static review) -> Gate C1 (macOS APFS capability + private scratch image check) -> Gate C2 (macOS dual-binary build + single-attempt run + review) -> Gate D1/D2/D3 (Linux `x86_64` ext4 capability, cross-build/receipt, single-attempt run) -> Gate E (closeout + authorized cleanup).

## 2. Row E Isolated Capped Scratch & Stage-Calibration Contract (HB-01, QP-02)

Never fill a shared host volume, `/tmp`, or repository filesystem. Only the `row_e_opener` child receives `TMPDIR=<stage_mount>` (configured in `cmd.Env` **before** `cmd.Start()`, replacing any inherited `TMPDIR`). Fixtures, Go `t.TempDir()`, binaries, and evidence live on a separate device (`cap_dev != fixture_dev` and `cap_dev != trace_dev`, verified both in `checks.py` and in `row_e_opener`'s `scratch-env` trace record).

### Inert Calibration Procedure (`checks.py:calibrate_stage_dir`)
Before launching `ROW_E`, the authorized operator/runner prepares three isolated stage mountpoints (or sequential recalibrations on the private capped volume `<= 16 MiB`, host reserve `>= 2 GiB`):
1. **`stage1_scratch_mkdir`:** Fill the private mount with a deterministic `filler.bin` + inode filler files until a control `mkdir` on that private mount returns `ENOSPC`/`EDQUOT`. Leave 0 free entries so `os.MkdirTemp("", "drydock-schema-")` fails with `ENOSPC`/`EDQUOT` (`bytes_written_main == 0`, `bytes_written_wal == 0`).
2. **`stage2_partial_main_copy`:** Remove filler so remaining allocatable space on the private mount is `>= 16 KiB` and `< len(main) - 16 KiB` (with `main` padded via deterministic valid `events` rows to `>= 256 KiB`). Verify `0 < bytes_written_main < len(main)` and `errno in {ENOSPC, EDQUOT}`.
3. **`stage3_partial_wal_copy`:** Remove filler so remaining allocatable space is `>= len(main) + 16 KiB` and `< len(main) + len(wal) - 16 KiB` (with `-wal` >= `256 KiB` via uncheckpointed `events` commits). Verify `bytes_written_main == len(main)`, `0 < bytes_written_wal < len(wal)`, and `errno in {ENOSPC, EDQUOT}`.
4. **Post-stage cleanup check:** Confirm `defer os.RemoveAll(dir)` removed any partial `drydock-schema-*` directory inside the private mount after the failed open (recording `scratch_clean: true`).

**Optional Stage 4 (`stage4_post_copy_wal_replay`):** Explicitly **DEFERRED** by owner decision. Not executed and carries zero `#14` (Q04B) credit.

## 3. Dual-Binary Build & Cleanup Provenance

1. Clean disposable clone at `37ccbc10`, detached checkout at `ecfc0e50`, verify `source.sha256` (23/23).
2. Build `storage.uninstrumented.test` (unmodified `open.go` `b05e4f12...` + `overlay.go.txt` + `hooks_uninstrumented.go.txt`).
3. Apply `open.go.patch` (`d6ad354a...`), verify `open.go` == `59fc53e1...`, build `storage.instrumented.test` (+ `overlay.go.txt` + `hooks_instrumented.go.txt`).
4. Both binary SHA-256s must be distinct, recorded in `approval.json` / `before-removal.json`, and verified before/after every command in `executions.jsonl`.
5. After sealing `manifest.sha256`, remove temporary binaries, fixtures, and unmounted private scratch images; record `cleanup.json` (`completed: true`, `errors: []`, `fixtures_absent: true`, `scratch_absent: true`).
