#!/bin/bash
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
EVIDENCE="$ROOT/docs/evidence/i2-remediation-004-verification-001"
cd "$ROOT"
OUT="$EVIDENCE/final-integrity.log"

{
	printf 'started_utc=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
	printf 'branch=%s\n' "$(git branch --show-current)"
	test "$(git branch --show-current)" = "feat/i2-persistent-control-plane"
	printf 'head=%s\n' "$(git rev-parse HEAD)"
	test "$(git rev-parse HEAD)" = "5102d99b7a88d806c5bd24af25f88aacdfae3c22"
	printf 'parent=%s\n' "$(git rev-parse HEAD^)"
	test "$(git rev-parse HEAD^)" = "db741204176f5ef0f8bdec17152531152bf897b5"
	git status --short --branch -uall
	test -z "$(git diff --cached --name-only)"
	expected_paths=$(printf '%s\n' internal/storage/correctness_test.go internal/storage/open.go internal/storage/ownership.go internal/storage/ownership_test.go internal/storage/review002_test.go internal/storage/store_test.go | sort)
	actual_paths=$(git diff --name-only | sort)
	printf 'expected_tracked_paths:\n%s\nactual_tracked_paths:\n%s\n' "$expected_paths" "$actual_paths"
	test "$actual_paths" = "$expected_paths"
	git diff --check
	git diff --cached --check

	printf 'production_source_hashes:\n'
	shasum -a 256 internal/storage/open.go internal/storage/ownership.go
	test "$(shasum -a 256 internal/storage/open.go | awk '{print $1}')" = "b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8"
	test "$(shasum -a 256 internal/storage/ownership.go | awk '{print $1}')" = "3362d0cd07ee635d58a314de22ab39238b256b22c0248d7768d4b067a331a23d"

	printf 'candidate_diff_hashes:\n'
	shasum -a 256 "$EVIDENCE/candidate-corrected.diff" "$EVIDENCE/ownership_test-from-head.diff"
	current_diff=$(git diff --binary HEAD | shasum -a 256 | awk '{print $1}')
	saved_diff=$(shasum -a 256 "$EVIDENCE/candidate-corrected.diff" | awk '{print $1}')
	test "$current_diff" = "$saved_diff"
	current_test_diff=$(git diff -- internal/storage/ownership_test.go | shasum -a 256 | awk '{print $1}')
	saved_test_diff=$(shasum -a 256 "$EVIDENCE/ownership_test-from-head.diff" | awk '{print $1}')
	test "$current_test_diff" = "$saved_test_diff"

	printf 'preexisting_untracked_file_hashes:\n'
	shasum -a 256 docs/investigations/issue-1/independent-local-pipe.json docs/investigations/issue-1/local-pipe.json docs/investigations/issue-1/local-pipe.py tools/m0probe/reproduce_backpressure.py

	printf 'original_remediation004_packet:\n'
	manifest_hash=$(shasum -a 256 docs/evidence/i2-remediation-004-local/manifest.sha256 | awk '{print $1}')
	printf 'original_manifest_sha256=%s\n' "$manifest_hash"
	test "$manifest_hash" = "012e1478b112724259050a9e3d3fd9eb038b01815b50a72a9f76ac375557ea6d"
	(cd docs/evidence/i2-remediation-004-local && shasum -a 256 -c manifest.sha256)
	printf 'historical_q01_and_q02_manifests:\n'
	(cd docs/evidence/i2-remediation-001 && shasum -a 256 -c manifest.sha256)
	(cd docs/evidence/i2-remediation-003 && shasum -a 256 -c manifest.sha256)
	(cd docs/evidence/i2-independent-verification-003 && shasum -a 256 -c manifest.sha256)
	(cd docs/evidence/i2-macos-q02-001 && shasum -a 256 -c manifest.sha256 && shasum -a 256 -c frozen.sha256)
	(cd docs/evidence/i2-macos-q02-002 && shasum -a 256 -c manifest.sha256 && shasum -a 256 -c frozen.sha256)

	printf 'runner_cleanup_record:\n'
	sed -n '1,80p' "$EVIDENCE/cleanup.txt"
	work=$(awk -F= '$1 == "temporary_directory" {print $2}' "$EVIDENCE/cleanup.txt")
	test -n "$work"
	test ! -e "$work"

	printf 'final_status:\n'
	git status --short --branch -uall
	printf 'finished_utc=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
	printf 'post_stop_integrity=PASS\n'
} > "$OUT" 2>&1