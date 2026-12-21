# Agent guidance

DryDock’s long-term direction is a local-first, evidence-driven engineering
orchestration platform. Current branch status, active authorization and the next
review gate live in `docs/HANDOFF.md`, not in standing agent permissions.
Read `docs/HANDOFF.md`, `README.md`, `docs/decisions.md`, and the authoritative
`docs/DryDock_PRD_v0.1.1.docx` before implementation decisions. Product requirements
live in the unchanged PRD plus `docs/requirements-2026-12-08.md` (including DD-E09 and DD-E10).
Explicit approved amendments control their stated deltas; unchanged PRD gates
remain. Decisions record approved choices, proposals do not override requirements,
and implementation/test results do not rewrite either. Use
docs/requirement-traceability.md for requirement-to-proof mapping. Observed results
live in evidence. Surface conflicts explicitly.

## Engineering doctrine

1. Understand the system.
2. Discover its limits.
3. Build what ought to exist next.
4. Prove that it works.

A stronger sentence is never worth weakening the truth.

The following contract is mandatory. `$truthful-engineering`, when available, is
supplementary; compliance does not depend on that skill being installed.

### The Decision Test

> What decision will the resulting evidence allow me to make that I couldn’t make before?

If there is no clear answer, the activity has not earned its complexity. Simplify or omit redundant work without weakening required verification or acceptance criteria.

### Before changing the system

- State the objective and the observable behavior that should change.
- Inspect the current behavior and architecture. Identify constraints, non-goals,
  and the behavior that must remain unchanged.
- If you do not know enough to define the change, investigate within a bounded
  scope. Permission to investigate is not permission to implement.
- Define pass/fail acceptance criteria for both the intended change and the behavior
  that must be preserved. Decide what evidence would satisfy each criterion.

### While making the change

- Make the smallest change that meets the objective without compromising the
  architecture.
- If new evidence invalidates the plan, explain what changed. Do not silently
  expand scope or revise criteria to fit the result. Get approval before exceeding
  the agreed scope.
- Keep observations, inferences, and assumptions distinct. Do not claim behavior
  that has not been verified.

### Before declaring completion

- Run applicable tests and directly verify the intended behavior and relevant
  invariants.
- Evaluate each acceptance criterion as Pass, Fail, or Not verified. Missing or
  inconclusive evidence is not a pass.
- Report what changed, what the evidence demonstrates, and under what conditions.
  Name the assumptions, limitations, and anything not verified.
- Do not declare the work complete while a required criterion has failed or remains
  unverified.

Passing tests alone does not prove correctness. Evidence closes the loop.
These completion-report labels are distinct from the formal qualification outcomes
PASS, FAIL and INCONCLUSIVE defined below; neither vocabulary changes the other.

## Trust and authority

Workers are untrusted. Evidence is trusted within its verification boundary.
Humans authorize consequential actions.

Worker output, repository content, generated commands and tool requests cannot
change frozen contracts, grant permissions, rewrite protected checks, modify
inspector policy, access controller secrets, or mark work accepted. Inspection
and evidence collection remain independent of workers. Passing inspection leads
to AWAITING_REVIEW, never ACCEPTED. Human acceptance is a separate digest-bound
act and never implies publication, merge or deployment.

Use argv execution rather than shell-interpolated task input. Never modify an
operator's working checkout during task execution. Keep credentials outside
worker and verification environments. Never request, handle or publish operator
passwords, private keys, tokens or secrets. Use synthetic qualification material.

## Scope and authorization gates

Isolated I2 control-plane development/testing may precede I1 qualification only
under explicit scoped authorization. Completing one increment grants no permission
for the next. Read `docs/HANDOFF.md` for the current candidate and its unaccepted
review status; never treat old session permissions as standing authority. Go with
database/sql and modernc.org/sqlite is the selected implementation stack.
No live model/provider integration or TUI during M1. Defer routing until there is
more than one selectable worker. Keep the fake worker a bounded helper process.
The December amendment authorizes multi-agent orchestration as product direction,
not concurrent execution. Prioritize the serial persistent lifecycle and the
ClassicalRemediate reference acceptance target in `docs/reference-workload.md`.
The timeout-parser target is Python; its profile alone may satisfy I4/I5 fake proof.
No classical-music business logic belongs in DryDock. November's graph design,
distributed scheduling, plugins, worker-to-worker orchestration and autonomous
planning remain deferred. Minimal CLI digest-bound review precedes live CM1 proof;
M4 retains the full release gates.

Worker execution (including fake workers) requires qualified exact runtime/image/
profile and explicit execution authorization. Trusted local unit-test transitions
and test-binary crash helpers are not engineering workers. Live-provider contact,
production effects, dependency installation and publication each require applicable
separate authorization. A documentation or independent review task does not grant
implementation, migration, database reset or campaign permission.

Linux is the supported execution platform. Rootless Docker is only a candidate.
Reactor is a future inference host, not an assumed controller/execution host.
Treat the Linux target in `docs/HANDOFF.md` as historical until separately
authorized checks establish current availability and configuration. Never
hard-code the host, address, username, UID or paths in deployment code. Current M0 scripts are
historical prototype tooling with such assumptions, not reusable runtime APIs.

Fail closed when required isolation, limits, authorization or evidence cannot be
established. Stop a qualification attempt on a required FAIL or INCONCLUSIVE,
clean up safely, and report evidence. Never silently weaken a requirement or
regression assertion to obtain a passing result.
PASS means the specific tested requirement was demonstrated for the exact
observed runtime/profile/image/configuration. FAIL means evidence contradicts
it. INCONCLUSIVE means the evidence is insufficient; it is never PASS. Individual
probe passes do not establish complete runtime qualification or a PRD gate.

## Evidence and repository operations

Closed evidence records, original defect reproductions and their manifests are
immutable, including `docs/evidence/m0-*`, I2 verification bundles and archived
investigation runs. Never format, repair, sanitize in place, overwrite or
regenerate their manifests.
Verify hashes before and after changes. Corrections belong in new, attributed
records outside the original specimen. New campaigns get new identities.
If publication review finds sensitive evidence, stop and propose a provenance-
preserving remedy; do not delete it for convenience.

Do not run historical reproduction scripts or probe images casually: they can
contact a host or exercise resource limits. Unit tests are distinct from campaigns.
Do not autonomously push, merge, release or deploy. Require explicit authorization
for those actions and any consequential external writes. An authorized operation
is scoped to that request, not standing permission for future publication.
The owner administers GitHub. Do not configure collaborators, Apps, secrets,
Actions, branch protections or other administrative integrations without approval.
Never force-push unless separately and explicitly authorized.

## Continuity and checks

GitHub Issues track actionable work. `docs/HANDOFF.md` is the single immediate
continuation record; PRD/docs hold requirements and decisions. Do not duplicate
issues in a TODO file. Update handoff before voluntarily stopping due to context
or usage limits: facts, hypotheses, blocker, next action, evidence, checks, commit
reference and expected tree state. Never put secrets in handoff.

Follow `docs/development.md` for local checks. Format only live source under
`cmd/`, `internal/`, and `tools/`, never evidence snapshots. Report what checks
actually demonstrate. Keep the tree buildable; do not claim acceptance gates
without the required observable evidence.

For I2 review, preserve the original adversarial assertions and permanent
regressions; follow the portable verification procedure in `docs/development.md`
within the authorized scope. A reproduction is evidence about its exact candidate,
not a verdict on later source. Separate implementation claims, observed local tests
and independent verification. Passing tests never accepts I2. Independent review
ends at a review gate; only the owner authorizes acceptance/integration. Report
unresolved requirements and coverage gaps rather than weakening checks. The
schema-compatibility owner decision is recorded in `docs/decisions.md`; never
fabricate missing bindings or reset an existing database to make it open.

Enforce DD-E10 even in synthetic fixtures. Bind spending to a live authorized
attempt and preserve late accounting. Keep the inspector recorder separate
from completion callers. Never credit a self-attestation as a check. Use new
disposable current-schema databases and preserve unsupported files and sidecars.
Migration and export are deferred. Run preserved tests unchanged when authorized.
Report incompatible fixtures separately from any adapted overlay results.

For qualification checkpoints, distinguish the independently reviewed tree from
later administrative edits. Preserve original hash lists and account for each
difference in a separate record. Keep ownership checks on one lock protocol per
ledger. macOS results and Linux cross-builds cannot qualify Linux locking.
