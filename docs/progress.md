# Implementation evidence

Entries below are dated/historical observations, not current authority or fresh
external-state checks. [HANDOFF](HANDOFF.md) is the current continuation record.

## Increment 1: foundations and prerequisite reporting

Implemented: Go module, minimal CLI, bounded Docker metadata query, fail-closed
preflight report, and approved architectural decisions. No task execution exists.

Observed development environment: Darwin 27.0.0 arm64, Go 1.24.5, no Docker
executable in PATH. This is not the supported Linux execution environment.

Tests cover unsupported-host rejection before Docker access, unavailable or
malformed metadata, rootful and rootless metadata, misleading rootless labels,
metadata output bounds, CLI JSON/exit behavior, and unsupported commands.

Verification performed on the development host:

- `go test ./...`: passed for cmd/drydock and internal/sandbox.
- `go vet ./...`: passed.
- Native CLI build: passed.
- Linux/amd64 cross-build: passed; binary was not executed on Linux.
- Native `drydock preflight`: exited 1 and emitted `qualified: false` with
  `linux_host` as the blocker.

Builds/tests used `GOCACHE=/tmp/drydock-go-cache` to keep cache writes within
the available workspace permissions.

Unproven: every behavioral isolation requirement; Linux runtime execution;
contract validation; SQLite durability; worker protocol; independent inspection;
evidence binding; cancellation and recovery. No PRD acceptance criterion is
claimed satisfied by this increment.

Next dependency: operator selection/access to an independently qualified Linux
execution host. Reactor's future inference role does not select that host.

## Increment 2: M0 campaign 001

The operator selected `drydock-exec` as the dedicated Linux execution host,
separate from Reactor. Host specifications remain operator-reported.

Campaign result: **INCONCLUSIVE**, stopped at host access. SSH name resolution
failed with exit code 255 both inside and outside the local network sandbox.
No remote commands ran; no packages, configuration, or runtime resources were
created. No cleanup was necessary. Runtime isolation remains unobserved; this
is not a rootless Docker failure or pass. No M1 work was begun.

Preserved specimen: [M0 campaign 001](evidence/m0-001/README.md).
Manifest: [manifest.sha256](evidence/m0-001/manifest.sha256).
Manifest SHA-256: `a91e3fbd138056330c93d65e685c0835609a45f75226b13c1b4e54bf37ad2581`.

The specimen includes the read-only reproduction command and both observed
failures, without SSH configuration, keys, credentials, or host secret contents.
Next required input: a resolvable address or explicit SSH route from this
workspace. A later campaign will preserve this specimen unchanged.

## Increment 3: M0 campaign 002

Campaign result: **INCONCLUSIVE** at installation privilege access. SSH to the
operator-supplied IP succeeded outside the local network sandbox. Observed:
`drydock-exec`, Ubuntu 24.04.5 LTS, kernel 6.8.0-142-generic, x86_64, user adam
(UID 1000). `sudo -n true` exited 1: a password was required. No remote
installation/configuration changes or isolation probes followed. No campaign
resources required cleanup. M1 remains untouched.

Specimen: [M0 campaign 002](evidence/m0-002/README.md).
Manifest: [manifest.sha256](evidence/m0-002/manifest.sha256).
Manifest SHA-256: `fe968feb2cb80233125c3380f1295b3a8358609603e0f6f4f6011e3bb04bc9d8`.

Campaign 001's manifest and all listed file hashes were reverified unchanged.
Campaign 002 preserves the prerequisite command and observed outputs without
credential material. Required next step: operator-provisioned noninteractive
installation access or operator-performed privileged setup. No password sharing.

## Increment 4: M0 campaign 003

Result: **INCONCLUSIVE**, stopped at rootless setup prerequisite. SSH confirmed
Docker packages 5:29.8.1-1~ubuntu.24.04~noble and containerd.io
2.3.6-1~ubuntu.24.04~noble, system runtime units masked/inactive, and lingering
enabled. The rootless setup check exited 1 requesting `modprobe nf_tables`.
No bypass, sudo operation, daemon configuration, or container execution followed.
No campaign resources needed cleanup. No M1 implementation occurred.

Specimen: [M0 campaign 003](evidence/m0-003/README.md).
Manifest: [manifest.sha256](evidence/m0-003/manifest.sha256).
Manifest SHA-256: `a2e4ffff4dbfc760ce0ac12c0ba008568f1b38498f932cf280451e80697e34c6`.

The setup diagnostic is not an independently verified kernel-module state.
All behavioral isolation properties remain unproven. Required next step is
operator review/manual remediation of the prerequisite, followed by a new run.

## Increment 5: M0 campaign 004

Final result: **INCONCLUSIVE**. Unprivileged rootless setup succeeded. Docker
29.8.1 / containerd 2.3.6 / runc 1.5.1 / RootlessKit 3.1.0 ran on the observed
Linux 6.8.0-142-generic host. Configuration inventory and several bounded
resource/synthetic isolation probes recorded passes, with scope limits described
in the specimen. No overall acceptance criterion or runtime qualification passes.

The output-flood probe's stop operation exceeded its ten-second deadline; initial
forced removal also timed out. Qualification stopped. Synchronous stop while
attached output is not drained is a plausible harness defect, not a proven
Docker defect. Flood output retention was incomplete. Remaining recovery,
fail-closed and other coverage were not run. No M1 code was implemented.

Subsequent checks found no campaign containers or Docker job cgroups. Campaign
images were removed after archiving. The approved rootless service remains
running; synthetic host evidence/tooling is retained. No sudo was executed.

Specimen: [M0 campaign 004](evidence/m0-004/README.md).
Manifest: [manifest.sha256](evidence/m0-004/manifest.sha256).
Manifest SHA-256: `a0f26ecf5aaf7ba38c5e56d6abf12af17ea32d2be17f9d5f9f85bb0831521a89`.

The specimen preserves exact image archives, source snapshots, profiles, runtime
versions and observations. Local Go tests/vet and the static Linux probe build
passed; three Python evaluator tests passed. These do not prove full harness
correctness. Earlier campaign specimens remain immutable. The next step is to
repair/test qualification output handling before a separately identified run.

## Public repository foundation

Runtime work paused for public repository housekeeping. No harness repair, new
campaign or M1 implementation is part of this increment. Publication review
found no credential material in candidates; ordinary reproducibility metadata
was deliberately retained. See [publication review](publication-review.md).
The authoritative PRD moved byte-for-byte to docs/DryDock_PRD_v0.1.1.docx.
All four historical manifests and artifacts remain unchanged.

README, agent guidance, architecture, development/bootstrap notes and evidence
interpretation now provide durable project context. [HANDOFF.md](HANDOFF.md) is
the canonical immediate continuation record. Actionable work lives in GitHub
Issues; no competing TODO file or milestone objects are introduced. The next
engineering action remains a harness-level investigation, not a runtime rerun.

Created backlog: [#1 harness investigation](https://github.com/admbahm/DryDock/issues/1),
[#2 output-flood regressions](https://github.com/admbahm/DryDock/issues/2),
[#3 qualification rerun/completion](https://github.com/admbahm/DryDock/issues/3),
[#4 gated M1 slice](https://github.com/admbahm/DryDock/issues/4), and
[#5 deferred Reactor integration](https://github.com/admbahm/DryDock/issues/5).
Used existing bug label; added milestone:m0, milestone:m1, milestone:m2,
area:harness, area:runtime and blocked. No administrative settings changed.

Local checks passed: gofmt on live sources; go test ./...; go vet ./...; three
Python evaluator tests; native CLI build; static Linux/amd64 probe cross-build;
Linux-targeted probe vet. Evidence/artifact hashes and archived input tar hashes
were reverified. These checks do not establish runtime qualification.

## Issue #1: output/stop backpressure investigation and harness repair

Two corrected diagnostic-only Docker A/B runs used the same imported synthetic
probe image, archived profile, rootless Docker/runtime versions, and bounded
output handling. In each run, the paused-drain case left `docker stop` pending
for the unchanged ten-second deadline; releasing the output drain when stop
started returned stop in 0.063 s and 0.076 s. The third run also observed a
one-second `docker inspect` timeout while stop was pending. After drain resumed,
the container state became observable as exited. Both modes retained at most
1 MiB, recorded truncation, and found no run-labelled container or probe cgroup
after cleanup. Reports and exact commands are preserved in
`investigations/issue-1/README.md` and the run JSON files; neither run was a
qualification campaign.

Established: the live M0 harness synchronously waits for Docker stop at the
output threshold without draining attached stdout/stderr. Repeating the A/B
comparison with only drain resumption changed reproduces the timeout versus
sub-0.08-second split. This establishes a harness-level coupling between the
blocked attach stream and termination/control completion. It does not establish
the Docker daemon's internal mechanism or an isolation failure. m0-004 remains
INCONCLUSIVE and immutable; M0 remains UNQUALIFIED.

Fixed locally in `tools/m0probe/behavior.py`: start the existing `docker stop
--time 2` request asynchronously, continue draining both streams, retain no
more than 1 MiB combined, record truncation, and enforce the same ten-second
stop deadline. Added a deterministic local output-flood test with a child and
grandchild; it verifies both are live before cancellation, the stop operation
overlaps continued output, retention stays capped, truncation is reported, and
both processes are reaped.
Verification: `gofmt -l` reported no unformatted Go source; `go test ./...`,
`go vet ./...`, native CLI build, Linux/amd64 probe cross-build, Linux-targeted
vet, Python compilation, all 5 Python tests, and `git diff --check` passed. Go
checks used `/private/tmp/drydock-issue1-go-cache` because the default cache was
outside the write sandbox. All four historical evidence manifests verified.
These local checks do not exercise Docker cleanup or prove runtime qualification.
Issue #2's real container/job-cgroup regression acceptance remains open.

No M0 qualification campaign or M1 implementation was run. Full Go/Python and
evidence-integrity checks are complete. Final diff review and commit
`2867b40` (`fix: prevent output backpressure during probe termination`) are
complete. Branch `fix/1-output-backpressure` was pushed and verified at
`1c56111a04b014ea151fed153a8f64cf2f224f2c`. PR [#6](https://github.com/admbahm/DryDock/pull/6)
was merged into `main` after independent review.

## Issue #2: output-flood cancellation regressions — review correction

PR #7 was opened at `0270c4e` against `e2115d6`. Independent review found
blocking gaps in stop-process-group coverage, exception cleanup/diagnostic
retention, and Docker cgroup cleanup verification. The original completion
claim was too strong; Issue #2 remains open.

The original run `e11f05eb2c0c` and its JSON hash remain unchanged. It supports
bounded output and stop completion, but full cleanup is INCONCLUSIVE because
the runner accepted unobservable cgroups. Remote transfer/file/image cleanup
claims lack supporting command records in the preserved artifact. See the
[attributed correction](investigations/issue-2/REVIEW-CORRECTION.md).

Local repairs share the production drain/attach path, protect client cleanup on
exceptions, persist bounded failure diagnostics, require positive cgroup
observability, and test a real stop descendant before fallback cleanup. These
changes have no new Docker execution evidence. A separately authorized bounded
regression with a new identity is still needed; Issue #3 is not included.

Historical specimens remain immutable. m0-004 is INCONCLUSIVE; M0 is UNQUALIFIED;
M1 is NOT STARTED. No qualification campaign or M1 work occurred.

### Authorized bounded rerun: 86a56976e3cf

Result INCONCLUSIVE before output consumption: target scope was found but live
membership validation failed. No bounded-stop result is claimed. Exact source,
transfer/hash checks, runtime observations, image verification and cleanup records
are in [the run record](investigations/issue-2/run-86a56976e3cf/README.md).
The container, exact scope, imported image and temporary files were subsequently
verified absent. No retry or qualification campaign followed. The cause of the
membership observation remains unknown; startup timing is only a hypothesis.

### Authorized bounded rerun: e8a097595a56

PASS for this regression only: 8 MiB read, 1 MiB retained, truncation true, stop
exit zero in 0.118 seconds. The target scope was positively observed populated
with PID 11977, then explicitly absent after cleanup; no run-labelled containers
remained. Transfer checks, input/image verification and image/file/result cleanup
are preserved in [the run record](investigations/issue-2/run-e8a097595a56/README.md).
Exact executed sources match the local repaired runner/helper. This does not
retroactively change 86a56976e3cf, qualify M0 or authorize Issue #3/M1. Changes
remain uncommitted/unpushed, pending human review and publication authorization.

### Authorized publication of the review fixes

The owner authorized committing and pushing the repaired sources, local tests,
correction records and both new bounded-run records to the existing Issue #2
branch/PR #7. The four pre-existing Issue #1 investigation artifacts are excluded.
Human review and any merge remain separate; no issue closure or qualification
claim is authorized. Verify PR head against the resulting commit when resuming.

## Product architecture review — 2026-11-08

Local main at `11207542494ba52f31149ce4f93a9cb917eedda7` contains PR #7. Read-only
GitHub inspection confirmed PRs #6/#7 merged and issues #1/#2 closed, superseding
the preceding historical pending-publication/issue-status statements. Issues
#3/#4/#5 remain open. Workflow closure does not change runtime qualification.

The [orchestration proposal](orchestration-proposal.md) records the requested
local-first engineering control plane, bounded asynchronous task graphs, provider
contracts, scheduling, integration, independent regression verification, document
workflows and evidence/authority boundaries. Its PRD amendment remains proposed;
the original DOCX is unchanged. The [roadmap](roadmap.md) preserves M0–M4 and
recommends later dependency-ordered increments. No issue was created or modified.

This increment changes documentation only. No campaign, runtime implementation,
provider integration, dependency installation or publication occurred. M0 remains
UNQUALIFIED and M1 NOT STARTED; future design descriptions are not runtime evidence.

## Validation of this documentation change

Passed: Go tests/vet, 19 local Python unit tests, native CLI build, Linux/amd64
probe cross-build and Linux-targeted probe vet. Live-source gofmt inspection
reported no changes needed. Diff whitespace and local Markdown link checks passed.
All four historical evidence manifests verified before and after edits; a separate
SHA-256 inventory confirmed every historical specimen file unchanged. The PRD
remains at SHA-256 `a80aba5eabc20f8a1f41c0b5d42cc0e62eabe95bf9989adc6d99b9c2c7c326e7`.
These checks establish local build/test and document integrity only; no Docker
campaign, Linux runtime execution or proposed orchestration behavior was tested.

## Isolated I2 candidate and correctness remediation — 2026-12-13

The branch `feat/i2-persistent-control-plane` at base `e44f9bd` contains the isolated
contract/SQLite/controller implementation. The original implementation's separate
authorization/numbered ownership amendment was not retrieved; this record does not
reconstruct it. Subsequent explicit authorization covered bounded remediation of
five independently reproduced trusted-API defects, permanent tests and DD-E09.
See [the remediation trace](i2-correctness-remediation.md) for the per-finding
requirement, correction and observed result.

Original focused reproductions on `e44f9bd` confirmed older-intent state overwrite,
zero-settlement attempt bypass, post-overrun reservation bypass, reconciliation/late
completion double charging, and unrelated evidence/operation review readiness.
Cross-task/revision rejection passed in the tested paths. Unknown settlement at
review was initially REQUIREMENT AMBIGUITY; DD-E09 subsequently permits read-only
review but bars spending, resource-consuming resume and final acceptance. The
[original report](evidence/i2-remediation-001/original-focused/report.md) retains
its original dispositions and wording.

Remediation implementation-phase observations on Go 1.24.5 darwin/arm64: the current
three-package suites, full preserved independent suite, race checks, 20 repeated
concurrency tests, relevant vet and added v2 immutability regression passed. Logs
and assertions are closed in [i2-remediation-001](evidence/i2-remediation-001/README.md).
These observations do not independently verify the remediation or establish B1–B9
acceptance, Linux qualification, power-loss durability, actual check execution,
worker dispatch or human acceptance. I2 remains UNACCEPTED; M0 remains UNQUALIFIED.
No commit/push/merge/tag or workers/campaigns occurred in that remediation phase.

## Documentation reconciliation and Antigravity preparation — 2026-12-13

Authorized housekeeping only: reconcile current docs/agent guidance, review schema
compatibility requirements, verify historical manifests and bind a new candidate.
No code/test/assertion change, source formatting, tests, builds, database opens,
reset/migration, worker/campaign or external contact occurred in this phase.

[New preparation evidence](evidence/i2-review-preparation-001/README.md) records the
inventory, before/after integrity results, branch/base, working-tree status and
candidate hashes. Original findings, specimens and manifests remain unchanged.
Schema v2 rejects v1 without migration; the compatibility/migration obligation
remains an [owner decision](decisions.md#i2-schema-compatibility--current-schema-only).
Independent verification by Antigravity is outstanding; this record is prepared
for review, not an assertion that review or acceptance occurred.

## Independent review remediation 002 — 2026-12-13

Supersedes the review and compatibility status above. Antigravity found the five
original defects corrected on paths tested in 001 and recommended against
integration. The owner authorized F-1 through F-3 and clarified DD-E10.
The working tree adds attempt checks, independent inspection records and
preflight schema validation. Migration and export are deferred. See the
[002 record](evidence/i2-remediation-002/README.md) for local macOS results,
including eight failures on unmodified independent fixtures. A separate overlay
with authorized attempts passed. No integration, owner acceptance, independent
002 verdict or supported runtime qualification follows.

## Local checkpoint after independent verification 003 — 2026-12-13

Verification 002 recommended remaining qualification. Q01 reproduced #20 on
`2228ca70c26f9e9cf4a7ed44f2d417c6bdd1fd53`. Remediation 003 replaced
temporary-root-dependent ownership with an inode-bound open-file-description
lock. [Antigravity](evidence/i2-independent-verification-003/README.md) verified
the tested macOS paths and reported no new confirmed defect. Linux remains
inconclusive. Keep #10 and #20 open. The administrative checkpoint preserved
the reviewed source and evidence without rerunning suites, executing Q02 or
contacting Foundry. See [HANDOFF](HANDOFF.md) for the proposed next unit.
I2 remains unaccepted and M0 unqualified.

## 2026-12-19 — Linux Q01 accepted

The owner accepted [Linux Q01 001](evidence/i2-linux-q01-001/README.md) on
`e1aa2fe` following Antigravity's independent evidence review. This resolves
#10 and #20 within scope and supersedes the earlier hold on those issues.
Attempt 1 remains INCONCLUSIVE. Attempt 2 passed the 10 contests, 16 permanent
cases, both 003 probes and a supplemental observation on Linux ext4.
The [disposition](evidence/i2-linux-q01-001-disposition.md) records the one-time
rerun exception, observation limits and post-run binary checks. Manifest SHA-256
`cc8a8b8cc65197e99fedb42569a587268b8a517ae903691f202f506c71c8adf1`.

[Q02](q02-assignment.md) awaits owner authorization. Q07 remains outstanding.
I2 remains UNACCEPTED and M0 remains UNQUALIFIED.

## 2026-12-19 — Q02 suspended after macOS schedule 1

This entry supersedes the earlier pending Q02 status. On `db74120`, macOS 001
was INCONCLUSIVE. The owner separately authorized 002 with an isolated positive
control. It failed when an unleased writer committed an intent after ownership
acquisition. The owner accepted [Antigravity's review and both results](evidence/i2-macos-q02-disposition.md).
That record includes both manifest hashes. F-01 is confirmed. Additional F-02
paths remain unverified. [#22](https://github.com/admbahm/DryDock/issues/22)
blocks #11 and #9. Q01 remains accepted.

[Alternative 3](decisions.md#i2-remediation-004) is approved. The
[004 assignment](i2-remediation-004-assignment.md) awaits release. No later Q02
schedules or Linux Q02 ran. I2 remains UNACCEPTED and M0 remains UNQUALIFIED.

## 2026-12-19 — I2 Remediation 004 implementation accepted (macOS verification 003)

Supersedes the awaiting-release status above for the Remediation 004 implementation
candidate (uncommitted over `5102d99b`, pre-administration implementation diff SHA-256
`0b52ada8eebe6444f2ca4da64c0719ab29b3b78be2199870d5ed50b0f62bbf7b`). Junie implemented
Alternative 3 in `internal/storage/{open.go,ownership.go}` with permanent regressions
and documented fixture adaptations; Codex completed the bounded Schedule 3 test-helper
cleanup correction and ran [Verification 003](evidence/i2-remediation-004-verification-003/README.md)
(manifest SHA-256 `99f3d83fe97f31538e0ee319bbeb6cc78223aef790a66213e6a3889ea7144bd2`,
89 entries; 59/59 commands, 35/35 selections, 32/32 clean Schedule 3 child exits,
10 compatible independent assertions, full/race suites with 75.5%/72.5%/78.3% coverage,
`go vet`, and clean teardown on macOS 27.2.1 arm64 APFS, Go 1.24.5).

Following Antigravity's Independent Review 003 (**PASS**) and Codex's administrative
closeout reviews, the owner accepted Remediation 004 within bounded implementation scope,
recorded limitation dispositions (including the 12-path mutation inventory: three paths with
direct observer-denial assertions, one separately tested schema observation and
initialization-prevention path, and eight remaining paths without individual direct
observer-denial assertions) in [i2-remediation-004-disposition.md](evidence/i2-remediation-004-disposition.md),
and authorized one selective local closeout commit (unpushed; resolve via
`git log -1 --format=%H -- docs/evidence/i2-remediation-004-disposition.md`). Stopped
attempts [Verification 001](evidence/i2-remediation-004-verification-001/README.md) and
[Verification 002](evidence/i2-remediation-004-verification-002/README.md) remain
immutable historical records. Primary implementation responsibility transitioned to
Antigravity with separate independent review required for future changes. For Q02
Schedule 5 (diagnostic sidecar hard-link concern; no formal qualification result), the
owner selected Option B (pre-Q02 engineering disposition under separate work package
**I2 Remediation 005 — Diagnostic Sidecar Integrity**). #22 remains OPEN pending formal
Q02 confirmation; Q02 remains suspended pending Remediation 005 and separate authorization
for [macOS requalification](q02-assignment.md); Linux confirmation remains outstanding;
I2 remains UNACCEPTED and M0 remains UNQUALIFIED.

## 2026-12-19 — I2 Remediation 005 implementation accepted (macOS verification 002)

Supersedes the pending Remediation 005 status above over committed Remediation 004 base
`381993d0f6e026738cec5c05a833669e838a8751` (corrected candidate diff SHA-256
`8fd9d14de3f5ad290fcfbe0ca30c3efaf5aade900f0a34c9a646b1218b7f86eb`, modifying only
`internal/storage/ownership.go` and `internal/storage/ownership_test.go`). Under
[#23](https://github.com/admbahm/DryDock/issues/23) and the approved
[Remediation 005 assignment](i2-remediation-005-assignment.md) (`abf81959...`), Antigravity
hardened diagnostic sidecar handling (`ErrUnsafeDiagnosticSidecar`, `validateExistingSidecar`,
non-truncating `writeDiagnosticSidecar`, `sf.Chmod(0o600)`, `fileNlink`) and added
`TestDiagnosticSidecarIntegrity` (6 subtests). [Verification 001](evidence/i2-remediation-005-verification-001/README.md)
stopped **INCONCLUSIVE** at sandbox `pgrep` teardown (manifest `20584302...`, preserved
immutable). Following Codex Independent Review 001 (`F-01`–`F-04`) and bounded corrections,
[Verification 002](evidence/i2-remediation-005-verification-002/README.md) passed offline
on macOS 27.2.1 arm64 APFS, Go 1.24.5 (manifest `eb87111e...`, 65 entries; frozen
`cd299a26...`, 10 entries; 42/42 commands, 16/16 raw-log test invocations, 11 binaries
incl. unexecuted Linux amd64 cross-compile, 75.5%/73.0%/78.3% race coverage, 42/42
`ESRCH` process-group teardown).

Following Codex Independent Review 002 (**PASS WITH NON-BLOCKING OBSERVATIONS** `OBS-01`–`OBS-03`),
the owner accepted Remediation 005 within implementation scope and recorded dispositions in
[i2-remediation-005-disposition.md](evidence/i2-remediation-005-disposition.md) (resolve
the eventual selective local closeout commit via
`git log -1 --format=%H -- docs/evidence/i2-remediation-005-disposition.md`). Primary
implementation responsibility transitions back to Codex with Antigravity resuming the
independent reviewer role. #23, #22, #11, and #9 remain **OPEN**; Q02 remains **SUSPENDED**
(`i2-macos-q02-003` unused); Schedule 5 has **NO FORMAL QUALIFICATION RESULT**; Linux
runtime confirmation remains outstanding; I2 remains **UNACCEPTED** and M0 remains **UNQUALIFIED**.

## 2026-12-19 — Q02 macOS 003 accepted within macOS scope

Supersedes the pending status above. The owner accepted [Q02 macOS 003](evidence/i2-macos-q02-003-disposition.md)
on `ecfc0e5` after Antigravity Evidence Review 001. All five schedules and 13
subtests passed in one attempt. The sealed packet and external launcher records
are preserved separately. No race-detector qualification was performed. Q01 remains
accepted. macOS 001 remains INCONCLUSIVE and 002 remains FAIL. Linux Q02 planning
is next. #9, #11, #22 and #23 stay open. I2 UNACCEPTED · M0 UNQUALIFIED.

## Q02 owner acceptance · macOS 003 and Linux 001

Superseding the earlier Linux pending status, the owner accepted [overall Q02](evidence/i2-linux-q02-001/README.md) on ecfc0e5.
Each platform passed all five schedules and thirteen subtests. S1–3 confirm Remediation 004,
S4 covers live and confirmed-death recovery with single settlement, and S5 confirms Remediation 005.
Gate 5 manifest 87f8b41c892dcfe3a2e9a69da3ca930fb51f3075c5a7e7c9f4c201b6ccb51df0.
Q01 remains accepted. macOS 001 remains INCONCLUSIVE and 002 remains FAIL.
Q03 planning only. Q07 remains outstanding. I2 UNACCEPTED · M0 UNQUALIFIED.
