# Q03 Gate B Harness Revision 008 — Phase A Development History & Phase B Declaration

## 1. Phase A — Draft Development History

1. **Baseline verification:** Confirmed `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`, clean tracked/staged tree, R1–R7 frozen manifests byte-for-byte intact, and 4 unrelated Issue #1 files intact.
2. **Bounded R8 edits:**
   - `overlay.go.txt`: moved `t.Cleanup` immediately after `cmd.Start()` before `q03RegisterHelperGroup`; refactored `q03RegisterHelperGroup` to return `error` on missing config, marshal, open, short/interrupted write, sync, or close (`R7-02`). Verified clean with `/opt/homebrew/bin/gofmt -e`; SHA-256 `9b1dd1b2669f5b96f6661d1b2885860b768ffdbf35e8fe2315baa46bf5481c81`.
   - `cases.json` & `matrix.json`: updated `approved_measurement_source_sha256` to R8 `overlay.go.txt` and added exact `expected_helpers` per command (`0,0,0,0,0,0,4,4,18,18` = `44`).
   - `runner.py`: hardened `read_helper_groups` mandatory field checks (`cmd_id`, `case`, `role`, `pid > 0`, `pgid == pid`) and added `evaluate_command_evidence` for immediate first-stop enforcement before dispatching the next command (`R7-03`).
   - `reconcile.py`: made `helper-groups.jsonl` mandatory, enforced complete 44-helper registration reconciliation, independent PID derivation from `helper-groups.jsonl`, 1:1 registration↔completion PID check, and `cleanup.json["helper_groups"]` set equality (`R7-01`).
3. **Documented fixture updates (preserving all 102 existing R7 test methods & original assertions):**
   - `tests/synthetic_builder.py`: added complete 44-entry `helper-groups.jsonl` generation matching `helper-wait` completions and `cleanup.json["helper_groups"]` (`R7-01`).
   - `tests/test_d_e_h_runner_preservation_processes.py`: updated mock passing `FakeProc` stdout from `b"PASS\n"` to `b"--- PASS: TestSynthetic (0.00s)\nPASS\n"` to match real `go test -v` output required by `R7-03`, and added matching `expected_helpers: 1` + `helper-wait` trace line in `UT-H01`.
4. **Added 29 targeted R8 regression tests** in `tests/test_r8_targeted_regressions.py` (`UT-R8-A01..A17`, `UT-R8-B01..B09`, `UT-R8-C01..C03`).
5. **Phase A Unit Test Run 1:** `python3 -B -m unittest discover -s docs/q03-harness-r8/tests -p 'test_*.py'` -> `131/131 PASS` (`137` parameterized behavioral cases) in `1.313s`, 0 failures, 0 errors, 0 skips, 0 `__pycache__`.
   - **Cosmetic fix observed during Run 1:** updated a refusal stderr string in `runner.py` from `"Q03 R7"` to `"Q03 R8"`.
6. **Unrelated substantive defects discovered:** None.

---

## 2. Phase B — Pre-Formal Verification Declaration

- **Draft development status:** COMPLETE.
- **Initial R8 source inventory (29 files before Phase B outputs `formal-verification.log`, `unit-test.log`, `frozen.sha256` -> 31 frozen entries + `frozen.sha256` = 32 files inside `docs/q03-harness-r8/`, plus external `docs/q03-harness-r8-post-seal.log`).**
- **Exact Formal Verification Step Inventory (`FV-01`–`FV-13`):**
  - `FV-01` (pre-seal): Baseline Git branch, `HEAD = 37ccbc10`, clean tracked & staged tree.
  - `FV-02` (pre-seal): Byte-for-byte preservation of R1–R7 `frozen.sha256` manifests and all entries.
  - `FV-03` (pre-seal): Historical preservation of 4 unrelated Issue #1 untracked files.
  - `FV-04` (pre-seal): Implementation source pins `source.sha256` (23/23) against Git object `ecfc0e5004d780156f4c25be1798c59a1641cd08`.
  - `FV-05` (pre-seal): Administrative pins `candidate.sha256` (36/36) against Git object `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`.
  - `FV-06` (pre-seal): Python AST syntax verification (`ast.parse`) of all 10 `.py` files in `docs/q03-harness-r8/`.
  - `FV-07` (pre-seal): Go template syntax verification (`/opt/homebrew/bin/gofmt -e`) of all 3 `.go.txt` files.
  - `FV-08` (pre-seal): Unchanged 4-hook patch `open.go.patch` (`ce2e5503...`) `--dry-run` against `internal/storage/open.go` (`b05e4f12...`).
  - `FV-09` (pre-seal): JSON & obligation consistency (`cases.json == matrix.json`, `approved_measurement_source_sha256 == overlay.go.txt`, 173 cells, 102 denials, 44 helpers, 46 snapshots).
  - `FV-10` (pre-seal): Complete isolated Python unit-test suite (`python3 -B -m unittest discover -s docs/q03-harness-r8/tests -p 'test_*.py' -v --failfast`; expected: `131` test methods / `137` behavioral cases, `131` passed, `0` failed, `0` errors, `0` skipped, exit `0`, zero `__pycache__`).
  - `FV-11` (pre-seal): Documentation & relative Markdown link verification (0 broken links).
  - `FV-12` (pre-seal): Final pre-seal log completion and `docs/q03-harness-r8/frozen.sha256` seal (31 entries).
  - `FV-13` (external post-seal, recorded outside frozen package at `docs/q03-harness-r8-post-seal.log`): Independent post-seal verification of `docs/q03-harness-r8/frozen.sha256` digest, exact 31-file membership, every entry digest, zero `__pycache__`, and R1–R7 untouched.
