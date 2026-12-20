# Linux Q02 Gate 5 qualification report

**Execution PASS, pending independent review and owner disposition.** One serial attempt i2-linux-q02-001 completed on 2026-12-20 UTC. No stop condition arose. No retry, rebuild, replacement transfer or further qualification occurred. The owner accepted both Gate 4 phases. Gate 4 dependency provenance, timestamp precision and review activity retain the accepted qualifications.

## Identities

| Object | Commit or SHA-256 |
|---|---|
| Implementation | ecfc0e5004d780156f4c25be1798c59a1641cd08 |
| Administrative child | 1d986c5019a88cc60b31a583e6fc3b72ca669e85 |
| Linux plan | a6b59db0e78dd53410061194c5a0031c6b1febaa06ddc388ca563819b0980b63 |
| Linux frozen harness | 2aa7912eaf70f04174c5f92f8f0adf83eea85f1475cd0178ab1bc951359cd741 |
| Gate 3 | 4a764c1c6ef55e98ca8bff0f99046af2c5cdef13725e371def7eb51fde4b1dad |
| Gate 4 | 4e94ddfe2d71ee147958018d016da44e9ff1fc0119527ca39993e1e8b6b7a198 |
| Build | 3480819c5db9f5c8e76cab3b620db88ffd88686a66a400264ddb6cf5096bb94a |
| storage.test | f519ddc3625df4061373b6a767ac39328060ec7c43d38ab4acd5da0b0774c355 |
| Guest manifest | d4773a9fbcf6c6b90a35824cccc4cbc6e24e0f9010d6ff117109c8816bef7176 |
| Return batch | cc80df1c9ac8521ec05bf5a238689be29ee66e04c8736f2b6497ff605f8d2ea0 |

The accompanying manifest.sha256 inventories this directory except itself. Its digest is supplied separately in the operator response.

## Prerequisites and execution

Local checks covered the implementation and administrative relationship, approved packages, prior records, clone and retained executable. Gate 4's 62 sealed entries exclude the dedicated checkout. The build manifest covers 18 entries. Before and after preservation logs matched the Gate 4 baseline, including 28 historical manifests covering 614 entries, both macOS freezes, accepted evidence and preservation pins. The A-01 index edit, local Linux packages and four unrelated untracked files remained intact.

Strict SSH trust and guest observations matched drydock-exec, adam UID 1000, Ubuntu 24.04.5, Linux 6.8.0-149-generic x86_64 and local ext4 mount ID 30. Resource, mount, permission and tool checks passed. The 16 staged files matched, including the 12,061,247-byte executable at mode 0700. Only package and work were present under the attempt root. No earlier launch was indicated within the reviewed staging controls.

The operator supplied guest approval and invoked the frozen guest launcher once. From 00:13:07 to 00:13:08 UTC at whole-second display precision, console PID 140419 parented launcher 140420 and the runner was 140421. Launcher elapsed about 1.517 s, SSH about 1.822 s. External exit was 0 with empty stderr. All five schedule commands returned 0 with matching executable identities before and after. Thirteen traces covered five parents and eight helpers. Seven helpers exited normally with status 0. The S4 wait record confirmed designated helper 140493 died by signal 9.

## Behavioral results

| Schedule | Parent PID | Passed | Snapshots | Equality pairs |
|---|---:|---:|---:|---:|
| S1 Preopened observers | 140423 | 2/2 | 10 | 2 |
| S2 Observer open overlap | 140436 | 2/2 | 14 | 6 |
| S3 Ownership transfer | 140449 | 4/4 | 16 | 6 |
| S4 Recovery | 140480 | 2/2 | 12 | 7 |
| S5 Diagnostic integrity | 140499 | 3/3 | 9 | 6 |
| Total | | 13/13 | 61 | 27 |

All 27 required comparisons matched. All snapshots covered 11 tables with successful integrity checks and no foreign-key violations. S4 includes 11 parent observations and one death-helper snapshot, bringing the 60 parent snapshots to 61.

1. **S1 PASS.** Same-process and separate-process preopened observers were denied protected mutations. Controls matched and the owner subsequently produced funded RUNNING version 2 state.
2. **S2 PASS.** Both PRECONNECT overlaps preserved owner task-new readback and the task-denied control. Denied admission left state unchanged.
3. **S3 PASS.** Release and Close each covered commit and rollback. Contender denials bracketed the synchronization observation of refused TryRLock or database closure with a live context. The transaction resolved as scheduled, the contender acquired ownership, stale writes were denied and successor admission succeeded. These observations establish the scheduled boundaries only.
4. **S4 PASS.** Live recovery was denied. Confirmed death produced BLOCKED version 3 with cleanup_required=1, one unresolved CLEANUP_OBLIGATION and one INTERRUPTED_WORK_BLOCKED event. INCONCLUSIVE was the expected stored attempt state. Two HELD_AMBIGUOUS reservations had no prior charge. Ordinary stale completion was denied. Late completion settled both reservations and charged one local attempt and seven worker wall seconds exactly once across the seven-account check. Verify consumption stayed zero. One LATE_OPERATION_COMPLETION_RECORDED event was present. Repetition returned AlreadyCompleted. Tasks, attempts, intents and findings remained unchanged during settlement. The synthetic obligation belongs to the fixture.
5. **S5 PASS.** Normal creation produced mode 0600. Sentinel and ledger alias cases yielded four expected unsafe rejections. Complete target and ledger triplets matched across checks. Three metadata records and subsequent legitimate ownership supported the assertions.

## Evidence and cleanup

- authorization.txt, guest-approval.json, before.log and after.log document authority and preservation.
- preflight, gate5, guest-inventory, retrieval and joined each have launch and exit JSON plus stdout and stderr. The guest inventory, retrieval-plan.json and return.batch bind one SFTP retrieval to 36 verified files including 31 guest manifest entries, the manifest and four outer records.
- i2-linux-q02-001/ contains the byte-matched build record, guest evidence, external records and transport.json. Inspect guest/S1.log through S5.log, executions.jsonl, processes.jsonl, trace files, cleanup.json and reconciliation.json. raw-audit.json records the local cross-check.
- Frozen guest teardown rehashed and removed the executable and removed disposable fixtures and work. Following verified retrieval and raw checks, local-before-removal.json and local-cleanup.json document rehash and removal of /private/tmp/drydock-q02-build-7a841f2c/storage.test and the empty work directory. Offline joined reconciliation exited 0 and requested independent review.
- Retain /Users/adam/Documents/ChatGPT/DryDockUpdate/linux-q02-gate4/checkout and the guest package, approval, evidence and outer records under /tmp/drydock-i2-linux-q02-001-79d310fe until separately authorized disposition. The local sealed evidence is preserved. Neither temporary binary remains available for later rehashing.

Scope is the approved Linux guest and schedules. No race-detector, Q07, power-loss or broader platform claim follows. Q01 and macOS 003 retain their accepted scopes. Linux Q02 awaits independent review and owner acceptance. I2 remains UNACCEPTED and M0 UNQUALIFIED. No project edits, GitHub changes or commits were made for Gate 5.
