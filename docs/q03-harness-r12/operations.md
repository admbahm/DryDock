# Q03 Operating Procedure, 3-Filesystem Calibration, and Owned Cleanup (R6)

**Gate B static design only.** No compilation, provisioning, capability probes, test execution, or Linux guest contact are authorized.

## 1. Three Independently Capped Non-Host Filesystems (R5-01)

The `serial_recalibration` alternative is **removed**. Row E requires **three distinct, independently capped non-host filesystems** (`stage1_scratch_mkdir`, `stage2_partial_main_copy`, `stage3_partial_wal_copy`):
- `len(set(stage_devs)) == 3`, and zero stage `st_dev` may match `fixtures_dir`, `evidence_dir`, or any host volume.
- Host reserve: `>= 2 GiB` free on `fixtures_dir` and `evidence_dir` (verified via `checks.py:check_host_reserve`).
- Each stage mount cap: `<= 16 MiB` total filesystem capacity.
- **Reproducible fixture-sizing provenance:** Prior to calibration, measure deterministic `q03PrepareRowEFixture` (`70` padded `events` checkpointed into `main` + `70` uncheckpointed into `-wal`) and record `fixture-sizes.json` (`measured_main_size >= 262144`, `measured_wal_size >= 262144`, `block_size >= 4096`, `tolerance_bytes <= 65536`, `fixture_recipe`, `measured_utc`, `source_sha256`).
- **Explicit post-calibration acceptance bounds (enforced in `checks.py` and re-checked in `reconcile.py`):**
  - Stage 1: `avail_after <= block_size` AND control `mkdir` returned `ENOSPC`/`EDQUOT`.
  - Stage 2: `block_size <= avail_after <= measured_main_size - block_size`.
  - Stage 3: `measured_main_size + block_size <= avail_after <= measured_main_size + measured_wal_size - block_size`.

## 2. Current-Run Ownership Inventory & Production Temp Dir Disposition (R5-02)

- Before calibrating any stage mount, `checks.py:calibrate_stage_dir` verifies the mount is **completely empty** (including no pre-existing marker). A non-empty or pre-marked mount is **refused untouched** and is **never** registered for cleanup.
- Only **after** `calibrate_stage_dir` succeeds does `runner.py` register the exact created file paths (`q03-filler.bin` and the attempt metadata file) in its in-memory `owned_resources` inventory.
- Deletion is **never** authorized from an on-disk marker, attempt identifier, or filename prefix.
- **Disposition of production-created `drydock-schema-*` directories:** Production `preflightSchema` (`open.go:546`) is responsible for removing `drydock-schema-*` via `defer os.RemoveAll(dir)`. If any `drydock-schema-*` directory (or any other unattributed entry) survives on a stage mount after execution, `cleanup_and_verify_scratch` **preserves it untouched**, records it in `cleanup.json["unresolved_ownership"]` and `cleanup.json["remaining"]`, sets `scratch_absent: false`, and triggers `INCONCLUSIVE` (never overwriting an earlier direct `FAIL`).
- `runner.py` wraps cleanup and `manifest.sha256` sealing in separate bounded `try/except` blocks so cleanup exceptions never bypass partial evidence preservation.
