# Q03 Gate B Harness Revision 006 — Static Verification Report

**Status:** Static Gate B verification ONLY. No Go compilation, type-checking, harness execution, Python import, storage provisioning, capability probe, Linux contact, or qualification attempt occurred.

---

## 1. Evidence Separation

- **Machine-verified static checks** (captured in `static-check.log` in a single clean pass):
  - Repository baseline (`HEAD` = `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`, clean tracked tree, 4 unrelated Issue #1 untracked files preserved byte-for-byte).
  - Byte-for-byte preservation of frozen manifests R1–R5 (`6c194d16...`, `6c14b5c9...`, `ef887994...`, `83affb2b...`, `7e45d66b...`).
  - Python AST parse (`ast.parse`) of all 4 dormant Python modules (`launch.py`, `checks.py`, `runner.py`, `reconcile.py`) — zero imports, zero execution.
  - Go syntax check (`/opt/homebrew/bin/gofmt -e`) of all 3 Go text proposals (`hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`, `overlay.go.txt`).
  - Unchanged 4-hook Option B patch (`open.go.patch`, SHA-256 `ce2e55034d368fd8668e9562f7ea140788e38cb4b77cc75862e061216ea98ceb`) dry-run applicability against `internal/storage/open.go` (`b05e4f12...`) with expected resultant digest `eb258e5f...`.
  - Cross-check of `cases.json` vs `matrix.json` (`10` commands, `173` cells, `102` denials, `44` helpers, `37 + 9 = 46` snapshots, `30` barriers, `6` checkpoints, `9` WAL residency, `20` SHM attribution, `18` exhaustion + `18` copy-obs, `serial_recalibration_allowed == false`, `three_distinct_non_host_devices_required == true`).
  - Absence of `strings.Index` / `fmt.Sscanf` in `overlay.go.txt` and absence of `serial_recalibration` in `checks.py`.
  - `source.sha256` (23/23) and `candidate.sha256` (36/36) verification against `ecfc0e5004d780156f4c25be1798c59a1641cd08`.
  - Zero broken Markdown file references across `docs/q03-harness-r6/*.md`.
  - `frozen.sha256` seal (22 entries + `frozen.sha256` = 23 files) and immediate re-verification.
- **Manual source cross-reference** (does NOT substitute for compilation or runtime execution):
  - All Go/Python and Python/Python JSON boundaries audited below.
  - All 13 failure/edge-case decision paths traced statically below.
- **Unverified / deferred to separately authorized later gates:**
  - Go type-checking, compilation, and linkage across all 4 target/mode combinations (see `compile-only-checkpoint.md`).
  - Runtime behavior on macOS APFS and Linux ext4, actual `statvfs` block-alignment under 3 capped filesystems, actual `io.Copy` partial-write counts, and actual `drydock-schema-*` cleanup under `ENOSPC`/`EDQUOT`.

---

## 2. Producer-Consumer Compatibility Matrix (R5-04)

Classification legend:
- **Mandatory**: Must be present with exact runtime type on every emitted record; missing, `null`, or wrong type triggers immediate controlled rejection (`INCONCLUSIVE`).
- **Conditional**: Required when a documented condition holds (e.g., `exists == true`, `type == "regular"`, `stage == "stage1_scratch_mkdir"`, `isolated_tmpdir_child == true`); rejected if absent/malformed when condition holds.
- **Optional**: Non-authoritative or diagnostic; may be omitted or empty without invalidating PASS.

| Boundary / Record | Field | Class | Producer (`file:line`) | Consumer (`file:line`) | Null / Type Guard |
|---|---|---|---|---|---|
| `trace-*.jsonl` envelope | `utc`, `elapsed_ns`, `pid`, `cmd_id`, `kind`, `data` | **Mandatory** | `overlay.go.txt:28-35, 111-126` | `reconcile.py:432-468` | `cmd_id` non-empty `str` bound to `per_cell_cmd_id`; `elapsed_ns` non-bool `int >= 0`; `kind in ALLOWED_KINDS`; `data` is `dict` |
| `cell-result` | `case`, `outcome` | **Mandatory** | `overlay.go.txt:1079, 1108, 1181, 1471, 1508, 1586, 1608, 1648, 1691, 1736, 1776, 1831, 1922, 1949, 1966` | `reconcile.py:470-478, 554-560` | `str`; exact set (173) + multiplicity `== 1` |
| `denial` (Row B) | `case`, `err`, `expected_substr` | **Mandatory** | `overlay.go.txt:1175` | `reconcile.py:479-483, 562-573` | Both `str`; exact set (102), `cmd_id == "ROW_B"`, multiplicity `== 1`, `expected_substr in err` |
| `snapshot` | `case`, `tables`, `integrity`, `foreign_keys` | **Mandatory** | `overlay.go.txt:50-53, 536-594` | `reconcile.py:484-498, 575-593` | `tables` has exact 11 keys; `columns`/`rows` are `list` (`make(..., 0)`); `integrity == [["ok"]]`; `foreign_keys == []` |
| `barrier` | `case`, `hook` | **Mandatory** | `overlay.go.txt:1400, 1533, 1670, 1704, 1750, 1798` | `reconcile.py:499-505, 595-602` | `str`; exact set (30), causal order `barrier_ts <= cell_result_ts` |
| `barrier` | `path` | **Optional** | `overlay.go.txt:1400` | Diagnostic only | Emitted for `q03HookAfterMainCopy`; not required on other hooks |
| `helper-wait` | `case`, `role`, `pid`, `exit`, `gone`, `err` | **Mandatory** | `overlay.go.txt:764-771` | `reconcile.py:506-518, 604-631` | `exit == 0`, `gone is True`, `err == ""`; exact role + multiplicity `== 1` for all **44** helpers (`24 + 18 + 2`) |
| `checkpoint` | `case`, `mode`, `busy`, `log`, `checkpointed` | **Mandatory** | `overlay.go.txt:1429, 1444` | `reconcile.py:519-523, 637-639` | `busy == 0`, non-bool `int` `log`/`checkpointed`; exact 6 cells |
| `generation` | `case`, `observed` | **Mandatory** | `overlay.go.txt:1091, 1492, 1598, 1640, 1728, 1823, 1933` | `reconcile.py:524-530, 633-636` | `str` in `per_cell_permitted_generations[cid]` |
| `wal-residency` | `case`, `main_schema_ver`, `wal_schema_ver`, `main_only_gen`, `wal_gen`, `wal_bytes` | **Mandatory** | `overlay.go.txt:1040, 1896` | `reconcile.py:531-533, 640-649` | `wal_bytes > 0`; schema versions match; distinct gen when `require_distinct_gen` |
| `shm-attribution` | `case`, `exam_before`, `exam_after`, `ctrl_before`, `ctrl_after` | **Mandatory** | `overlay.go.txt:370-376` | `reconcile.py:220-254, 534-539, 650-654` | All 4 substantive file maps; control zero-drift; observer SHM `size >= 32768`, `mode == "0600"`, 64-hex SHA-256 |
| `files` | `case`, `label`, `phase`, `files` (5 canonical keys + `exists`, `type`) | **Mandatory** | `overlay.go.txt:37-48, 128-230` | `reconcile.py:193-213, 544-552, 756-766` | `phase in ("live","quiescent")`; `before` precedes `after`/`after-live`/`after-rejection` |
| `files` entry metadata | `dev`, `ino`, `links`, `mode`, `size`, `mtime_ns` | **Conditional** (`exists == true`) | `overlay.go.txt:140-148` | `reconcile.py:203-208` | Non-bool `int` + 4-char octal `mode` when `exists is True` |
| `files` entry digest/target | `sha256` (`type == "regular"`), `target` (`type == "symlink"`) | **Conditional** | `overlay.go.txt:46-47, 150-175` | `reconcile.py:209-212` | 64-hex `sha256` for regular files; `str` `target` for symlinks |
| `exhaustion` (`ROW_E`) | `case`, `stage`, `api`, `source_path`, `errno`, `fail_op`, `fail_path`, `device_isolated`, `scratch_clean`, `main_size`, `wal_size`, `avail_before_open`, `avail_after_open`, `err` | **Mandatory** | `overlay.go.txt:936-951` | `reconcile.py:540-541, 661-679` | Exact stage/api/fail_op/suffix; `errno in ("ENOSPC","EDQUOT")`; non-empty `err`; sizes within `tolerance_bytes` |
| `copy-obs` (`ROW_E_COPY_OBS`) | `case`, `stage`, `api`, `source_path`, `errno`, `fail_op`, `fail_path`, `err`, `device_isolated`, `scratch_clean`, `main_size`, `wal_size`, `copy_events` | **Mandatory** | `overlay.go.txt:920-934` | `reconcile.py:542-543, 681-754` | `copy_events` is `list` (never `null`, initialized `make([]q03CopyEvent, 0)`); stage-specific lengths 0/1/2 + paired cross-check vs `ROW_E` |
| `RESULT_JSON` helper stdout | `stage`, `api`, `errno`, `fail_op`, `fail_path`, `err`, `device_isolated`, `scratch_clean`, `main_size`, `wal_size`, `copy_events` | **Mandatory** (`copy_events` **Conditional** on `requireCopyObs`) | `overlay.go.txt:63-75, 898-953` | `overlay.go.txt:77-145, 1959-1962, 2007-2010` | Strict `strings.CutPrefix("RESULT_JSON ")` + `json.Unmarshal` + `q03ValidateStageResult`; zero `strings.Index` or `fmt.Sscanf` |
| `fixture-sizes.json` | `measured_main_size`, `measured_wal_size`, `block_size`, `tolerance_bytes`, `fixture_recipe`, `measured_utc`, `source_sha256` | **Mandatory** | Operator measurement step (`operations.md`) | `checks.py:127-165`, `runner.py:129`, `reconcile.py:88-120` | `>= 262144`; `block_size <= tolerance_bytes <= 65536`; 64-hex `source_sha256` |
| `calibration.json` | `host_reserve`, `stage_isolation`, `stages` (3), `owned_resources` | **Mandatory** | `checks.py:58-293`, `runner.py:135-172` | `reconcile.py:122-190` | 3 distinct non-host `st_dev`; host `>= 2 GiB`; per-stage `avail_after` bounds; `stage1_mkdir_errno` **Conditional** on Stage 1 |
| `cleanup.json` | `completed`, `errors`, `fixtures_absent`, `owned_resources`, `removed_scratch`, `scratch_absent`, `scratch_remaining`, `unresolved_ownership`, `groups`, `surviving_groups` | **Mandatory** | `checks.py:296-328`, `runner.py:315-343` | `reconcile.py:318-328` | `unresolved_ownership == []`, `scratch_absent is True`, `scratch_remaining == []`, `errors == []` |
| `executions.jsonl` / `processes.jsonl` | `id`, `binary`, `instrumented`, `hooks_nil`, `argv`, `env`, `expected_binary`, `before`, `after`, `exit`, `interrupted`, `gone`, `cleanup_errors`, `verdict`, `pid`, `pgid`, `start`, `end`, `elapsed_ns`, `sha256` | **Mandatory** (`DD_Q03_CAP_TMPDIR` in `env` **Conditional** on `isolated_tmpdir_child`) | `runner.py:217-255` | `reconcile.py:331-385` | Exact 10-command order, exact `argv`, exact `env`, exact SHA-256 before/after |

---

## 3. Static Decision Table (13 Required Conditions — R5-04)

| # | Trigger Condition | Exact Verdict | Immediate Stop Location | Preserved Evidence | Permitted Cleanup Action |
|---|---|---|---|---|---|
| 1 | `approval.json` has `execution_authorized == false` or `serial_recalibration == true` | Refusal (exit `2`) | `runner.py:71-75` (before creating evidence or launching commands) | Existing repository & mounts untouched; no evidence dir created | None (no resources created) |
| 2 | Pre-launch or pre-command binary SHA-256 mismatch (or identical uninstrumented/instrumented hashes) | `INCONCLUSIVE` | `runner.py:106-123` (before subprocess spawn) | `approval.json`, `STOP.json`, `before-removal.json`, `cleanup.json`, `manifest.sha256` | Remove current-run `fixtures_dir` only; zero scratch resources owned |
| 3 | Host reserve `< 2 GiB` on `fixtures_dir` or `evidence_dir` | `INCONCLUSIVE` | `checks.py:67-70` -> `runner.py:135, 269-272` (before Row E) | Prior command logs/traces, `fixture-sizes.json`, `STOP.json`, `cleanup.json`, `manifest.sha256` | Remove current-run `fixtures_dir` only; zero scratch mounts touched |
| 4 | Fewer than 3 distinct non-host `st_dev` mounts, symlink mount, or mount `> 16 MiB` | `INCONCLUSIVE` | `checks.py:83-124` -> `runner.py:141, 269-272` (before calibration) | Prior command logs/traces, `fixture-sizes.json`, `STOP.json`, `cleanup.json`, `manifest.sha256` | Remove current-run `fixtures_dir` only; refused mounts preserved untouched |
| 5 | `fixture-sizes.json` missing, malformed, out of bounds (`< 256 KiB` or `tol > 65536`), or invalid `source_sha256` | `INCONCLUSIVE` | `checks.py:127-165` -> `runner.py:129, 269-272` (before Row E) | Prior command logs/traces, `STOP.json`, `cleanup.json`, `manifest.sha256` | Remove current-run `fixtures_dir` only; zero scratch mounts touched |
| 6 | Any Row E stage mount is non-empty before calibration (including pre-existing marker or files) | `INCONCLUSIVE` | `checks.py:204-206` -> `runner.py:148, 269-272` (before writing to refused mount) | Refused mount untouched; `STOP.json`, `cleanup.json` (`unresolved_ownership` populated), `manifest.sha256` | Delete ONLY `owned_resources` from earlier successfully calibrated mounts; NEVER delete from refused mount |
| 7 | Post-calibration `avail_after` violates stage bounds or Stage 1 control `mkdir` succeeds | `INCONCLUSIVE` | `checks.py:252-275` -> `runner.py:148, 269-272` (before Row E) | `STOP.json`, `cleanup.json`, `manifest.sha256` | `calibrate_stage_dir` unlinks its own `created_paths` before raising; `finally` removes `owned_resources` + `fixtures_dir` |
| 8 | Helper stdout missing `RESULT_JSON ` prefix, malformed JSON, `null` `copy_events`, or wrong stage/op/path/errno/byte count | `INCONCLUSIVE` | `overlay.go.txt:77-145` (`q03Inconclusive`) -> `-test.failfast` stops cell & command immediately -> `runner.py:257-268` | Cell log, partial traces, `STOP.json`, `calibration.json`, `cleanup.json`, `manifest.sha256` | Remove `fixtures_dir` + in-memory `owned_resources` only; verify `groups` gone |
| 9 | Substantive production defect (e.g., rejected open mutates source/sidecars, unsupported schema accepted, observer write succeeds) | `FAIL` | `overlay.go.txt` (`q03Fail` -> `Q03_VERDICT=FAIL`) -> `-test.failfast` -> `runner.py:257-268` | Full cell log, traces, `STOP.json` (`verdict: "FAIL"`), `cleanup.json`, `manifest.sha256` | Remove `fixtures_dir` + `owned_resources` only; cleanup errors CANNOT overwrite `STOP.json`'s `FAIL` (`runner.py:340`) |
| 10 | Command exceeds `outer_command` deadline (`195s`) | `INCONCLUSIVE` | `runner.py:194-206` (`SIGTERM`, `1s`, `SIGKILL` to `-pgid`) -> `runner.py:257-268` | Partial `<CMD>.log`, `executions.jsonl` (`interrupted: true`), `processes.jsonl`, `STOP.json`, `manifest.sha256` | Kill `-pgid`, verify `group_absent`, remove `fixtures_dir` + `owned_resources` only |
| 11 | Production-created `drydock-schema-*` directory survives on a stage mount after Row E | `INCONCLUSIVE` (or preserves earlier `FAIL`) | `checks.py:313-321` -> `runner.py:315-343` (and `overlay.go.txt:909-915` during cell) | Surviving `drydock-schema-*` preserved untouched; recorded in `cleanup.json["unresolved_ownership"]` & `STOP.json` | NEVER auto-deleted by runner; owner/operator disposes separately |
| 12 | Cleanup raises an unexpected exception (e.g., `PermissionError` removing `fixtures_dir`) | `INCONCLUSIVE` (or preserves earlier `FAIL`) | `runner.py:293-343` (bounded per-step `try/except`) | `cleanup.json` records `errors`; separate `try/except` at `runner.py:346-350` STILL seals `manifest.sha256` | Best-effort bounded cleanup of remaining `owned_resources`; sealing never bypassed |
| 13 | Post-run reconciliation detects missing/duplicate denial (102), helper (44), `cmd_id` mismatch, tolerance drift, or paired `ROW_E`/`ROW_E_COPY_OBS` mismatch | `FAIL` (reconciler exit `1`) | `reconcile.py:272-780` (read-only post-run verification) | Sealed evidence packet remains immutable; reconciler JSON output lists every discrepancy | None (strictly read-only) |

---

## 4. Remaining Uncertainties & Non-Authorizations

- **Not verified in Gate B:** Go compilation/type-checking (`go test -c`), runtime execution on macOS APFS or Linux ext4, actual `statvfs` behavior on 3 capped mounts, actual `io.Copy` partial-copy byte counts, and Stage 4 (`Q04B` deferred).
- **Recommended next gate:** Separately authorized **compile-only readiness checkpoint** (`compile-only-checkpoint.md`, 4 build combinations in a disposable clone) after Codex's independent R6 delta review.
