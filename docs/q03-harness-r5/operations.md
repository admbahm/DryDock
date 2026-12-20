# Q03 Operating Procedure, Fixture Sizing, and Owned Calibration (R5)

**Gate B static design only.** No compilation, provisioning, capability probes, test execution, or Linux guest contact are authorized.

## 1. Pre-Execution & Reproducible Fixture Sizing (R4-04, R3-06)

1. `runner.py` requires fresh, empty `evidence_dir` and `fixtures_dir` and verifies both approved binary SHA-256 digests (`uninstrumented` != `instrumented`) **before launching any subprocess**.
2. **Fixture-sizing procedure (R4-04):** Before Row E calibration, the authorized operator/runner runs a disposable sizing probe (using `q03PrepareRowEFixture` recipe: 70 padded `events` rows checkpointed into `main` + 70 uncheckpointed padded `events` rows into `-wal`) and records exact measured `main_size` and `wal_size` (>= 256 KiB each) in `fixture-sizes.json` inside `evidence_dir`. `runner.py` binds calibration strictly to `fixture-sizes.json` (never unverified defaults) and verifies actual generated fixture sizes in `exhaustion` / `copy-obs` match within block alignment.
3. **Independent stage capacity boundaries (R4-04):** `checks.py:verify_stage_capacities` requires either (a) **three distinct non-host `st_dev` mounts** (`stage1`, `stage2`, `stage3` on separate capped images), OR (b) explicit `serial_recalibration: true` where one private capped mount (`<= 16 MiB`, host reserve `>= 2 GiB`) is freshly calibrated and verified via `statvfs` immediately before each stage. Distinct subdirectories on the same filesystem are **rejected** unless `serial_recalibration: true` is active.

## 2. Empty-Mount Precondition & Explicit Attempt Ownership (R4-05)

- Before writing the JSON ownership marker `q03-attempt-<attempt_id>.owner` (`{"attempt_id": ..., "targets": ["q03-filler.bin", "q03-stage1-probe"]}`), `checks.py:calibrate_stage_dir` verifies the isolated stage mount is **completely empty** (refuses any pre-existing material without deleting it).
- `checks.py:cleanup_and_verify_scratch` deletes **only** targets explicitly listed in the verified current-attempt ownership marker plus `drydock-schema-*` directories, refusing unexpected material without deleting it, and independently verifies absence by re-scanning the mount.
- `runner.py` wraps cleanup and final `manifest.sha256` sealing in separate bounded `try/except` blocks so cleanup exceptions never bypass partial evidence preservation, and preserves earlier direct `FAIL` over later cleanup uncertainty.
