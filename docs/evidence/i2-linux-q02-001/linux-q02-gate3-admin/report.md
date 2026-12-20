# DryDock Linux Q02 Gate 3 · December 19, 2026 UTC

**PASS for observed environment and capability checks, pending independent review and owner disposition.** No Linux behavioral result. The owner authorized one bounded session on the previous Q01 guest. Gate 2 accepted with LH-01 through LH-03. No clone, build, guest file upload, qualification schedule, Linux evidence identifier or configuration change. Gates 4 and 5 remain reserved.

## Identity and checks

Implementation ecfc0e5004d780156f4c25be1798c59a1641cd08. Administrative HEAD 1d986c5019a88cc60b31a583e6fc3b72ca669e85. Plan a6b59db0e78dd53410061194c5a0031c6b1febaa06ddc388ca563819b0980b63. Harness 2aa7912eaf70f04174c5f92f8f0adf83eea85f1475cd0178ab1bc951359cd741. baseline.log and after.log agreed byte for byte. Parent and administrative pins, A-01 only tracked edit, approved packages and 28 historical lists (614 entries) verified. Local scratch /private/tmp had 356352000000 free bytes (floor 4 GiB), Python 3.14.6.

Existing strict SSH host trust and ordinary Q01 account adam UID 1000, drydock-exec, Ubuntu 24.04.5 LTS, Linux 6.8.0-149-generic x86_64 matched the intended guest. Guest identity is based on the Q01 SSH trust boundary and guest observations. No hypervisor, physical CPU or independent VM-number attestation. One SSH invocation 23:21:47.580818 to 23:21:48.189599 UTC, exit 0, empty stderr. The isolated interpreter received console commands inline. No harness or binary was sent. All 38 guest record timestamps fell within the outer interval. This does not establish clock synchronization. All 20 recorded observation commands exited 0 inside 15 seconds.

| Check | Observed | Required |
|---|---|---|
| CPU | 4 online, affinity 4, no finite quota observed | 2 |
| Available memory | 3264479232 bytes | 1 GiB |
| Space | 40457695232 bytes | 512 MiB |
| Free inodes | 3073033 | 1024 |
| Soft open files | 1024 | 256 |
| Process headroom | 20698 minimum across sampled limits | 64 |
| Interpreter | /usr/bin/python3 3.12.3 | 3.11+ |

The three proposed distinct future subdirectories share /tmp. Capacity is shared, not additive. The opened directory's mount ID 30 matched device 252:0 and the local block device, writable ext4 without noexec. See guest.jsonl mount record for the exact line. Python SHA-256 and required tool paths were observed. The two temporary names reported 64512:2228228:2, both were unlinked and the empty private directory was removed and confirmed absent. The inert /bin/cat group 139955 was present, its leader returned 0 after EOF and the post-wait probe returned ESRCH. No timeout or unexpected cleanup event occurred.

## Boundaries

No measured threshold shortfall or Q01 identity discrepancy. Capacity, cgroups and mount records are point-in-time samples. Process headroom is a derived estimate, not a stress test. The future paths do not yet exist. Reconfirm actual mount IDs, options, guest identity, effective limits and executable identity under the approved launch permissions before use. No proof of native artifact launch, OFD behavior, transport or Linux Q02. LH-01 still needs a clean named-branch clone before build. LH-02 uses cases.json. Repeat LH-03 preservation checks around future activity. Keep Q01 and macOS 003 accepted within scope, I2 unaccepted and M0 unqualified.
