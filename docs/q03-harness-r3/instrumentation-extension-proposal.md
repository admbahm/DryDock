# Bounded Instrumentation-Extension Proposal — Row E Partial-Copy Byte Evidence (R2-02)

**PROPOSAL ONLY — NOT IMPLEMENTED IN `open.go.patch`.** Per owner instructions, `docs/q03-harness-r3/open.go.patch` retains ONLY the three previously approved Option 2 hooks (`q03HookAfterMainCopy`, `q03HookAfterOwnerPreflight`, `q03HookAfterOwnerAcquire`).

## 1. The Architectural Constraint in Unmodified `internal/storage/open.go`

In `internal/storage/open.go:542-569` (`preflightSchema`):
1. `dir, err := os.MkdirTemp("", "drydock-schema-")` creates the temporary scratch directory and immediately registers `defer os.RemoveAll(dir)` (line 546).
2. Inside the `for _, suffix := range []string{"", "-wal"}` loop, `io.Copy(dst, src)` copies `main` then `-wal` into `dir/check.db` and `dir/check.db-wal`.
3. On exhaustion (`ENOSPC`/`EDQUOT`), `preflightSchema` returns `*os.PathError` (`Op: "mkdir"` for Stage 1; `Op: "write", Path: ".../check.db"` for Stage 2; `Op: "write", Path: ".../check.db-wal"` for Stage 3).
4. **Limitation:** Because `defer os.RemoveAll(dir)` deletes `check.db` and `check.db-wal` *before* `preflightSchema` returns to the caller, an uninstrumented binary (`storage.uninstrumented.test`) **can** directly prove:
   - Exact failing OS operation (`*os.PathError.Op` = `"mkdir"` vs `"write"`);
   - Exact failing target file (`*os.PathError.Path` ending in `/check.db` vs `/check.db-wal`);
   - Exact OS error (`ENOSPC` or `EDQUOT`);
   - Pre-open calibrated space window (`avail_before_open` via `syscall.Statfs`) and post-open space reclamation (`avail_after_open >= avail_before_open`, `scratch_clean == true`);
   - **Cannot** directly `stat` the exact byte count written to `check.db` / `check.db-wal` immediately prior to `os.RemoveAll(dir)`.

## 2. Two Options for Owner Disposition Before Gate C

### Option A — Retain Unmodified 3-Hook `open.go.patch` (Keep Row E Fully Uninstrumented)
- Accept direct `*os.PathError` (`Op` + `Path` suffix `/check.db` vs `/check.db-wal` + `ENOSPC`/`EDQUOT`) combined with calibrated `avail_before_open` (`0 < avail < main_size` for Stage 2; `main_size < avail < main_size + wal_size` for Stage 3) and post-return reclamation as sufficient Row E stage proof on `storage.uninstrumented.test`.
- **Pro:** Row E runs 100% on the exact unmodified `ecfc0e50` production source (`storage.uninstrumented.test`).
- **Con:** Exact pre-deletion partial byte count (`n` returned by `io.Copy`) is inferred from `Path` + `avail_before_open`, not directly read before `os.RemoveAll(dir)`.

### Option B — Authorize Bounded 4th Read-Only Observation Hook (`q03HookPreflightCopyResult`)
- Extend `open.go.patch` in a future Revision 004 (or Gate C pre-build addendum) with one read-only, void, nil-default callback invoked inside `preflightSchema` immediately after `io.Copy(dst, src)` returns (`n, err := io.Copy(dst, src)`) and *before* `defer os.RemoveAll(dir)`:
  ```go
  // Proposed only — NOT applied:
  // invokeQ03CopyObserver(path, suffix, n, err)
  ```
- **Pro:** Directly observes exact `n` (`0 < n < main_size` for Stage 2; `n_main == main_size` and `0 < n_wal < wal_size` for Stage 3) before `os.RemoveAll(dir)` deletes the scratch files.
- **Con:** Moves Row E (or a companion Row E observation run) onto `storage.instrumented.test` rather than purely `storage.uninstrumented.test` (uninstrumented Row E could still run as a control).

No extension has been applied. Awaiting owner disposition.
