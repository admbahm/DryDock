# Proposed Measurement-Only Compilation & Execution Plan (C1A-05 — Proposal Only)

**PROPOSAL ONLY — NOT AUTHORIZED AND NOT EXECUTED IN GATE C1-A2.**

## 1. Inert Adapter Identity

- Source proposal: `docs/q03-gate-c1a2/zz_q03_measure_test.go.txt` (SHA-256 `35030cc723c425a50855c0e7e86513b0986afc60fa6eed2b3e98bf581c5a9cf6`, `/opt/homebrew/bin/gofmt -e` clean).
- Zero changes to production `internal/storage/open.go` (`b05e4f12...`), frozen R9 `overlay.go.txt` (`9b1dd1b2...`), or `hooks_uninstrumented.go.txt` (`b4ff2f56...`).

## 2. Proposed Execution Sequence (Requires Separate Owner Authorization)

1. Create a fresh disposable clone of `37ccbc10`, detach to `ecfc0e5`, verify `source.sha256` (23/23).
2. Materialize `overlay.go.txt` -> `internal/storage/zz_q03_qual_test.go`, `hooks_uninstrumented.go.txt` -> `internal/storage/zz_q03_hooks_test.go`, and `zz_q03_measure_test.go.txt` -> `internal/storage/zz_q03_measure_test.go`.
3. Build offline (`Go 1.24.5`, `GOTOOLCHAIN=local`, `CGO_ENABLED=0`, `GOPROXY=off`, `GOSUMDB=off`, `GOOS=darwin GOARCH=arm64`):
   `go test -c -o <measurement_dir>/storage.measure.test ./internal/storage`
4. Execute ONLY `TestQ03MeasureRowEFixtures` with `DD_Q03_MEASURE_OUT=<measurement_dir>/fixture-sizes.json` and `DD_Q03_OVERLAY_PATH=<r9_dir>/overlay.go.txt`:
   `<measurement_dir>/storage.measure.test -test.v -test.count=1 -test.run=^TestQ03MeasureRowEFixtures$`
5. Validate output `fixture-sizes.json` via `checks.validate_fixture_sizes` against R9 `cases.json["obligations"]["calibration_policy"]`.
6. Remove disposable measurement clone and `storage.measure.test`; seal `<measurement_dir>/manifest.sha256`; return for owner review before Gate C1-B.
