# Development and bootstrap

Go 1.24+, Python 3 and cached dependencies pinned in `go.mod`/`go.sum` support
the local checks. The I2 candidate uses `modernc.org/sqlite v1.38.2`; an offline
run requires those modules already available. No model account or Docker daemon
is required for the I2 unit suite. Missing dependencies are a reported blocker,
not permission to install them. A Linux preflight test outside the bounded I2
suite may inspect Docker metadata but creates no jobs.

```sh
gofmt -w cmd/drydock/*.go internal/sandbox/*.go tools/m0probe/*.go
go test ./...
go vet ./...
python3 -m unittest discover -s tools/m0probe -p 'test_*.py'
go build -o bin/drydock ./cmd/drydock
GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -o bin/m0probe ./tools/m0probe
GOOS=linux GOARCH=amd64 go vet ./tools/m0probe
```

Never format `docs/evidence/` snapshots. A cross-build is not a Linux execution
or isolation test. If the environment restricts cache writes, set GOCACHE to an
approved writable directory. Build outputs in `bin/`, Python bytecode caches and
IDE files are ignored. Evidence archives are intentionally versioned, not caches.

The Go module remains `drydock`; changing its import path to the GitHub module
path is deferred rather than mixed into publication housekeeping. Isolated I2
contract/controller/storage APIs and SQLite persistence now exist. Current
implementation and review status are in [HANDOFF](HANDOFF.md); the general checks
above are not authorization to run campaigns or expand the active task.

## I2 independent verification

For the [003 checkpoint](evidence/i2-independent-verification-003/README.md),
verify the reviewed source, the recorded documentation differences and both
evidence packets using the checkpoint procedure. Follow [HANDOFF](HANDOFF.md)
for the next gate. Use only cooperating binaries with the same ownership
protocol on a given ledger.

The following historical procedure applies to [002](evidence/i2-remediation-002/README.md)
at `2228ca70c26f9e9cf4a7ed44f2d417c6bdd1fd53`.
Verify both hash lists before and after. Use disposable databases only. Do not
run the archived scratch runner, install dependencies, contact providers, dispatch
workers, alter evidence or repair failures as part of independent review.

```sh
packet=docs/evidence/i2-remediation-002
shasum -a 256 -c "$packet/candidate.sha256"
(cd "$packet" && shasum -a 256 -c manifest.sha256)
python3 "$packet/verify.py.txt" current preserved probes adapted repeat race vet
```

The replay helper uses local Go and cached modules offline, writes overlays and
logs into a new temporary directory and reports each exit code. Expect an overall
failure if any suite fails. Preserve the original independent sources unmodified.
Inspect the separate fixture changes before interpreting adjusted results.
The probe overlay excludes the promoted test file to avoid duplicate helpers.
Review both the legacy replacement assertion (which can hit NOT NULL first)
and `TestV2IntentBindingCannotBeReplaced` with all required columns.
Current-schema only, with migration and export deferred under DD-E10.
Local test passes do not qualify Linux or constitute acceptance.

## Known execution-host bootstrap

The operator manually installed the following on Ubuntu 24.04 amd64 from the
signed Docker/Ubuntu repositories; these are observed versions, not a universal
installation recommendation:

| Package | Version |
| --- | --- |
| docker-ce, docker-ce-cli, docker-ce-rootless-extras | 5:29.8.1-1~ubuntu.24.04~noble |
| containerd.io | 2.3.6-1~ubuntu.24.04~noble |
| slirp4netns | 1.2.1-1build2 |
| libslirp0 | 4.7.0-1ubuntu3.1 |

Operator actions masked system docker.service/docker.socket/containerd.service,
enabled lingering for the ordinary user, and loaded nf_tables. Existing subordinate
IDs and cgroup-v2 cpu/memory/pids delegation needed no modification. AppArmor and
user-namespace restrictions were not disabled. No unrestricted passwordless sudo
was granted. Future privileged changes remain manual operator work; never ask an
agent to handle the operator's password.

Unprivileged setup used the packaged rootless setup tool, user D-Bus and the user
Docker systemd service with `{"log-driver":"none","live-restore":false}`.
Rootless daemon availability is not qualification. The exact user service and
runtime versions are in m0-004. These records include host-specific prototype
paths; they must not become a fixed deployment API.

Runtime qualification is paused. The live `tools/m0probe/behavior.py` now starts
the bounded stop request asynchronously and keeps draining attached stdout and
stderr; its local regression covers a bounded output flood and process-tree
reaping. This does not demonstrate Docker container/job-cgroup cleanup for the
repaired harness, and it does not qualify a runtime. Do not run the full
`inventory.py` or `behavior.py` campaign as part of Issue #1. Any later M0
campaign requires a new identity and separate authorization. No M1 authorization
is implied.
