# Q03 Gate B Harness Revision 008 — First-Stop Decision Table & Enforcement Boundary

## 1. Immediate First-Stop (`runner.py`) vs Final Reconciliation (`reconcile.py`)

| Check | Enforced Immediately Before Next Command (`runner.py`)? | Enforced at Final Reconciliation (`reconcile.py`)? | Verdict & Reason |
|---|---|---|---|
| Substantive `Q03_VERDICT=FAIL`, `panic:`, `DATA RACE` | **YES** (`runner.py:126-127`) | **YES** (`reconcile.py:396-397`) | `FAIL` (preserved over subsequent admin errors) |
| Nonzero exit, timeout/interruption, surviving PGID, binary hash drift | **YES** (`runner.py:128-130`) | **YES** (`reconcile.py:386-393`) | `INCONCLUSIVE` |
| Empty required command log | **YES** (`runner.py:132-133`) | **YES** (`reconcile.py:394-398`) | `INCONCLUSIVE` |
| Skipped required test (`--- SKIP:` / `SKIP`) | **YES** (`runner.py:134-135`) | **YES** (`reconcile.py:396-397`) | `INCONCLUSIVE` |
| Required test did not execute (`no tests to run` or absent `--- PASS:`) | **YES** (`runner.py:136-137`) | **YES** (missing cell/regression passes) | `INCONCLUSIVE` |
| Unresolved command cleanup/survival errors | **YES** (`runner.py:138-139`) | **YES** (`reconcile.py:386-387`) | `INCONCLUSIVE` |
| Malformed `helper-groups.jsonl` during command | **YES** (`runner.py:141-143`) | **YES** (`reconcile.py:412-436`) | `INCONCLUSIVE` |
| Missing or unexpected `helper-groups.jsonl` count for `cid` (`expected_helpers`) | **YES** (`runner.py:144-169`) | **YES** (`reconcile.py:442-446`) | `INCONCLUSIVE` |
| Missing `helper-wait` completion count for `cid` | **YES** (`runner.py:151-166`) | **YES** (`reconcile.py:678-706`) | `INCONCLUSIVE` |
| Legitimate non-helper command (`expected_helpers == 0`) with absent/empty `helper-groups.jsonl` | **PASS** (advances to next command) | **YES** (complete packet requires all 44 helpers) | `PASS` (until helper-producing commands run) |
| Cross-command 1:1 `(cmd_id, case, role, pid)` registration↔completion mapping & swapped PIDs | Partial (per-command count) | **YES** (inherently cross-command, `reconcile.py:690-706`) | `FAIL` at reconciliation |
| Cross-command `ROW_A` vs `ROW_A_PARITY` normalized 11-table equality & `ROW_E` vs `ROW_E_COPY_OBS` pairing | No (requires both commands completed) | **YES** (`reconcile.py:638-646, 780-810`) | `FAIL` at reconciliation |
| Full 173-cell, 102-denial, 46-snapshot, 30-barrier, 6-ckpt, 9-wal, 20-shm global set equality | No (requires full matrix completion) | **YES** (`reconcile.py:554-795`) | `FAIL` at reconciliation |
| `cleanup.json` `helper_groups` == registered PGIDs, `STOP.json`/`cleanup.json`/`manifest.sha256` preservation | **YES** (in `finally` + `launch.py`, nonzero exit) | **YES** (`reconcile.py:55-85, 326-340, 448-450`) | `INCONCLUSIVE` / nonzero exit (preserves earlier `FAIL`) |
