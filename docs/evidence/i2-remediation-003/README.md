# I2 remediation 003 — ownership identity · 2026-12-13

**Local verification only. I2 UNACCEPTED.** [Defect #20](https://github.com/admbahm/DryDock/issues/20)
and [Q01 #10](https://github.com/admbahm/DryDock/issues/10) require independent review.
Branch `feat/i2-persistent-control-plane`, baseline
`2228ca70c26f9e9cf4a7ed44f2d417c6bdd1fd53` plus the two uncommitted files
in [implementation.patch](implementation.patch). The [candidate list](candidate.sha256)
covers the 231 tracked paths as tested plus the new permanent test, relative to
the repository root. This record has its own directory-relative manifest.
See [integrity](integrity.txt) for exact deltas and exclusions.

## Requirement and design

The AcquireControllerOwnership and OpenOwned contracts require one authoritative
lease per database inode across aliases. See [I2 transactions and B3/B8](../../work-package-i2.md#transactions-and-recovery-semantics)
and [DD-E01/05/10](../../requirements-2026-12-08.md). The historical numbered
ownership amendment remains unavailable. No requirement was changed.

The old device/inode filename was relative to the process temporary root.
Two valid roots could select different lock files. A pathname-local sidecar
would also diverge for hard links. The corrected code holds a nonblocking
open-file-description write lock on byte zero of the database descriptor
until close or process death. The kernel resolves aliases to the same inode.
The lock writes no bytes and does not use a lock directory. SQLite's main
locking range starts at 0x40000000 in the pinned driver. Ownership checks
use F_OFD_GETLK on the same range. Unsupported locking fails closed.
Cooperating processes must all use this protocol. Do not mix 002 and 003
controllers on a live ledger. Stop prior owners before any authorized upgrade.

## Local trace

macOS 27.2.1 (26B131), Darwin 27.2.0, Go 1.24.5 darwin/arm64,
modernc.org/sqlite v1.38.2. Offline cached modules, temporary build cache,
disposable databases and synchronized trusted test processes only.

| Obligation | Evidence and disposition |
| --- | --- |
| Reproduce #20 | [Before](baseline-run.txt), exit 1. Two writable active sessions on one inode with distinct temporary roots. Shared-root controls passed. |
| Reject the original schedule | [After](results/q01.log), exit 0. Exact archived Go overlay and Python coordinator. Shared and distinct temporary roots, absolute, relative, symlink and hard-link cases passed. Main and WAL comparisons passed. |
| Permanent regression | [TestOwnershipIdentity](../../../internal/storage/ownership_test.go) exercises both AcquireControllerOwnership and OpenOwned for each alias and root, including hard links across directories. [Current run](results/current.log) passed all 16 combinations across normal release and SIGKILL. Additional assertions cover same-process exclusion, observer mode, legitimate admission, state readback, integrity and foreign keys. |
| Regression checks | Current contract/storage/controller suites, 19 adjusted independent cases and four earlier probes passed. The eight unchanged legacy fixture incompatibilities retain their 002 disposition. The adjusted overlay is separate. |
| Concurrency | [Race](results/race.log) passed all three packages. [Repeated runs](results/repeat.log) passed 20 times each for ownership identity, second-controller rejection, adjusted independent concurrent handles and competing late accounting. |
| Tool checks | Vet for storage and controller passed. Linux/amd64 storage tests compiled only. Formatting and tracked diff checks passed. |

All final verification commands and exits are in [results/exits.tsv](results/exits.tsv)
and [verify.sh](verify.sh). The initial baseline build failed to access the
default Go cache (before-build.txt, home prefix redacted, before.exit 1).
No test ran in that attempt. The same archived build with GOCACHE under
the temporary work directory succeeded (baseline-build.txt, exit 0).
The development checks used go test -count=1 -v with -run
'TestB8Persistence|TestAmendment2' on storage and controller, then -run
'^TestOwnershipIdentity$' on storage before adding same-process checks.
See design-test and ownership-first logs and exit files. The final results
supersede these intermediate checks. All temporary Q01 children exited or
were reaped after the controlled signal. The harness removed fixture state.

## Independent replay under separate authorization

Use separate disposable copies of the baseline and the corrected source.
Check the original snapshot against its 002 list before applying the patch.
Validate this packet from its directory with `shasum -a 256 -c manifest.sha256`.
Check corrected source from repository root with
`shasum -a 256 -c docs/evidence/i2-remediation-003/candidate.sha256`.
For each run set and export w to a fresh absolute temporary directory.
Copy this packet's harness directory to "$w/evidence". These three original
source files were verified byte for byte against the preserved Q01 archive.
Use Python 3 with assertions enabled and cached Go dependencies.

- Clean baseline only, from its repository root, run
  `GOCACHE="$w/cache" sh "$w/evidence/build.sh"` followed by
  `python3 -u "$w/evidence/run.py"`. Require the specific simultaneous-owner
  observation. A setup error cannot reproduce the finding.
- Corrected tree, from its repository root, run `sh /path/to/packet/verify.sh`.
  This rebuilds against the changed files with a fresh overlay because the
  original build script intentionally accepts only clean baseline source.
  The probe and coordinator remain unchanged. Retain results in a new record.

## Limits and remaining gates

The owner contract applies to cooperating processes on a supported local
filesystem. Verify the OFD commands, file permissions, interaction with
SQLite's own process-scoped locks on unrelated descriptor closes, and exact
Linux kernel/filesystem behavior independently. A hard-link alias shares
the ownership lock but does not unify SQLite WAL sidecar names.

**Q02 remains open.** Open samples ownership when selecting observer mode.
A store with a lease checks Active before mutation. Previously writable
unleased handles do not acquire retroactive fencing. The diagnostic sidecar
hard-link concern also remains outside #20. **Q03 remains open.** Preflight
still precedes ownership in OpenOwned. A descriptor-bound lease does not
make the main/WAL copy atomic or prevent replacement between preflight and
SQLite open. No dedicated Q02/Q03 attempts or new incident findings here.
No proof of Linux behavior, power loss, complete B1–B9 or I2 acceptance.
