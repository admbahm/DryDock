# Q03 Gate B Harness Revision 007 — Phase A Development History & Phase B Declaration

## 1. Phase A — Draft Development History

1. **Baseline & R6-01 Git reconciliation:** Verified `HEAD = 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`, clean tracked tree, R1–R6 `frozen.sha256` byte-for-byte intact, `source.sha256` 23/23 against `ecfc0e5`, `candidate.sha256` 36/36 against `37ccbc10`, and the exact 9-file administrative diff (`7` changed docs + `2` added Linux Q02 index files).
2. **Draft authoring of R7 harness sources:** Authored `overlay.go.txt` (with `q03RegisterHelperGroup` and `q03CheckFixtureTolerance`, `/opt/homebrew/bin/gofmt -e` clean, SHA-256 `424463049d298f1ad22fd62d5b4f399c8130c43863e695e9dddc398ae0cbb017`), `cases.json`, `matrix.json`, `checks.py`, `launch.py`, `runner.py`, and `reconcile.py`.
3. **Phase A Unit Test Run 1 (97 tests):** Executed `python3 -m unittest discover -s docs/q03-harness-r7/tests -p 'test_*.py' -v` -> `97/97 PASS` in `0.767s` (0 failures, 0 errors, 0 skips).
   - **Development observation discovered:** Running without `-B` created `__pycache__` directories inside `docs/q03-harness-r7/` and `docs/q03-harness-r7/tests/`. **Correction:** Standardized Phase B execution on `python3 -B` (`PYTHONDONTWRITEBYTECODE=1`) and removed `__pycache__` before Phase B sealing so zero `.pyc` artifacts pollute the frozen tree.
   - **Coverage completeness review:** Added 5 additional dedicated unit tests (`UT-E09`, `UT-E10`, `UT-F23`, `UT-H07`, `UT-H08`) so every bullet of Section 10 A–H has a dedicated named test.
4. **Phase A Unit Test Run 2 (102 tests):** Executed `python3 -B -m unittest discover -s docs/q03-harness-r7/tests -p 'test_*.py'` -> `102/102 PASS` (108 parameterized behavioral cases) in `0.844s`, zero `__pycache__` created.
5. **Defects outside assignment:** None observed; no production defect, architectural conflict, or authorization conflict arose.

---

## 2. Phase B — Pre-Formal Verification Declaration

- **Draft development status:** COMPLETE. No further edits to R7 source, test, or specification files will be made during Phase B.
- **Initial R7 source inventory (27 files before Phase B outputs `formal-verification.log`, `unit-test.log`, `frozen.sha256`):**
  - Preserved pins & patch (5): `source.sha256`, `candidate.sha256`, `open.go.patch`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`
  - JSON specs (2): `cases.json`, `matrix.json`
  - Harness & reconciler sources (5): `checks.py`, `launch.py`, `runner.py`, `reconcile.py`, `overlay.go.txt`
  - Unit-test sources (5): `tests/synthetic_builder.py`, `tests/test_a_b_provenance_calibration.py`, `tests/test_c_cleanup_ownership.py`, `tests/test_d_e_h_runner_preservation_processes.py`, `tests/test_f_g_attribution_reconciliation.py`
  - Documentation (10): `README.md`, `revision.md`, `dev-history.md`, `unit-test-matrix.md`, `plan-addendum.md`, `instrumentation.md`, `acceptance.md`, `operations.md`, `compile-only-checkpoint.md`, `static.md`, `review.md` *(11 docs -> 28 files before Phase B outputs; 30 frozen entries + `frozen.sha256` = 31 files after Phase B)*.
- **Exact Phase B formal verification commands (fail-fast, single attempt):**
  1. `python3 -B` formal static & baseline verifier checking: Git `HEAD = 37ccbc10`, clean tracked/staged tree, R1–R6 `frozen.sha256` byte-for-byte, 4 Issue #1 untracked files, `source.sha256` (23/23 vs `ecfc0e5`), `candidate.sha256` (36/36 vs `37ccbc10`), Python AST parse (9/9 `.py` files), `/opt/homebrew/bin/gofmt -e` (3/3 `.go.txt`), `open.go.patch` (`ce2e5503...`) `--dry-run`, `cases.json == matrix.json`, Markdown link check (0 broken links).
  2. `python3 -B -m unittest discover -s docs/q03-harness-r7/tests -p 'test_*.py' -v --failfast` (expected: `102` test methods / `108` parameterized behavioral cases, `102` passed, `0` failed, `0` errors, `0` skipped, exit `0`).
  3. Seal `docs/q03-harness-r7/frozen.sha256` (30 entries + `frozen.sha256` = 31 files) and immediately re-verify every entry and absence of `__pycache__`.
- **Separation from qualification evidence:** All Phase B outputs (`formal-verification.log`, `unit-test.log`) and all synthetic unit-test fixtures are explicitly labelled synthetic / Gate B harness-component verification only and remain completely separate from historical and formal qualification evidence.
