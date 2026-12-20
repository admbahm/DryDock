# Linux Q02 · proposed qualification plan 001

**Design only · pending independent review and owner decision.** No Linux evidence identifier, harness, transfer or run is authorized. The next action is [Antigravity plan review](review-prompt.md). Review the [evidence contract](evidence.md), [case inventory](cases.json) and [input pins](inputs.sha256) together.

## What would qualify

Demonstrate the five [Q02 assignment](../q02-assignment.md) schedules under the same single-host, cooperative, non-hostile administrator boundary on one identified Linux configuration. The behavioral rules in the [approved checklist](../q02-macos-harness-r2/acceptance.md) and [evidence requirements](../q02-macos-review/evidence.md) carry forward. Replace only platform, build, transport and observation mechanics as specified here. Historical authorization and platform labels in those files do not carry over.

| Identity | Expected |
|---|---|
| Implementation | `ecfc0e5004d780156f4c25be1798c59a1641cd08` |
| Implementation tree | `cf0cef6039ac9cb0ff062deecfc6cd9eac29bc13` |
| Local administrative child | `1d986c5019a88cc60b31a583e6fc3b72ca669e85` |
| Administrative tree | `bc123b1597b6f91eee1fec3fbb3f0c4979ded1fd` |
| Administrative inventory | 118 paths, six status documents and 112 additions. No source change. |

Use the exact parent Git objects for the build inputs. Verify 57 candidate pins there. HANDOFF.md and decisions.md changed in the child. Never regenerate the parent list against the child. Verify all 21 source entries and exact internal Go membership at both revisions. Check inputs.sha256 relative to the administrative root and review.sha256 relative to this folder. Preserve the [accepted macOS disposition](../evidence/i2-macos-q02-003-disposition.md) and Q01 on its own candidate. Q02 supplies no Q03, Q07, power-loss, worker or I1/M0 credit.

## Proposed platform choices for owner review

- Target a single native Linux x86-64 guest with disposable local ext4 storage. [Q01](../evidence/i2-linux-q01-001-disposition.md) provides historical context only. No current host identity, resources, tool paths or capabilities are assumed. Select and authorize the exact endpoint separately.
- Prefer one offline Go 1.24.5 cross-build on the trusted preparation machine for linux/amd64, GOAMD64=v1, CGO disabled, cached modernc.org/sqlite v1.38.2. This avoids assuming Go exists on the guest. Execute the resulting binary only on the approved Linux guest. No emulation, alternate build, package install or dependency fetch. A build alone earns no Linux credit.
- The future overlay must map a single new Linux-selected test file in internal/storage, with no collision. Preserve r2 behavior including helpers, ordering and assertions. Replace macOS paths, platform guard, tool and mount discovery and APFS check. Use reviewed native Linux observation of kernel, process groups and fixture filesystem. Verify the Linux branch of databaseLock in internal/storage/ownership.go uses the same ledger byte and OFD queries/acquisition (36/37). Require actual held and free observations, no alternate lock protocol or diagnostic-sidecar authority.
- Require owner-approved isolated executable scratch, writable local fixture root, real hard-link support, exact process accounting and sufficient disk, memory, time and process limits. Freeze quantitative minimums, interpreter and tool requirements before preflight. Reject ambiguous mounts, network storage, overlay filesystems or unknown group visibility. No system changes to make a check pass.

## Separate gates

1. Independent read-only plan review and owner disposition. Confirm architecture, storage, build route, archive retention and cleanup constraints.
2. Separate owner authority for local harness preparation only. Freeze exact commands, paths or bounded substitutions, deadlines, expected names, hashes, overlay, launcher, transfer inventory, stop/cleanup protocol and independent reconciler. Obtain independent harness review. The macOS runner cannot be reused unchanged.
3. Separate owner approval for limited host contact and capability checks only. Bind actual machine, user, kernel, tools, filesystem, limits and cleanup support. Record approved facts. No test binary transfer or schedule. Resolve changes through review and owner approval.
4. Obtain explicit authorization before any build, transfer, fresh Linux identifier allocation or execution. Bind candidate, reviewed freeze, guest identity and authorized actions. Confirm unused destination before allocation. Transfer only the approved inputs after build identity checks. Do not launch until received hashes and actual runtime facts agree with the approved record.
5. One serial attempt under that authority only. Preserve stopped or complete evidence, independently reconcile, then seek owner disposition. No retries, host substitutions, issue closure or automatic next campaign.

Stop at the first required FAIL or INCONCLUSIVE, including preflight. Preserve the first result, collect available evidence and perform bounded cleanup only. Return to the owner before further action. Q01's one-time deviation grants no retry authority.
