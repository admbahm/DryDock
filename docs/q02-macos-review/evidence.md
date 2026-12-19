# Evidence requirements • proposed for independent review

This is a specification for a future authorized run. File names below describe future evidence. No run, packet, result or executable is created by this specification.

## Before authorization

- Review the exact commit, tree and parent in [plan.md](plan.md). Verify candidate.sha256 from the repository root and review.sha256 from this directory. These are planning checksums. They do not replace future execution manifests.
- Confirm clean tracked tree and index, inventory untracked material, and exclude it from all build inputs except a separately approved isolated overlay. Compare implementation and tests with accepted Q01 and historical Q02 candidates. Retain the original Issue #1 file identities. Verify all historical manifests against their own baselines, including the documented original-focused filename mapping. Never update a historical record to match a new tree.
- Before any future build require independently reviewed plan, expected.json, command matrix, harness sources, overlay and runner hashes. Include fixture versions, exact error classes, allowed record deltas, bounded timeout values, cleanup strategy and helper selection/exit matrix. Freeze them in frozen.sha256. Pin input file bytes and include generated inputs. Changes invalidate the freeze and require review.
- Confirm offline Go 1.24.5, cached modernc.org/sqlite v1.38.2, macOS arm64, local APFS, isolated temporary and build-cache roots, absolute helper paths, and availability of required cleanup observations. No dependency installation or external contact. Missing preconditions block start. Do not allocate the formal identifier in advance.

## Future minimum record set

| Record | Required contents |
|---|---|
| Authorization and identity | Owner decision, reviewed input digest, reviewer disposition, branch, full commit and tree, tracked and untracked status, source.sha256 for internal Go files, go.mod, go.sum and every additional input, pre/post checks, historical verification results |
| Environment and builds | macOS build, kernel, architecture, filesystem, Go and SQLite versions, safe allowlisted environment settings, dependencies including transitive inputs, overlay mapping and hashes, build command and binary hashes at build, before and after each use |
| Command ledger and raw logs | Predeclared unique command ID, sequence, argv, working directory, effective approved settings, UTC start/end, monotonic elapsed time, command status, timeout flag, exact output paths and raw byte hashes. Keep separate raw output for each command. Never capture credentials or an unrestricted environment dump. |
| Selection ledger | Parent and subtest identities from expected.json, observed RUN and terminal results parsed from raw output, helper roles recorded separately with no behavioral credit. Reject missing, extra, duplicate, skipped or empty selections. |
| Per-case timeline | Schedule, case, fixture, role, PID, session, database device/inode, lease status, sequence number, barrier send/acknowledgment and correlation ID, operation and result, error chain and classification. Use causal acknowledgments across processes. Separate observed events from inferences. |
| State evidence | Original inputs, eligibility, positive and negative controls, per-checkpoint snapshots and diffs, raw file observations, integrity and foreign-key results, task and accounting assertions. Preserve actual values as well as digests. |
| Process and cleanup | One process record per command plus a correlated helper record per child, PID, group membership, waits, status or signal, deadline outcome, post-wait and final disappearance checks, remaining fixture inventory, scratch removal and verification, runner status |
| Verdict and preservation | Case-by-case criteria and evidence references, first stop and outstanding observations, cleanup disposition, limitations, independent reconciliation, final manifest.sha256 over all retained files except itself. Verify membership, no extras and every digest. |

## Snapshot contract

For each required logical checkpoint use a consistent read view and capture all eleven application tables ordered by rowid. Preserve column order, row identity, counts, nulls, storage types and unambiguous value boundaries, including binary data. Capture schema_migrations, contract_revisions, tasks, attempts, operation_intents, operation_completions, budget_accounts, budget_reservations, events, findings and artifact_refs. Require integrity_check to return only ok and foreign_key_check to return no rows. Preserve raw results and query errors.

Record main, WAL, SHM and diagnostic files separately, including absence, identity, size, link count, mode and hashes at applicable stable checkpoints. Record whether a file was live or quiescent. Never classify an unstable read as evidence of equality. Distinguish SQLite housekeeping from logical state and protected target changes. Do not use housekeeping to excuse a protected target change.

| Schedule | Minimum comparisons in addition to common evidence |
|---|---|
| S1 | Distinct matched control versus contested eligibility, before/after each denial, committed owner transitions and exact accounting |
| S2 | Before owner write, after write, resumed readback, before/after denial, positive admission control |
| S3 | Pre-transaction, committed or rolled-back result, successor before/after stale request, successor admission, four separate timelines |
| S4 | Live before/after each challenge, durable state before owner death, successor before recovery, first and repeated recovery, first and repeated late settlement |
| S5 | Each independent fixture's baseline and result for each required observation, including protected raw bytes and ledger integrity |

## Independent reconciliation and preservation

1. Match the exact command IDs, order and multiplicity to the reviewed command plan. On a stop verify the observed prefix and identify every unrun item. Compare process records one-to-one with execution records by ID, PID, group and status. Account separately for every expected helper.
2. Recompute raw log digests. Derive test results independently of the runner's summary flags. Reconcile expected selections, ledger identities, binary hashes, barriers, state deltas and verdicts. Any unaccounted event or missing required proof precludes PASS.
3. Require direct waits and evidence no run-owned processes remain. Where process groups are used, establish membership and account separately for any detached helper. Distinguish absence from insufficient permission. Confirm empty fixtures before scratch removal and verify removal. Preserve first failure and cleanup errors together.
4. Verify the final inventory and historical preservation after cleanup. Keep new records separate and immutable, including stopped attempts. Submit to Antigravity for read-only review. No recommendation for Linux work or issue closure can follow from macOS evidence alone.
