# Current handoff — Q02 suspended, Remediation 004 awaits authorization

**I2 UNACCEPTED · M0 UNQUALIFIED.** [Defect #22](https://github.com/admbahm/DryDock/issues/22)
blocks [Q02 #11](https://github.com/admbahm/DryDock/issues/11) and
[tracker #9](https://github.com/admbahm/DryDock/issues/9). The owner accepted
[Antigravity's review and the two macOS outcomes](evidence/i2-macos-q02-disposition.md)
on 19 December 2026. The tested candidate was `db741204176f5ef0f8bdec17152531152bf897b5`.
001 remains INCONCLUSIVE. 002 failed schedule 1 when a previously opened
unleased store committed a protected write during ownership. F-01 is a BLOCKER.
F-02 is MAJOR and its additional paths need verification. Schedules 2–5 and
Linux Q02 have not run. Q03 remains separate.

## Next decision

Review the [Junie assignment](i2-remediation-004-assignment.md) against
[Alternative 3](decisions.md#i2-remediation-004). The approved direction requires
explicit ownership for initialization and protected writes through transaction
resolution. Implementation and regression execution await separate approval.
Do not resume [Q02](q02-assignment.md) until independent review and owner
authorization. Stop on the first required FAIL or INCONCLUSIVE, clean up and
return to the owner before any correction or retry.

The local administrative checkpoint on `feat/i2-persistent-control-plane`
adds evidence and documentation only. Confirm its SHA with #11. Preserve the
four unrelated untracked investigation files listed below. The owner’s
[Q01 acceptance](evidence/i2-linux-q01-001-disposition.md) for lease identity
on `e1aa2fe` stands. #10 and #20 remain closed. The earlier macOS failure
on `2228ca7` and the one-time Linux Q01 rerun exception remain historical.

## Linux control-plane environment

The dedicated Foundry guest identified historically as Proxmox VM 204
(`drydock-exec`, SSH endpoint `adam@192.168.50.99`) reported Ubuntu 24.04.5,
kernel 6.8.0-149-generic x86_64, ext4, four CPUs, 3,937,436 kB memory and a
48 GiB root filesystem during Q01. These guest observations differ from the
historical 8 GB / 100 GB plan. Go was absent from the noninteractive SSH PATH.
The guest executed a static cross-build. Recheck identity, capacity, filesystem,
toolchain and candidate before any separately authorized run. Keep [Q07](https://github.com/admbahm/DryDock/issues/17)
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
