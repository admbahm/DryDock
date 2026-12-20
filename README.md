# DryDock

DryDock is the primary commercial project for resource-aware, evidence-driven
orchestration of AI-assisted engineering, aimed at independent developers and
small teams with constrained inference budgets. Its first commercial milestone is
one serial task accepted, delegated, persisted, independently verified and
presented for human approval. This is a target, not current capability.

The [December requirements amendment](docs/requirements-2026-12-08.md) records the
authorized direction and explicit PRD deltas. ClassicalRemediate is a separate
project and the [first reference acceptance target](docs/reference-workload.md).
The [November proposal](docs/orchestration-proposal.md) remains design input;
multi-agent direction does not authorize concurrency or distributed scheduling.

The intended workflow starts with a bounded task contract executed by an
untrusted worker. Candidate changes are independently inspected. Objective
evidence determines whether a result can proceed to human review. Policy may
permit bounded escalation to a stronger model; consequential actions remain
human-authorized.

**Workers are untrusted. Evidence is trusted. Humans authorize consequential actions.**
Evidence supports observed behavior within a defined verification boundary, not
universal correctness. Passing inspection means `AWAITING_REVIEW`, not `ACCEPTED`.

## Current state

**M0 runtime remains UNQUALIFIED; I2 remains UNACCEPTED.** The feature-branch
candidate implements isolated Go contract, SQLite ledger and controller APIs with
synthetic regression tests. Antigravity verified five fixes on tested paths in 001.
Verification 002 classified eight historical failures as incompatible
attempt-free fixtures. The adjusted tests passed. [Verification 003](docs/evidence/i2-independent-verification-003/README.md)
confirmed the ownership correction on macOS. The owner accepted
[Linux Q01](docs/evidence/i2-linux-q01-001-disposition.md) on `e1aa2fe`.
The owner accepted [Q02](docs/evidence/i2-linux-q02-001/README.md) on macOS and Linux
on `ecfc0e5` after Remediations 004 and 005. Q03 and Q07 remain outstanding.
See the [current handoff](docs/HANDOFF.md).

The CLI still reports prerequisites only. There is no task dispatch, engineering
worker, independent check executor, provider integration, TUI or human acceptance
path. Synthetic inspector records exercise trusted internal binding/storage semantics, not
actual candidate inspection. Schema v2 rejects v1 databases; no migration was
implemented or performed. [Compatibility and deferred migration](docs/decisions.md#i2-schema-compatibility--current-schema-only)
apply to existing databases.

All four qualification campaigns are INCONCLUSIVE. In m0-004, rootless Docker
operated and several bounded-resource/synthetic-isolation probes produced
positive evidence, but the output-flood stop command exceeded ten seconds.
Later investigations established harness-level output/stop coupling and repaired
it; they did not establish Docker’s internal mechanism or an isolation failure.
Cleanup found no campaign containers or job cgroups remaining.

## Development

Requires Go 1.24+ and the dependencies pinned in `go.mod`/`go.sum`; the local I2
record used Go 1.24.5 on darwin/arm64. Python 3 is used for experimental M0
tooling/tests and the documented temporary-overlay setup. See
[development guidance](docs/development.md#i2-independent-verification) for bounded
I2 checks; no dependency download or test execution is implied by reading it.

```sh
go test ./...
go vet ./...
python3 -m unittest discover -s tools/m0probe -p 'test_*.py'
go build -o bin/drydock ./cmd/drydock
./bin/drydock preflight
```

`preflight` emits JSON and currently always denies qualification. Exit codes:
0 qualified (not currently reachable), 1 unqualified/operational error, 2 invalid
usage. It does not create containers or pull images. Metadata alone cannot
qualify isolation. M0 probes are separate experimental tools with known gaps.
Do not run campaign scripts or archived images as ordinary development tests.

Linux is the supported execution platform. macOS builds do not qualify macOS
execution. Reactor is a future inference target, separate from execution-host
qualification. No automatic push, merge, release or deployment is part of DryDock.

## Project records

- [Original authoritative PRD](docs/DryDock_PRD_v0.1.1.docx)
- [Versioned December requirements amendment](docs/requirements-2026-12-08.md)
- [Requirement traceability](docs/requirement-traceability.md)
- [I2 remediation and permanent regressions](docs/i2-correctness-remediation.md)
- [Reference workload contract](docs/reference-workload.md)
- [I1 qualification proposal](docs/work-package-i1.md)
- [I2 isolated control-plane proposal](docs/work-package-i2.md)
- [Architecture and trust boundaries](docs/architecture.md)
- [Roadmap and dependency-ordered backlog recommendation](docs/roadmap.md)
- [Proposed post-v0.1 architecture and PRD amendment](docs/orchestration-proposal.md)
- [Approved decisions](docs/decisions.md)
- [Runtime qualification requirements](docs/runtime-qualification.md)
- [Progress and evidence hashes](docs/progress.md)
- [Evidence interpretation](docs/evidence/README.md)
- [Development and bootstrap notes](docs/development.md)
- [Current handoff](docs/HANDOFF.md)
- [Actionable backlog](https://github.com/admbahm/DryDock/issues)
- [Agent instructions](AGENTS.md)
