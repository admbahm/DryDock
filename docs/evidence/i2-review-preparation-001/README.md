# I2 independent review preparation 001

Documentation reconciliation and integrity record for Antigravity, 2026-12-13.
**I2 UNACCEPTED; M0/Linux runtime UNQUALIFIED.** No implementation iteration or
runtime verification occurred here. Start at [HANDOFF](../../HANDOFF.md).

## Candidate identity and coverage

Base/unchanged HEAD: `e44f9bd17ffdc4761c0c7a0312a627b1418e8bb3`.
Branch: `feat/i2-persistent-control-plane`. Review the base plus complete uncommitted
working tree. `candidate.json` records modified/new paths, phase attribution and
manifest coverage. `working-tree.txt` records exact Git status;
`tracked-changes.patch` records tracked changes against the base (new files must
also be supplied). No commit, staging, push, merge or tag was performed.

`candidate.sha256` uses repository-root-relative paths and covers all tracked
files plus candidate untracked files, including prior evidence and current docs.
The four pre-existing untracked investigation artifacts are excluded from the
candidate, listed/hashes verified in `excluded-files.json`. Git internals and
ignored caches/build outputs are not candidate content. The candidate manifest
also excludes itself and this record's `manifest.sha256` to avoid circular hashes.
This record's `manifest.sha256` covers every other file in this directory, including
`candidate.sha256`, using paths relative to this directory. Verify both layers:

```sh
# From repository root:
shasum -a 256 -c docs/evidence/i2-review-preparation-001/candidate.sha256
# From docs/evidence/i2-review-preparation-001:
shasum -a 256 -c manifest.sha256
```

Use `sha256sum -c` on Linux if preferred. Hashes bind bytes relative to these
references; they do not sign the candidate or establish behavioral correctness.

## Inventory and reconciliations

| Location | Stale/incomplete information | Reconciliation |
| --- | --- | --- |
| `AGENTS.md` | Qualification-only implementation, SQLite unimplemented, old session commit grant mixed with durable rules | Authority precedence, current-status pointer to HANDOFF, scoped permissions, immutable evidence/assertions and independent review gates; no new permissions |
| `README.md`, `docs/architecture.md` | SQLite/control plane described as future-only | Isolated implemented but unaccepted candidate, current state/accounting/review boundaries, actual inspector/dispatch/acceptance still absent |
| `docs/development.md` | Claimed no SQLite dependency; review depended on private/temporary paths in old logs | Existing dependency pin, offline prerequisites, portable repository-contained overlay instructions and exact test scope; no tests run in this phase |
| `docs/requirements-2026-12-08.md` | Revision 2 dependency paragraph read as current M1 status | Marked baseline statements historical; revision 3/DD-E09 normative rules unchanged |
| `docs/requirement-traceability.md` | All requirements unimplemented, no storage/dependency | Current I2 evidence limits and DD-E09 mapping; detailed test names remain in the existing remediation trace |
| `docs/i2-correctness-remediation.md` | Current/independent status and schema migration decision incomplete | Prior local observations distinguished from independent review; link to new candidate record and owner decision; no original archived findings altered |
| `docs/decisions.md` | Current M1-not-started summary and no v1 compatibility disposition | Scoped I2 authority, historical entries retained, one canonical unresolved owner migration/compatibility decision |
| `docs/work-package-i2.md`, `docs/roadmap.md` | I2 planning-only/unexecuted and dependency unselected | Candidate status reconciled while B1–B9 remain criteria, not accepted results; I1 and execution gates unchanged |
| `docs/runtime-qualification.md`, `docs/orchestration-proposal.md` | Current M1/old closeout wording; historical daemon state sounded current | Isolated I2 distinguished from runtime qualification and proposed graph design; no current host observation claimed |
| `docs/progress.md`, `docs/evidence/README.md` | No I2 history/index and no housekeeping evidence boundary | Attributed new entries/index; dated historical observations and closed records preserved |
| `docs/HANDOFF.md` | No self-contained Antigravity workflow or complete outstanding-decision summary | Single continuation entry with exact candidate, requirements, preserved evidence, portable review procedure and owner gate; old handoff explicitly historical |

Inventory also included `docs/work-package-i1.md`, `docs/reference-workload.md`,
`docs/publication-review.md` and the original PRD. They remain unchanged: I1 is
still proposed, reference fixtures remain a separate target, publication review
is historical, and PRD authority bytes are fixed. Repository instruction search
found only root `AGENTS.md`; no additional AGENTS/CLAUDE/GEMINI/instructions or
Cursor policy files were found in the inspected non-Git working tree. Known
ancestor AGENTS paths were absent. The session's supplied truthful-engineering
rule continues to apply; no user-level configuration was edited.

## Integrity and verification boundaries

`historical-before.json` and `historical-after.json` verify eight pre-existing
repository manifests (129 listed-entry checks, including nested records) against
the files they bind. M0 manifest digests also match their recorded progress
anchors. The original focused manifest's `focused_review_test.go` maps to the
byte-identical `.go.txt` copy, as documented in the closed parent record; no
historical manifest was rewritten. Remote image/input hash references are
historical metadata, not a fresh inspection of unavailable hosts or inputs.

`preservation.json` compares the starting working-tree bytes with final bytes,
including all implementation/tests/dependencies, prior evidence/investigations,
original PRD and four excluded untracked files. `prior-source-comparison.json`
compares current files with the closed remediation `source.sha256`: runtime
source/tests still match; the requirements document intentionally has new
housekeeping wording. The old manifest and its test claims remain scoped to the
older bytes. `checks.txt` records local Markdown link/anchor, snippet syntax and
whitespace checks. No Go/Python runtime tests, builds, formatting, database opens,
provider/host calls or worker/campaign runs occurred during this preparation.

The [prior remediation record](../i2-remediation-001/README.md) contains actual
implementation-phase test results: Go 1.24.5 darwin/arm64, current and preserved
suites, race/concurrency, vet and v2 immutability PASS. This preparation reads and
hash-verifies those records; it does not turn them into independent validation.
Antigravity's new observations must use a new identity/location and preserve
original assertions and evidence. See [development instructions](../../development.md#i2-independent-verification).

Outstanding: independent verification/owner acceptance of I2; Linux runtime
qualification; real inspector/worker/provider/acceptance functionality; prior
ownership/admission and coverage concerns; and the
[owner's v1 compatibility/migration decision](../../decisions.md#i2-schema-compatibility--owner-decision-pending).
Schema v2 rejects v1 with no migration implemented or performed. No explicit
v1-to-v2 migration obligation was found; conditional backup/restore requirements
remain binding if a later destructive migration is proposed. This record grants
no authority to migrate, reset, remediate, commit or integrate.
