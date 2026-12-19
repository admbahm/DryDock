# Linux Q01 001 • Controller ownership identity

**PASS on attempt 2, 19 December 2026 UTC. Ready for independent review.**
This record addresses #10 and the distinct-TMPDIR failure in #20. No issue disposition or I2 acceptance is implied.

## Candidate and conditions

The tracked tree was clean at e1aa2febc797aef74fac76afb4206423d926e2d7. Only AGENTS.md changed after f6873291465dbdcb04ff9cf59aa9c48def1cdaff. The original failing parent was 2228ca70c26f9e9cf4a7ed44f2d417c6bdd1fd53. We ran only corrected source. Both 003 evidence packet manifests verified locally. The 274 checkpoint entries matched using the parent for AGENTS.md. The reviewed list matched using the original failing parent for the nine administrative differences in identity.txt. See source.sha256 for repository-relative input hashes.

Existing strict SSH host trust, expected guest hostname and ordinary account checked. No hypervisor inspection. Ubuntu 24.04.5 LTS, Linux 6.8.0-149-generic x86_64, ext4 rw,relatime under /tmp, four CPUs, 3937436 kB memory, 48 GiB filesystem with 38 GiB free. Guest memory and root filesystem differed from historical estimates. Python 3.12.3 with assertions enabled. Go was absent from the noninteractive guest PATH. The guest ran a static binary built offline on macOS arm64 with Go 1.24.5, CGO disabled and modernc.org/sqlite v1.38.2. No guest installation or native Linux build. The same binary and pre-run plan hashes verified on both transfers.

## Attempts and findings

Attempt 1 was **INCONCLUSIVE**. The archived replay passed. My relative executable path failed at ownership_test.go:102 when the child changed directory before exec. The runner stopped, reported exit 1 and removed its temporary directory. See attempt-1.sh and attempt-1.log. The fresh second run changed only the executable invocation to an absolute path. No source, assertion, plan or binary changes. See run.sh and linux.log.

| Required observation in plan.md | Attempt 2 evidence | Result |
|---|---|---|
| Guest and input identity | Environment, three transfer digests and five expected tests checked before testing | PASS |
| Preserved coordinator | 10 ErrControllerOwned denials. One active writable owner, QUEUED v1, one event, unchanged main/WAL snapshots during each contest. Clean and post-SIGKILL reacquisition. Integrity and foreign keys OK | PASS |
| Permanent TestOwnershipIdentity | All 16 leaves passed across both temporary-root arrangements, absolute, relative, symbolic and cross-directory hard links and both termination modes. Lease and store exclusion, read-only observers, same-process contention, successor read and admission, integrity assertions passed | PASS |
| Both 003 probes | Intent, completion, SQLite checkpoint invocation, observer and contender descriptor closure, directory rejection and invalidation after replacement passed | PASS |
| Supplemental overlay | Ledger and diagnostic file mode 0600. Linux fdinfo showed advisory OFDLCK WRITE 0–0 on the same inode before and after TRUNCATE. WAL 173072 to 0 bytes, result (0,0,0), integrity passed | PASS |
| Cleanup | Both coordinator logs list reaped children including the intentional kill. No matching test processes or residual fixture directories reported. Both disposable directories removed. Second runner exit 0 | PASS |

The observed exclusion and recovery agree with the earlier macOS results. The old failing schedule was replayed on corrected Linux code. This does not establish the old revision failed on Linux. Advisory coordination assumes cooperating controllers. Hard links do not unify WAL names. No Q02 stale-writer, sidecar hard-link or live recovery fencing, Q03 preflight, Q07 full suite, power-loss or worker runtime claims. I2 remains unaccepted and M0 unqualified. Recommend independent review before owner disposition of #10 and #20 or Q02 authorization.

## Verification and reproduction

Run shasum -a 256 -c manifest.sha256 here and check source.sha256 from the candidate repository root. transfer.sha256 describes the ephemeral payload. The binary is excluded from this record.

For a separately authorized replay use a fresh absolute work directory exported as w. Copy the 003 remediation harness directory to $w/evidence, the 003 independent probe source from scratch/probe003/zz_independent_003_probe_test.go.txt to $w/probe.go.txt and this record's extra.go.txt and plan.md to $w. Run sh "$w/build.sh" from this candidate root with the recorded toolchain and cached modules. build.log replaces absolute local paths with placeholders. Compare the binary digest and investigate any differences before use. In the work directory copy transfer.sha256 and run.sh from this packet. The transport used the equivalent of the following with a separately verified destination. The guest runner removes only its own temporary directory.

    COPYFILE_DISABLE=1 tar -cf - q01.test plan.md transfer.sha256 evidence/run.py | ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o ConnectTimeout=8 -o ForwardAgent=no -o ClearAllForwardings=yes "$destination" "$(cat run.sh)" > linux.log 2>&1

Both logs retain benign tar warnings for ignored macOS extended attributes. All transferred file contents passed SHA-256 checks.
