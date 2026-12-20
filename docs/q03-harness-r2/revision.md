# Q03 Gate B Harness Revision 002 — R1-to-R2 Delta Record

Preserves [docs/q03-harness-r1/](../q03-harness-r1/) (`frozen.sha256` = `6c194d1621f7af3938e6ce78418e502807e42bc03e2aaf5d708801be92c0baaf`) byte-for-byte.

## HB-01 through HB-08 Resolution Summary

| Finding | Severity | R1 Defect | R2 Resolution |
|---|---|---|---|
| **HB-01** | BLOCKER | `q03SpawnHelper` called `cmd.Start()` before caller appended capped `TMPDIR`; missing stage-calibration and device-isolation evidence | `q03SpawnHelper` builds deduplicated `cmd.Env` (replacing inherited `TMPDIR`) **before** `cmd.Start()`; `row_e_opener` emits `scratch-env` proving effective `TMPDIR`, `dev != fixtureDev`, `dev != traceDev`; `checks.py` + `runner.py` implement inert stage-calibration contract for Stages 1–3 with byte counts and cleanup; shared host exhaustion forbidden. |
| **HB-02** | BLOCKER | `INSERT INTO schema_migrations (version, applied_at) VALUES (2, ?) ON CONFLICT DO NOTHING` was a no-op because v2 initialization already inserts version 2 | Generation markers use real schema-v2 rows in `contract_revisions`, `tasks.checkpoint_json`, and append-only `events` (`event_id = "gen-<label>"`), verifying `RowsAffected() == 1` and checking every SQL error; `v2_wal_uncheckpointed_marker` proves WAL-only residency via main-only vs main+WAL readback; checkpoints scan and assert `(busy == 0, log, checkpointed)`. |
| **HB-03** | BLOCKER | `reconcile.py` could pass with 0 snapshots, missing cells, missing parity, missing helpers/barriers/exhaustion/cleanup/launch records | `cases.json` freezes an explicit `obligations` block (`173` cells, `15` parity, `2` regressions [6 Go selections], `46` snapshots, `24` helpers, `30` barriers, `6` checkpoints, `18` exhaustion cells, `9` commands); `reconcile.py` enforces exact membership, rejects duplicates/extras/empty traces/zero snapshots, validates approved binary SHA-256s, cleanup, and outer launch/exit records. |
| **HB-04** | MAJOR | Rows C and D lacked distinct before/after copy controls, real checkpoint checks, full post-rejection preservation, real rejection-to-successor controls, and paired no-opener controls | Row C implements distinct `control_before_copy` vs `control_after_copy` ordering, real `PRAGMA wal_checkpoint(TRUNCATE|RESTART)` verification, paired no-opener controls, 11-table generation readback, and strict post-rejection preservation; Row D implements full observer write-denial checks, contender/observer outcomes, real rejection-before-successor controls, and paired no-opener controls. |
| **HB-05** | MAJOR | `missing_column_*` dropped tables without restoring their immutability triggers, causing rejection at trigger checks instead of column checks; Row B did not verify rejection category | Each `missing_column_*` fixture recreates the full table DDL minus only the single target column **and** recreates both immutability triggers; every Row B cell asserts exact `expected_err_substr` matching the intended rejection boundary. |
| **HB-06** | MAJOR | Ignored `emit` / `cmd.Wait()` / cleanup errors; no child `Setpgid` cleanup; `runner.py` allowed non-empty evidence dir; `STOP.json` did not separate `FAIL` from `INCONCLUSIVE` | `q03Tracer.emit` fails test on marshal/write error; helpers launch with `Setpgid: true`, emit `helper-wait` with exit code, and reap surviving groups on cleanup; `runner.py` requires fresh non-existent/empty `evidence_dir`, writes `before-removal.json` & `cleanup.json`, and classifies `STOP.json` as `FAIL` vs `INCONCLUSIVE` without downgrading earlier `FAIL`. |
| **HB-07** | MAJOR | `q03StatSafe` swallowed stat/read/readlink errors; `q03FilesEqualStrict` omitted `Dev`/`MtimeNS`; observer comparison used blanket `main-shm` exemption | `q03StatSafe` returns `(q03FileStat, error)` failing closed on unexpected errors; `q03FilesEqualStrict` compares all 10 attributes (`Exists`, `Type`, `Dev`, `Ino`, `Links`, `Mode`, `Size`, `MtimeNS`, `SHA256`, `Target`); accepted observer opens emit affirmative `shm-attribution` verifying `main-shm` is regular while all non-SHM files remain strictly equal. |
| **HB-08** | MINOR | R1 `static.md` did not document the initial unsuccessful `gofmt` PATH command | R2 `static.md` explicitly records the historical R1 `gofmt` `FileNotFoundError` and subsequent `/opt/homebrew/bin/gofmt` check, preserves R1 untouched, and adds the 9-scenario adversarial static evaluation of `reconcile.py`. |

## Unchanged Files from R1 (Byte-Identical)

- `source.sha256` (`737b3340...`)
- `candidate.sha256` (`ef9c02fd...`)
- `open.go.patch` (`d6ad354a...`)
- `hooks_uninstrumented.go.txt` (`963848cd...`)
- `hooks_instrumented.go.txt` (`b12a5feb...`)
