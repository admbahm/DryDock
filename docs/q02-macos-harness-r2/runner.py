"""Dormant until separately reviewed and authorized. No automatic invocation."""
import sys
sys.dont_write_bytecode = True
import datetime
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
    return sp.check_output(["git",*args]).decode().strip()

def baseline(plan):
    root=Path(plan["repo"])
    need(Path.cwd()==root and git("rev-parse","HEAD")==plan["candidate"] and git("rev-parse","HEAD^{tree}")==plan["tree"],"candidate")
    need(not git("status","--porcelain","--untracked-files=no"),"tracked changes")
    need(git("branch","--show-current")==plan["branch"],"branch")
    verify_list(HERE/"candidate.sha256",root)
    verify_list(HERE/"source.sha256",root)
    verify_list(HERE/"preserve.sha256",root)
    need(not (root/plan["virtual"]).exists(),"overlay collision")
    inputs=list((root/"internal").rglob("*.go"))+[HERE/"overlay.go.txt"]
    for p in inputs:
        need(not any(token in p.read_text() for token in ("Setsid","Setpgid")), "group change "+str(p))
    actual={str(p.relative_to(root)) for p in (root/"internal").rglob("*.go")}
    need(actual=={x for x in verify_list(HERE/"source.sha256",root) if x.endswith(".go")},"source membership")
    for name in (HERE/"history.txt").read_text().splitlines():
        m=root/name
        for row in m.read_text().splitlines():
            h,rel=row.split(maxsplit=1)
            if m.parent.name=="original-focused" and rel=="focused_review_test.go":
                rel+=".txt"
            need(digest(m.parent/rel)==h,name+" "+rel)

def capability():
    # One inert environment check, outside the formal attempt. No test binary.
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

def run(approval_path):
    plan=load(HERE/"matrix.json")
    expected=load(HERE/"expected.json")
    cases={g["schedule"]:g for g in expected["selections"]}
    frozen=verify_list(HERE/"frozen.sha256",HERE)
    approval=load(approval_path)
    need(approval["candidate"]==plan["candidate"] and approval["frozen"]==digest(HERE/"frozen.sha256") and
         approval["macos_one_attempt"] is True and approval["review_reference"] and approval["owner_reference"],"separate authorization required")
    need(frozen|{"frozen.sha256"}=={p.name for p in HERE.iterdir()},"unreviewed harness input")
    need(platform.system()=="Darwin" and platform.machine()=="arm64","macOS arm64 only")
    need(approval["packet"]==plan["future_packet"],"packet approval")
    out=Path(plan["repo"])/"docs"/"evidence"/approval["packet"]
    need(not os.path.lexists(out),"packet already exists")
    baseline(plan)
    need(not expected["execution_authorized"] and expected["candidate"]==plan["candidate"],"unexpected proposal")
    cap=capability()
    out.mkdir(mode=0o700)
    work=None
    groups=[]
    stopped=None
    current="setup"
    try:
        for name in sorted(frozen|{"frozen.sha256"}):
            shutil.copyfile(HERE/name,out/name)
        verify_list(out/"frozen.sha256",out)
        write(out/"authorization.json",approval)
        write(out/"capability.json",cap)
        write(out/"initial.json",dict(start=stamp(),head=git("rev-parse","HEAD"),status=git("status","--porcelain","-uall"),python=sys.version,interpreter=sys.executable))
        work=Path(tempfile.mkdtemp(prefix="dd-q02-",dir="/private/tmp")).resolve()
        fixtures=work/"fixtures"
        fixtures.mkdir()
        (work/"temp").mkdir()
        env={k:os.environ[k] for k in ("HOME","PATH")}
        env.update(plan["environment"],GOCACHE=str(work/"cache"),TMPDIR=str(work/"temp"))
        write(out/"environment.json",{k:v for k,v in env.items() if k!="HOME"})
        overlay=load(HERE/"overlay.template.json")
        need(overlay=={"Replace":{str(Path(plan["repo"])/plan["virtual"]):str(out/"overlay.go.txt")}},"overlay path")
        shutil.copyfile(out/"overlay.template.json",out/"overlay.json")
        overlay_id=digest(out/"overlay.json")
        write(out/"overlay-id.json",{"sha256":overlay_id})
        binary=work/"storage.test"
        for spec in plan["commands"]:
            key=current=spec["id"]
            argv=[s.replace("{work}",str(work)).replace("{packet}",str(out)).replace("{repo}",plan["repo"]) for s in spec["argv"]]
            e=env.copy()
            entry=dict(id=key,argv=argv,start=stamp(),work=str(work),cwd=str(Path.cwd()))
            if key in cases:
                e.update(TMPDIR=str(fixtures),DD_Q02_ROOT=str(fixtures),DD_Q02_TRACE=str(out))
                entry["before"]=digest(binary)
                need(entry["before"]==load(out/"binary.json")["sha256"],"binary drift")
            need(digest(out/"overlay.json")==overlay_id and digest(out/"overlay.go.txt")==digest(HERE/"overlay.go.txt"),"overlay drift")
            entry["environment"]={k:v for k,v in e.items() if k!="HOME"}
            path=out/(key+".log")
            execute(out, path, entry, e, spec, groups, binary if key in cases else None)
            if key=="build":
                need(digest(out/"overlay.json")==digest(HERE/"overlay.template.json"),"mapping drift")
            if key=="version":
                need(path.read_text().strip()=="go version go1.24.5 darwin/arm64","go version")
            if key=="filesystem":
                device=(out/"volume.log").read_text().splitlines()[-1].split()[0]
                need(any(line.startswith(device+" on ") and "(apfs" in line.lower() for line in path.read_text().splitlines()),"APFS required")
            if key=="dependencies":
                need("modernc.org/sqlite v1.38.2" in path.read_text(),"sqlite version")
            if key=="build":
                write(out/"binary.json",dict(build=key,sha256=digest(binary)))
            if key in cases:
                need(entry["before"]==entry["after"],"binary changed")
                append(out/"selections.jsonl",dict(id=key,names=selections(path,cases[key])))
                verify_trace(out,entry,cases[key])
                need(not list(fixtures.iterdir()),"fixture residue")
        current="postflight"
        baseline(plan)
        write(out/"postflight.json",dict(head=git("rev-parse","HEAD"),historical_recheck=True))
    except BaseException as ex:
        stopped=(current,repr(ex))
    finally:
        try:
            remaining=[g for g in groups if not gone(g)]
            left=sorted(p.name for p in fixtures.iterdir()) if work and (work/"fixtures").is_dir() else ["unavailable"]
            if work and not remaining:
                shutil.rmtree(work)
            removed=bool(work and not work.exists())
            write(out/"cleanup.json",dict(groups=groups,remaining=remaining,fixtures=left,removed=removed,completed=not stopped and not left and not remaining and removed))
            need(removed and not remaining and not left,"cleanup incomplete")
        except BaseException as ex:
            write(out/"cleanup-error.json",dict(error=repr(ex)))
            stopped=stopped or ("cleanup",repr(ex))
    if not stopped:
        try:
            write(out/"reconciliation.json",reconcile(out))
        except BaseException as ex:
            stopped=("reconciliation",repr(ex))
    if stopped:
        logs=[(out/(key+".log")) for key in cases]
        contradiction=any("FAIL " in line and "FAIL:" not in line for log in logs if log.exists() for line in log.read_text(errors="replace").splitlines())
        write(out/"STOP.txt",dict(first=stopped,time=stamp(),provisional="FAIL" if contradiction else "INCONCLUSIVE",rule="manual review preserves any earlier direct FAIL; later cases NOT RUN"))
    write(out/"runner-status.json",dict(expected_exit=int(bool(stopped)),end=stamp(),disposition="pending independent review"))
    with (out/"manifest.sha256").open("x") as f:
        for p in sorted(out.iterdir()):
            if p.name!="manifest.sha256":
                print(digest(p)+"  "+p.name,file=f)
    listed=verify_list(out/"manifest.sha256",out)
    need(listed|{"manifest.sha256"}=={p.name for p in out.iterdir()},"final membership")
    print("manifest",digest(out/"manifest.sha256"))
    if stopped:
        raise SystemExit(1)
    reconcile(out,sealed=True)

if __name__=="__main__":
    need(len(sys.argv)==2,"external owner approval record required")
    run(Path(sys.argv[1]))

