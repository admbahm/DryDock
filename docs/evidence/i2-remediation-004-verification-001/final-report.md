# Remediation 004 follow-up — final report

## A. Executive verdict

**BLOCKED — ADDITIONAL OWNER DISPOSITION REQUIRED.** The first required build
gate failed because the new test helper references undefined `sql.ErrDBClosed`.
The runner stopped before behavioral tests and was not retried. No conclusion
about Remediation 004 runtime behavior or acceptance is supported.

## B. Candidate and environment

- Branch: `feat/i2-persistent-control-plane`.
- HEAD: `5102d99b7a88d806c5bd24af25f88aacdfae3c22`; parent:
  `db741204176f5ef0f8bdec17152531152bf897b5`.
- Initial binary diff SHA-256 recorded at baseline:
  `4a7a23cfdf0558e6ef90b895d1582a2b6639c30d5aaabafd857df68173d9c9b5`.
- Corrected candidate diff SHA-256:
  `51319b2c4683547de0bd85dd927411086551299eac46b05569bab51d41cfa5f2`.
- `ownership_test.go` diff-from-HEAD SHA-256:
  `8ee01f49d3979c49d8556eb556a661b436f27eb26e5a34a431e0e4996a8b86b8`.
- macOS `27.2.1`, Darwin `27.2.0`, arm64, Go `1.24.5`; 14 CPUs, 36 GiB
  memory. The environment log's `stat -f %T` value is `/`, which does not
  establish the filesystem type; no filesystem-type claim is made.
- Go module operations used `GOTOOLCHAIN=local`, `GOPROXY=off`, `GOSUMDB=off`,
  `GOWORK=off`, an isolated `GOCACHE`, and the existing module cache. `go mod
  verify` passed; no dependency was installed or upgraded.

## C. F-01 through F-05

| Finding | Result | Disposition |
| --- | --- | --- |
| F-01 · Raw artifacts/assertions omitted | INCONCLUSIVE | Raw provenance and the failed compiler output are retained, but none of the required behavioral or compatible independent assertions ran. |
| F-02 · Post-successor state comparison | INCONCLUSIVE | The corrected assertion snapshots the successor before and after stale-handle use, but its test binary did not compile. |
| F-03 · Synchronization | INCONCLUSIVE | Elapsed-time ordering was removed in favor of lease/pool observations and child request/result barriers. These were not executed; direct and inferred conditions are distinguished in `acceptance.md`. |
| F-04 · Absolute helper path | INCONCLUSIVE | The helper now resolves and checks `os.Executable`; no helper ran. |
| F-05 · Source/dependency inventory | INCONCLUSIVE | Internal Go source hashes, `go.mod`, `go.sum`, module graph, package dependencies, overlay sources, toolchain, flags and platform were recorded. No executable was produced or used, so executable provenance is absent. |

## D. Test-only changes

Only `internal/storage/ownership_test.go` was changed in this follow-up. It
replaces the tautological stale-handle comparison with a successor snapshot
before/after the stale call and requires `ErrOwnershipRequired`; uses explicit
commit/rollback and release/close barriers; adds a separate-process contender
protocol; and uses a verified absolute test executable path. The exact final
file diff from `HEAD` is retained; because the initial candidate was already
uncommitted, that diff also includes the prior Remediation 004 candidate work.
See `followup-test-changes.md`.

## E. Production and existing candidate files

The production files remained byte-identical to their starting hashes:

- `internal/storage/open.go`: `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8`.
- `internal/storage/ownership.go`: `3362d0cd07ee635d58a314de22ab39238b256b22c0248d7768d4b067a331a23d`.

No other pre-existing candidate source file was edited. Final tracked modifications
are exactly the six paths present at task start; the index is clean. The four
unrelated untracked investigation files remain present and their final hashes
are recorded in `final-integrity.log`.

## F. Acceptance matrix

| Criterion | Result | Evidence |
| --- | --- | --- |
| A1 · Candidate/scope integrity | PASS | `candidate-initial.md`, `environment.txt`, `final-integrity.log`. |
| A2 · Transaction handoff / F-02 | INCONCLUSIVE | No behavioral test executed. |
| A3 · Deterministic ordering / F-03 | INCONCLUSIVE | No behavioral test executed. |
| A4 · Absolute helper executable / F-04 | INCONCLUSIVE | Static source correction only; no helper execution. |
| A5 · Focused, permanent, compatible and full regressions | FAIL | Required `go test -c` failed before any test run; execution stopped. |
| A6 · Source/build provenance / F-05 | INCONCLUSIVE | Source and module inventories exist; no binary hash-at-use exists. |
| A7 · Historical evidence and limitations | INCONCLUSIVE | Historical packet manifests and Q02 source snapshots were checked. The original Q01 Remediation 003 candidate list was not independently reconstructed from baseline `2228ca7` plus its patch in this stopped attempt. |
| A8 · Evidence integrity and cleanup | PASS | `final-integrity.log` and new packet manifest; the isolated runner directory was removed. |

## G. Commands and results

The reviewed `verification-runner.sh` was invoked exactly once. Historical packet
checks, Q02 source comparisons against `db741204`, Q01 checkpoint-source checks
against `f687329`, module/package inventories, `go mod verify`, formatting and
whitespace checks passed before the build gate. The first focused command,
`go test -c -o <isolated>/bin/storage-focused.test ./internal/storage`, exited
`1` with:

```text
internal/storage/ownership_test.go:954:25: undefined: sql.ErrDBClosed
```

The raw compiler output is in `build-storage-focused.log`; the ordered command
and exit record is `executions.tsv`; cleanup is `cleanup.txt`. No test executable
was produced. No behavioral, independent assertion, full suite, race, coverage,
or vet command ran. This failure was not corrected or retried.

## H. Evidence packet

Packet: `docs/evidence/i2-remediation-004-verification-001/`.
It contains frozen acceptance, finding and compatibility matrices, candidate
diffs, source/module/package inventories, historical integrity logs, the runner,
raw build failure, stop report, post-stop integrity record, and final manifest.
The manifest SHA-256 is recorded after creation in the repository-side final
response.

## I. Independent assertion compatibility

`independent-assertions.md` identifies selected unchanged assertions and fixture
conflicts. The overlay and archived source hashes are retained. Because the build
failed, **no independent assertion is reported as passed**. Legacy fixtures that
assume unleased writable stores, duplicate ownership, or a worker operation
without an authorized attempt remain explicitly incompatible; no fixture was
adapted or weakened.

## J. Historical evidence integrity

- Original Remediation 004 manifest hash remains
  `012e1478b112724259050a9e3d3fd9eb038b01815b50a72a9f76ac375557ea6d`; its
  packet verifies. Its original `ownership_test.go` hash is retained as
  `cb542ea02630497f824a64e7bf28d77ea64285bcad80fa0ebeaf0d068936dbc3`; the
  intentional follow-up file hash is `3c509aba44cd3976ab0110136c24d88bc29287dcc6cd1440f1e57faaa7743da7`.
- Q01 remediation/independent packet manifests and the Q01 checkpoint source
  list against `f687329` passed. The separate Q01 candidate source list was
  preserved and manifest-verified but not rebuilt against its `2228ca7` plus
  patch source snapshot; this remains Not verified.
- Q02 macOS 001/002 manifests and frozen lists passed; both source lists matched
  their recorded `db741204` source candidate. Remediation 001's packet manifest
  also passed.
- No historical manifest, checkpoint, source archive, probe, or assertion file
  was modified.

## K. Remaining gaps and limitations

- No Schedule 1, 2, or 3 behavior was established, and no preserved independent
  assertion result is available from this attempt.
- The SQL rollback-command-failure/connection-disposal branch remains
  un-fault-injected. It concerns the Remediation 004 transaction-resolution
  invariant; whether the owner requires this targeted evidence for Remediation
  004 acceptance or assigns it to a later unit is unresolved. This report does
  not authorize a fault-injection campaign.
- Individual observer-denial tests do not directly exercise every protected
  mutator. The shared mutation boundary may reduce the needed test set, but a
  complete source-to-mutator mapping was not established here. Because this
  concerns the Remediation 004 ownership invariant, additional evidence or an
  explicit owner disposition is required before claiming exhaustive coverage;
  it is not represented as a Linux/Q02 result.
- The local filesystem type is not established by the captured `stat` output.
- No Linux behavior, formal Q02 resumption, Q03/Q07 qualification, worker/provider
  execution, production effects, or human acceptance is claimed.

## L. Cleanup and final repository state

The runner exited `1`; its unique temporary cache, binary directory and test
`TMPDIR` were removed. Test helper processes were never started. Final integrity
checks confirmed the expected branch/HEAD/parent, clean index, six pre-existing
tracked modifications, unchanged production hashes, original Remediation 004
manifest, historical packet manifests, and four pre-existing untracked files.
No stage, commit, push, merge, issue update, host contact, or dependency
installation occurred.

## M. Recommendation and authorization boundary

**BLOCKED — ADDITIONAL OWNER DISPOSITION REQUIRED.** The owner must authorize a
test-helper correction and a new verification attempt. No correction or retry is
authorized by this report. Remediation 004 remains unaccepted, Q02 remains
suspended, I2 remains UNACCEPTED, and M0 remains UNQUALIFIED.