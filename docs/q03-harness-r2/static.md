# Q03 Gate B Static Verification Report — Revision 002 (`r2`)

**Strictly read-only static verification.** No harness code was executed or imported; no Go compilation, tests, patch application, scratch provisioning, capability probes, or Linux guest contact occurred.

## 1. Historical R1 Static Verification Note (HB-08)

During R1 Gate B preparation, the initial static verification script invoked bare `gofmt` without an absolute path and exited with code `1` (`FileNotFoundError: [Errno 2] No such file or directory: 'gofmt'`) because `/opt/homebrew/bin` was not in the default sandbox `PATH`. A subsequent read-only static inspection resolved `/opt/homebrew/bin/gofmt` and parsed all three inert Go overlay files cleanly. Original R1 (`docs/q03-harness-r1/static.md` and `frozen.sha256` = `6c194d1621f7af3938e6ce78418e502807e42bc03e2aaf5d708801be92c0baaf`) is preserved byte-for-byte without retroactive alteration.

## 2. Observed R2 Static Checks

| Check | Scope | Result |
|---|---|---|
| R1 preservation | `docs/q03-harness-r1/frozen.sha256` (`6c194d16...`) & all 19 entries | **PASS** (byte-for-byte unchanged) |
| Repository baseline | `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (candidate `ecfc0e50...`), clean tracked tree & empty index | **PASS** |
| Unrelated files | Four Issue #1 untracked files matching `q02-final/excluded.json` | **PASS** (4/4 unchanged) |
| Python AST parse (`ast.parse`, zero import/exec) | `launch.py`, `checks.py`, `runner.py`, `reconcile.py` | **PASS** (4/4) |
| Go syntax parse (`/opt/homebrew/bin/gofmt -e` on stdin) | `overlay.go.txt`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt` | **PASS** (3/3) |
| Unified diff dry-run (`patch -s --dry-run -p1`) | `open.go.patch` (`d6ad354a...`) vs unmodified `internal/storage/open.go` (`b05e4f12...`) | **PASS** (0 fuzz, 0 repo writes) |
| JSON & obligations cross-check | `cases.json`, `matrix.json` (`execution_authorized: false`, 173 cells, 15 parity, 46 snapshots, 24 helpers, 30 barriers, 6 checkpoints, 18 exhaustion, 9 commands, Stage 4 deferred) | **PASS** |
| Pins & Markdown links | `source.sha256` (23/23), `candidate.sha256` (36/36), relative links (0 broken) | **PASS** |

## 3. Static Adversarial Evaluation of `reconcile.py` (HB-03)

Static code inspection of `docs/q03-harness-r2/reconcile.py` confirms that it **cannot** accept any of the nine invalid scenarios below:

1. **Empty traces:** Rejects immediately if `trace-*.jsonl` list is empty (`no trace-*.jsonl files found`), if any `trace-*.jsonl` has zero non-blank lines (`empty trace file`), or if total parsed events == 0 (`zero trace events recorded`).
2. **Missing required subtests / cells:** Enforces exact set equality `set(seen_cells.keys()) == set(ob["required_cell_ids"])` (all 173 cells), rejects duplicates (`v != 1`), enforces exact `required_command_ids` order (9 commands), and enforces exact `required_regression_tests` (6 Go `--- PASS:` selections across `REG1`/`REG2`).
3. **Missing parity evidence:** Requires `ROW_A_PARITY` to execute on `binary == "instrumented"` with `instrumented == True` and `hooks_nil == True`, enforces exact 15-cell `seen_parity_cells` membership, compares every parity outcome against `ROW_A`, and requires all 12 parity snapshots (`seen_parity_snaps`).
4. **Missing or ineffective generation transitions:** Requires `wal-residency` records on all 3 `v2_wal_uncheckpointed_marker` cells asserting `main_only_gen != wal_gen` and `wal_bytes > 0`, requires `checkpoint` records with `busy == 0` on all 6 Row C checkpoint cells, and requires 11-table snapshots (`total_snaps == 46`, rejecting `total_snaps == 0`).
5. **Unreached exhaustion stages:** Requires exact 18-cell membership in `seen_exhaustion`, rejects non-`ENOSPC`/`EDQUOT` errnos, rejects `device_isolated == False` or `scratch_clean == False`, requires `avail_after_open >= avail_before_open`, and enforces stage-specific `avail_before_open` windows (`stage1 <= 4096`; `stage2` in `(0, main_size)`; `stage3` in `(main_size, main_size + wal_size)`).
6. **Wrong executable identities:** Requires distinct non-empty `approved_binary_sha256` for `uninstrumented` and `instrumented` in `approval.json`, verifies `before-removal.json` against both, and checks `before == after == expected_binary == approved_bins[binary]` on every `executions.jsonl` record.
7. **Unverified helper exits:** Enforces exact per-role `helper-wait` counts (`row_d_owner_hold: 3`, `row_d_contender: 3`, `row_e_opener: 18`) and rejects any record where `exit != 0`, `gone != True`, or `err` is non-empty.
8. **Failed cleanup / missing launch records:** Requires `cleanup.json` (`completed == True`, `errors == []`, `fixtures_absent == True`, `scratch_absent == True`, `surviving_groups == []`) and outer `q03-launch.json`, `q03-exit.json` (`exit == 0`, `interrupted == False`, `group_absent == True`, `cleanup_errors == []`), `q03.out`, and empty `q03.err` with verified digests.
9. **Missing required file observations:** Requires `files` events with `phase in {"live", "quiescent"}` and both `before` and an after-label (`after`, `after-live`, or `after-rejection`) for every one of the 173 required cells.

## 4. Remaining Runtime Uncertainties (Not Verifiable Statically)

- Go type-checking and compilation of `overlay.go.txt` + `hooks_*.go.txt` against `internal/storage` (including exact `AdmitContract` / `ContractRecord` signature and `syscall.Statfs_t` field types across darwin/arm64 and linux/amd64; requires Gate C/D disposable build authorization).
- Runtime nil-hook equivalence of `storage.instrumented.test` vs `storage.uninstrumented.test`.
- Actual APFS/ext4 capped-volume creation, filler block granularity, and `ENOSPC`/`EDQUOT` reachability across Row E Stages 1–3.
- Runtime outcome of Row D `post_preflight_unsupported_release/OpenOwned` (preserved architectural watch item in `open.go:59-76, 110-155`).
