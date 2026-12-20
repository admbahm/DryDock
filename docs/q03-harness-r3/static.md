# Q03 Gate B Static Verification Report — Revision 003 (`r3`)

**Strictly read-only static verification.** No harness code was executed or imported; no Go compilation, tests, patch application, scratch provisioning, capability probes, or Linux guest contact occurred. R1 (`6c194d16...`) and R2 (`6c14b5c9...`) are preserved byte-for-byte.

## 1. Observed Static Checks

| Check | Scope | Result |
|---|---|---|
| R1 & R2 preservation | `docs/q03-harness-r1/frozen.sha256` (`6c194d16...`) & `docs/q03-harness-r2/frozen.sha256` (`6c14b5c9...`) | **PASS** (byte-for-byte unchanged) |
| Repository baseline | `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (candidate `ecfc0e50...`), clean tracked tree, empty index, 4 Issue #1 files unchanged | **PASS** |
| Python AST parse (`ast.parse`, zero import/exec) | `launch.py`, `checks.py`, `runner.py`, `reconcile.py` | **PASS** (4/4) |
| Go syntax parse (`/opt/homebrew/bin/gofmt -e` on stdin) | `overlay.go.txt`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt` | **PASS** (3/3) |
| Option 2 patch dry-run (`patch -s --dry-run -p1`) | `open.go.patch` (`d6ad354a...`, unchanged 3-hook diff) vs `internal/storage/open.go` (`b05e4f12...`) | **PASS** (0 fuzz, 0 repo writes) |
| Single-source JSON counts (`R2-07`) | `cases.json` & `matrix.json`: `173` cells, `15` parity, `37` ordinary + `9` parity = `46` snapshots, `30` barriers, `24` helpers, `6` checkpoints, `9` WAL-residency, `20` SHM attributions, `18` exhaustion, `9` commands, `execution_authorized: false`, Stage 4 deferred | **PASS** |
| Pins & Markdown links | `source.sha256` (23/23), `candidate.sha256` (36/36), relative links (0 broken) | **PASS** |

## 2. Complete Static Go API Compatibility Audit (R2-01)

Every package symbol, struct, field, and method called by `docs/q03-harness-r3/overlay.go.txt` was statically cross-referenced against `internal/storage/` at `ecfc0e5004d780156f4c25be1798c59a1641cd08`:

| Symbol / Call in `overlay.go.txt` | Exact Candidate Definition | Static Status |
|---|---|---|
| `Open(ctx, dbPath)` | `internal/storage/open.go:87` `func Open(ctx context.Context, dbPath string) (*Store, error)` | Verified |
| `OpenReadOnly(ctx, dbPath)` | `internal/storage/open.go:81` `func OpenReadOnly(ctx context.Context, dbPath string) (*Store, error)` | Verified |
| `OpenOwned(ctx, dbPath, ownerID)` | `internal/storage/open.go:59` `func OpenOwned(ctx context.Context, dbPath, ownerID string) (*Store, error)` | Verified |
| `openObserver(ctx, dbPath, beforeConnect)` | `internal/storage/open.go:97` `func openObserver(ctx context.Context, dbPath string, beforeConnect func()) (*Store, error)` | Verified |
| `(*Store).Close()` | `internal/storage/open.go:370` `func (s *Store) Close() error` | Verified |
| `(*Store).db` | `internal/storage/open.go:43` `db *sql.DB` (package-internal field) | Verified |
| `makeParsedContract(t, taskID, 1, nil)` | `internal/storage/store_test.go:25` `func makeParsedContract(t *testing.T, taskID string, rev int64, mutate func(*contract.Contract)) *contract.ParsedContract` | Verified |
| `(*Store).AdmitContract(ctx, parsed, eventID, now)` | `internal/storage/store.go:368` `func (s *Store) AdmitContract(ctx context.Context, parsed *contract.ParsedContract, eventID string, now time.Time) (AdmitResult, error)` | Verified |
| `ErrControllerOwned` / `ErrOwnershipRequired` | `internal/storage/ownership.go:18, 20` | Verified |
| `requiredTablesV2` / `requiredIndexesV2` / `requiredTriggersV2` | `internal/storage/schema.go:9, 23, 27` | Verified |
| `q03HooksAvailable()` / `q03SetHooks(...)` | `hooks_uninstrumented.go.txt` / `hooks_instrumented.go.txt` | Verified |
| `syscall.Stat_t` (`Dev`, `Ino`, `Nlink`), `syscall.Statfs_t` (`Bavail`, `Bsize`), `syscall.Mkfifo`, `syscall.Kill`, `syscall.SysProcAttr{Setpgid: true}`, `ENOSPC`, `EDQUOT`, `ESRCH`, `SIGKILL` | Go 1.24.5 stdlib `syscall` on `darwin/arm64` and `linux/amd64` | Verified (type-check deferred to compile-only checkpoint) |

Zero references to non-existent `ContractRecord` remain.

## 3. Static Adverse-Scenario Verification Matrix — 19 Scenarios (R2-08)

| # | Adverse Scenario | Enforcing Code (`reconcile.py` / `runner.py`) | Decision Rule |
|---|---|---|---|
| 1 | Empty traces / zero trace files | `reconcile.py`: `if not trace_files` / `if not lines` / `if not events` | Returns `ok=False` with explicit error |
| 2 | Missing required subtests / cells | `reconcile.py`: `set(cell_outcomes.keys()) != set(exp_outcomes.keys())` & `missing_regs` | Requires exact 173 cells + 6 regression selections |
| 3 | Missing parity evidence | `reconcile.py`: `set(parity_outcomes.keys()) != set(req_parity)` & `par_snaps` | Requires all 15 parity cells + 9 parity snapshots |
| 4 | Missing or ineffective generation transitions | `reconcile.py`: `cell_gens`, `wal-residency` (`main_only_gen != wal_gen`), `checkpoint` (`busy == 0`) | Rejects missing/equal WAL-only gen or `busy != 0` |
| 5 | Unreached exhaustion stages | `reconcile.py`: `per_cell_exhaustion` (`stage`, `errno`, `fail_op`, `fail_path`, `avail_before_open`) | Rejects missing stage, wrong `Op`/`Path`, non-`ENOSPC`/`EDQUOT`, or out-of-window capacity |
| 6 | Wrong executable identities | `reconcile.py`: `approved_bins` distinctness, `before-removal.json`, `e["before"] == e["after"] == exp_sha` | Rejects identical or drifted binary digests |
| 7 | Unverified helper exits | `reconcile.py`: `per_cell_helpers` (`role`, `len == 1`) & `exit == 0`, `gone == True`, `err == ""` | Rejects missing, failed, or surviving helpers |
| 8 | Failed cleanup / missing launch records | `reconcile.py`: `verify_outer_launch` & `cleanup.json` (`completed`, `errors`, `fixtures_absent`, `scratch_absent`, `surviving_groups`) | Rejects missing launch/exit or incomplete cleanup |
| 9 | Missing required file observations | `reconcile.py`: `files_by_case` (`before` + after-label for all 173 cells) | Rejects any cell missing before or after observation |
| 10 | Duplicate parity records | `reconcile.py`: `if len(got_p) != 1` | Rejects multiplicity `!= 1` per parity cell |
| 11 | Duplicate snapshots | `reconcile.py`: `any(v != 1 for v in ord_snaps.values())` / `par_snaps` & `total_snaps != 46` | Rejects any duplicate ordinary or parity snapshot |
| 12 | Wrong expected cell outcomes | `reconcile.py`: `if len(got_list) != 1 or got_list[0] != want_out` | Enforces exact per-cell expected outcome (`opened`/`rejected`/`exhausted`) |
| 13 | Correct aggregate barrier counts assigned to wrong cases | `reconcile.py`: `set(cell_barriers.keys()) != set(exp_barriers.keys())` & `cell_barriers.get(cid) != [want_hook]` | Enforces per-cell barrier identity, not aggregate count |
| 14 | Empty substantive file observations | `reconcile.py`: `is_substantive_files_map(d.get("files"))` | Requires non-empty dict containing all 5 canonical keys with `exists` and `type` |
| 15 | Wrong binary assigned to a valid command | `reconcile.py`: `e.get("binary") != spec["binary"]` / `instrumented` / `hooks_nil` / `-test.run=` | Enforces exact per-command binary, mode, and argv regex |
| 16 | Unsupported generation transitions | `reconcile.py`: `any(g not in allowed_gens for g in glist)` | Rejects any observed generation outside `per_cell_permitted_generations[cid]` |
| 17 | Incorrect exhaustion-stage attribution | `reconcile.py`: `d.get("fail_op") != spec["fail_op"]` or `not fail_path.endswith(spec["fail_path_suffix"])` | Rejects `mkdir` vs `write /check.db` vs `write /check.db-wal` mismatch |
| 18 | Unverified scratch absence | `runner.py`: `checks.cleanup_and_verify_scratch(stage_mounts)`; `reconcile.py`: `cleanup.get("scratch_absent") is not True or cleanup.get("scratch_remaining")` | Never hardcodes `scratch_absent`; fails if entries remain |
| 19 | Qualification `INCONCLUSIVE` misclassified as `FAIL` | `runner.py`: `classify_verdict` parses `Q03_VERDICT=(FAIL\|INCONCLUSIVE)` before framework markers | Go `--- FAIL:` alone never upgrades `Q03_VERDICT=INCONCLUSIVE` to `FAIL` |

## 4. Separation of Verified Static Properties, Inferences, and Runtime Uncertainties

- **Verified statically:** File hashes, manifest membership, R1/R2 immutability, Python AST validity, Go syntax validity, `open.go.patch` zero-fuzz dry-run applicability, single-source JSON count consistency, Go API signature correspondence, and static control-flow rejection rules in `reconcile.py` and `runner.py`.
- **Inferred (not yet executed):** That `overlay.go.txt` + `hooks_*.go.txt` will pass full Go type-checking and compilation on `darwin/arm64` and `linux/amd64` (covered by proposed [compile-only-checkpoint.md](compile-only-checkpoint.md)).
- **Remaining runtime uncertainties:** Runtime nil-hook equivalence, APFS/ext4 capped-volume filler block granularity for Stages 1–3, whether owner selects Option A or Option B in [instrumentation-extension-proposal.md](instrumentation-extension-proposal.md) for pre-`RemoveAll` partial byte counts, and runtime outcome of the preserved `OpenOwned` post-preflight unsupported architectural watch item (`open.go:59-76, 110-155`).
