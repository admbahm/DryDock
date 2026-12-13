set -eu
test "$(git rev-parse HEAD)" = 2228ca70c26f9e9cf4a7ed44f2d417c6bdd1fd53
git diff --quiet HEAD
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off
go version
go env GOOS GOARCH
uname -sr
python3 - "$w" <<'PY'
from pathlib import Path as P
import sys,json
w=P(sys.argv[1])
p=P('internal/storage/zz_q01_test.go').absolute()
assert not p.exists()
(w/'overlay.json').write_text(json.dumps({'Replace':{str(p):str(w/'evidence/q01_test.go.txt')}}))
PY
go test -c -overlay="$w/overlay.json" -o "$w/q01.test" ./internal/storage
shasum -a 256 "$w/q01.test" "$w/evidence/q01_test.go.txt"
