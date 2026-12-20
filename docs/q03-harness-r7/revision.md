# Q03 Gate B Harness Revision 007 — Dispositions (`R6-01`–`R6-06`), Baseline Reconciliation & Procedural Record

## 1. Finding-by-Finding Disposition (`R6-01`–`R6-06`)

| Finding | Disposition | Exact R7 Implementation & Evidence References |
|---|---|---|
| **R6-01** — Verification baseline reporting | **Resolved** | `source.sha256` (23/23) verified directly against Git object `ecfc0e5004d780156f4c25be1798c59a1641cd08`; `candidate.sha256` (36/36) verified directly against Git object `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4`. Exact 9-file administrative diff reconciled in Section 2 below. Verified by `checks.verify_manifest_against_blob_reader` (`checks.py:100-118`) and `UT-A01..A03`. |
| **R6-02** — Fixture measurement provenance | **Resolved** | `cases.json` & `matrix.json` pin `approved_measurement_policy`, `approved_fixture_recipe`, and `approved_measurement_source_sha256` (`424463049d298f1ad22fd62d5b4f399c8130c43863e695e9dddc398ae0cbb017` = R7 `overlay.go.txt`). `checks.validate_fixture_sizes` (`checks.py:224-275`) validates recipe, strict ISO-8601 UTC timestamp, policy, source digest, block size & tolerance. `runner.py:226-231` propagates `DD_Q03_MEASURED_MAIN`, `DD_Q03_MEASURED_WAL`, `DD_Q03_SIZE_TOLERANCE` to Row E commands; `overlay.go.txt:2059-2099` checks actual generated main/WAL sizes against tolerances BEFORE invoking each opener and stops immediately with `INCONCLUSIVE` on mismatch. `reconcile.py:88-100, 381-385, 680-715` independently enforces provenance and env propagation. Verified by `UT-A04..A12`, `UT-B09..B18`, `UT-F18`. |
| **R6-03** — Evidence preservation | **Resolved** | `runner.py:157-166, 336-380` tracks `preservation_errors` for `STOP.json`, `cleanup.json`, and `manifest.sha256` creation + immediate readback verification (`runner.py:45-57`). Any mandatory preservation failure NEVER returns exit `0` (`runner.py:382`) and preserves any earlier substantive `FAIL`. `launch.py:32-70, 121-155` independently verifies manifest existence, membership, digest, stdout seal agreement, and runner exit status. `reconcile.py:55-85, 297-302, 326-340` rejects missing/empty files or external check failures. Verified by `UT-D10..D12`, `UT-E01..E10`, `UT-F19`, `UT-F21`, `UT-H08`. |
| **R6-04** — Trace command attribution | **Resolved** | `reconcile.py:424-565` enforces explicit bidirectional `kind` ↔ `cmd_id` ↔ `case` ↔ `helper-wait` role checks (`copy-obs` forbidden outside `ROW_E_COPY_OBS`, `exhaustion` forbidden outside `ROW_E`, `denial` forbidden outside `ROW_B`, `ROW_A_PARITY` restricted to parity cells & kinds) AND verifies every trace record's `pid` against recorded command PIDs (`executions.jsonl`) or `helper-wait` PIDs. Preserves 102 denials and 44 helpers. Verified by `UT-F01..F17`, `UT-F22..F23`, `UT-G01`. |
| **R6-05** — Exceptional cleanup | **Resolved** | `checks.calibrate_stage_dir` (`checks.py:310-415`) tracks `created_paths` from first write and wraps post-meta calibration (including Stage 1 successful control `mkdir`) in rollback via `_rollback_created_paths`, raising `CalibrationError` with exact `created_paths`/`removed_paths`/`remaining_paths`. `overlay.go.txt:734-738, 2029-2057` records every `Setpgid` helper PID/PGID in `DD_Q03_HELPER_GROUPS` (`helper-groups.jsonl`) immediately after launch. `runner.py:249-277, 320-355` terminates registered helper PGIDs on outer timeout and verifies absence of BOTH outer and helper PGIDs before declaring cleanup complete. Verified by `UT-C01..C16`, `UT-H01..H07`, `UT-F20`. |
| **R6-06** — Procedural record | **Resolved** | Recorded in Section 3 below: owner-accepted one-time deviation for the 2 unsuccessful R6 pre-seal verification invocations, available records preserved unchanged, unavailable outputs explicitly named as unavailable (never fabricated), and strict Phase A vs Phase B separation enforced for R7. |

---

## 2. R6-01 — Baseline Reconciliation (`ecfc0e5` vs `37ccbc10`)

- **`source.sha256` (23/23):** Verified 23/23 against Git object `ecfc0e5004d780156f4c25be1798c59a1641cd08` (implementation candidate; identical at `37ccbc10` — zero production or permanent-test changes).
- **`candidate.sha256` (36/36):** Verified 36/36 against Git object `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (administrative closeout baseline).
- **Reconciliation of the 9 `candidate.sha256` differences vs `ecfc0e5`:** All 9 are administrative-only documentation/evidence-index updates introduced in `1d986c50` (Q02 macOS 003 administrative closeout) and `37ccbc10` (Q02 final administrative closeout):

| # | Path | Status vs `ecfc0e5` | `ecfc0e5` SHA-256 (prefix) | `37ccbc10` SHA-256 (prefix) | Administrative Commit(s) |
|---|---|---|---|---|---|
| 1 | `README.md` | Changed | `aa75accc6746` | `762c5852ac4b` | `1d986c50`, `37ccbc10` |
| 2 | `docs/HANDOFF.md` | Changed | `ebbfbfdef1a0` | `fe98ff15bf9b` | `1d986c50`, `37ccbc10` |
| 3 | `docs/decisions.md` | Changed | `770212debf6a` | `376870e56233` | `1d986c50`, `37ccbc10` |
| 4 | `docs/evidence/README.md` | Changed | `629ef8a0f838` | `eea93f0ab004` | `37ccbc10` |
| 5 | `docs/progress.md` | Changed | `4f075db6fa5d` | `710b7f71dd68` | `1d986c50`, `37ccbc10` |
| 6 | `docs/requirement-traceability.md` | Changed | `b1a7ef0d99ac` | `422ccf21f757` | `1d986c50`, `37ccbc10` |
| 7 | `docs/roadmap.md` | Changed | `8af77a09cf81` | `178bbe03bdb9` | `1d986c50`, `37ccbc10` |
| 8 | `docs/evidence/i2-linux-q02-001/README.md` | Absent at `ecfc0e5` | *(absent)* | `2e3d113f1607` | `37ccbc10` |
| 9 | `docs/evidence/i2-linux-q02-001/archive.sha256` | Absent at `ecfc0e5` | *(absent)* | `928c50a8cf30` | `37ccbc10` |

Every discrepancy is fully consistent with the administrative history; zero production or test source files changed between `ecfc0e5` and `37ccbc10`.

---

## 3. R6-06 — Procedural Deviation Record

- **Owner-accepted one-time deviation:** During R6 pre-seal preparation, two unsuccessful verification script invocations occurred before `docs/q03-harness-r6/frozen.sha256` was created: (1) a substring check tripped on the word `Sscanf` inside a Go comment in `docs/q03-harness-r6/overlay.go.txt:62`, and (2) a JSON cross-check caught a missing `calibration_policy` key in `docs/q03-harness-r6/matrix.json`. Both were corrected before R6 sealing, and a third invocation passed and sealed R6 (`4164be31...`).
- **Preserved vs unavailable historical records:** The final sealed R6 package (`docs/q03-harness-r6/`, manifest `4164be31...`) and its final `static-check.log` are preserved byte-for-byte unchanged. The intermediate raw `static-check.log` files from the two pre-seal unsuccessful R6 invocations were overwritten prior to sealing and are **unavailable** as standalone files on disk; no missing original output is reconstructed or fabricated here.
- **R7 Phase A / Phase B separation:** R7 explicitly separates iterative Phase A draft development (`dev-history.md`) from the single, fail-fast Phase B formal verification and sealing run (`formal-verification.log`, `unit-test.log`, `frozen.sha256`). This one-time R6 acceptance does NOT establish standing permission to repeat a failed formal verification attempt.
