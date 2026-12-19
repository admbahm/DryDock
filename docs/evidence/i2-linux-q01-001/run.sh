set -eu
umask 077
test "$(hostname)" = drydock-exec
test "$(id -un)" = adam
test "$(id -u)" != 0
test "$(uname -sm)" = 'Linux x86_64'
test "$(findmnt -T /tmp -no FSTYPE)" = ext4
date -u
uname -smr
grep PRETTY_NAME /etc/os-release
nproc
head -1 /proc/meminfo
df -h --output=size,avail /tmp
findmnt -T /tmp -no FSTYPE,OPTIONS
python3 -V
python3 -c 'import sys; sys.exit(not __debug__)'
d=$(mktemp -d /tmp/drydock-q01.XXXXXXXX)
cd "$d"
cleanup(){
 rc=$?
 trap - EXIT
 cd /tmp
 if pgrep -f "^$d/q01.test( |$)" ; then echo 'live child'; exit 51; fi
 echo "No matching children. Remaining files:"
 find "$d" -mindepth 1 -printf '%P\n'
 if [ -n "$(find "$d/tmp" -mindepth 1 -print -quit)" ] || [ -n "$(find "$d" -name 'q01-state-*' -print -quit)" ]; then rc=52; fi
 rm -rf -- "$d"
 test ! -e "$d"
 echo "Disposable directory removed. Exit $rc"
 exit "$rc"
}
trap cleanup EXIT
mkdir tmp
export TMPDIR="$d/tmp"
tar -xf -
sha256sum -c transfer.sha256
run(){
 echo "COMMAND $*"
 rc=0
 timeout -k 5 120 "$@" > last.log 2>&1 || rc=$?
 cat last.log
 echo "EXIT $rc"
 test "$rc" = 0 || exit "$rc"
 if grep -qE 'SKIP|FAIL|forced cleanup' last.log; then exit 53; fi
}
run "$d/q01.test" -test.list '^(TestOwnershipIdentity|TestQ01Process|Test003Independent.*|TestLinuxQ01Observation)$'
test "$(grep -c '^Test' last.log)" = 5
run python3 -u evidence/run.py
grep -q '^PASS Q01 local' last.log
test "$(grep -c 'DENIED ErrControllerOwned' last.log)" = 10
for name in TestOwnershipIdentity Test003IndependentSQLiteCompatAndDescriptorLifetime Test003IndependentFailClosedTargetsAndInodeReplacement TestLinuxQ01Observation; do
 run "$d/q01.test" -test.timeout=90s -test.v -test.failfast -test.run "^$name$"
 grep -q "^--- PASS: $name " last.log
 if [ "$name" = TestOwnershipIdentity ]; then test "$(grep -Ec -- '--- PASS: TestOwnershipIdentity/(close|kill)/(same|distinct)/' last.log)" = 16; fi
done
echo 'All requested checks ran'
