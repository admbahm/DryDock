# Row E Fixture Measurement Feasibility Assessment & Proposed Adapter Design

**Status:** Static design analysis ONLY. No Go compilation, no SQLite/DryDock fixture execution, and no adapter implementation occurred during Gate C1-A.

## 1. Feasibility Finding on Existing Frozen R9 Materials

- **Direct finding:** The frozen R9 Go materials (`overlay.go.txt`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`) do **NOT** expose an independently callable standalone measurement entrypoint.
- Both `TestQ03RowEScratchExhaustion` (`overlay.go.txt:1872`) and `TestQ03RowECopyObservation` (`overlay.go.txt:1985`) call `q03CheckFixtureTolerance` BEFORE spawning any Row E helper, which requires pre-populated `DD_Q03_MEASURED_MAIN`, `DD_Q03_MEASURED_WAL`, and `DD_Q03_SIZE_TOLERANCE` from an already-validated `fixture-sizes.json`.
- Therefore, obtaining reproducible `fixture-sizes.json` without modifying `overlay.go.txt` requires a small, separately reviewed, disposable measurement adapter.

## 2. Analysis of `valid_v2_wal` vs `wal_dependent_future_v99`

- Inspecting `q03PrepareRowEFixture` (`overlay.go.txt:1847-1869`):
  - Both variants execute identical main-database generation (`q03SeedValidV2("e-a")` + `q03PadEvents("pad-main", 70, false)` + `PRAGMA wal_checkpoint(TRUNCATE)`) followed by `q03PadEvents("pad-wal", 70, true)` with `wal_autocheckpoint = 0`.
  - Only the final WAL transaction differs: `wal_dependent_future_v99` executes `INSERT INTO schema_migrations VALUES (99, 'e-future-wal')` (~1 WAL frame), while `valid_v2_wal` calls `q03CommitGeneration("e-b", true)` (1 `UPDATE tasks` + 1 `INSERT INTO events`, ~2–3 WAL frames).
- **Equivalence position (no unverified assumption):** Static inspection indicates main DB sizes should be identical and WAL sizes should differ by at most a few SQLite pages (well inside `tolerance_bytes <= 65536`), **but equivalence is NOT assumed**. The proposed measurement adapter must generate and stat **BOTH** `valid_v2_wal` and `wal_dependent_future_v99`, record both actual `(main_size, wal_size)` pairs in provenance output, verify `abs(main_a - main_b) <= tolerance_bytes` and `abs(wal_a - wal_b) <= tolerance_bytes`, and fail closed (`INCONCLUSIVE`) if a single `(measured_main_size, measured_wal_size, tolerance_bytes)` tuple cannot cover both within `<= 65536` bytes.

## 3. Proposed Measurement Adapter Design (Requires Separate Owner Review & Authorization)

- **File (disposable measurement clone only, NEVER added to R9 qualification binaries):** `internal/storage/zz_q03_measure_test.go` (~45 lines) defining `TestQ03MeasureRowEFixtures`.
- **Materialization:** Built ONLY in a fresh disposable measurement clone alongside unchanged `overlay.go.txt` (`9b1dd1b2...`) + `hooks_uninstrumented.go.txt` (`b4ff2f56...`) + unmodified `internal/storage/open.go` (`b05e4f12...`). Zero changes to production source or R9 qualification binaries.
- **Output (`fixture-sizes.json`):** Emits `measured_main_size`, `measured_wal_size`, `block_size` (from `syscall.Statfs`), `tolerance_bytes` (`max(block_size, 16384)`, `<= 65536`), `measurement_policy: "q03-r7-three-device-v1"`, `fixture_recipe: "q03PrepareRowEFixture:seed_v2+70_main_events+truncate+70_wal_events"`, `measured_utc` (RFC3339 UTC), and `source_sha256: "9b1dd1b2669f5b96f6661d1b2885860b768ffdbf35e8fe2315baa46bf5481c81"` (R9 `overlay.go.txt`), plus auxiliary `variants` provenance recording both `valid_v2_wal` and `wal_dependent_future_v99` measurements.
- **Review gate:** Requires separate owner approval & Codex review before implementation or execution in Gate C1-B.
