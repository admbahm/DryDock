# Junie assignment — I2 Remediation 004

**DRAFT FOR OWNER REVIEW.** This file grants no authority. Apply the following
prompt only when the owner explicitly authorizes implementation and the listed
local regression checks. Formal qualification remains suspended.

## Objective and baseline

Address [#22](https://github.com/admbahm/DryDock/issues/22) under #11 and #9.
Follow AGENTS.md and the [approved Alternative 3 decision](decisions.md#i2-remediation-004).
Make unleased handles observers only. Require an exclusive owner for initialization
and for every protected transaction through its final outcome, including transfer.

Start on feat/i2-persistent-control-plane at the local 004 administrative checkpoint
identified in #11. Verify HEAD, branch, index, tracked and untracked files. Confirm
the parent is db741204176f5ef0f8bdec17152531152bf897b5 and only documentation
and evidence changed. Preserve unrelated work. Stop on an unexplained discrepancy.

Read HANDOFF, README, the authoritative PRD, decisions, development, architecture,
requirement traceability, DD-E01/05/09/10, B3/B6/B8, q02-assignment.md and
[the accepted review](evidence/i2-macos-q02-disposition.md). Read both Q02 packets,
the Q01 disposition and issues #9–12, #20 and #22. Verify packet hashes against
their recorded snapshots before and after work. No repeat of the failed baseline.

## Scope and invariants

1. Before editing, identify the intended observable changes, preserved behavior,
   public API compatibility impacts and pass criteria. Trace the existing storage
   entry points and legitimate callers. Map each protected operation to its
   authority check and transaction lifetime. Distinguish F-01 from unverified
   F-02 concerns. Explain synchronization, lock ordering, cleanup and error paths.
2. Limit implementation to internal/storage, necessary direct caller adjustments,
   focused tests and accompanying documentation. Keep the Go/SQLite stack and
   schema v2. No unrelated refactor, migration, new service or dependency.
   Stop for owner direction if the approved boundary is insufficient.
3. Open and OpenReadOnly may observe compatible existing ledgers only. They must
   never initialize, migrate or authorize protected writes. Missing or unsupported
   ledgers must fail closed without creating or altering protected data. Preserve
   unsupported files and sidecars. Require explicit ownership for creation and
   initialization. Keep legitimate reads available during ownership.
4. Keep exclusive authority bound to the correct ledger and session until commit
   or rollback completes. Serialize release, close and successor acquisition with
   outstanding writes. A one-time ownership observation cannot establish this.
   Reject stale or absent authority without protected state changes. Preserve
   bounded waits, cancellation, transaction atomicity, Q01 inode identity and
   same-process and cross-process behavior.
5. Preserve DD-E09 accounting, late settlement, unknown usage, overrun and
   replay rules. Preserve DD-E10 attempt, revision, authorization, independent
   inspection and schema conditions. Ownership alone never authorizes execution,
   spending, recovery of live work, inspection approval or human acceptance.
6. Keep historical packets, manifests and independent assertions byte-identical.
   For each live fixture that legitimately writes, explain the old precondition,
   new owner setup and invariant preserved. Keep distinct observer-denial tests.
   Report any incompatible historical setup separately. The 002 child expects
   writable Open, so failure at that old precondition cannot prove the fix.
   Preserve the original and add an explicit equivalent regression that exercises
   the attempted operation. Do not broadly replace Open calls or relax assertions.

## Required local evidence after approval

Use offline cached dependencies, new disposable v2 ledgers and trusted macOS
test processes only. Freeze a test matrix before execution. No worker processes.
Use acknowledged barriers, bounded timeouts and absolute helper paths. Avoid
sleep-based ordering. Distinguish permanent regression checks from formal Q02.

| Criterion | Evidence required |
|---|---|
| Creation and observation | Missing and unsupported inputs preserved, successful owned initialization, observer reads work, protected observer writes denied even without an owner. |
| Schedule 1 | Pre-opened observer cannot commit after acquisition. Matched authorized control on a separate ledger succeeds. Verify the contested target is otherwise eligible, with zero active attempts, intents and reservations. Require authority-specific denial and unchanged protected state. |
| Schedule 2 | Coordinate ownership acquisition during Open. Prove the ordering and absence of conflicting writes or initialization. |
| Schedule 3 | Coordinate pending mutation, release and successor acquisition. Demonstrate transaction resolution before handoff, rejection of stale authority and a legitimate successor transition. Exercise commit and rollback outcomes. |
| Broader coverage | Map every protected write path to regression evidence or a named gap. Include normal authorized operations and denial controls with valid inputs. Preserve DD-E09/DD-E10 and Q01 regressions, including aliases and descriptor lifetime. |
| Verification | Run applicable focused and full contract, storage and controller unit suites, race-enabled coverage, repeated synchronized cases and go vet within approved scope. Use the compatible independent assertions per development.md. Report skipped or incompatible tests explicitly. |

For schedules 1–3 cover same-process and separate-process cases where applicable.
Record errors, sessions, inode identities, timelines, task versions, attempts,
events, reservations, integrity, foreign keys, child exits and cleanup. Separate
SQLite housekeeping from protected ledger changes. Record exact commands, versions,
source and overlay hashes, transitive inputs, executable hashes at build and use,
raw results and a new manifest outside closed records. Never infer coverage from
suite names or an unrelated rejection.

## Stop and review gates

Stop at the first required FAIL or INCONCLUSIVE. Clean up, preserve the record
and return to the owner before any correction or retry. Do not continue to
later checks, silently revise criteria or record missing evidence as success.

Return a scoped diff, decision rationale, fixture mapping, criterion-by-criterion
Pass / Fail / Not verified table with evidence references, limitations, remaining
owner decisions and exact candidate identity. Recommend READY FOR INDEPENDENT
REVIEW only if all required criteria are supported. Otherwise report the blocker.

Stop for independent Antigravity review and owner disposition. Do not accept
the change yourself. Leave schedules 4–5, formal Q02 resumption, Linux confirmation,
Q03 and Q07 for separate authorization. No infrastructure contact, dependency
installation, workers, providers, runtime campaigns, GitHub changes, staging,
commit, push, merge or publication. I2 stays UNACCEPTED and M0 UNQUALIFIED.
