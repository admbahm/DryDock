import datetime, errno, hashlib, json, os, re, shutil, signal, subprocess as sp, sys, tempfile, traceback
from pathlib import Path as P

v = P(__file__).resolve().parent
GO = shutil.which("go") or "/opt/homebrew/bin/go"
GOFMT = shutil.which("gofmt") or "/opt/homebrew/bin/gofmt"


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(p: P) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def append(name: str, content: str):
    with (v / name).open("a") as f:
        f.write(content + "\n")


def require(ok: bool, why: str):
    if not ok:
        raise RuntimeError(why)


def pgid_is_gone(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
        return False
    except OSError as e:
        if e.errno == errno.ESRCH:
            return True
        raise


ledger = v / "executions.jsonl"
ledger.touch(exist_ok=False)
proc_ledger = v / "processes.jsonl"
proc_ledger.touch(exist_ok=False)

work = P(tempfile.mkdtemp(prefix="dd005v2-", dir="/private/tmp"))
for d in ["cache", "build", "fixtures"]:
    (work / d).mkdir()

env = {k: os.environ[k] for k in ["HOME", "PATH", "USER", "LANG"] if k in os.environ}
if "/opt/homebrew/bin" not in env.get("PATH", ""):
    env["PATH"] = "/opt/homebrew/bin:" + env.get("PATH", "")
env.update(
    GOTOOLCHAIN="local",
    GOPROXY="off",
    GOSUMDB="off",
    GOWORK="off",
    GOFLAGS="",
    GOENV="off",
    GOCACHE=str(work / "cache"),
    TMPDIR=str(work / "build"),
    GOTELEMETRY="off",
)

plan = json.loads((v / "expected.json").read_text())
pkgs = ["./internal/" + k for k in plan["full"]]
bins = {}
spawned_pgids = []
step = "startup"


def record(name, cmd, tests=None, secs=300, extra_env=None):
    global step
    step = name
    print(stamp(), name, flush=True)
    raw = v / (name + ".log")
    entry = dict(name=name, start=stamp(), argv=list(map(str, cmd)), output=raw.name)
    e = env.copy()
    if extra_env:
        e.update(extra_env)
    if tests:
        e["TMPDIR"] = str(work / "fixtures")
        entry["expected"] = sorted(tests)
        entry["before"] = sha(P(cmd[0]))
        require(entry["before"] == bins[P(cmd[0])], "pre-run binary mismatch")
    with raw.open("xb") as f:
        proc = sp.Popen(cmd, stdout=f, stderr=sp.STDOUT, env=e, start_new_session=True)
        pgid = proc.pid
        spawned_pgids.append((name, pgid))
        try:
            code = proc.wait(timeout=secs)
        except sp.TimeoutExpired:
            os.killpg(pgid, signal.SIGKILL)
            code = proc.wait()
            entry["timeout"] = True
    gone = pgid_is_gone(pgid)
    if not gone:
        try:
            os.killpg(pgid, signal.SIGKILL)
        except OSError:
            pass
    append(
        proc_ledger.name,
        json.dumps(dict(name=name, pid=proc.pid, pgid=pgid, exit=code, post_wait_pgid_esrch=gone)),
    )
    entry.update(end=stamp(), exit=code, raw_sha256=sha(raw), pid=proc.pid, pgid=pgid)
    if tests:
        entry["after"] = sha(P(cmd[0]))
    append(ledger.name, json.dumps(entry))
    require(gone, f"process group {pgid} still alive after {name} wait")
    text = raw.read_text(errors="replace")
    if tests:
        starts = re.findall(r"^=== RUN\s+(\S+)", text, re.M)
        passes = re.findall(r"^\s*--- PASS: (\S+)", text, re.M)
        equal = sorted(starts) == sorted(passes) == sorted(tests)
        skip = "--- SKIP:" in text or "no tests to run" in text
        append(
            "selection.jsonl",
            json.dumps(
                dict(
                    name=name,
                    expected=sorted(tests),
                    starts=starts,
                    passes=passes,
                    matched=equal,
                    skipped_or_empty=skip,
                )
            ),
        )
        require(entry["before"] == entry["after"], "binary changed")
        require(code == 0 and "--- FAIL:" not in text and "WARNING: DATA RACE" not in text, "test failure")
        require(equal and not skip and re.search("^PASS$", text, re.M), "missing or incomplete test evidence")
        if "TestOwnershipLeaseSpansTransactionResolution" in tests:
            count = text.count("schedule 3 child contender exited cleanly")
            append("child-exits.tsv", f"{name}\t{count}")
            require(count == 4, "expected four clean child exits")
    require(code == 0, f"exit {code}")
    return text


def build(pkg, name, *flags, extra_env=None):
    b = work / (name + ".test")
    record(
        "build-" + name,
        [GO, "test", "-mod=readonly", "-c", *flags, "-o", b, "./internal/" + pkg],
        secs=600,
        extra_env=extra_env,
    )
    bins[b] = sha(b)
    append("binaries.tsv", f"{stamp()}\t{b.name}\t{bins[b]}")
    return b


def test(name, b, top, full=False, cover=False):
    required = list(top)
    for t in top:
        required += [t + "/" + sub for sub in plan["required_subtests"].get(t, [])]
    cmd = [b, "-test.v", "-test.failfast", "-test.count=1", "-test.timeout=300s"]
    if not full:
        cmd += ["-test.run", "^(" + "|".join(top) + ")$"]
    profile = v / (name + ".out")
    if cover:
        cmd += ["-test.coverprofile=" + str(profile)]
    text = record(name, cmd, required, secs=330)
    if cover:
        require(profile.stat().st_size > 10 and "coverage:" in text, "coverage missing")


def main():
    append("environment.txt", json.dumps({k: x for k, x in env.items() if k not in ("PATH", "HOME", "USER")}))
    record("identity", [sys.executable, "-B", v / "integrity.py"])
    record("os", ["sw_vers"])
    record("kernel", ["uname", "-smr"])
    dev = record("filesystem", ["df", "-P", work]).splitlines()[-1].split()[0]
    mount = [l for l in sp.check_output(["mount"], text=True).splitlines() if l.startswith(dev + " on ")]
    append("environment.txt", str(mount))
    require(bool(mount), "filesystem unresolved")
    record("go-version", [GO, "version"])
    record("go-env", [GO, "env", "GOOS", "GOARCH", "CGO_ENABLED", "GOVERSION", "CC", "GOPROXY", "GOTOOLCHAIN"])
    record("go-mod-verify", [GO, "mod", "verify"])
    record("module-list", [GO, "list", "-m", "-json", "all"])
    record("module-graph", [GO, "mod", "graph"])
    record("dependencies", [GO, "list", "-deps", "-test", "-f", "{{.ImportPath}} {{join .Imports \" \"}}", *pkgs])
    record("packages", [GO, "list", "-test", "-json", *pkgs])
    record("whitespace", ["git", "diff", "--check"])
    mod_files = sp.check_output(["git", "diff", "--name-only", "HEAD"], text=True).splitlines()
    require(not record("format", [GOFMT, "-d", *mod_files]), "format diff")

    b = build("storage", "focused")
    test("sidecar", b, ["TestDiagnosticSidecarIntegrity"])
    test("observers", b, ["TestOpenObserversDoNotCreateOrMutate"])
    names = plan["synchronized"]
    for k, t in enumerate(names):
        test("focused-" + str(k + 1), b, [t])
    test("q01", b, ["TestOwnershipIdentity"])
    for pkg, top in plan["independent"].items():
        test("independent-" + pkg, build(pkg, "independent-" + pkg, "-overlay=" + str(v / "independent-overlay.json")), top)
    for race in [False, True]:
        for pkg, top in plan["full"].items():
            n = ("race-" if race else "full-") + pkg
            test(n, build(pkg, n, *(["-race", "-cover"] if race else [])), top, True, race)

    record("vet", [GO, "vet", "./..."])
    # Compile-only offline Linux amd64 cross-compilation (NEVER executed)
    build(
        "storage",
        "linux-amd64-storage",
        extra_env={"GOOS": "linux", "GOARCH": "amd64", "CGO_ENABLED": "0"},
    )
    record("identity-after", [sys.executable, "-B", v / "integrity.py"])


status = 1
try:
    main()
    status = 0
except BaseException as ex:
    append("STOP.txt", f"{stamp()} {step} {ex}")
    traceback.print_exc()
finally:
    alive = []
    for cname, pgid in spawned_pgids:
        if not pgid_is_gone(pgid):
            alive.append((cname, pgid))
    left = list((work / "fixtures").iterdir())
    append(
        "cleanup.txt",
        f"{stamp()} mechanism=posix_killpg_esrch pgid_count={len(spawned_pgids)} alive_pgids={alive} fixtures={left}",
    )
    if not alive and not left:
        shutil.rmtree(work)
        append("cleanup.txt", f"scratch_removed={not work.exists()}")
    if alive or left or work.exists():
        append("STOP.txt", "cleanup incomplete")
        status = 1
    append("cleanup.txt", f"runner_exit={status}")
sys.exit(status)
