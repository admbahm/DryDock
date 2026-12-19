# Q02 macOS requalification assignment (for owner review)

**DRAFT · No execution, harness build, or host access authorized.** This revised
assignment covers [#11](https://github.com/admbahm/DryDock/issues/11) and formal
confirmation of [#22](https://github.com/admbahm/DryDock/issues/22) (Schedules 1–3)
and [#23](https://github.com/admbahm/DryDock/issues/23) (Schedule 5) under
[#9](https://github.com/admbahm/DryDock/issues/9). It supersedes the earlier
pre-Remediation-004 draft's writable-`Open` setup while preserving all five Q02
qualification schedules and invariants under the approved
[Alternative 3 ownership architecture](decisions.md#i2-remediation-004).

**Historical context (immutable):** [Q01](evidence/i2-linux-q01-001-disposition.md)
is accepted on `e1aa2fe`. [Q02 macOS 001](evidence/i2-macos-q02-001/README.md)
remains **INCONCLUSIVE** and [Q02 macOS 002](evidence/i2-macos-q02-002/README.md)
remains **FAIL** on `db741204`. [I2 Remediation 004](evidence/i2-remediation-004-disposition.md)
and [I2 Remediation 005](evidence/i2-remediation-005-disposition.md) are accepted within
macOS implementation scope only; unit regressions in `Verification 003` and
`Verification 002` do **not** confer formal Q02 or Schedule 5 qualification credit.

---

## 1. Authorization sequence and governance

Q02 execution follows a strict seven-step authorization sequence (each step requires
explicit owner approval where indicated; no step implies authority for the next):

1. **Administrative closeout & assignment approval:** Required pre-Q02 engineering work
   under **I2 Remediation 005 — Diagnostic Sidecar Integrity** ([#23](https://github.com/admbahm/DryDock/issues/23))
   has completed within its approved implementation scope
   ([disposition](evidence/i2-remediation-005-disposition.md); Schedule 5 retains
   `NO FORMAL QUALIFICATION RESULT`). Remediation 005 administrative closeout and owner
   approval of this Q02 assignment precede Q02 resumption.
2. **Local committed candidate establishment:** The eventual Q02 qualification candidate
   is the exact committed, independently reviewed candidate on
   `feat/i2-persistent-control-plane` incorporating both Remediation 004 (`381993d0...`)
   and Remediation 005 closeout commits.
3. **Qualification harness preparation authorization:** Owner separately authorizes
   authoring the isolated Q02 harness and frozen qualification plan against that
   exact committed candidate SHA.
4. **Independent review of prepared harness and frozen plan:** A separate independent
   reviewer reviews the prepared harness, overlays, expected test selections, and frozen
   criteria before any execution.
5. **Owner authorization for macOS execution:** Owner authorizes one macOS execution
   into the next unused macOS packet (`docs/evidence/i2-macos-q02-003/`, subject to
   pre-execution inventory confirmation; historical `i2-macos-q02-001` and
   `i2-macos-q02-002` remain immutable).
6. **Independent review of resulting evidence:** A separate independent reviewer
   audits the resulting macOS evidence packet before owner disposition.
7. **Separate Linux authorization:** Only after macOS Q02 disposition does the owner
   separately authorize Linux Q02 transfer and execution under a fresh Linux packet ID.

### Technical & evidentiary rules

- **Environment & provenance:** Offline Go 1.24.5, cached `modernc.org/sqlite v1.38.2`,
  disposable local APFS files only. Freeze `plan.md`, `expected.json`, overlay (if any),
  and harness scripts in `frozen.sha256` before execution. Record exact OS/kernel/APFS/Go/SQLite
  versions, full `source.sha256` (all `internal/**/*.go`, `go.mod`, `go.sum`), transitive
  dependency inventory, executable SHA-256 at build, before use, and after use, exact
  expected/started/passed test and subtest names (rejecting `--- SKIP:` and `no tests to run`),
  complete raw logs, child exit records, cleanup proof, and a final `manifest.sha256`.
- **Cleanup verification:** Before starting the attempt, confirm that the execution
  environment supports the planned cleanup checks. Account for each command and its
  helpers, record termination and wait results, and verify no run-owned processes
  remain. Use process-group checks where group membership is established or an
  equivalent supported method. Verify the fixture directory is empty and the scratch
  directory has been removed. If cleanup cannot be confirmed, stop and report
  **INCONCLUSIVE**. Preserve any earlier FAIL.
- **Snapshot scope (all 11 schema-v2 tables):** Schema v2 (`internal/storage/schema.go`)
  declares **11** application tables: `schema_migrations`, `contract_revisions`, `tasks`,
  `attempts`, `operation_intents`, `operation_completions`, `budget_accounts`,
  `budget_reservations`, `events`, `findings`, and `artifact_refs`. Every schedule requiring
  a protected-state snapshot must capture **all 11 application tables** ordered by `rowid`
  (complete logical protected-state snapshot) separately from raw SQLite file bytes
  (`main`, `-wal`, `-shm`, `.owner.lock`). Do not call a narrower selected-table dump a
  complete database snapshot; any exclusion must be explicitly justified.
- **Observations vs. inferences:** Distinguish directly observed synchronization events
  (pipe/channel acknowledgments, `TryRLock` failure, closed-pool error, `probeOwnershipHeld`,
  child exit status) from inferences about internal runtime behavior (such as continuous lock
  hold between probes or internal `db.Close()` wait state; preserve Verification 003's
  documented `F-03`/`F-06` limits).
- **Verdict definitions (applied uniformly to all schedules):**
  - **PASS:** Every required positive control succeeded, every required negative control
    produced the required authority/invariant outcome, no protected state changed
    improperly, and cleanup verified complete. No skipped required observation receives PASS.
  - **FAIL:** Directly observed behavior contradicted a required invariant (unauthorized
    commit, protected-row change, live-work mutation/recovery, duplicate effect, or target
    truncation/corruption).
  - **INCONCLUSIVE:** Missing/ambiguous evidence, unsuccessful fixture setup, failed
    positive control, unproved synchronization/barrier ordering, unrelated error masking
    the required check, or incomplete cleanup.
- **Synchronization, stop rule & review:** Trusted synchronized test processes, explicit
  barriers, absolute `os.Executable()` paths, isolated `GOCACHE`/`TMPDIR`, bounded timeouts,
  no sleep-based ordering, no production edits. Stop immediately on the first required
  **FAIL** or **INCONCLUSIVE**, clean up safely, preserve the stopped packet, and return
  to the owner with no correction or retry without separate authorization. Any harness
  authored/executed by Antigravity requires separate independent review.

---

## 2. Qualification schedules (Schedules 1–5)

### Schedule 1 — Pre-existing observer and subsequent exclusive ownership
- **Requirement & invariant:** Single authoritative controller mutation (B3, DD-E01/10, #11, #22); Alternative 3 (`Open`/`OpenReadOnly` are read-only `mode=ro` observers). An observer opened before ownership acquisition must never mutate protected state after an owner acquires `OpenOwned`.
- **Preconditions:** New disposable v2 ledger seeded and closed via `OpenOwned` (`QUEUED v1`, zero active attempts, zero intents, zero reservations); separate disposable `control.db` on a distinct inode.
- **Controls:** *Positive:* Owner commits identical `CommitIntent` on `control.db` (`RUNNING v2`, 1 active attempt, 1 intent, 2 reservations) and, after denials, commits on the contested ledger. *Negative:* Pre-opened same-process and separate-process `Open` observers confirm `probeOwnershipHeld == true` and call `CommitIntent` on the eligible contested target.
- **Synchronization:** Child sends `READY` (inode + session) before parent `OpenOwned`; parent sends `write` after confirming lease + zero-attempt precondition; child returns result before parent readback and `close`.
- **Required evidence:** Inode IDs, sessions, complete 11-table before/after logical snapshots, raw file observations (`main`, `-wal`, `-shm`, `.owner.lock`, separating SQLite housekeeping from protected rows), `ErrOwnershipRequired`, integrity/FK checks, child exit `0`.
- **Verdict:** **PASS:** Both observers return `ErrOwnershipRequired`, all 11 tables unchanged, owner lease active, matched control and post-denial owner write succeed, integrity/FK OK, cleanup verified. **FAIL:** Any competing commit or protected row change. **INCONCLUSIVE:** Unrelated error masking ownership denial, failed positive control, unsuccessful fixture setup, broken barrier, or incomplete cleanup.
- **Cleanup & limits:** Graceful child shutdown before context cancel; verify no child/fixture remains. Does not establish Linux behavior or non-cooperating bypass resistance.
- **Relationship to permanent regressions:** Distinct formal qualification run over the committed candidate; `TestPreopenedObserversCannotMutateDuringOwnership` in `Verification 003` is implementation regression evidence only.

### Schedule 2 — Ownership acquisition coordinated with observer opening
- **Requirement & invariant:** No TOCTOU window during `Open` can yield a writable or initializing handle when another process acquires `OpenOwned` (B3, DD-E10, Alternative 3).
- **Preconditions:** Seeded, closed disposable v2 ledger (`QUEUED v1`, zero active attempts/intents/reservations).
- **Controls:** *Positive:* Owner acquires `OpenOwned` and commits a valid write while observer `Open` is paused; resumed observer reads updated state. *Negative:* Resumed observer attempts a valid protected write (`CommitIntent` / `AdmitContract`) on an eligible target.
- **Synchronization:** Deterministic pre-connect barrier (after `preflightSchema`, before `sql.Open`) in both same-process and separate-process runs, proving overlap via `PRECONNECT`/`continue` acknowledgments.
- **Required evidence:** Barrier order proof (directly observed `PRECONNECT`/`continue`), observer `IsReadOnly() == true` and `Lease() == nil`, readback of owner write, `ErrOwnershipRequired` denial, complete 11-table unchanged snapshots, integrity/FK OK.
- **Verdict:** **PASS:** Proven overlap, positive owner write + readback succeed, observer strictly read-only, mutation denied, all 11 tables unchanged, cleanup verified. **FAIL:** Writable observer, initialization side effect, or unauthorized mutation. **INCONCLUSIVE:** Unproven overlap, failed setup/positive control, barrier timeout, or incomplete cleanup.
- **Cleanup & limits:** Release barriers, reap child, remove fixtures. Does **not** establish Q03 (#12) preflight/WAL copy consistency.
- **Relationship to permanent regressions:** Formal qualification counterpart to `TestOwnershipAcquiredDuringObserverOpen*`; unit pass does not substitute for formal Q02 evidence.

### Schedule 3 — Ownership transfer, transaction resolution, successor acquisition, and stale authority
- **Requirement & invariant:** Exclusive authority spans `BEGIN IMMEDIATE` through `COMMIT`/`ROLLBACK` and connection closure; `Release()` and `Store.Close()` block until resolution; stale handles are fenced after successor acquisition (DD-E05/10, Alternative 3).
- **Preconditions:** Owned disposable v2 ledger with `QUEUED v1` target; synchronized separate-process contender ready.
- **Controls:** *Positive:* Four combinations (`{release, close} x {commit, rollback}`): atomic commit (`RUNNING v2`) vs. clean rollback (`QUEUED v1`, zero attempts/intents/reservations), followed by successor `OpenOwned` and valid successor `AdmitContract`. *Negative:* Separate-process contender denied (`ErrControllerOwned`) during pending transaction and during pending `Release`/`Close`; stale old handle denied (`ErrOwnershipRequired`) *after* successor acquisition.
- **Synchronization:** `before_commit` hook holds transaction; `waitForQueuedLeaseWriter` (`release`) / closed-pool observation (`close`) + child `probe` before resuming transaction; graceful child `close` before context cancel.
- **Required evidence:** Barrier logs (directly observed `TryRLock` failure for `release` and closed-pool error for `close`, distinct from inferred internal `db.Close` wait), contender `DENIED`/`DENIED`/`ACQUIRED`, post-successor before/after 11-table snapshots across stale call, clean child exits, integrity/FK OK.
- **Verdict:** **PASS:** All 4 cases serialize transfer, preserve exact commit/rollback state across all 11 tables, deny stale handle post-successor with unchanged rows, allow valid successor write, and verify cleanup. **FAIL:** Premature acquisition, partial state, or stale mutation. **INCONCLUSIVE:** Unproved wait ordering, failed setup/positive control, killed child during cleanup, timeout, or incomplete cleanup.
- **Cleanup & limits:** Reap contender before cancel; remove fixtures. Notes Go 1.24.5 closed-pool error wording dependency and un-injected SQL rollback-command failure (Q04B #14).
- **Relationship to permanent regressions:** Formal qualification counterpart to `TestOwnershipLeaseSpansTransactionResolution`; requires fresh committed-candidate execution.

### Schedule 4 — Live authorized work, competing recovery, and confirmed owner death
- **Requirement & invariant:** Live authorized work owned by an active controller session must never be recovered or mutated by a competitor (`ErrControllerOwned` / `ErrOwnershipRequired` / `ErrLiveWorkActive`); after confirmed owner death (`SIGKILL`), a legitimate successor recovers interrupted work without replay, duplicate effects, or double settlement (DD-E01/09/10, B6, #11).
- **Preconditions:** Two separate disposable v2 ledgers: (4a) live-owner fixture with active `RUNNING` attempt, open intent, and active reservations; (4b) death-recovery fixture seeded identically by a child owner process.
- **Controls:** *Positive (4b):* Kill owner child with `SIGKILL`, reap (`-9`), acquire successor `OpenOwned`, run `ReconcileInterrupted`, verify `INCONCLUSIVE` attempt, `BLOCKED` task, `HELD_AMBIGUOUS` reservations, and idempotent/non-replaying post-recovery behavior (plus explicit cleanup + resume or late settlement without double charge). *Negative (4a):* Separate-process competitor attempts `OpenOwned` and observer `Open` + `ReconcileInterrupted` against live owner, plus live owner calling `ReconcileInterrupted` on its own live work (`ErrLiveWorkActive`).
- **Synchronization:** Pipe handshakes confirming live active attempt before competing attempts and before `SIGKILL`; verified `SIGKILL` wait status before successor acquisition.
- **Required evidence:** Session IDs, complete 11-table snapshots before/after competing attempts and after death recovery, exact error classifications, `SIGKILL` wait status, integrity/FK OK, process exit codes.
- **Verdict:** **PASS:** Positive death-recovery succeeds with zero duplicate effects/charges and valid integrity; live work untouched across all 11 tables under competing and self-recovery attempts; cleanup verified. **FAIL:** Any mutation/recovery of live work, replay, or double settlement. **INCONCLUSIVE:** Unverified overlap, failed fixture setup, missing `SIGKILL` proof, incomplete snapshots, or incomplete cleanup.
- **Cleanup & limits:** Reap all children (including killed owner); remove fixtures. Does not establish power-loss durability (Q09).
- **Relationship to permanent regressions:** **No complete multi-process Q02 Schedule 4 regression currently exists** (only single-process/crash-helper B6 unit tests); this schedule supplies new required Q02 qualification evidence.

### Schedule 5 — Diagnostic sidecar integrity (hard links)
- **Requirement & invariant:** `<dbPath>.owner.lock` is non-authoritative diagnostic output; hard-linking `<dbPath>.owner.lock` to a disposable sentinel file or separately to a disposable ledger must never truncate or corrupt protected targets (DD-E05, #11).
- **Preconditions:** Fresh disposable directory with (5a) normal sidecar control, (5b) `<db>.owner.lock` hard-linked to a disposable sentinel file with known bytes/SHA-256, and (5c) `<db>.owner.lock` hard-linked directly to the disposable ledger itself (never real data).
- **Controls:** *Positive (5a):* Normal `OpenOwned` writes diagnostic sidecar (`0600`) and succeeds with valid ledger integrity. *Negative (5b, 5c):* `OpenOwned` / `AcquireControllerOwnership` invoked with hard-linked sidecar targets; compare sentinel and ledger device/inode, byte length, SHA-256, and SQLite integrity/FK before and after.
- **Synchronization:** Deterministic single-process/sequential setup with explicit pre-/post-call `os.Lstat`/`os.Stat` link-count (`Nlink`), inode, and SHA-256 checks.
- **Required evidence:** Target `(dev, ino)`, `Nlink`, pre-/post-SHA-256, returned errors, and SQLite `integrity_check`/`foreign_key_check` for 5a, 5b, and 5c.
- **Verdict:** **PASS:** Zero unauthorized truncation or modification of sentinel or ledger; normal control succeeds; integrity/FK OK; cleanup verified. **FAIL:** Any truncation, byte change, or corruption of hard-linked sentinel or ledger. **INCONCLUSIVE:** Missing pre-/post-hash or link-count verification, failed fixture setup, or incomplete cleanup.
- **Governance note (Remediation 005 implementation accepted; formal Schedule 5 outstanding):** Required pre-Q02 engineering work under **I2 Remediation 005 — Diagnostic Sidecar Integrity** ([#23](https://github.com/admbahm/DryDock/issues/23)) completed within bounded macOS implementation scope ([disposition](evidence/i2-remediation-005-disposition.md)). **No formal Schedule 5 qualification result has been established**, and Q02 remains **SUSPENDED** pending Remediation 005 administrative closeout, local commit establishment, and separate owner authorization. Approved Schedule 5 acceptance criteria remain preserved unchanged.
- **Cleanup & limits:** Remove disposable files only; never touch real ledgers.
- **Relationship to permanent regressions:** `TestDiagnosticSidecarIntegrity` in Remediation 005 `Verification 002` provides local macOS implementation regression evidence only; formal Q02 Schedule 5 execution on the committed candidate (macOS and separately authorized Linux) remains required before `#23` or `#11` disposition.

---

## 3. Out of scope

No production/test remediation during qualification execution; no Q03 (#12) preflight work; no Q04A/B (#13/#14) fault campaigns; no Linux execution without separate authorization; no workers, providers, M0 campaigns, commits, pushes, or GitHub issue closures.
