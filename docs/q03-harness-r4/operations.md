# Q03 Operating Procedure, Owned Calibration, and Exceptional Cleanup (R4)

**Gate B static design only.** No compilation, provisioning, capability probes, test execution, or Linux guest contact are authorized.

## 1. Pre-Execution Prerequisites (R3-06)

1. `runner.py` verifies fresh, empty `evidence_dir` and `fixtures_dir` before any work.
2. `runner.py` verifies **both** approved binary SHA-256 digests (`uninstrumented` and `instrumented`, distinct) **BEFORE launching ANY subprocess**. A mismatch stops immediately with `STOP.json` (`verdict: "INCONCLUSIVE"`) and seals partial evidence.
3. For `ROW_E` and `ROW_E_COPY_OBS`, `runner.py` requires `approval["row_e_measured_main_size"] >= 262144` and `approval["row_e_measured_wal_size"] >= 262144` (bound to actual measured fixture sizes, never unverified defaults) and verifies `cap_dev != fixture_dev` and `cap_dev != evidence_dev` before writing any calibration filler.

## 2. Attempt-Owned Calibration and Real Stage 1 Creation Failure (R3-06)

- `checks.py:calibrate_stage_dir` writes an attempt-owned marker `q03-attempt-<attempt_id>.owner` inside each isolated stage mount (`<= 16 MiB`, host reserve `>= 2 GiB`).
- For `stage1_scratch_mkdir`, calibration fills the private mount until a control `mkdir` returns `ENOSPC` or `EDQUOT` and records `stage1_mkdir_errno` in `calibration.json`; if the control `mkdir` succeeds or fails with a non-exhaustion error, calibration stops immediately (`INCONCLUSIVE`).
- `checks.py:cleanup_and_verify_scratch` **never** deletes any existing filler or scratch object unless the current-attempt ownership marker `q03-attempt-<attempt_id>.owner` is verified present on that mount. After removal, it actively lists every stage mount to verify `scratch_absent` on disk.

## 3. Exceptional Cleanup and First-Stop Discipline (R3-07)

- Calibration, process launch, trace/log writes, and cleanup are wrapped in bounded `try/except` blocks so partial evidence is always preserved and sealed with `manifest.sha256`.
- Structured `Q03_VERDICT=FAIL|INCONCLUSIVE` prevents Go framework `--- FAIL:` lines from upgrading `INCONCLUSIVE` to `FAIL`.
- An earlier direct `FAIL` in `STOP.json` is never overwritten by subsequent cleanup or evidence uncertainty.
