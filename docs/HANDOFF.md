# Current handoff — I2 remediation 003 checkpoint

**I2 UNACCEPTED · M0 UNQUALIFIED.** Antigravity recommends **READY FOR
REMAINING QUALIFICATION** on the [reviewed 003 source](evidence/i2-independent-verification-003/README.md).
The local checkpoint on `feat/i2-persistent-control-plane` is the direct child of
`2228ca70c26f9e9cf4a7ed44f2d417c6bdd1fd53` containing this record. Confirm its
SHA against [tracker #9](https://github.com/admbahm/DryDock/issues/9) before use.

[Q01 #10](https://github.com/admbahm/DryDock/issues/10) and
[defect #20](https://github.com/admbahm/DryDock/issues/20) stay open. The
original distinct-TMPDIR failure is preserved. Antigravity verified the
correction on darwin/arm64. Linux OFD exclusion, descriptor lifetime, alias
handling, process death and SQLite interaction still need runtime evidence.

## Next proposed unit — Q02

Follow Qualification Planning 001 and [issue #11](https://github.com/admbahm/DryDock/issues/11).
The owner must authorize execution and disposition the pending Linux dependency.
On disposable state, use synchronized trusted processes to check a writer opened
before ownership, acquisition during Open, stale writes after release, live-work
recovery fencing and diagnostic sidecar hard links. Include legitimate owner
writes and successor recovery after process death. Record lease history,
interleavings, ledger changes and integrity. Stop on unauthorized writes,
premature recovery or damage. Preserve new evidence separately and return to
the owner. Q03 preflight consistency is a separate unit. No Q02 run or host
contact was authorized for this checkpoint.

## Intended Linux control-plane environment

The owner identified a dedicated VM on Foundry. Historical configuration was
Proxmox VM 204, `drydock-exec`, SSH endpoint `adam@192.168.50.99`, Ubuntu
24.04 LTS, 4 vCPU, 8 GB RAM and 100 GB storage. Availability, power state,
identity and configuration are unverified. Before any separately authorized
Linux checks, verify the endpoint, guest, kernel, filesystem and mount options,
capacity, toolchain and candidate. Keep [Q07](https://github.com/admbahm/DryDock/issues/17)
separate from [I1/M0 runtime qualification](https://github.com/admbahm/DryDock/issues/3).
No worker, provider, campaign, remediation, integration or publication authority
follows from this record.

Remaining limits include B8 disk-full and commit faults, residual B1–B9
coverage, admission trust and the missing original numbered ownership amendment.
Power-loss proof remains unestablished and deferral is proposed. The historical
Issue #1 transfer uncertainty remains open.

# Historical handoff — December 8 baseline

## State and authority — 2026-12-08 baseline closeout

M0 runtime **UNQUALIFIED**; M1 **NOT STARTED** until explicitly authorized.
The operator reports independent review READY FOR HUMAN APPROVAL with zero blocking
and eight non-blocking findings, and directed the amendments recorded here. The
separate review report/development log was not retrieved. The operator subsequently
authorized baseline verification, selective documentation staging and one local
commit, with no push. No code, installs, campaigns, providers or production access
are authorized. Older publication permissions are not standing authority.

[Requirements revision 2](requirements-2026-12-08.md) permits separately authorized
isolated I2 development before I1 qualification completes. It does not authorize
I2 now. Worker execution (including fake workers) requires qualified runtime and
explicit execution authorization; live providers and production effects have
separate authorization boundaries. Existing qualification/release gates remain.

## Baseline and reviewable changes

Local branch `main`; parent baseline `3b11ac0`. Resolve the closeout commit with
`git log -1 --format=%H -- docs/HANDOFF.md`; its message is
`docs: establish commercial requirements and reference workload`.
Runtime still exposes prerequisite reporting only. The incremental
remediation updates requirements, decisions, roadmap, traceability, reference
contract, guidance and this handoff, and adds independently scoped proposals:

- [A — I1 qualification](work-package-i1.md): candidate host/runtime, numeric limits,
  per-probe thresholds, transfer ownership, cleanup and evidence. New reviewed
  runner/image pins and host confirmation are still required; no campaign launched.
- [B — I2 isolated control plane](work-package-i2.md): contract/SQLite/transaction/
  ledger/budget invariants, deterministic recovery tests, shared interfaces and
  merge boundaries. No worker/provider path or provider cooldown/negative-cache work.

Timeout-parser is Python per original PRD; its profile alone may satisfy I4/I5 fake
proof. The original bug-fix, missing-test and refactor evaluation fixtures remain
explicitly deferred to M4 coverage. ClassicalRemediate is a separate target whose
identity/validation rules stay in external profiles, not DryDock business logic.
All-or-nothing malformed batches are accepted: report every invalid ordinal in
ascending order; duplicate source occurrences are valid; reimport adds no already
committed occurrences. Schema, bytes, expected results and argv still need review.
Reported 2,960 records and zero probe errors remain assertions; inputs were not read.

## Evidence and unresolved incident

Historical m0-001–004 remain INCONCLUSIVE; e8a097595a56 supports its bounded
cancellation regression only. The [Issue #1 transfer incident](investigations/issue-1/README.md#remote-transfer-exception)
remains unresolved: mistaken generic /tmp transfer may have overwritten earlier
files whose contents cannot be reconstructed. Authorized hash-guarded cleanup
and absence checks do not establish no overwrite. Preserve that uncertainty.
[Issue-to-increment mappings](roadmap.md#existing-issue-mapping-and-unresolved-evidence)
are restored without asserting current GitHub status; no remote query/write occurred.

Closeout checked DD-E01–DD-E08 against the supplied source and each enumerated
operator review amendment against the final documents. All listed corrections are
addressed. The original eight-item independent report was not supplied, so its
full finding count cannot be independently reconciled. Historical manifests and
82 protected-file hashes passed verification; tracked specimens/PRD also match
the parent Git objects. Local links/anchors and diff whitespace are checked before
commit. No Go/Python test suite, build or campaign ran; these are documentation
and integrity checks, not runtime qualification or acceptance evidence.

## Next action and expected tree

The documentation baseline is authorized for local commit only. Next, resolve I1 host,
runner/image pins, endpoints and campaign authorization; independently review and
explicitly authorize I2/M1 scope/dependency pin before implementation. Neither
package is authorized for execution yet. I3 requires both I1 qualification for the
actual worker image/profile and I2 control-plane proof. See proposal acceptance
tests and traceability; GitHub remains the actionable backlog.

Expected tree after closeout: the thirteen intended documentation files committed,
no tracked changes, no new branch or dependency change, and only these four
pre-existing files untracked, untouched and unstaged:

- `docs/investigations/issue-1/independent-local-pipe.json`
- `docs/investigations/issue-1/local-pipe.json`
- `docs/investigations/issue-1/local-pipe.py`
- `tools/m0probe/reproduce_backpressure.py`
