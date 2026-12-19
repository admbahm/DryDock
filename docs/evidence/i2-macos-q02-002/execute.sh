set -eu
cd "$w"
set -C
export TMPDIR="$w/tmp"
(cd packet && shasum -a 256 -c frozen.sha256)
shasum -a 256 -c packet/binary.sha256
test -z "$(ls -A tmp)"
date -u
rc=0
"$w/q02.test" -test.v -test.run '^TestQ02Preopened$' -test.count=1 -test.failfast -test.timeout=45s > packet/run.log 2>&1 || rc=$?
echo "test exit $rc"
date -u
if pgrep -f "^$w/q02[.]test( |$)"; then echo 'matching process remains'; exit 2; else test "$?" = 1; echo 'no matching process'; fi
test -z "$(ls -A tmp)"
echo "fixture directory empty"
exit "$rc"
