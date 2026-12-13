#!/bin/sh
# From the corrected source root. w points to a fresh work directory with the
# archived Q01 evidence/ extracted there. Keep verification output separate.
set -eu
: "${w:?set a new work directory}"
export GOCACHE="$w/cache" GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GORACE=atexit_sleep_ms=0
out="$w/results"
mkdir "$out"
run(){
 name=$1
 shift
 rc=0
 "$@" > "$out/$name.log" 2>&1 || rc=$?
 printf '%s\t%s\t%s\n' "$name" "$rc" "$*" | tee -a "$out/exits.tsv"
 if [ "$rc" -ne 0 ]; then failed=1; fi
}
failed=0
(cd "$w/evidence" && shasum -a 256 -c manifest.sha256)
python3 - "$w" <<'PY'
from pathlib import Path as P
import json,sys
w=P(sys.argv[1])
src=P("internal/storage")
rec=P('docs/evidence/i2-remediation-002')
old=rec.parent/'i2-remediation-001'
for name,files in {
 'q01':{src/'zz_q01_test.go':w/'evidence/q01_test.go.txt'},
 'adjusted':{src/'adversarial_review_test.go':rec/'adapted.go.txt',P('internal/controller/adversarial_review_test.go'):rec/'adapted-controller.go.txt',P('internal/contract/adversarial_review_test.go'):old/'contract_adversarial_test.go.txt'},
 'probes':{src/'zz_probe_test.go':rec/'original/scratch/probe/zz_independent_probe_test.go.txt',src/'review002_test.go':None}
}.items():
 assert all(not p.exists() for p,v in files.items() if v)
 (w/(name+'.json')).write_text(json.dumps({'Replace':{str(k.resolve()):str(v.resolve()) if v else '' for k,v in files.items()}}))
PY
run build go test -c -overlay="$w/q01.json" -o "$w/q01.test" ./internal/storage
test "$(awk '$1=="build"{print $2}' "$out/exits.tsv")" = 0
run q01 python3 -u "$w/evidence/run.py"
run current go test -count=1 -v ./internal/contract ./internal/storage ./internal/controller
run adjusted go test -count=1 -v -overlay="$w/adjusted.json" -run '^TestIndependent' ./internal/contract ./internal/storage ./internal/controller
run probes go test -count=1 -v -overlay="$w/probes.json" -run '^TestProbe' ./internal/storage
run race go test -race -count=1 ./internal/contract ./internal/storage ./internal/controller
run repeat go test -v -race -count=20 -overlay="$w/adjusted.json" -run '^(TestOwnershipIdentity|TestIndependentConcurrentHandles|TestReconciledUsageConflictAndConcurrentLateCompletion|TestAmendment2ControllerOwnershipRejectsSecondController)$' ./internal/storage ./internal/controller
run vet go vet ./internal/storage ./internal/controller
run linux_compile env GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go test -c -o "$w/storage-linux.test" ./internal/storage
exit "$failed"
