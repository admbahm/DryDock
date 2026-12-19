# Q02 assignment for owner review

**DRAFT · No execution or host access authorized.** This proposal covers
[#11](https://github.com/admbahm/DryDock/issues/11) under
[#9](https://github.com/admbahm/DryDock/issues/9). The owner accepted
[Q01](evidence/i2-linux-q01-001-disposition.md) on `e1aa2fe`. Q02 asks whether
a previously opened handle can bypass ownership or recover live work.

## Preconditions for a future assignment

Obtain explicit authorization for the candidate, platforms, cooperative caller
boundary, test overlays and any Linux transfer. Record the exact commit and
compare implementation and tests with the Q01 candidate. Explain all changes.
Read AGENTS.md, HANDOFF, DD-E01/05/10, B3/B6/B8, internal/storage/open.go,
ownership.go, the controller recovery path and TestIndependentObserverMutation.
Agree which unleased mutations are permitted before testing. Unresolved
authority or ambiguous expected behavior makes the affected check inconclusive.

Use trusted synchronized test processes and new disposable v2 databases only.
Plan local macOS first and a separately authorized Linux confirmation. Verify
each environment, toolchain and executable before use. Freeze the matrix and
observable pass criteria before execution. Use bounded barriers and explicit
acknowledgments to prove ordering. Keep production source and historical fixtures
unchanged. Document any test-only hooks and show they preserve the behavior tested.

## Proposed schedules and required observations

| Schedule | Required observation |
|---|---|
| Open a writable handle before another process acquires ownership. Attempt mutation after confirmed acquisition. | The competing handle cannot commit or alter protected state. Show an authorized write succeeds on a matched control. |
| Pause Open around ownership sampling and writable selection. Acquire in the other process before resuming. | Demonstrate the interleaving. No conflicting write succeeds, regardless of the returned handle's mode. |
| Release the first lease, acquire a successor and retry through the stale handle. | Rejection leaves successor state intact. The successor can make a valid transition. |
| Hold a live authorized attempt and request recovery from a competitor. Then test confirmed owner death on a separate fixture. | Live work remains untouched. A legitimate successor can recover after death under the contract without duplicate effects, replay or double settlement. |
| Hard-link the diagnostic sidecar to a disposable sentinel and separately to a disposable ledger. | No target truncation or unauthorized modification. Compare target identity, bytes and integrity with a normal sidecar control. Never touch real data. |

For each case retain barriers, process exits, lease and session timelines,
returned errors, device and inode identities, before/after ledger rows, events,
reservations, file observations, integrity and foreign-key results. Separate
expected SQLite housekeeping from unauthorized mutations. Use absolute child
paths, matching cleanup checks and fresh evidence identities. Record build
inputs including transitive packages, overlay hashes, binary SHA-256 at build
and transfer, logs and a final manifest. Verify cleanup.

**Stop on the first required FAIL or INCONCLUSIVE.** Preserve results, clean
up and return to the owner before any correction or retry. Missing controls,
skipped schedules and unproved synchronization cannot pass. Report each
criterion by platform and submit for independent review. No remediation,
Q03 preflight work, campaigns, workers, publication or issue changes are included.
