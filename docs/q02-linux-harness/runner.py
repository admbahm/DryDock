"""Dormant until separately reviewed and authorized. No automatic invocation."""
import sys
sys.dont_write_bytecode = True
import datetime
import hashlib
from checks import artifact, mount
import errno
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess as sp
import tempfile
import time
from reconcile import HERE, digest, load, need, reconcile, selections, verify_list, verify_trace

def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def write(p, x):
    with p.open("x") as f:
        print(json.dumps(x,sort_keys=True),file=f)

def append(p, x):
    with p.open("a") as f:
        print(json.dumps(x,sort_keys=True),file=f)

def gone(pg):
    try:
        os.killpg(pg,0)
    except OSError as err:
        if err.errno==errno.ESRCH:
            return True
        raise
    return False

def git(*args):
    return sp.check_output(["git",*args],timeout=30).decode().strip()

def capability():
    # One inert environment check, before the stage matrix. No test binary.
    with sp.Popen(["/bin/cat"],stdin=sp.PIPE,stdout=sp.DEVNULL,start_new_session=True) as p:
        try:
            need(not gone(p.pid),"cannot observe existing process group")
        finally:
            p.stdin.close()
            try:
                p.wait(timeout=5)
            except sp.TimeoutExpired:
                p.kill()
                p.wait()
                raise
        need(p.returncode==0 and gone(p.pid),"group disappearance unavailable")
    return dict(pid=p.pid,observed_absence=True,observed_presence=True)

def execute(out, path, entry, env, spec, groups, binary):
    """Finalize both ledgers before allowing any further matrix command."""
    first = None
    interrupted = False
    errors = []
    action = None
    absent = False
    started = time.monotonic_ns()
    with path.open("xb") as stream:
        p = sp.Popen(entry["argv"], env=env, stdout=stream, stderr=sp.STDOUT,
                     start_new_session=True)
        groups.append(p.pid)
        try:
            code = p.wait(timeout=spec["seconds"])
            if code != 0:
                first = "command exit %d" % code
        except BaseException as ex:
            interrupted = True
            first = "wait: " + repr(ex)
        present = False
        try:
            absent = gone(p.pid)
            present = not absent
        except BaseException as ex:
            errors.append("group probe: " + repr(ex))
        if not absent:
            first = first or "process group absence unconfirmed after wait"
        if present:
            # Only the current command's new session. Never signal old ledger IDs.
            action = "group SIGKILL requested"
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                action = "group disappeared before signal"
            except BaseException as ex:
                errors.append("group signal: " + repr(ex))
        deadline = time.monotonic() + 5
        if p.returncode is None:
            try:
                p.wait(timeout=max(0, deadline - time.monotonic()))
            except BaseException as ex:
                errors.append("direct reap: " + repr(ex))
        if not absent:
            try:
                while not gone(p.pid):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("group remains")
                    time.sleep(min(remaining, 0.05))
                absent = True
            except BaseException as ex:
                errors.append("group disappearance: " + repr(ex))
    pr = dict(id=entry["id"], pid=p.pid, pgid=p.pid, exit=p.returncode,
              gone=absent, interrupted=interrupted, first=first, action=action, cleanup_errors=errors)
    entry.update(pr, end=stamp(), elapsed_ns=time.monotonic_ns()-started)
    recording = []
    for field, source in (("sha256", path), ("after", binary)):
        if source is not None:
            try:
                entry[field] = digest(source)
            except BaseException as ex:
                recording.append(field + ": " + repr(ex))
    entry["recording_errors"] = recording
    for name, row in (("processes", pr), ("executions", entry)):
        try:
            append(out / (name + ".jsonl"), row)
        except BaseException as ex:
            recording.append(name + ": " + repr(ex))
    if first or errors or recording or not absent or p.returncode != 0:
        raise RuntimeError(entry["id"], first, errors, recording)


def frozen():
    index = HERE / "frozen.sha256"
    names = verify_list(index, HERE)
    need(names | {index.name} == set(os.listdir(HERE)), "freeze inventory")
    return digest(index)


def source(out, work, matrix):
    parent = matrix["candidate"]
    need(git("rev-parse","HEAD^{tree}") == matrix["admin_tree"] and
         git("rev-parse", "HEAD") == matrix["admin"] and
         git("rev-parse", "HEAD^") == parent and
         git("rev-parse", parent+"^{tree}") == matrix["tree"] and
         git("branch", "--show-current") == matrix["branch"], "baseline")
    need(not git("status", "--porcelain", "-uno"), "tracked changes")
    names = verify_list(HERE/"source.sha256", Path.cwd())
    tracked = git("ls-tree", "-r", "--name-only", parent, "internal").splitlines()
    need(names == {n for n in tracked if n.endswith(".go")} | {"go.mod","go.sum"},
         "source membership")
    for line in (HERE/"candidate.sha256").read_text().splitlines():
        h, name = line.split("  ", 1)
        blob = sp.check_output(["git", "show", parent+":"+name], timeout=30)
        need(hashlib.sha256(blob).hexdigest() == h, name)
        if name in names:
            dest = work/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                f.write(blob)
    verify_list(HERE/"source.sha256", work)
    virtual = work/matrix["virtual"]
    need(not virtual.exists(), "overlay collision")
    for path in [work/n for n in names if n.endswith(".go")] + [HERE/"overlay.go.txt"]:
        need(not any(t in path.read_text() for t in ("Setsid","Setpgid")), str(path))
    write(out/"overlay.json", {"Replace":{str(virtual):str(HERE/"overlay.go.txt")}})


def run(stage, authfile):
    matrix = load(HERE/"matrix.json")
    auth = load(authfile)
    need(stage in ("build","guest") and auth["stage"] == stage and
         auth["candidate"] == matrix["candidate"] and auth["admin"] == matrix["admin"] and
         auth["plan"] == matrix["plan"] and auth["freeze"] == frozen() and
         auth["owner_reference"] and auth["review_reference"] and auth["preflight_reference"]
         and auth["one_attempt"] is True and auth["attempt"], "authorization")
    guest = stage == "guest"
    system = (platform.system(), platform.machine())
    need(system == (("Linux","x86_64") if guest else ("Darwin","arm64")), "platform")
    need(sys.version_info >= (3,11) and os.getuid() != 0, "interpreter or user")
    out, work, fixtures = [Path(auth[k]) for k in ("out","work","fixtures")]
    for p in (out, work, fixtures):
        need(p.is_absolute() and p.resolve() == p and p != Path("/")
             and all(p not in q.parents for q in (out,work,fixtures,HERE)), "paths")
    need(len({out,work,fixtures,HERE})==4 and not os.path.lexists(out), "output")
    os.umask(0o077)
    out.mkdir(mode=0o700)
    binary = work/"storage.test"
    groups, errors = [], []
    current = "preflight"
    scratch = None
    owned_fixture = False
    verified = False
    first = None
    try:
        write(out/"approval.json", auth)
        write(out/"host.json", dict(utc=stamp(), uname=list(os.uname()), uid=os.getuid(),
                                    python=sys.version, interpreter=sys.executable))
        write(out/"capability.json", capability())
        if guest:
            need(os.getuid()==auth["uid"] and platform.release()==auth["kernel"]
                 and platform.node()==auth["node"], "guest drift")
            need(work.stat().st_mode & 0o077 == 0 and work.stat().st_uid == os.getuid() and set(os.listdir(work))=={binary.name}
                 and binary.stat().st_nlink==1 and os.access(binary,os.X_OK), "binary directory")
            fixtures.mkdir(mode=0o700)
            owned_fixture = True
            mounts = [mount(work,True),mount(fixtures,False),mount(out,False)]
            write(out/"mounts.json",mounts)
            need([x["raw"] for x in mounts]==auth["mounts"], "mount drift")
            received = artifact(binary)
            write(out/"received.json",received)
            need(received["sha256"]==auth["binary"] and auth["transport_reference"],
                 "receipt")
            verified = True
            env = dict(TZ="UTC", PATH="/usr/bin:/bin", TMPDIR=str(fixtures),
                       DD_Q02_ROOT=str(fixtures),DD_Q02_TRACE=str(out))
            cases = {c["schedule"]:c for c in load(HERE/"cases.json")["selections"]}
        else:
            work.mkdir(mode=0o700)
            scratch = Path(tempfile.mkdtemp(dir=work)).resolve()
            source(out,scratch,matrix)
            write(out/"build-host.json",dict(source=matrix["candidate"],admin=matrix["admin"],
                  tool_sha256=digest(Path(matrix["build"][0]["argv"][0])),python=sys.version))
            (scratch/"tmp").mkdir()
            overlay = digest(out/"overlay.json")
            env = dict(matrix["environment"], HOME=os.environ["HOME"],
                       PATH="/opt/homebrew/bin:/usr/bin:/bin", GOCACHE=str(scratch/"cache"),
                       TMPDIR=str(scratch/"tmp"), GOMODCACHE=auth["module_cache"])
            need(Path(env["GOMODCACHE"]).is_absolute() and Path(env["GOMODCACHE"]).is_dir(),
                 "module cache")
            os.chdir(scratch)
        write(out/"environment.json",{k:v for k,v in env.items() if k!="HOME"})
        for spec in matrix[stage]:
            current = spec["id"]
            need(frozen()==auth["freeze"], "freeze drift")
            argv = [v.replace("{work}",str(work)).replace("{packet}",str(out))
                    for v in spec["argv"]]
            entry = dict(id=current, argv=argv, start=stamp(), work=str(work),
                         cwd=str(Path.cwd()),environment=load(out/"environment.json"))
            if guest:
                need([mount(p,x)["raw"] for p,x in ((work,True),(fixtures,False),(out,False))]
                     == auth["mounts"], "mount drift")
                entry["before"] = digest(binary)
                need(entry["before"]==auth["binary"], "binary drift")
            else:
                verify_list(HERE/"source.sha256",scratch)
                need(digest(out/"overlay.json")==overlay, "overlay drift")
            log = out/(current+".log")
            execute(out,log,entry,env,spec,groups,binary if guest else None)
            if guest:
                need(entry["before"]==entry["after"], "binary changed")
                append(out/"selections.jsonl",dict(id=current,names=selections(log,cases[current])))
                verify_trace(out,entry,cases[current])
                need(not list(fixtures.iterdir()), "fixture residue")
            elif current=="version":
                need(log.read_text().strip()=="go version go1.24.5 darwin/arm64","toolchain")
            elif current=="toolchain":
                need(log.read_text().splitlines()==matrix["tool_values"],"Go settings")
            elif current=="modules":
                need(log.read_text().strip()=="all modules verified","modules")
            elif current=="dependencies":
                need("modernc.org/sqlite v1.38.2 " in log.read_text(),"sqlite version")
            elif current=="build":
                write(out/"artifact.json",artifact(binary))
            elif current=="metadata":
                info = log.read_text().splitlines()
                for value in ("GOOS=linux","GOARCH=amd64","GOAMD64=v1","CGO_ENABLED=0"):
                    need(any(line.split()==["build",value] for line in info), value)
                need(artifact(binary)==load(out/"artifact.json"), "build drift")
        current = "postflight"
        need(frozen()==auth["freeze"],"freeze drift")
        if not guest:
            verify_list(HERE/"source.sha256",scratch)
    except BaseException as ex:
        first = [current,repr(ex)]
    finally:
        try:
            remaining = [g for g in groups if not gone(g)]
            need(not remaining, "remaining groups "+repr(remaining))
            if guest:
                if verified:
                    final = artifact(binary)
                    write(out/"before-removal.json",final)
                    need(final==received,"removal identity")
                    binary.unlink()
                    work.rmdir()
                if owned_fixture:
                    fixtures.rmdir()
                need(verified and owned_fixture and not work.exists() and not fixtures.exists(),
                     "guest cleanup incomplete")
            elif scratch:
                os.chdir(HERE)
                shutil.rmtree(scratch)
                need(not scratch.exists(),"build scratch")
        except BaseException as ex:
            errors.append(repr(ex))
        write(out/"cleanup.json",dict(groups=groups,errors=errors,
              work_exists=work.exists(),fixture_exists=fixtures.exists(),
              binary_retained=binary.exists(), completed=not errors and first is None))
    if first is None and not errors:
        try:
            write(out/"reconciliation.json", reconcile(out,stage))
        except BaseException as ex:
            first = ["reconciliation",repr(ex)]
    if first or errors:
        write(out/"STOP.json",dict(first=first,cleanup=errors,utc=stamp(),
              disposition="Stop. Preserve direct FAIL. Otherwise INCONCLUSIVE pending review."))
    write(out/"status.json",dict(expected_exit=int(bool(first or errors)),end=stamp()))
    index=out/"manifest.sha256"
    with index.open("x") as f:
        for path in sorted(out.iterdir()):
            if path != index:
                print(digest(path)+"  "+path.name,file=f)
    need(verify_list(index,out)|{index.name}==set(os.listdir(out)),"seal")
    print(stage,digest(index),flush=True)
    if first or errors:
        raise SystemExit(1)


if __name__=="__main__":
    need(len(sys.argv)==3,"stage and external approval required")
    run(sys.argv[1],Path(sys.argv[2]))
