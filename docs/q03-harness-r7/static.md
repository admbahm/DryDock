# Q03 Gate B Harness Revision 007 — Static Compatibility Matrix & Decision Table

## 1. Evidence Separation

- **Machine-executed Python component tests (`unit-test.log`):** 102 test methods (108 parameterized behavioral cases) exercising real R7 `checks.py`, `launch.py`, `runner.py`, and `reconcile.py` with synthetic data and mocked OS/process interfaces.
- **Machine-verified static checks (`formal-verification.log`):** Git baseline, R1–R6 byte-for-byte preservation, `source.sha256` (23/23 vs `ecfc0e5`), `candidate.sha256` (36/36 vs `37ccbc10`), Python AST (9/9), `/opt/homebrew/bin/gofmt -e` (3/3), `open.go.patch` (`ce2e5503...`) `--dry-run`, `cases.json == matrix.json`, Markdown link check, and `frozen.sha256` seal + re-verification.
- **Static Go source inspection only:** `overlay.go.txt` (`q03CheckFixtureTolerance`, `q03RegisterHelperGroup`, `q03ParseHelperResult`, `q03ValidateStageResult`) is syntax-checked only — NOT compiled or executed.
- **Unverified runtime & qualification behavior:** Go compilation, macOS/Linux runtime execution, actual 3-device storage exhaustion, and actual Q03 qualification.

---

## 2. Updated Producer-Consumer Compatibility Matrix (R6-02..R6-05)

| Boundary / Record | Field(s) | Class | Producer (`file:line`) | Consumer (`file:line`) | Guard / Rejection |
|---|---|---|---|---|---|
| `fixture-sizes.json` | `measured_main_size`, `measured_wal_size`, `block_size`, `tolerance_bytes`, `measurement_policy`, `fixture_recipe`, `measured_utc`, `source_sha256` | **Mandatory** | Operator measurement step | `checks.py:224-275`, `runner.py:182`, `reconcile.py:88-100` | Strict ISO-8601 UTC, exact recipe/policy, exact `overlay.go.txt` SHA-256 (`42446304...`) |
| Row E command `env` | `DD_Q03_CAP_TMPDIR`, `DD_Q03_MEASURED_MAIN`, `DD_Q03_MEASURED_WAL`, `DD_Q03_SIZE_TOLERANCE` | **Conditional** (`isolated_tmpdir_child`) | `runner.py:226-231` | `overlay.go.txt:2059-2099`, `reconcile.py:381-385` | Checked BEFORE invoking opener; `q03Inconclusive` if missing or `abs(actual - measured) > tol` |
| Command `env` | `DD_Q03_HELPER_GROUPS` | **Mandatory** | `runner.py:223` | `overlay.go.txt:2029-2057`, `runner.py:252-277, 324-332`, `reconcile.py:377` | Records every `Setpgid` helper PID/PGID immediately on start |
| `helper-groups.jsonl` | `cmd_id`, `case`, `role`, `pid`, `pgid` | **Conditional** (when helpers launch) | `overlay.go.txt:734-738, 2029-2057` | `runner.py:72-97, 252-277, 324-332` | Malformed line or surviving helper PGID fails cleanup |
| `cleanup.json` | `completed`, `errors`, `preservation_errors`, `fixtures_absent`, `owned_resources`, `removed_scratch`, `scratch_absent`, `scratch_remaining`, `unresolved_ownership`, `partial_calibration_remaining`, `groups`, `surviving_groups`, `helper_groups`, `surviving_helper_groups`, `helper_accounting_errors` | **Mandatory** | `runner.py:338-368` | `reconcile.py:326-340` | Write failure sets `preservation_errors` & forces nonzero runner exit (`R6-03`) |
| `q03-exit.json` | `exit`, `interrupted`, `group_absent`, `cleanup_errors`, `external_evidence_check` | **Mandatory** (`external_evidence_check` **Conditional** on `--evidence-dir`) | `launch.py:121-155` | `reconcile.py:55-85` | Verifies manifest existence, membership, digest, stdout seal, and `runner_exit == 0` |
| `trace-*.jsonl` envelope | `utc`, `elapsed_ns`, `pid`, `cmd_id`, `kind`, `data` | **Mandatory** | `overlay.go.txt:28-35, 111-126` | `reconcile.py:424-565` | Bidirectional `kind` ↔ `cmd_id` ↔ `case` ↔ `role` + `pid` in command/helper PIDs (`R6-04`) |
| `RESULT_JSON` stdout | `stage`, `api`, `errno`, `fail_op`, `fail_path`, `err`, `device_isolated`, `scratch_clean`, `main_size`, `wal_size`, `copy_events` | **Mandatory** (`copy_events` **Conditional**) | `overlay.go.txt:63-75, 898-953` | `overlay.go.txt:77-145, 1959-1966, 2007-2014` | Strict `CutPrefix("RESULT_JSON ")` + `json.Unmarshal` + `q03ValidateStageResult` |

---

## 3. Updated Static Decision Table (15 Required Conditions — R6-01..R6-05)

| # | Trigger Condition | Exact Verdict & Exit | Immediate Stop Location | Preserved Evidence | Permitted Cleanup Action |
|---|---|---|---|---|---|
| 1 | `execution_authorized == false` or `serial_recalibration == true` | Refusal (exit `2`) | `runner.py:124-129` | Existing repo/mounts untouched | None |
| 2 | Pre-launch or pre-command binary SHA-256 mismatch | `INCONCLUSIVE` (exit `1`) | `runner.py:168-179` | `approval.json`, `STOP.json`, `cleanup.json`, `manifest.sha256` | Remove `fixtures_dir` only |
| 3 | `fixture-sizes.json` invalid recipe, timestamp, policy, source SHA-256, or bounds | `INCONCLUSIVE` (exit `1`) | `checks.py:224-275` -> `runner.py:182` | Prior logs/traces, `STOP.json`, `cleanup.json`, `manifest.sha256` | Remove `fixtures_dir` only |
| 4 | Host reserve `< 2 GiB` or `< 3` distinct non-host devices (`<= 16 MiB`) | `INCONCLUSIVE` (exit `1`) | `checks.py:148-221` -> `runner.py:194-208` | Prior logs/traces, `STOP.json`, `cleanup.json`, `manifest.sha256` | Remove `fixtures_dir` only; mounts untouched |
| 5 | Non-empty stage mount (including pre-existing marker or unrelated file/dir) | `INCONCLUSIVE` (exit `1`) | `checks.py:324-326` | Refused mount untouched; `unresolved_ownership` logged | Delete ONLY prior `owned_resources`; never touch refused mount |
| 6 | Partial calibration failure (after meta/filler, Stage 1 `mkdir` succeeds, or bound miss) | `INCONCLUSIVE` (exit `1`) | `checks.py:338-415` (`CalibrationError`) | `partial_calibration_remaining`, `STOP.json`, `cleanup.json`, `manifest.sha256` | `_rollback_created_paths` unlinks created files; `finally` cleans earlier `owned_resources` |
| 7 | Actual generated Row E main/WAL size drifts `> tolerance_bytes` | `INCONCLUSIVE` (exit `1`) | `overlay.go.txt:2059-2099` (before opener spawn) | Cell log, traces, `STOP.json`, `cleanup.json`, `manifest.sha256` | Remove `fixtures_dir` + `owned_resources` |
| 8 | Malformed `RESULT_JSON` or stage/op/path/errno/copy_events mismatch | `INCONCLUSIVE` (exit `1`) | `overlay.go.txt:77-145` -> `-test.failfast` | Cell log, traces, `STOP.json`, `cleanup.json`, `manifest.sha256` | Remove `fixtures_dir` + `owned_resources` |
| 9 | Substantive production defect (`Q03_VERDICT=FAIL`, panic, data race) | `FAIL` (exit `1`) | `overlay.go.txt` -> `-test.failfast` -> `runner.py:293-305` | `STOP.json` (`verdict: "FAIL"`), logs, traces, `manifest.sha256` | Cleanup errors CANNOT overwrite `STOP.json`'s `FAIL` |
| 10 | Outer command timeout (`195s`) | `INCONCLUSIVE` (exit `1`) | `runner.py:249-259` | Partial `<CMD>.log`, `STOP.json`, `cleanup.json`, `manifest.sha256` | Terminate outer PGID **AND** all registered helper PGIDs; verify all absent |
| 11 | Outer PGID absent but registered helper PGID survives (or malformed `helper-groups.jsonl`) | `INCONCLUSIVE` (exit `1`) | `runner.py:268-277, 324-332` | `surviving_helper_groups` / `helper_accounting_errors` in `cleanup.json` | Never claim cleanup complete solely from outer PGID absence |
| 12 | Surviving `drydock-schema-*` dir on stage mount | `INCONCLUSIVE` (or preserves `FAIL`, exit `1`) | `checks.py:432-442` -> `runner.py:315-336` | Preserved untouched; recorded in `unresolved_ownership` | Never auto-deleted; operator disposes separately |
| 13 | Failure writing `STOP.json` or `cleanup.json` | `INCONCLUSIVE` (or preserves `FAIL`, exit `1`) | `runner.py:157-166, 360-370` | `preservation_errors` recorded; `manifest.sha256` still attempted | NEVER returns exit `0` (`runner.py:382`) |
| 14 | Failure creating or reading back `manifest.sha256` | `INCONCLUSIVE` (or preserves `FAIL`, exit `1`) | `runner.py:45-57, 372-380` | `STOP.json` recorded if not already set; partial files preserved | NEVER returns exit `0`; `launch.py` also rejects missing/mismatched manifest |
| 15 | Post-run reconciliation detects `R6-01`–`R6-05` violation (attribution, PID, denial, helper, calibration, cleanup, external exit) | `FAIL` (reconciler exit `1`) | `reconcile.py:272-795` | Sealed evidence immutable; JSON error list emitted | None (strictly read-only) |
