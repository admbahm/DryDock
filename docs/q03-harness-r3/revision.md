# Q03 Gate B Harness Revision 003 — R2-to-R3 Delta Record

Preserves [docs/q03-harness-r1/](../q03-harness-r1/) (`6c194d16...`) and [docs/q03-harness-r2/](../q03-harness-r2/) (`6c14b5c9...`) byte-for-byte.

## R2-01 through R2-08 Resolution Summary

| Finding | Severity | R2 Defect | R3 Resolution |
|---|---|---|---|
| **R2-01** | BLOCKER | `s.AdmitContract(ctx, ContractRecord{})` incompatible with `internal/storage/store.go:368` | Replaced with `makeParsedContract(t, taskID, 1, nil)` (`store_test.go:25`) + `s.AdmitContract(ctx, parsed, eventID, now)` (`store.go:368`), verifying contract validation succeeds before testing `ErrOwnershipRequired`; complete static Go API compatibility audit included in [static.md](static.md). |
| **R2-02** | BLOCKER | Row E established capacity & errno only; did not prove failing operation, sufficient padded main/WAL fixtures, Stage 3 WAL residency, integrated calibration, or pre-cleanup partial bytes | Implemented `*os.PathError` (`Op`, `Path` suffix `/check.db` vs `/check.db-wal`, `Err` = `ENOSPC`/`EDQUOT`) inspection, deterministic `>= 256 KiB` main and uncheckpointed `-wal` fixtures with verified Stage 3 WAL residency, integrated `checks.py:calibrate_stage_dir` in `runner.py`, and returned a separate bounded [instrumentation-extension-proposal.md](instrumentation-extension-proposal.md) for owner disposition on pre-`RemoveAll` partial byte counts (without modifying `open.go.patch`). |
| **R2-03** | BLOCKER | Reconciler relied on aggregate counts, set membership, and unkeyed checks | `cases.json["obligations"]` and `reconcile.py` enforce exact per-command binary/argv, exact per-cell expected outcome, multiplicity == 1 for every cell/parity/snapshot, per-cell barrier identity, per-cell helper role/wait/exit, per-cell checkpoint/generation/exhaustion/SHM/WAL-residency records, substantive non-empty file observations, and complete parity comparisons. |
| **R2-04** | MAJOR | Row C/D permitted generations, writer lifecycle, before/after ordering, and paired no-opener controls were incomplete | Froze exact `per_cell_permitted_generations` in `cases.json`; kept writer open through WAL observation boundaries (preventing writer close/checkpoint misattribution); implemented genuine `control_before_copy` vs `control_after_copy` ordering and matched no-opener controls with logical state comparison; preserved `OpenOwned` watch item. |
| **R2-05** | MAJOR | Go `FAIL` marker could upgrade `INCONCLUSIVE` to `FAIL`; `scratch_absent` was hardcoded `True`; cleanup signaled completed helper PGIDs | Structured `Q03_VERDICT=FAIL\|INCONCLUSIVE` emitted by tests and parsed by `runner.py` (Go framework `--- FAIL:` alone does not upgrade `Q03_VERDICT=INCONCLUSIVE` to `FAIL`); earlier direct `FAIL` preserved over cleanup uncertainty; `scratch_absent` actively verified on disk; helper cleanup tracks completion state and never signals an already-exited historical PGID. |
| **R2-06** | MAJOR | Checking `main-shm` is a regular file did not prove legitimate SQLite read-mark activity | Implemented paired no-opener control SHM comparison (`shm-attribution` compares opener fixture vs no-opener control, records `control_shm` and `opener_shm`, verifies non-SHM equality, and requires `reconcile.py` to verify all 20 observer `shm-attribution` cells; unexplained attribution is `INCONCLUSIVE`). |
| **R2-07** | MODERATE | R2 text reported `34` ordinary + `12` parity snapshots while `cases.json` had `37` + `9` = `46` | Corrected to `37` ordinary + `9` parity = `46` total snapshots across all R3 docs, verified programmatically against `cases.json` in `static.md`. |
| **R2-08** | MODERATE | Static report covered 9 scenarios without additional adverse cases or exact enforcing code citations | Expanded [static.md](static.md) to all **19** adverse static scenarios (original 9 + 10 new) with exact enforcing code lines and decision rules, clearly separating static properties, inferences, and runtime uncertainties. |

## Unchanged Files from R2 (Byte-Identical)

- `source.sha256` (`737b3340...`)
- `candidate.sha256` (`ef9c02fd...`)
- `open.go.patch` (`d6ad354a...` — unchanged 3-hook patch; no unauthorized extension applied)
- `hooks_uninstrumented.go.txt` (`963848cd...`)
- `hooks_instrumented.go.txt` (`b12a5feb...`)
