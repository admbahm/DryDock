# Q02 macOS 003 · owner disposition

**ACCEPTED · PASS on macOS only.** The owner accepted all five schedules and 13 subtests after [Antigravity Independent Qualification Evidence Review 001](i2-macos-q02-003-review-001.txt) and Codex's follow-up. The review reported PASS and no findings. Codex executed one authorized attempt on 2026-12-19. No retry occurred. The reviewer’s initial external-record inspection error was outside qualification. The external launcher exited 0 with empty stderr.

## Identity and preservation

| Record | Identity |
|---|---|
| Tested implementation | `ecfc0e5004d780156f4c25be1798c59a1641cd08`, tree `cf0cef6039ac9cb0ff062deecfc6cd9eac29bc13` |
| [Approved Revision 002](../q02-macos-harness-r2/frozen.sha256) | `0224138bbebe0600e798dfee9272d9a55863d4d34492318d4dc76bc9a673a4b0` |
| [Packet](i2-macos-q02-003/manifest.sha256) · 59 entries | `116511f087604ad3ee4a662b73fdad2fb32c6aac10ba8b6ff8b100fc50f872df` |
| [External records](i2-macos-q02-003-external/manifest.sha256) · 9 entries | `ee76c257122f4de3565c7d96f90b4058cf9f317e974e66615cfe3fbe60f02628` |
| [Temporary binary](i2-macos-q02-003/binary.json) | `75f928780d0cda8b8f6a6f773a0941d039e7584936cbb07b8fd0601bc2c52a43` |

The external directory is a byte-preserved copy. Original launcher paths refer to the execution workspace. Verify each seal relative to its own directory. The [plan](../q02-macos-review/review.sha256), [first freeze](../q02-macos-harness/frozen.sha256), revised freeze and packet retain their historical instructions and pre-run status. No new authorization follows from those copies.

This administrative commit has the tested candidate as its sole parent. Resolve it with `git log -1 --diff-filter=A --format=%H -- docs/evidence/i2-macos-q02-003-disposition.md`. Verify candidate.sha256 against blobs at that parent, including the pre-closeout HANDOFF and decisions. The status edits are outside the qualification boundary. The 21 source pins remain unchanged. The preservation list also references four local Issue #1 files excluded from version control.

## Evidence adjudication

macOS 27.2.1 arm64, local APFS, Go 1.24.5, CGO disabled, offline modernc.org/sqlite v1.38.2. The [executions](i2-macos-q02-003/executions.jsonl) match all 14 commands and recorded binary digests across five schedules. Seven helpers exited normally and one designated death wait recorded signal 9. [Cleanup](i2-macos-q02-003/cleanup.json) confirmed empty fixtures, no remaining groups and scratch removal. The review reconciled 61 snapshots of 11 tables, integrity and foreign-key checks and 27 equality pairs.

| Accepted schedule | Evidence and boundary |
|---|---|
| [S1](i2-macos-q02-003/S1.log) · 2/2 | Both pre-opened observers denied, matched controls and legitimate owner writes succeeded. |
| [S2](i2-macos-q02-003/S2.log) · 2/2 | Both overlap cases observed owner admission, observer readback and denial without protected mutation. |
| [S3](i2-macos-q02-003/S3.log) · 4/4 | Release and close crossed commit and rollback. Contention probes, stale denial and successor admission matched expectations. Probes establish sampled observations only. |
| [S4](i2-macos-q02-003/S4.log) · 2/2 | Live recovery denied. Confirmed death yielded BLOCKED v3 and an INCONCLUSIVE domain attempt. Two ambiguous reservations had no prior charge. Late settlement charged one attempt and seven worker seconds once. Repeat snapshots were equal. |
| [S5](i2-macos-q02-003/S5.log) · 3/3 | Fresh 0600 metadata valid. Both APIs rejected both linked fixtures with target and ledger records preserved. Legitimate reacquisition succeeded. Existing-file tightening remains separate remediation evidence. |

## Accepted limits and remaining gates

Preserve the [original review](i2-macos-q02-003-review-001.txt) verbatim with these reporting qualifications. Race-detector qualification was **not performed**. No race warning was observed. The recording_errors field belongs to the execution ledger. Both ledgers agree on shared fields. Scratch cleanup removed the binary as designed. Provenance rests on source, overlay, module, build and before/after records. Exceptional C-01 interruption, timeout and survivor cleanup paths were not exercised.

Q01 remains ACCEPTED. [macOS 001 and 002](i2-macos-q02-disposition.md) remain INCONCLUSIVE and FAIL respectively. Linux Q02 remains outstanding. Keep #22 (S1–3), #23 (S5), #11 (full Q02) and #9 (remaining I2 gates) open. Q07 is separate. I2 UNACCEPTED · M0 UNQUALIFIED. Only local Linux plan and evidence design is authorized.
