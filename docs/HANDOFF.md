# Current handoff — Remediation 005 accepted locally; primary implementation handoff to Codex

**I2 UNACCEPTED · M0 UNQUALIFIED.** On 19 December 2026 the owner accepted
[I2 Remediation 005 and Verification 002](evidence/i2-remediation-005-disposition.md)
within bounded implementation scope (Codex Independent Review 002: **PASS WITH NON-BLOCKING
OBSERVATIONS**), completing the authorized pre-Q02 engineering work under
[#23](https://github.com/admbahm/DryDock/issues/23) over committed Remediation 004 baseline
`381993d0f6e026738cec5c05a833669e838a8751` (`feat/i2-persistent-control-plane`, parent
`5102d99b7a88d806c5bd24af25f88aacdfae3c22`). The reviewed Remediation 005 implementation
candidate has diff SHA-256 `8fd9d14de3f5ad290fcfbe0ca30c3efaf5aade900f0a34c9a646b1218b7f86eb`
(`internal/storage/ownership.go` `1667f890...`, `internal/storage/ownership_test.go`
`28f69ee3...`). Once the separately authorized selective local closeout commit is created,
resolve it reproducibly with `git log -1 --format=%H -- docs/evidence/i2-remediation-005-disposition.md`.
No push or merge is authorized.

- **Remediation 004 — ACCEPTED WITHIN IMPLEMENTATION SCOPE** (`381993d0f6e026738cec5c05a833669e838a8751`,
  [disposition](evidence/i2-remediation-004-disposition.md)).
- **Remediation 005 — ACCEPTED WITHIN IMPLEMENTATION SCOPE**
  ([disposition](evidence/i2-remediation-005-disposition.md)).
- **Q01 — ACCEPTED** on `e1aa2fe` ([disposition](evidence/i2-linux-q01-001-disposition.md));
  #10 and #20 remain **CLOSED**. (Read-only check on 2026-12-19 observed #21 still **OPEN**
  despite accepted `e1aa2fe`; owner disposition pending.)
- **Q02 — SUSPENDED.** [Q02 macOS 001](evidence/i2-macos-q02-001/README.md) (**INCONCLUSIVE**)
  and [Q02 macOS 002](evidence/i2-macos-q02-002/README.md) (**FAIL**) remain immutable
  historical outcomes; `i2-macos-q02-003` remains **UNUSED**; **Schedule 5 — NO FORMAL
  QUALIFICATION RESULT**.
- **Open issues:** [#23](https://github.com/admbahm/DryDock/issues/23),
  [#22](https://github.com/admbahm/DryDock/issues/22),
  [#11](https://github.com/admbahm/DryDock/issues/11), and
  [#9](https://github.com/admbahm/DryDock/issues/9) remain **OPEN**.

## Primary implementation handoff (back to Codex)

Following this administrative closeout, primary implementation responsibility transitions
**back to Codex**, and **Antigravity resumes the independent reviewer role** for subsequent
Codex-authored implementation and evidence.

- **Ownership & sidecar baseline:** Alternative 3 ownership in `internal/storage/{open.go,ownership.go}`
  (`Open`/`OpenReadOnly` = read-only `mode=ro` observers; `OpenOwned` = sole init/write
  path; `OwnershipLease` `RWMutex` read guard across `withImmediateTx` through `conn.Close()`),
  plus Remediation 005 fail-closed diagnostic sidecar hardening (`ErrUnsafeDiagnosticSidecar`
  on symlinks, hard links `Nlink > 1`, ledger-inode aliases, and non-regular files; `sf.Chmod(0o600)`
  on verified descriptor; committed `OwnershipLease.Release()` lifecycle preserved unchanged).
- **Accepted implementation evidence & stopped historical attempts:**
  - Remediation 004: [Verification 003](evidence/i2-remediation-004-verification-003/README.md)
    accepted (manifest `99f3d83f...`, 89 entries); stopped
    [001](evidence/i2-remediation-004-verification-001/README.md) and
    [002](evidence/i2-remediation-004-verification-002/README.md) preserved immutable.
  - Remediation 005: [Verification 002](evidence/i2-remediation-005-verification-002/README.md)
    accepted (manifest `eb87111e...`, 65 entries; frozen `cd299a26...`, 10 entries; offline
    Linux amd64 cross-compile compile-only); stopped
    [001](evidence/i2-remediation-005-verification-001/README.md) (`INCONCLUSIVE` at sandbox
    `pgrep`, manifest `20584302...`) preserved immutable.
- **Tracked limitations & deferred non-blocking observations:**
  - Remediation 004: 11 incompatible historical assertions excluded (0 credit); Go 1.24.5
    private `"sql: database is closed"` wording (`ownership_test.go:959`); un-injected SQL
    rollback-command-failure branch (`open.go:470-478`, carried to Q04B #14); 12-path mutation
    inventory (3 direct observer-denial, 1 schema observation/init-prevention, 8 without
    individual direct observer-denial assertions).
  - Remediation 005: `OBS-01` (deferred test maintenance at `ownership_test.go:1570-1572`
    nil-`preFI` risk on `Lstat` error); `OBS-02` (future runner reconciliation to check exact
    command identities and 1:1 `processes.jsonl`/`executions.jsonl` correspondence); `OBS-03`
    (implementation verification != formal qualification); no Linux runtime verification;
    process-group cleanup scoped to recorded verification processes; single-host non-hostile-admin
    trust boundary unchanged.
- **Preservation:** All closed evidence directories (`m0-*`, `i2-review-preparation-001`,
  `i2-remediation-001`–`003`, `i2-independent-verification-003`, `i2-linux-q01-001`,
  `i2-macos-q02-001/002`, `i2-remediation-004-{local,verification-001..003}`,
  `i2-remediation-005-verification-001..002`), the reviewed
  [docs/i2-remediation-005-assignment.md](i2-remediation-005-assignment.md) (`abf81959...`),
  and the four pre-existing untracked Issue #1 files remain immutable and untouched.
- **Independent review boundary:** Antigravity may not independently accept its own
  administrative closeout edits; Codex reviews this closeout before owner commit authorization.
  Thereafter, Codex is the primary implementation agent and Antigravity is the independent
  reviewer (neither agent may self-accept its own changes). No standing agent permissions
  are added to `AGENTS.md`.
- **Issue closure boundaries:** `#22` (formal Q02 Schedules 1–3 + owner disposition); `#23`
  (formal Q02 Schedule 5 + owner disposition); `#11` (complete formal Q02 macOS + Linux +
  owner acceptance); `#9` (complete applicable I2 acceptance requirements).
- **Next bounded sequence (owner-reserved):** (1) Independent review by Codex of this
  Remediation 005 administrative closeout; (2) owner authorization for selective local
  Remediation 005 closeout commit and GitHub status comments (`#23`, `#11`, `#9`);
  (3) separate owner authorization for [Q02 harness preparation and macOS requalification](q02-assignment.md)
  (Schedules 1–5, unused packet `i2-macos-q02-003`) against the exact committed candidate
  incorporating Remediation 004 and Remediation 005; (4) separate authorization for Linux
  Q02, Q03 (#12), Q04A/B (#13/#14), Q05–Q09 (#15–#19), and I1/M0 (#3).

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
