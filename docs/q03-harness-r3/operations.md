# Q03 Operating Procedure and Integrated Stage Calibration (R3)

**Gate B static design only.** No compilation, provisioning, capability probes, test execution, or Linux guest contact are authorized.

## 1. Gate Sequence

1. Gate B (current): Independent static delta review of `docs/q03-harness-r3/` by Codex.
2. Optional pre-Gate-C compile-only checkpoint ([compile-only-checkpoint.md](compile-only-checkpoint.md)) if separately authorized by owner.
3. Gate C1 (macOS APFS capability + private scratch image check) -> Gate C2 (macOS dual-binary build + single-attempt execution + independent review).
4. Gate D1/D2/D3 (Linux `x86_64` ext4 capability, cross-build/receipt, single-attempt execution).
5. Gate E (closeout + separately authorized cleanup).

## 2. Integrated Row E Calibration and Real Scratch Cleanup Verification (R2-02, R2-05)

- Before launching `ROW_E`, `runner.py` invokes `checks.py:calibrate_stage_dir` on the isolated capped scratch mount (`cap_dev != fixture_dev`, `cap_dev != trace_dev`, `total_bytes <= 16 MiB`, host reserve `>= 2 GiB`) for `stage1_scratch_mkdir`, `stage2_partial_main_copy`, and `stage3_partial_wal_copy`, writing `calibration.json` into `evidence_dir`.
- `overlay.go.txt` pads `main` to `>= 256 KiB` via deterministic valid `events` rows and builds `>= 256 KiB` uncheckpointed `-wal` for Stage 3 with verified WAL residency (`wal-residency` record).
- `row_e_opener` inspects `*os.PathError` (`Op`, `Path` suffix `/check.db` vs `/check.db-wal`, `Err` = `ENOSPC`/`EDQUOT`) and `syscall.Statfs` before/after open. (Pre-`RemoveAll` exact byte-count hook is proposed separately in [instrumentation-extension-proposal.md](instrumentation-extension-proposal.md) and NOT applied.)
- **Actual `scratch_absent` verification (R2-05):** `runner.py` actively checks that all calibrated filler files and any `drydock-schema-*` directories are removed from `capped_scratch_mount` (and verifies `not fixtures_dir.exists()`) before recording `cleanup.json`. It never hardcodes `scratch_absent: true`.
