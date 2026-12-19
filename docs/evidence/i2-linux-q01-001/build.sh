set -ex
export GOOS=linux GOARCH=amd64 CGO_ENABLED=0 GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local GOWORK=off GOCACHE="$w/cache"
go version
go mod verify
printf '{"Replace":{"%s/internal/storage/zz_linux_q01_test.go":"%s/extra.go.txt","%s/internal/storage/zz_q01_test.go":"%s/evidence/q01_test.go.txt","%s/internal/storage/zz_independent_003_probe_test.go":"%s/probe.go.txt"}}' "$PWD" "$w" "$PWD" "$w" "$PWD" "$w" > "$w/overlay.json"
go test -mod=readonly -trimpath -buildvcs=false -c -overlay="$w/overlay.json" -o "$w/q01.test" ./internal/storage
go version -m "$w/q01.test"
file "$w/q01.test"
