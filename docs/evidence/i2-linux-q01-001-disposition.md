# Linux Q01 001 review and owner disposition

On 19 December 2026 the owner accepted **PASS for Q01 only** on
`e1aa2febc797aef74fac76afb4206423d926e2d7`. This resolves the ownership
identity requirement [#10](https://github.com/admbahm/DryDock/issues/10)
and the distinct-TMPDIR defect [#20](https://github.com/admbahm/DryDock/issues/20)
for the tested cooperating processes. **I2 remains UNACCEPTED. M0 remains UNQUALIFIED.**

This administrative record summarizes Antigravity's *Independent Linux Q01
Verification Review 001* and the owner's response. The [original packet](i2-linux-q01-001/README.md)
retains its pre-review status, logs and wording. Its [manifest](i2-linux-q01-001/manifest.sha256)
has SHA-256 `cc8a8b8cc65197e99fedb42569a587268b8a517ae903691f202f506c71c8adf1`
and covers 12 files. The earlier [macOS review](i2-independent-verification-003/README.md)
and failing macOS reproduction on `2228ca7` remain separate historical records.

## Independent assessment

Antigravity returned **READY FOR OWNER DISPOSITION** after a read-only review
of the requirements, code, harnesses, source and execution records. It found
no implementation defect or need for another Q01 run. Antigravity did not
rebuild the executable or run Linux tests independently.

[Attempt 1](i2-linux-q01-001/attempt-1.log) remains **INCONCLUSIVE**.
The coordinator passed, then a relative path prevented the permanent test's
child from starting in another working directory. [Attempt 2](i2-linux-q01-001/linux.log)
used an absolute executable path in a fresh directory with unchanged binary,
plan and assertions. On Ubuntu 24.04.5, Linux 6.8.0-149-generic x86_64,
ext4, the corrected candidate passed all 10 synchronized contests and all
16 alias, temporary-root and termination combinations. Both 003 probes passed.
The tests covered legitimate writes, contention, observers, descriptor closes,
successor acquisition after close or SIGKILL, state readback and integrity.
Only the corrected candidate ran on Linux.

## Owner disposition of findings

| Finding | Decision and evidence boundary |
|---|---|
| F-01 · Major | The owner accepted the immediate rerun under the same identity as a **one-time procedural deviation**. The first result stands. Stop on any future required FAIL or INCONCLUSIVE, clean up, preserve evidence and return to the owner. A new attempt requires separate authorization and a fresh identity. |
| F-02 · Minor | The probe observed the same byte-zero OFD write-lock record **before and after** SQLite's TRUNCATE checkpoint. WAL size fell from 173,072 bytes to zero and the result was (0,0,0). The probe did not monitor continuity during the call. |
| F-03 · Minor | Accept the provenance limitation with the supplemental checks below. Future builds should log the executable digest at build time and cover all transitive internal inputs. |
| F-04 · Minor | The probe read the lease descriptor's fdinfo but did not independently match its device and inode to stat of the database path. Add that comparison in future Linux probes. |
| F-05 · Advisory | The first cleanup pattern could miss a relative invocation. Preserve that limitation. Use an absolute executable path and matching process checks in future runs. |

## Supplemental local provenance checks

At closeout the retained static Linux amd64 executable matched both the
[transfer SHA-256](i2-linux-q01-001/transfer.sha256) and the ELF BuildID in
[build.log](i2-linux-q01-001/build.log). The offline Go 1.24.5 build used
CGO_ENABLED=0 and modernc.org/sqlite v1.38.2. These checks connect the retained
file to both records after execution. They do not reproduce the build or supply
a contemporaneous build digest. No executable is included in the packet.

| Item | Observed value |
|---|---|
| q01.test SHA-256 | `da511a0172c6fb2973649ad2d679bc9f3a4b0b5cb50900936906752a67ea13de` |
| ELF BuildID (SHA-1) | `27b1e8aba12bceb53133fd623b955b1fa0ac082d` |
| internal/contract/contract.go SHA-256 | `5e113ba0e90944d1f8bb8fbb01d8e04e4e3acc24e835d9288cdaab25f812bfab` |
| internal/contract/validate.go SHA-256 | `4819e5cd64a3529266ff7214af073e6a7367071b1ffc4b93a9af9be89dbd3127` |

The last two hashes supplement the original source list using the tested commit.
Verify the packet from its directory and its source list from the candidate root.
Further work includes [Q02](../q02-assignment.md), Q03 and full Linux Q07
including race testing. No stale-writer, live recovery, WAL alias equivalence,
power-loss or worker isolation conclusion follows.
