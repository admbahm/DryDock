set -eu
p="$w/packet"
export GOWORK=off GOPROXY=off GOTOOLCHAIN=local GOSUMDB=off GOCACHE="$w/cache" CGO_ENABLED=0 TMPDIR="$w/build-tmp"
test "$(git rev-parse HEAD)" = db741204176f5ef0f8bdec17152531152bf897b5
git diff --exit-code HEAD --
git diff --exit-code e1aa2fe HEAD -- internal cmd tools go.mod go.sum
git diff --stat e1aa2fe HEAD > "$p/delta.txt"
test ! -e internal/storage/zz_mac_q02_test.go
printf '{"Replace":{"%s/internal/storage/zz_mac_q02_test.go":"%s/probe.go.txt"}}\n' "$PWD" "$p" > "$w/overlay.json"
sed -e "s|$PWD|<repo>|g" -e "s|$p|<packet>|g" "$w/overlay.json" > "$p/overlay.template.json"
date -u
uname -smr
sw_vers
stat -f 'device %d' "$TMPDIR"
go version
go env GOOS GOARCH CGO_ENABLED
go mod verify
go list -mod=readonly -overlay="$w/overlay.json" -deps -test -f '{{if not .Standard}}{{.ImportPath}} {{with .Module}}{{.Path}} {{.Version}} {{.Sum}}{{end}}{{end}}' ./internal/storage | sed '/^$/d' > "$p/dependencies.txt"
git ls-files 'internal/**/*.go' go.mod go.sum | xargs shasum -a 256 > "$p/source.sha256"
(cd "$p"; shasum -a 256 plan.md probe.go.txt overlay.template.json build.sh execute.sh > frozen.sha256)
(cd "$w"; shasum -a 256 overlay.json)
go test -mod=readonly -trimpath -buildvcs=false -overlay="$w/overlay.json" -c -o "$w/q02.test" ./internal/storage
(cd "$w"; shasum -a 256 q02.test > packet/binary.sha256; cat packet/binary.sha256; file q02.test; go version -m q02.test)
