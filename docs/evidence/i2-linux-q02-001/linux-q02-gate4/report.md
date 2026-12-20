# DryDock Linux Q02 · Gate 4

**Build and receipt checks passed. Independent review and owner disposition pending.** Attempt i2-linux-q02-001 is reserved and has one build. No Linux test or harness launch. No behavioral credit. Gate 5 requires separate release.

## Scope and integrity

- Owner accepted Gate 3 seal 4a764c1c6ef55e98ca8bff0f99046af2c5cdef13725e371def7eb51fde4b1dad and authorized one build with conditional transfer only. Plan a6b59db0e78dd53410061194c5a0031c6b1febaa06ddc388ca563819b0980b63, harness 2aa7912eaf70f04174c5f92f8f0adf83eea85f1475cd0178ab1bc951359cd741.
- Implementation ecfc0e5004d780156f4c25be1798c59a1641cd08, administrative HEAD 1d986c5019a88cc60b31a583e6fc3b72ca669e85 on feat/i2-persistent-control-plane. The dedicated local clone is separate from the original repository. Git emitted a Darwin temporary-directory warning and used /tmp during cloning. Exit 0, verified named branch, exact tree, source pins and clean tracked status. A-01 stays in the original repository. No alternate build tool or guest was used.
- before.log, after-build.log and after-receipt.log matched. Each check included 28 historical lists with 614 entries and original-focused mapping, both macOS freezes and accepted records, the administrative inventory, source identifiers and A-01. Gate 3 and the approved plan and harness retained their seals.
- Local executable paths and digests are in local-tools.json. Guest tool identities are in guest-preflight.out. Wrapper and child identifiers are separate in the outer records. See phase4a.json for launcher and runner roles. Scripts and recorded commands are evidence only. Do not replay.

## Mandatory checkpoint

The clean checkout supplied parent Git blobs. One test-only overlay and offline Go 1.24.5 generated a Linux amd64 v1 executable with CGO disabled. All six commands completed and reconciled. Nine external module sums matched go.sum, including modernc.org/sqlite v1.38.2. Scratch removed, executable retained by design. Build seal 3480819c5db9f5c8e76cab3b620db88ffd88686a66a400264ddb6cf5096bb94a covers 18 entries. The separate phase4a.sha256 binds the local checkpoint before guest contact.

storage.test is 12,061,247 bytes, mode 0700, SHA-256 f519ddc3625df4061373b6a767ac39328060ec7c43d38ab4acd5da0b0774c355. The ELF64 x86-64 executable header and load segments passed the static profile, including absence of PT_INTERP and PT_DYNAMIC. No execution was used to establish format.

## Dispatch and receipt

Guest reconfirmed drydock-exec, UID 1000, Linux 6.8.0-149-generic x86_64, Python 3.12.3 and shared local ext4 mount 30. Memory, affinity, process limits, open files, free space and inodes met thresholds. Same SSH trust boundary as Gate 3. Remote root absent before the single batch. Membership and local shasum were frozen in dispatch.json and outbound.sha256. One SFTP batch created private staging directories, set modes only within those new directories and sent 15 package files and one executable. A read-only receipt session matched all names, file types, ownership, links and SHA-256 values using guest sha256sum. See receipt.out and transfer.out. No guest script file outside the approved package was uploaded.

## Retention

Keep /private/tmp/drydock-q02-build-7a841f2c/storage.test, /Users/adam/Documents/ChatGPT/DryDockUpdate/linux-q02-gate4/checkout and guest /tmp/drydock-i2-linux-q02-001-79d310fe/package and /tmp/drydock-i2-linux-q02-001-79d310fe/work/storage.test pending owner direction. Temporary storage can expire. Reconfirm digests, mount identity and permissions before any later use. Do not rebuild or retransfer on drift. No guest approval, fixture or schedule output was created. Gate 4 receipt is distinct from the final transport.json, which requires future guest evidence retrieval, local removal and cleanup proof. Preserve evidence before any authorized disposal. No current approval for Gate 5, cleanup of retained artifacts or issue changes.

The outer manifest covers the Gate 4 records relative to this directory, excluding itself and the dedicated checkout tree. The clone is a working copy, verified separately by Git. The temporary binary is outside the evidence directory. phase4a.sha256 and outbound.sha256 are earlier subset seals. Keep this record unchanged and use a separate review root for any later combined reconciliation. Q01 and macOS 003 remain accepted within scope. I2 UNACCEPTED · M0 UNQUALIFIED.
