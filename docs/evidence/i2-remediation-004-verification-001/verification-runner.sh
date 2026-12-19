#!/bin/bash
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
EVIDENCE="$ROOT/docs/evidence/i2-remediation-004-verification-001"
cd "$ROOT"

ORIGINAL_TMPDIR=${TMPDIR:-/tmp}
WORK=$(mktemp -d "$ORIGINAL_TMPDIR/drydock-rem004v001.XXXXXX")
case "$WORK" in
	"$ORIGINAL_TMPDIR"/drydock-rem004v001.*) ;;
	*) printf 'refusing unexpected temporary directory: %s\n' "$WORK" >&2; exit 125 ;;
esac
mkdir -p "$WORK/bin" "$WORK/cache" "$WORK/tmp"
MODULE_CACHE=$(go env GOMODCACHE)
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOFLAGS=
export GOCACHE="$WORK/cache" GOMODCACHE="$MODULE_CACHE" TMPDIR="$WORK/tmp"

cleanup() {
	status=$?
	trap - EXIT
	{
		printf 'runner_exit=%s\n' "$status"
		printf 'temporary_directory=%s\n' "$WORK"
		if [ -d "$WORK" ]; then
			rm -rf "$WORK"
		fi
		if [ ! -e "$WORK" ]; then
			printf 'temporary_directory_removed=yes\n'
		else
			printf 'temporary_directory_removed=no\n'
			status=125
		fi
	} >> "$EVIDENCE/cleanup.txt"
	exit "$status"
}
trap cleanup EXIT

record() {
	name=$1
	shift
	log="$EVIDENCE/$name.log"
	{
		printf 'started_utc=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
		printf 'cwd=%s\n' "$ROOT"
		printf 'GOTOOLCHAIN=%s GOPROXY=%s GOSUMDB=%s GOWORK=%s GOFLAGS=%s\n' "$GOTOOLCHAIN" "$GOPROXY" "$GOSUMDB" "$GOWORK" "$GOFLAGS"
		printf 'GOCACHE=%s GOMODCACHE=%s TMPDIR=%s\n' "$GOCACHE" "$GOMODCACHE" "$TMPDIR"
		printf 'argv='
		printf ' %q' "$@"
		printf '\n'
	} > "$log"
	set +e
	"$@" >> "$log" 2>&1
	rc=$?
	set -e
	{
		printf 'finished_utc=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
		printf 'exit_code=%s\n' "$rc"
	} >> "$log"
	printf '%s\t%s\t%s\n' "$name" "$rc" "$log" >> "$EVIDENCE/executions.tsv"
	return "$rc"
}

must_record() {
	name=$1
	shift
	if record "$name" "$@"; then
		return 0
	else
		rc=$?
		printf 'STOP: %s exited %s; no later verification command will run.\n' "$name" "$rc" >> "$EVIDENCE/STOP.txt"
		exit "$rc"
	fi
}

build_test() {
	name=$1
	pkg=$2
	shift 2
	bin="$WORK/bin/$name.test"
	must_record "build-$name" go test -c "$@" -o "$bin" "$pkg"
	sha=$(shasum -a 256 "$bin" | awk '{print $1}')
	printf '%s\t%s\t%s\t%s\n' "$name" "$sha" "$bin" "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" >> "$EVIDENCE/test-binaries.tsv"
	printf '%s\n' "$sha" > "$WORK/bin/$name.sha256"
}

run_test() {
	name=$1
	build_name=$2
	shift 2
	bin="$WORK/bin/$build_name.test"
	expected=$(<"$WORK/bin/$build_name.sha256")
	actual=$(shasum -a 256 "$bin" | awk '{print $1}')
	log="$EVIDENCE/$name.log"
	{
		printf 'started_utc=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
		printf 'binary=%s\n' "$bin"
		printf 'binary_sha256_before=%s\n' "$actual"
		printf 'binary_sha256_at_build=%s\n' "$expected"
		printf 'cwd=%s\n' "$ROOT"
		printf 'GOTOOLCHAIN=%s GOPROXY=%s GOSUMDB=%s GOWORK=%s GOFLAGS=%s\n' "$GOTOOLCHAIN" "$GOPROXY" "$GOSUMDB" "$GOWORK" "$GOFLAGS"
		printf 'GOCACHE=%s GOMODCACHE=%s TMPDIR=%s\n' "$GOCACHE" "$GOMODCACHE" "$TMPDIR"
		printf 'argv=%s' "$bin"
		printf ' %q' "$@"
		printf '\n'
	} > "$log"
	if [ "$actual" != "$expected" ]; then
		printf 'binary_hash_mismatch=yes\nexit_code=125\n' >> "$log"
		printf '%s\t125\t%s\n' "$name" "$log" >> "$EVIDENCE/executions.tsv"
		printf 'STOP: %s executable changed before use.\n' "$name" >> "$EVIDENCE/STOP.txt"
		exit 125
	fi
	set +e
	"$bin" "$@" >> "$log" 2>&1
	rc=$?
	set -e
	after=$(shasum -a 256 "$bin" | awk '{print $1}')
	{
		printf 'binary_sha256_after=%s\n' "$after"
		printf 'finished_utc=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
		printf 'exit_code=%s\n' "$rc"
	} >> "$log"
	printf '%s\t%s\t%s\n' "$name" "$rc" "$log" >> "$EVIDENCE/executions.tsv"
	if [ "$after" != "$expected" ]; then
		printf 'STOP: %s executable hash changed during execution.\n' "$name" >> "$EVIDENCE/STOP.txt"
		exit 125
	fi
	if [ "$rc" -ne 0 ]; then
		printf 'STOP: %s exited %s; no later verification command will run.\n' "$name" "$rc" >> "$EVIDENCE/STOP.txt"
		exit "$rc"
	fi
}

{
	printf 'recorded_utc=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
	printf 'branch=%s\n' "$(git branch --show-current)"
	printf 'head=%s\n' "$(git rev-parse HEAD)"
	printf 'parent=%s\n' "$(git rev-parse HEAD^)"
	printf 'go_version=%s\n' "$(go version)"
	printf 'os_release:\n'
	sw_vers
	printf 'kernel=%s\n' "$(uname -a)"
	printf 'architecture=%s\n' "$(uname -m)"
	printf 'go_executable=%s\n' "$(command -v go)"
	printf 'cpu_count=%s\n' "$(sysctl -n hw.ncpu)"
	printf 'memory_bytes=%s\n' "$(sysctl -n hw.memsize)"
	printf 'filesystem_type=%s\n' "$(stat -f %T "$ROOT")"
	printf 'filesystem_usage:\n'
	df -P "$ROOT"
	printf 'go_environment:\n'
	go env GOOS GOARCH CGO_ENABLED GOROOT GOMODCACHE GOTOOLCHAIN GOPROXY GOSUMDB
	printf 'isolated_build_cache=%s\n' "$GOCACHE"
	printf 'isolated_test_tmpdir=%s\n' "$TMPDIR"
	printf 'repository_status_before_behavioral_checks:\n'
	git status --short --branch -uall
} > "$EVIDENCE/environment.txt" 2>&1

{
	printf 'recorded_utc=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
	git ls-files internal | while IFS= read -r path; do
		case "$path" in
			*.go) shasum -a 256 "$path" ;;
		esac
	done
	shasum -a 256 go.mod go.sum
} > "$EVIDENCE/source-hashes.txt"

shasum -a 256 \
	docs/evidence/i2-remediation-001/contract_adversarial_test.go.txt \
	docs/evidence/i2-remediation-001/storage_adversarial_test.go.txt \
	docs/evidence/i2-remediation-001/controller_adversarial_test.go.txt \
	docs/evidence/i2-independent-verification-003/scratch/probe003/zz_independent_003_probe_test.go.txt \
	"$EVIDENCE/independent-overlay.json" > "$EVIDENCE/independent-source-hashes.txt"

# Verify closed packet bytes and historical source lists against the exact
# source commits named by their records, never against the later candidate.
must_record historical-remediation-001-manifest sh -c 'cd docs/evidence/i2-remediation-001 && shasum -a 256 -c manifest.sha256'
must_record historical-q01-remediation-003-manifest sh -c 'cd docs/evidence/i2-remediation-003 && shasum -a 256 -c manifest.sha256'
must_record historical-q01-independent-003-manifest sh -c 'cd docs/evidence/i2-independent-verification-003 && shasum -a 256 -c manifest.sha256'
must_record historical-q01-checkpoint-source bash -c 'set -euo pipefail; commit=f6873291465dbdcb04ff9cf59aa9c48def1cdaff; while read -r expected path; do actual=$(git show "$commit:$path" | shasum -a 256 | awk "{print \$1}"); if [ "$actual" != "$expected" ]; then printf "MISMATCH %s expected=%s actual=%s\n" "$path" "$expected" "$actual"; exit 1; fi; printf "PASS %s %s\n" "$path" "$actual"; done < docs/evidence/i2-independent-verification-003/checkpoint.sha256'
must_record historical-q02-001-packet sh -c 'cd docs/evidence/i2-macos-q02-001 && shasum -a 256 -c manifest.sha256 && shasum -a 256 -c frozen.sha256'
must_record historical-q02-002-packet sh -c 'cd docs/evidence/i2-macos-q02-002 && shasum -a 256 -c manifest.sha256 && shasum -a 256 -c frozen.sha256'
for packet in docs/evidence/i2-macos-q02-001/source.sha256 docs/evidence/i2-macos-q02-002/source.sha256; do
	name=$(basename "$(dirname "$packet")")
	must_record "historical-${name}-source" bash -c 'set -euo pipefail; commit=db741204176f5ef0f8bdec17152531152bf897b5; list=$1; while read -r expected path; do actual=$(git show "$commit:$path" | shasum -a 256 | awk "{print \$1}"); if [ "$actual" != "$expected" ]; then printf "MISMATCH %s expected=%s actual=%s\n" "$path" "$expected" "$actual"; exit 1; fi; printf "PASS %s %s\n" "$path" "$actual"; done < "$list"' _ "$packet"
done
must_record historical-remediation-004-original-manifest sh -c 'cd docs/evidence/i2-remediation-004-local && shasum -a 256 -c manifest.sha256'
must_record historical-remediation-004-original-source bash -c 'set -euo pipefail; while read -r expected path; do if [ "$path" = "internal/storage/ownership_test.go" ]; then if [ "$expected" != "cb542ea02630497f824a64e7bf28d77ea64285bcad80fa0ebeaf0d068936dbc3" ]; then printf "unexpected starting-candidate hash for %s: %s\n" "$path" "$expected"; exit 1; fi; printf "EXPECTED_FOLLOWUP_DIFFERENCE %s original=%s current=%s\n" "$path" "$expected" "$(shasum -a 256 "$path" | awk "{print \$1}")"; continue; fi; actual=$(shasum -a 256 "$path" | awk "{print \$1}"); if [ "$actual" != "$expected" ]; then printf "MISMATCH %s expected=%s actual=%s\n" "$path" "$expected" "$actual"; exit 1; fi; printf "PASS %s %s\n" "$path" "$actual"; done < docs/evidence/i2-remediation-004-local/source.sha256'

must_record module-list go list -m -json all
must_record module-graph go mod graph
must_record package-dependencies go list -deps -test -f '{{.ImportPath}} {{join .Imports " "}}' ./internal/contract ./internal/storage ./internal/controller
must_record test-package-list go list -test -json ./internal/contract ./internal/storage ./internal/controller

must_record dependency-verification go mod verify

git diff --binary HEAD > "$EVIDENCE/candidate-corrected.diff"
git diff -- internal/storage/ownership_test.go > "$EVIDENCE/ownership_test-from-head.diff"
shasum -a 256 "$EVIDENCE/candidate-corrected.diff" "$EVIDENCE/ownership_test-from-head.diff" > "$EVIDENCE/candidate-diff-hashes.txt"

must_record format-check gofmt -d internal/storage/open.go internal/storage/ownership.go internal/storage/ownership_test.go internal/storage/store_test.go internal/storage/review002_test.go internal/storage/correctness_test.go
must_record whitespace-check git diff --check

# Focused Remediation 004 and permanent Q01 ownership regressions.
build_test storage-focused ./internal/storage
run_test focused-schedule-1 storage-focused -test.v -test.count=1 -test.timeout=90s -test.run '^TestPreopenedObserversCannotMutateDuringOwnership$'
run_test focused-schedule-2 storage-focused -test.v -test.count=1 -test.timeout=90s -test.run '^(TestOwnershipAcquiredDuringObserverOpen|TestOwnershipAcquiredDuringObserverOpenInOtherProcess)$'
run_test focused-schedule-3 storage-focused -test.v -test.count=1 -test.timeout=90s -test.run '^TestOwnershipLeaseSpansTransactionResolution$'
run_test permanent-q01-identity storage-focused -test.v -test.count=1 -test.timeout=90s -test.run '^TestOwnershipIdentity$'
for iteration in 1 2 3 4 5; do
	run_test "repeat-schedule-3-$iteration" storage-focused -test.v -test.count=1 -test.timeout=90s -test.run '^TestOwnershipLeaseSpansTransactionResolution$'
done

# Preserved independent assertions: only tests frozen as compatible are selected.
build_test contract-independent ./internal/contract -overlay="$EVIDENCE/independent-overlay.json"
run_test independent-contract-strict-json contract-independent -test.v -test.count=1 -test.timeout=90s -test.run '^TestIndependentStrictJSON$'
build_test storage-independent ./internal/storage -overlay="$EVIDENCE/independent-overlay.json"
run_test independent-storage-compatible storage-independent -test.v -test.count=1 -test.timeout=120s -test.run '^(TestIndependentOwnership|TestIndependentDigestBinding|TestIndependentAttemptsAndReserve|TestIndependentUnexpectedSchema|TestIndependentOwnershipPositiveControls|TestIndependentConnectionPragmas|Test003IndependentSQLiteCompatAndDescriptorLifetime|Test003IndependentFailClosedTargetsAndInodeReplacement)$'
build_test controller-independent ./internal/controller -overlay="$EVIDENCE/independent-overlay.json"
run_test independent-controller-live-owner-recovery controller-independent -test.v -test.count=1 -test.timeout=120s -test.run '^TestIndependentLiveOwnerRecovery$'

# Full applicable unit suites, followed by race-enabled coverage suites.
for package in contract storage controller; do
	build_test "${package}-full" "./internal/$package"
	run_test "full-${package}" "${package}-full" -test.v -test.count=1 -test.timeout=300s
done

for package in contract storage controller; do
	build_test "${package}-race-coverage" "./internal/$package" -race -cover
	run_test "race-coverage-${package}" "${package}-race-coverage" -test.v -test.count=1 -test.timeout=600s -test.coverprofile="$EVIDENCE/coverage-${package}.out"
	must_record "coverage-summary-${package}" go tool cover -func="$EVIDENCE/coverage-${package}.out"
done

must_record go-vet go vet ./internal/contract ./internal/storage ./internal/controller

printf 'all_required_checks_exit_0=yes\n' >> "$EVIDENCE/verification-summary.txt"
printf 'completed_utc=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" >> "$EVIDENCE/verification-summary.txt"