# Q03 Gate B Harness Revision 008 — Dispositions (`R7-01`–`R7-04`), Contracts & Control-Flow Analysis

## 1. Finding-by-Finding Disposition (`R7-01`–`R7-04`)

| Finding | Severity | Disposition | Exact R8 File & Line References |
|---|---|---|---|
| **R7-01** — Independent helper reconciliation | BLOCKER | **Resolved** | `helper-groups.jsonl` required as mandatory non-empty evidence file (`reconcile.py:297-302`); full 44-helper registration reconciliation (`24 + 18 + 2`), mandatory field & `pgid == pid` validation, duplicate/missing/unexpected rejection, independent allowed-PID derivation from `helper-groups.jsonl` (not `helper-wait`), 1:1 registration↔completion PID check, and `cleanup.json["helper_groups"]` set equality (`reconcile.py:400-490, 690-706`); complete 44-registration synthetic builder (`tests/synthetic_builder.py:235-266, 333`); verified by `UT-G01` & `UT-R8-A01..A17`. |
| **R7-02** — Cleanup responsibility ordering | MAJOR | **Resolved (static Go)** | `q03SpawnHelper` constructs `h` and registers `t.Cleanup` **immediately** after `cmd.Start()` succeeds, **before** calling `q03RegisterHelperGroup` (`overlay.go.txt:731-754`); `q03RegisterHelperGroup` returns `error` on missing `DD_Q03_HELPER_GROUPS` (when `DD_Q03_TRACE` active), invalid fields, marshal, open, partial/interrupted write (`n != len(payload)`), `Sync`, or `Close` (`overlay.go.txt:2044-2085`); on error, caller immediately closes stdin, `SIGKILL`s `-pgid`, `Wait()`s, sets `waited=true`, and calls `q03Inconclusive` (never emitting `helper-wait`). |
| **R7-03** — Immediate first-stop enforcement | MAJOR | **Resolved** | `cases.json` & `matrix.json` specify exact `expected_helpers` per command (`0,0,0,0,0,0,4,4,18,18` = `44`). `runner.evaluate_command_evidence` (`runner.py:114-182`, invoked at `runner.py:345-353`) rejects empty log, skipped test (`--- SKIP:`/`SKIP`), non-executed test (`no tests to run` or absent `--- PASS:`), malformed `helper-groups.jsonl`, missing/unexpected helper registrations, missing `helper-wait` completions, and unresolved cleanup/survival errors **before** dispatching the next command while preserving earlier substantive `FAIL`. Verified by `UT-R8-B01..B09` & `UT-R8-C01..C03`. |
| **R7-04** — Formal verification reporting | MINOR | **Resolved** | R7 discrepancy recorded in Section 4 below (R7 preserved unchanged). R8 defines explicit pre-seal step IDs `FV-01`..`FV-12` inside `formal-verification.log` and external post-seal verification `FV-13` recorded outside the immutable frozen package at `docs/q03-harness-r8-post-seal.log`. |

---

## 2. Helper Registration & Completion Reconciliation Contract (`R7-01`)

- **Required ledger:** `helper-groups.jsonl` is mandatory and non-empty for any complete qualification packet. Before the first helper-producing command (`REG1`..`ROW_C`, `expected_helpers == 0`), an absent or empty `helper-groups.jsonl` is legitimate; on helper-producing commands (`ROW_D_OBS`: 4, `ROW_D_OWN`: 4, `ROW_E`: 18, `ROW_E_COPY_OBS`: 18), missing or short registrations fail immediately with `INCONCLUSIVE`.
- **Mandatory registration schema:** Every line is a JSON object with non-empty strings `cmd_id`, `case`, `role`, positive integers `pid`, `pgid`, and `pgid == pid`.
- **Independent obligation binding:** Expected set of 44 `(cmd_id, case, role)` keys is derived strictly from `cases.json` (`24` `per_cell_helpers` + `2` `per_cell_ctrl_helpers` + `18` `per_cell_copy_obs`). Allowed helper trace PIDs are derived exclusively from `helper-groups.jsonl`, NOT from `helper-wait` completion records.
- **One-to-one completion & cleanup agreement:** Every expected `(cmd_id, case, role)` must have exactly one registration in `helper-groups.jsonl` AND exactly one `helper-wait` completion with identical `pid`; `set(cleanup.json["helper_groups"])` must equal the exact set of registered `pgid`s, with `surviving_helper_groups == []` and `helper_accounting_errors == []`.

---

## 3. Exceptional Helper Cleanup Control-Flow Analysis (`R7-02`, Static Go Inspection)

1. `cmd.Start()` succeeds (`Setpgid: true`, so `pgid == cmd.Process.Pid`).
2. `h := &q03HelperHandle{...}` is constructed and `t.Cleanup(...)` is registered immediately (`overlay.go.txt:736-743`) — guaranteeing that any panic or `t.Fatalf` thereafter terminates `-h.cmd.Process.Pid` with `SIGKILL` and reaps it with `Wait()`.
3. `q03RegisterHelperGroup(tr.cmdID, caseID, role, cmd.Process.Pid)` runs (`overlay.go.txt:744`). Every failure mode returns an `error`:
   - Missing `DD_Q03_HELPER_GROUPS` while `DD_Q03_TRACE != ""`
   - Invalid/empty `cmdID`, `caseID`, `role`, or `pid <= 0`
   - `json.Marshal` failure
   - `os.OpenFile` failure
   - `f.Write` error or short/interrupted write (`n != len(payload)`)
   - `f.Sync()` or `f.Close()` error
4. On any registration error (`overlay.go.txt:744-750`): closes `h.stdin`, sends `SIGKILL` to `-h.cmd.Process.Pid`, calls `h.cmd.Wait()`, sets `h.waited.Store(true)`, and calls `q03Inconclusive(...)` (`t.Fatalf("Q03_VERDICT=INCONCLUSIVE ...")`). `h.wait` is never reached, so no successful `helper-wait` record can be emitted.
5. **Remaining runtime uncertainty:** Go compilation, actual OS `Setpgid` + `SIGKILL` delivery, and filesystem write/sync error behavior remain unverified until the separately authorized compile-only checkpoint and subsequent qualification execution.

---

## 4. R7-04 Reporting Discrepancy Record

- In R7, the handoff report stated `13/13 steps PASS`, whereas the frozen `docs/q03-harness-r7/formal-verification.log` contained **12** timestamped `PASS` records (post-seal verification ran after `formal-verification.log` was frozen and was printed to stdout rather than recorded as a separate external post-seal artifact).
- Codex independently verified the R7 frozen manifest (`3f3770c9...`) and all 30 frozen entries.
- R7 is preserved byte-for-byte unchanged. R8 explicitly numbers `FV-01`..`FV-12` inside `formal-verification.log` and records `FV-13` (external post-seal verification) in `docs/q03-harness-r8-post-seal.log` outside the immutable frozen directory.
