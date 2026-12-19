# Q02 macOS 001 • INCONCLUSIVE at schedule 1

19 December 2026 UTC. Candidate `db741204176f5ef0f8bdec17152531152bf897b5`
differs from the accepted Q01 candidate only in documentation and evidence.
The owner authorized macOS Q02 with an immediate stop on FAIL or INCONCLUSIVE
and no retry. One execution occurred. No Linux access, changes to production
code, recovery actions, workers or later schedules.

## Result

The [frozen plan](plan.md) requires an ownership-specific rejection with valid
controls. The [test log](run.log) reports a Go test failure (exit 1) because
the required observation could not be made. The qualification verdict is
**INCONCLUSIVE**, with no demonstrated unauthorized commit.

1. Child 36966 opened the new v2 database writable and unleased on device
   16777234, inode 177685933. Parent 36965 then acquired ownership on the
   same file. SQLite 3.50.3 used WAL on macOS 27.2.1 arm64.
2. The owner admitted two queued tasks. Its control intent succeeded, leaving
   att-control ACTIVE and two active reservations. The owner confirmed its lease
   and signaled the child over a pipe. The child observed ownership before its
   single CommitIntent call for target.
3. SQLite returned extended code 2067 on idx_attempts_one_active. The parent
   still observed ownership and target QUEUED v1. Snapshots of the seven
   recorded tables compared equal. Main, WAL, SHM and diagnostic file hashes
   matched before and after. Integrity and foreign-key checks passed both times.
4. The child exited 0, the owner closed without error, the fixture directory
   was empty and no matching process remained. See [cleanup](execution.log).

## Interpretation and stop

My control occupied the one active attempt allowed across all tasks
(internal/storage/schema.go:118). The error matches the attempt insert path
(internal/storage/store.go:736–747). The pre-opened store appears to have
passed requireWritable (internal/storage/open.go:406–414), but the independent
uniqueness constraint prevented the attempted insert. The run cannot establish
whether a competing commit would succeed or be fenced with the slot free.

Schedules 2–5 and every Linux check remain unexecuted. I2 remains unaccepted
and M0 unqualified. Only with new owner approval, use a fresh identity and
an isolated matched control ledger. Verify zero active attempts on the target
before the contested call. Preserve all ownership and state assertions.

## Evidence

[Build](build.sh) and [launcher](execute.sh) ran via sh with w set to the
absolute scratch root and the packet in its packet subdirectory. The build
ran at the candidate repository root, offline. The temporary build directory
containing xcrun metadata was set aside and an empty private tmp directory
created before execution. The only overlay added a test file. The template
replaces absolute repository and packet paths, and build.log records the original
overlay digest. No binary was transferred. binary.sha256 identifies the retained
local executable. Verify source.sha256 from the candidate root and manifest.sha256
and frozen.sha256 from this directory. Do not rerun without authorization.
