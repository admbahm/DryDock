# Current handoff — Antigravity review of I2 remediation 002

**I2 UNACCEPTED. M0/Linux UNQUALIFIED. Stop at the owner review gate.**
Branch `feat/i2-persistent-control-plane`, base
`e44f9bd17ffdc4761c0c7a0312a627b1418e8bb3` plus unstaged and untracked
candidate files. HEAD alone omits both remediation rounds.

## Review packet

1. Verify the [candidate](evidence/i2-remediation-002/candidate.sha256) and
   [packet](evidence/i2-remediation-002/manifest.sha256) using
   [development instructions](development.md#i2-independent-verification).
   Compare [status](evidence/i2-remediation-002/working-tree.txt). Exclude only
   the four unrelated files identified in the packet, plus hash-list self references.
2. Read the unchanged [PRD](DryDock_PRD_v0.1.1.docx), [revision 4 including
   DD-E09 and DD-E10](requirements-2026-12-08.md), [decisions](decisions.md)
   and [B1–B9](work-package-i2.md). Explicit amendments control their deltas.
   Current v2 only. Preserve unsupported ledgers. Migration and export deferred.
3. Compare [Antigravity's 001 report](evidence/i2-remediation-002/original/i2-independent-review.md)
   with the [002 trace and local observations](evidence/i2-remediation-002/README.md).
   The earlier five passed independent tested paths on 001 only. Recheck F-1
   through F-3 and regressions independently on 002 when authorized. Investigate
   all eight unchanged suite failures and assess the separate adjusted fixtures.
4. Preserve fresh evidence outside closed records. Report expected versus
   observed behavior, tests, environment, coverage gaps and disposition by
   requirement. Stop for owner approval. No fixes, database reset, migration,
   worker, campaign, provider, publication, commit, push, merge or tag authority
   follows from this handoff.

## Outstanding limits

- Earlier static ownership concerns were outside five-defect remediation: writable
  handles opened before lease acquisition, TMPDIR/path lock identity, and a
  diagnostic-sidecar hard-link truncation scenario. Direct storage admission of
  caller-constructed ParsedContract values and capability/trusted-profile binding
  also remain outside this disposition. These are prior suspicions, not newly
  reproduced failures on this candidate.
- The complete B1–B9 acceptance coverage is not established by suite names: effective
  schema constraints, disk-full/commit faults, some recovery/provenance assertions
  and other earlier review gaps require independent assessment. No power-loss
  durability or full PRD release-gate proof is claimed.
- Linux runtime qualification, actual independent candidate inspection, workers,
  providers and human acceptance remain later gates. No live host/provider/GitHub
  state was queried here. The original separate I2 authorization/numbered ownership
  amendment remains unavailable; it was not reconstructed from source comments.
- The historical Issue #1 transfer-overwrite uncertainty remains unresolved.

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
