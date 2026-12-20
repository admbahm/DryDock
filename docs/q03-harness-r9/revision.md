# Q03 Gate B Harness Revision 009 — Dispositions (`R8-01`, `R8-02`) & Compiled-Input Inheritance

## 1. `R8-01` and `R8-02` Disposition Table

| Finding | Severity (Operational) | Disposition | Exact R9 File & Line References |
|---|---|---|---|
| **R8-01** — Exact selected-test identity enforcement | MAJOR | **Resolved** | `runner.expected_top_level_test` (`runner.py:118-124`) extracts the exact anchored `^TestName$` top-level test from `cmd_spec["run"]`. `runner.evaluate_command_evidence` (`runner.py:165-189`) requires an exact unindented top-level `^--- PASS:\s+<want_top>\s+\(` line (rejecting unrelated tests like `TestSynthetic`, similarly-named tests like `TestOneExtra`, subtest-only passes without top-level completion, empty logs, `"testing: warning: no tests to run"`, and any skipped test or subtest `--- SKIP:` / `SKIP`), and checks every required regression selection for `REG1`/`REG2` from `cases.json`. Preserves earlier substantive `FAIL`. Verified by `UT-R9-A01..A13` and `UT-R9-C01..C06`. |
| **R8-02** — Immediate per-command helper identity agreement | MAJOR | **Resolved** | `runner.derive_command_obligations` (`runner.py:127-147`) derives the exact per-command `{(case, role)}` helper obligation sets directly from `cases.json` (`ROW_D_OBS`: 4, `ROW_D_OWN`: 4, `ROW_E`: 18, `ROW_E_COPY_OBS`: 18; sum = 44). `runner.evaluate_command_evidence` (`runner.py:194-268`, invoked at `runner.py:456-468`) enforces exact `(case, role)` registration & completion set equality, duplicate rejection, mandatory field & `exit==0`/`gone==True`/`err==""` validation, 1:1 registration↔completion PID equality, cross-command isolation, and zero-helper enforcement **before** dispatching the next command. Verified by `UT-R9-B01..B16` and `UT-R9-C03..C05`. |

---

## 2. Exact R8-to-R9 Compiled-Input & Specification Equality

All 11 files below are machine-verified byte-for-byte identical between `docs/q03-harness-r8/` and `docs/q03-harness-r9/` (recorded in `formal-verification.log` & `comparison-records.json`):
- **Compiled Go inputs (4, inheriting accepted Attempt 002 4/4 `PASS`):** `overlay.go.txt` (`9b1dd1b2...`), `hooks_uninstrumented.go.txt` (`b4ff2f56...`), `hooks_instrumented.go.txt` (`52ddffd1...`), `open.go.patch` (`ce2e5503...`).
- **Unchanged specs, pins & Python components (7):** `cases.json`, `matrix.json`, `source.sha256`, `candidate.sha256`, `checks.py`, `launch.py`, `reconcile.py`.
- **Unchanged qualification obligations:** `173` cells, `15` parity cells, `102` Row B denials, `37 + 9 = 46` snapshots, `30` barriers, `44` helpers (`24 + 18 + 2`), `6` checkpoints, `9` WAL-residency, `20` SHM attribution, `18` exhaustion + `18` copy-obs, `2` regression groups (`6` selections), unchanged 4-hook patch, and OpenOwned post-preflight unsupported-schema watch item.
