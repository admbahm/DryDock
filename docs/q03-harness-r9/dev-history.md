# Q03 Gate B Harness Revision 009 — Phase A Development History & Phase B Declaration

## 1. Phase A — Draft Development History

1. **Historical manifest verification check:** Confirmed `37ccbc10:docs/q02-macos-harness-r2/preserve.sha256` (`d4e8791b...`) contains 38 entries, including the 28 historical manifests (`26` in `docs/evidence/` = `590` entries + `2` in `docs/investigations/issue-2/` = `24` entries -> `614` individual entries, with the 1 documented filename mapping `focused_review_test.go` -> `focused_review_test.go.txt` in `docs/evidence/i2-remediation-001/original-focused/manifest.sha256`) plus the 4 unrelated Issue #1 files.
2. **Copied byte-identical R8 files into `docs/q03-harness-r9/`:** Preserved all 4 compiled Go materials (`overlay.go.txt`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`, `open.go.patch`) and all 7 unchanged specs/pins/modules (`cases.json`, `matrix.json`, `source.sha256`, `candidate.sha256`, `checks.py`, `launch.py`, `reconcile.py`).
3. **Implemented `R8-01` & `R8-02` in `docs/q03-harness-r9/runner.py`:** Added `expected_top_level_test`, `derive_command_obligations`, and upgraded `evaluate_command_evidence` + `run_matrix`.
4. **Phase A Unit Test Run 1 (pre-fixture-alignment observation):** Ran the unmodified R8 131-test suite against the new R9 `runner.py` -> **exited `1` as expected**, proving `R8-01` immediately rejects the legacy generic `--- PASS: TestSynthetic` fixture when `^TestOne$` / `^TestTwo$` is expected!
5. **Documented fixture update (zero assertion weakening):** Replaced generic `TestSynthetic` in `tests/test_d_e_h_runner_preservation_processes.py` (and `tests/test_r8_targeted_regressions.py` import) with `pass_log_for_cmd(cmd_id)` returning `--- PASS: TestOne (0.00s)` for `CMD1` and `--- PASS: TestTwo (0.00s)` for `CMD2`. All 131 original test methods and assertions remain intact.
6. **Added 35 targeted R9 regression test methods (44 behavioral cases)** in `tests/test_r9_runner_identity_regressions.py` (`UT-R9-A01..A13`, `UT-R9-B01..B16`, `UT-R9-C01..C06`).
7. **Phase A Unit Test Run 2:** `python3 -B -m unittest discover -s docs/q03-harness-r9/tests -p 'test_*.py'` -> **`166/166` PASS (`181` parameterized behavioral cases)** in `1.261s`, `0` failures, `0` errors, `0` skips, `0` `__pycache__`.

---

## 2. Phase B — Pre-Formal Verification Declaration

- **Draft development status:** COMPLETE.
- **Exact Formal Verification Step Inventory (`FV-01`–`FV-14`):**
  - `FV-01` (pre-seal): Repository baseline (`HEAD = 37ccbc10`, clean tracked & staged tree, `ecfc0e5` ancestry).
  - `FV-02` (pre-seal): R1–R8 frozen manifests, exact memberships, all entries, and R8 external post-seal (`d4a463b4...`).
  - `FV-03` (pre-seal): Both compile-only attempts (`Attempt 001`: `1cd9f14f...` / `a3e25df0...`; `Attempt 002`: `3b8d1019...` / `5eeb7ab5...`, procedure `055a8379...`).
  - `FV-04` (pre-seal): Authoritative Issue #1 preservation via machine-read `37ccbc10:docs/q02-macos-harness-r2/preserve.sha256` (`d4e8791b...`).
  - `FV-05` (pre-seal): All 28 historical manifests and all 614 individual entries (with documented `focused_review_test.go` -> `focused_review_test.go.txt` mapping), emitting machine-generated `comparison-records.json`.
  - `FV-06` (pre-seal): Implementation pins `source.sha256` (23/23 vs `ecfc0e5`) and administrative pins `candidate.sha256` (36/36 vs `37ccbc10`).
  - `FV-07` (pre-seal): Exact R8-to-R9 compiled-input equality (4 Go/patch files) + unchanged specs/modules equality (7 files) verified against R8 `frozen.sha256`.
  - `FV-08` (pre-seal): Exact qualification matrix & cases consistency (`173` cells, `102` denials, `44` helpers, `46` snapshots).
  - `FV-09` (pre-seal): Python AST syntax verification of all 11 `.py` files in `docs/q03-harness-r9/`.
  - `FV-10` (pre-seal): Original 131 R8 test method preservation check (confirm all 131 R8 test method names exist in R9 `tests/`).
  - `FV-11` (pre-seal): Complete isolated Python component suite (`python3 -B -m unittest discover -s docs/q03-harness-r9/tests -p 'test_*.py' -v --failfast`; expected: `166` methods / `181` behavioral cases, `166` passed, `0` failed, `0` errors, `0` skipped, exit `0`, `0` `__pycache__`).
  - `FV-12` (pre-seal): Documentation & relative Markdown link check (0 broken links).
  - `FV-13` (pre-seal): Final pre-seal record completion and `docs/q03-harness-r9/frozen.sha256` seal (33 entries).
  - `FV-14` (external post-seal, recorded outside frozen package at `docs/q03-harness-r9-post-seal.log`): Independent verification of `docs/q03-harness-r9/frozen.sha256`, exact 33-entry membership, all digests, `0` `__pycache__`, and R1–R8 untouched.
