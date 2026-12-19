# Q02 macOS 002 — FAIL at schedule 1

19 December 2026, 16:07:32 UTC. Candidate `db741204176f5ef0f8bdec17152531152bf897b5`.
The owner authorized a fresh macOS run with a separate control ledger following
[001](../i2-macos-q02-001/README.md), which remains INCONCLUSIVE. No changes to
implementation or permanent tests since the accepted Q01 candidate. One execution,
no retries. The first required assertion failed. Schedules 2–5 and Linux were not run.

## Evidence for #11

The [plan](plan.md) requires the already open unleased writer to be denied while
a different process owns the ledger. The readback contradicts this requirement.
Line references below are in [run.log](run.log).

- Lines 1–3. Child 37670 opened the disposable ledger writable with no lease.
  Parent 37669 acquired ownership after the child's READY acknowledgment.
- Lines 4–56. A separate owner on inode 177689871 committed the matched control
  for the same contract. One active attempt, one intent and two reservations resulted.
- Lines 57–81. On device 16777234, inode 177689862, the parent observed an active
  lease and ownership lock. Target was QUEUED v1. Active attempts, intents and
  reservations were all zero before the parent signaled the child.
- Lines 82–111. The child observed ownership immediately before its single
  CommitIntent call. The call returned success. The owner again observed the
  lock and its active lease, then read RUNNING v2. Both att-target and op-target
  carried the child's store session, distinct from the owner's session. An intent
  event and active reservations for one tool call and one local attempt appeared.
  WAL size grew from 173072 to 243112 bytes. Integrity and foreign-key checks passed.
- Lines 112–118 and [execution.log](execution.log). Exit 1. Both owner handles closed,
  the child exited 0 and was reaped. No matching process or temporary fixture remained.

## Interpretation and limits

The code path is consistent with the observation. Open samples ownership at open
time (internal/storage/open.go lines 88–101). The writable check at lines 406–414
rejects read-only handles and inactive non-nil leases. A writable store with no
lease passes that check. CommitIntent uses withImmediateTx and records the store
session when no lease is attached (store.go lines 636, 742 and 770).
This result concerns write fencing, not simultaneous successful lease acquisition.
No worker ran. No crash, recovery, power-loss, Linux or continuous lock observation
is claimed. Q01 acceptance is unchanged. I2 remains unaccepted and M0 unqualified.

## Provenance

Offline Go 1.24.5, macOS 27.2.1 arm64, SQLite 3.50.3 in WAL mode.
The [overlay](probe.go.txt) adds only test code. All mutations use the public
storage API. The owner reads the resulting ledger via a separate process from
the child. The [launcher](execute.sh) verifies frozen files and binary before use.
Both scripts ran via sh with w set to an absolute scratch root containing packet,
build-tmp and tmp. The build ran from the repository root. The overlay template
uses placeholders for absolute paths. The original overlay digest is in build.log.
The executable remained local. Verify manifest.sha256 and frozen.sha256 here,
source.sha256 from the candidate root and binary.sha256 from the scratch root.
Do not rerun, remediate or proceed to another schedule without owner approval.
