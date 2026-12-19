## Local execution boundary

Planned behavioral commands run only the explicit packages
`./internal/contract`, `./internal/storage`, and `./internal/controller`. The
repository search for `net/http`, HTTP request helpers, SSH, Docker client use,
and `exec.Command` found no network/SSH use in those test packages. The only
Docker command found is `exec.CommandContext(..., "docker", "info", ...)` in
`internal/sandbox/preflight.go`; the sandbox package is inventoried but not run.

The subprocesses in the selected tests are the test executable itself: ownership
holder/observer/contender helpers and the controller crash-boundary helper. They
receive only synthetic database paths and test protocol variables. No worker,
model, provider, container, campaign, remote host, or application server is
started.

The runner sets `GOTOOLCHAIN=local`, `GOPROXY=off`, `GOSUMDB=off`, `GOWORK=off`,
an empty `GOFLAGS`, a fresh temporary `GOCACHE`, and a fresh test `TMPDIR`.
`GOMODCACHE` is the pre-existing local cache and is not modified; no installation
or upgrade command is used. It records the environment and exact command/output
for each build and run. Test binaries are hashed immediately after building and
immediately before and after each execution.

This establishes a local test boundary only; it is not Linux qualification,
formal Q02, or evidence about actual engineering-worker execution.