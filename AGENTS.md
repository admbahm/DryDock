# Agent guidance

DryDock’s long-term direction is a local-first, evidence-driven engineering
orchestration platform. Current implementation remains a qualification prototype.
Read `docs/HANDOFF.md`, `README.md`, `docs/decisions.md`, and the authoritative
`docs/DryDock_PRD_v0.1.1.docx` before implementation decisions. Product requirements
live in the PRD plus docs/requirements-2026-12-08.md; use
docs/requirement-traceability.md for requirement-to-proof mapping. Observed results
live in evidence. Surface conflicts explicitly.

## Trust and authority

Workers are untrusted. Evidence is trusted within its verification boundary.
Humans authorize consequential actions. A stronger sentence is never worth
weakening the truth. Apply `$truthful-engineering` when available; independently
follow its discipline here: understand constraints, make the smallest justified
change, test behavior, and distinguish observed facts, hypotheses and unknowns.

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

## Current scope and gates

M0 runtime is UNQUALIFIED. M1 is NOT STARTED and requires explicit authorization;
finishing M0 is not implicit permission to begin M1. Go is the implementation
language; database/sql with modernc.org/sqlite is approved but not implemented.
No live model/provider integration or TUI during M1. Defer router until there is
more than one selectable worker. Keep the fake worker a bounded helper process.
The December 8 amendment authorizes multi-agent orchestration as product direction,
not concurrent execution. Prioritize the serial persistent lifecycle and the
ClassicalRemediate reference acceptance target in docs/reference-workload.md.
The timeout-parser target is Python; its profile alone may satisfy I4/I5 fake proof.
No classical-music business logic belongs in DryDock. November's graph design remains proposed; distributed scheduling, plugin
systems, worker-to-worker orchestration and autonomous planning remain deferred.
The operator authorized documentation baseline closeout and a local commit only.
No runtime changes, campaigns, provider contact, dependency installation, production
access or push are authorized. Minimal CLI digest-bound review is planned before live CM1 proof; M4 retains
full release gates. Isolated I2 control-plane development/testing may precede I1
qualification after explicit I2/M1 authorization; none is granted this session.
Worker execution (including fake workers) still requires a qualified runtime and
execution authorization. Live-provider contact and production effects each require
separate authorization. Implementation and campaigns need scoped approval.

Linux is the supported execution platform. Rootless Docker is only a candidate.
Reactor is a future inference host, not an assumed controller/execution host.
`drydock-exec` is the current qualification host; deployment architecture must
not hard-code that host, address, username, UID or paths. Current M0 scripts are
historical prototype tooling with such assumptions, not reusable runtime APIs.

Fail closed when required isolation, limits, authorization or evidence cannot be
established. Stop a qualification attempt on a required FAIL or INCONCLUSIVE,
clean up safely, and report evidence. Never silently weaken a requirement.
PASS means the specific tested requirement was demonstrated for the exact
observed runtime/profile/image/configuration. FAIL means evidence contradicts
it. INCONCLUSIVE means the evidence is insufficient; it is never PASS. Individual
probe passes do not establish complete runtime qualification or a PRD gate.

## Evidence and repository operations

`docs/evidence/m0-*` are immutable historical specimens, including code snapshots.
Never format, repair, sanitize in place, overwrite or regenerate their manifests.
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
