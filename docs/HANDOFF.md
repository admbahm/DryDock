# Current handoff — Remediation 004 closed locally; Remediation 005 prepared before Q02

**I2 UNACCEPTED · M0 UNQUALIFIED.** On 19 December 2026 the owner accepted
[I2 Remediation 004 and Verification 003](evidence/i2-remediation-004-disposition.md)
within bounded implementation scope (Antigravity Review 003: **PASS**) and authorized
selective local closeout on `feat/i2-persistent-control-plane` over base
`5102d99b7a88d806c5bd24af25f88aacdfae3c22` (reviewed pre-administration implementation
diff SHA-256 `0b52ada8eebe6444f2ca4da64c0719ab29b3b78be2199870d5ed50b0f62bbf7b`, six
files under `internal/storage/`). Resolve the resulting local unpushed closeout commit
reproducibly with `git log -1 --format=%H -- docs/evidence/i2-remediation-004-disposition.md`.
No push or merge is authorized.

[Defect #22](https://github.com/admbahm/DryDock/issues/22),
[Q02 #11](https://github.com/admbahm/DryDock/issues/11), and
[tracker #9](https://github.com/admbahm/DryDock/issues/9) remain **OPEN**.
[Q02 macOS 001](evidence/i2-macos-q02-001/README.md) (**INCONCLUSIVE**) and
[Q02 macOS 002](evidence/i2-macos-q02-002/README.md) (**FAIL**) remain immutable
historical outcomes; formal Q02 remains **suspended** pending owner authorization.
[Q01 acceptance](evidence/i2-linux-q01-001-disposition.md) on `e1aa2fe` stands;
#10 and #20 remain **CLOSED**. (Note: read-only GitHub check on 2026-12-19 observed
#21 still **OPEN** despite accepted commit `e1aa2fe`; owner disposition pending.)

## Primary implementation handoff (Antigravity)

The owner transitioned primary implementation responsibility from Junie and Codex
to Antigravity starting with this administrative closeout.

- **Implementation baseline:** Alternative 3 ownership in `internal/storage/{open.go,ownership.go}`
  (`Open`/`OpenReadOnly` = read-only `mode=ro` observers; `OpenOwned` = sole init/write
  path; `OwnershipLease` `RWMutex` read guard across `withImmediateTx` through `conn.Close()`).
- **Accepted evidence:** [Verification 003](evidence/i2-remediation-004-verification-003/README.md)
  (macOS 27.2.1 arm64 APFS, Go 1.24.5; manifest `99f3d83f...`, 89 entries); stopped
  attempts [001](evidence/i2-remediation-004-verification-001/README.md) and
  [002](evidence/i2-remediation-004-verification-002/README.md) preserved separately.
- **Tracked limitations:** 11 incompatible historical assertions excluded with zero credit;
  Go 1.24.5 private `"sql: database is closed"` wording (`ownership_test.go:959`);
  un-injected SQL rollback-command-failure branch (`open.go:470-478`, carried to Q04B #14);
  mutation coverage across the 12 production write paths comprises three paths with direct
  observer-denial assertions (`AdmitContract`, `CommitIntent`, `ReconcileInterrupted`), one
  separately tested schema observation and initialization-prevention path (`ensureSchema`),
  and eight remaining paths without individual direct observer-denial assertions
  (`recordInspection` architecturally restricted via `OpenWithInspectionRecorder` plus 7
  shared-gate mutators); Linux confirmation and formal Q02 Schedules 1–5 outstanding.
- **Schedule 5 owner decision (Option B):** The owner selected pre-Q02 engineering
  disposition for the diagnostic sidecar hard-link concern via a separate bounded work
  package (**I2 Remediation 005 — Diagnostic Sidecar Integrity**, tracked in a dedicated
  GitHub issue and proposed in `docs/i2-remediation-005-assignment.md` outside the
  Remediation 004 closeout commit). Approved Schedule 5 criteria remain preserved unchanged,
  **no formal Schedule 5 qualification result has been established**, and Remediation 004
  acceptance is unaffected. Formal Q02 remains **SUSPENDED** pending Remediation 005.
- **Preservation:** All closed evidence directories (`m0-*`, `i2-review-preparation-001`,
  `i2-remediation-001`–`003`, `i2-independent-verification-003`, `i2-linux-q01-001`,
  `i2-macos-q02-001/002`, `i2-remediation-004-{local,verification-001..003}`) and the four
  pre-existing untracked Issue #1 files remain immutable and untouched.
- **Independent review boundary:** Antigravity may implement, test, document, and prepare
  evidence within explicitly authorized future assignments, but **must never independently
  accept its own future changes**. All future Antigravity implementation, test, or
  substantive doc changes require separate independent review or explicit owner review.
  Prior independent reviews of Junie's and Codex's work do not review Antigravity's own
  future edits. No standing agent permissions are added to `AGENTS.md`.
- **Next bounded sequence (owner-reserved):** (1) Independent review and owner disposition
  of the proposed **I2 Remediation 005 — Diagnostic Sidecar Integrity** assignment
  (prepared uncommitted after the Remediation 004 closeout commit); (2) separately
  authorized Remediation 005 implementation, verification, independent review, and local
  closeout commit; (3) separate owner authorization for
  [Q02 macOS requalification](q02-assignment.md) (Schedules 1–5, next unused packet
  `i2-macos-q02-003`) against the exact committed, reviewed candidate resulting from all
  applicable engineering work; (4) separate authorization for Linux Q02, Q03 (#12),
  Q04A/B (#13/#14), Q05–Q09 (#15–#19), and I1/M0 (#3).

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
