# Q03 Gate B Harness Revision 009 — Updated First-Stop Decision Table

| Check | Enforced Immediately Before Next Command (`runner.py`)? | Enforced at Final Reconciliation (`reconcile.py`)? | Verdict & Reference |
|---|---|---|---|
| Substantive `Q03_VERDICT=FAIL`, `panic:`, `DATA RACE` | **YES** (`runner.py:159-160`) | **YES** (`reconcile.py:396-397`) | `FAIL` (preserved over admin errors) |
| Nonzero exit, timeout/interruption, surviving PGID, binary hash drift | **YES** (`runner.py:161-163`) | **YES** (`reconcile.py:386-393`) | `INCONCLUSIVE` |
| Empty required log, `"no tests to run"`, skipped top-level test or skipped subtest | **YES** (`runner.py:166-171`) | **YES** (`reconcile.py:394-398`) | `INCONCLUSIVE` |
| Exact anchored top-level `^--- PASS: <TestName> (` match (rejects unrelated, similarly-named, or subtest-only PASS) | **YES** (`runner.py:118-124, 173-189`) | **YES** (indirect via cell/regression sets) | `INCONCLUSIVE` (`R8-01`) |
| Mandatory regression selections (`REG1`/`REG2`) present in command log | **YES** (`runner.py:183-189`) | **YES** (`reconcile.py:400-405`) | `INCONCLUSIVE` (`R8-01`) |
| Malformed `helper-groups.jsonl`, malformed/failed `helper-wait` (`exit!=0`, `gone!=True`, `err!=""`) | **YES** (`runner.py:194-239`) | **YES** (`reconcile.py:412-436, 560-575`) | `INCONCLUSIVE` (`R8-02`) |
| Exact per-command `(case, role)` registration & completion set equality, duplicate rejection, and 1:1 PID agreement | **YES** (`runner.py:127-147, 200-262`) | **YES** (`reconcile.py:400-450, 678-706`) | `INCONCLUSIVE` (`R8-02`) |
| Cross-command isolation (record from another `cmd_id` cannot satisfy current command) | **YES** (`runner.py:199, 224`) | **YES** (`reconcile.py:480-520`) | `INCONCLUSIVE` (`R8-02`) |
| Zero-helper command (`expected_helpers == 0`): absent ledger allowed; unexpected reg or `helper-wait` rejected | **YES** (`runner.py:263-268`) | **YES** (`reconcile.py:442-450`) | `PASS` / `INCONCLUSIVE` (`R8-02`) |
| Cross-command `ROW_A` vs `ROW_A_PARITY` normalized 11-table equality & `ROW_E` vs `ROW_E_COPY_OBS` pairing | No (inherently multi-command) | **YES** (`reconcile.py:638-646, 780-810`) | `FAIL` at final reconciliation |
| Global 173-cell, 102-denial, 46-snapshot, 30-barrier, 6-ckpt, 9-wal, 20-shm, 44-helper & `cleanup.json` global reconciliation | No (inherently multi-command) | **YES** (`reconcile.py:554-795`) | `FAIL` at final reconciliation |
