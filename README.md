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

Early-stage, under active development. **M0 runtime is UNQUALIFIED; M1 is NOT
STARTED.** The repository contains a Go CLI prerequisite check and experimental
qualification tooling. It does not yet execute task contracts. SQLite persistence,
worker orchestration, independent task inspection, Ollama/frontier integration,
escalation and a TUI are planned, not operational.

All four qualification campaigns are INCONCLUSIVE. In m0-004, rootless Docker
operated and several bounded-resource/synthetic-isolation probes produced
positive evidence, but the output-flood stop command exceeded ten seconds.
Later investigations established harness-level output/stop coupling and repaired
it; they did not establish Docker’s internal mechanism or an isolation failure.
Cleanup found no campaign containers or job cgroups remaining.

## Development

Requires Go 1.24+; Python 3 is used for experimental M0 tooling/tests.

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
