"""Read-only independent ledger reconciliation. No subprocess or network access."""
from pathlib import Path
import hashlib
import json
import re
import signal

HERE = Path(__file__).resolve().parent

def need(ok, message):
    if not ok:
        raise ValueError(message)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return json.loads(path.read_text())

def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

def verify_list(index, root):
    names = set()
    for line in index.read_text().splitlines():
        h, rel = line.split("  ", 1)
        p = root / rel
        need(rel not in names and p.is_file() and not p.is_symlink() and digest(p) == h, rel)
        names.add(rel)
    return names

def selections(log, group):
    text = log.read_text(errors="strict")
    want = [group["parent"]] + group["subtests"]
    starts = re.findall(r"^=== RUN\s+(\S+)", text, re.M)
    passed = re.findall(r"^\s*--- PASS: (\S+)", text, re.M)
    need(starts == want and sorted(passed) == sorted(want) and len(set(want)) == len(want), "selection " + log.name)
    need(text.rstrip().endswith("\nPASS") and not any(s in text for s in
         ("--- FAIL:", "--- SKIP:", "no tests to run", "WARNING: DATA RACE", "panic:")), "incomplete " + log.name)
    return starts

def verify_files(items):
    live = [x["data"][:3] for x in items if x["kind"] == "snapshot"]
    files = [x["data"] for x in items if x["kind"] == "files"]
    for case, label, path, records, phase in files:
        need(set(records) == {"main","main-wal","main-shm","main.owner.lock"}, "file set")
        closed = label in ("linked", "OpenOwned", "AcquireControllerOwnership", "released")
        need(phase == ("quiescent" if closed else "live"), "fixture phase " + label)
    need([f[:3] for f in files if f[4] == "live"] == live, "live file coverage")

def verify_targets(main, group):
    # Pair each raw target with the next closed-fixture observation in trace order.
    actual = [(x["kind"], x["data"]) for x in main if x["kind"] == "target" or
              (x["kind"] == "files" and x["data"][4] == "quiescent")]
    expected = []
    for case in group["subtests"]:
        paths = {x["data"][2] for x in main if x["kind"] == "snapshot" and x["data"][0] == case}
        need(len(paths) == 1, case + " fixture path")
        path = paths.pop()
        if not case.endswith("/normal"):
            for label in ("linked", "OpenOwned", "AcquireControllerOwnership"):
                expected.extend([("target", case, path, label), ("files", case, path, label)])
        expected.append(("files", case, path, "released"))
    need(len(actual) == len(expected), "S5 closed observation count")
    for (kind, data), (want, case, path, label) in zip(actual, expected):
        need(kind == want, case + " target ordering")
        if kind == "target":
            initial = label == "linked"
            need(data[0] == ("before" if initial else label) and len(data) == (3 if initial else 4),
                 case + " target checkpoint")
            if initial:
                baseline = data[1:3]
                for f in baseline:
                    need(set(f) == {"Exists","Dev","Ino","Links","Size","Mode","Digest"} and
                         f["Exists"] is True and re.fullmatch("[0-9a-f]{64}", f["Digest"]), case + " file record")
                need(baseline[0]["Links"] == 2 and
                     (baseline[0] == baseline[1]) == case.endswith("/ledger"), case + " link identity")
            need(data[1:3] == baseline, case + " target or ledger changed at " + label)
        else:
            need(data[:3] == [case,label,path], case + " closed checkpoint")
            if label != "released":
                need([data[3]["main.owner.lock"], data[3]["main"]] == baseline, case + " alias or ledger mismatch")

def verify_trace(out, record, group):
    pid = record["pid"]
    def trace(p):
        items = rows(out / ("trace-%d.jsonl" % p))
        need(items and all(x["pid"] == p and x["utc"] for x in items), "trace pid")
        verify_files(items)
        return items
    main = trace(pid)
    def events(kind):
        return [x["data"] for x in main if x["kind"] == kind]
    starts, ends = events("spawn"), events("wait")
    acks = events("ack")
    matrix = load(HERE / "matrix.json")
    roles = matrix["helpers"][group["schedule"]]
    need([[s[0].split("/")[-1],s[1]] for s in starts] == roles and len(ends)==len(starts), "helper selection")
    pids = [pid]
    for (case,role,child,path,pg), (label,waited,code,sig,death) in zip(starts,ends):
        need(pg == pid and child == waited and case == label and child not in pids, "wait correlation")
        child_trace = trace(child)
        need(child_trace[0]["kind"] == "helper" and child_trace[0]["data"] == [role,pid,pid,path], "helper group")
        replies=[x.split()[0] for i,x in acks if i==child]
        need(replies==matrix["replies"][role],"helper acknowledgments "+role)
        if role == "overlap":
            observed=[x["kind"] for x in child_trace]
            need(observed.index("observer") < observed.index("readback") < observed.index("denial"),"S2 child order")
        if role == "death":
            need(events("designated-death")==[child],"designated death identity")
            ready=[e["data"][3] for e in child_trace if e["kind"]=="snapshot" and e["data"][1]=="death-ready"]
            need(ready==[s[3] for s in events("snapshot") if s[1]=="before-death"],"owner durability")
            need(death and sig == signal.SIGKILL and code == -1, "owner wait status")
        else:
            need(not death and code == 0, "unexpected helper termination")
        pids.append(child)
    tables = set(matrix["tables"])
    snaps = events("snapshot")
    need(len(snaps)*2==len(events("pragma")) and len(snaps)==len(events("integrity")), "integrity coverage")
    for (case,label,path,state), result in zip(snaps,events("integrity")):
        need(set(state)==tables and result==[label,"ok",0], "snapshot schema or integrity")
        need(all(t["Columns"] and all(len(r)==len(t["Columns"]) for r in t["Rows"]) for t in state.values()),"row width")
    for case in group["subtests"]:
        observed = [s[1] for s in snaps if s[0]==case]
        need(observed == matrix["checkpoints"][group["schedule"]][case.split("/")[-1]],case+" checkpoints")
    need(len(events("files"))>=len(snaps), "missing file observations")
    for i,(case,label,path,state) in enumerate(snaps):
        need(events("pragma")[i*2:i*2+2]==[[label,"PRAGMA integrity_check",[["ok"]]],[label,"PRAGMA foreign_key_check",[]]],"pragma results")
        need(any(r[:3]==[case,label,path] and set(r[3])=={"main","main-wal","main-shm","main.owner.lock"} for r in events("files")),"file observations")
    if group["schedule"]=="S5":
        verify_targets(main, group)
        need(len(events("metadata"))==3 and len(events("target"))==6 and len(events("denial"))==4,"S5 controls")
    if group["schedule"]=="S2":
        order=[x["kind"] for x in main]
        need(order.index("observer")<order.index("readback")<order.index("denial"),"S2 parent order")
    bycase = {(case.split("/")[-1], label): state for case,label,_,state in snaps}
    for case in group["subtests"]:
        sub = case.split("/")[-1]
        for pair in matrix["equal"][group["schedule"]].get(sub,[]):
            need(bycase[sub,pair[0]]==bycase[sub,pair[1]],case+" row mismatch")
    return pids


def reconcile(out,stage):
    auth = load(out/"approval.json")
    matrix = load(HERE/"matrix.json")
    cases = {g["schedule"]:g for g in load(HERE/"cases.json")["selections"]}
    need(stage == auth["stage"] and not (out/"STOP.json").exists(), "stage stopped")
    need(auth["candidate"]==matrix["candidate"] and auth["admin"]==matrix["admin"]
         and auth["freeze"]==digest(HERE/"frozen.sha256"), "identity")
    cmds, procs = rows(out/"executions.jsonl"),rows(out/"processes.jsonl")
    need(len(cmds)==len(procs)==len(matrix[stage])==len({p["pid"] for p in procs}),
         "command inventory")
    work=auth["work"]
    names, pids, selected = [], [], []
    for spec,c,p in zip(matrix[stage],cmds,procs):
        key=spec["id"]
        need(c["id"]==key and c["work"]==work and all(c[k]==p[k] for k in
             ("id","pid","pgid","exit","gone","interrupted","first","action","cleanup_errors"))
             and p["pid"]==p["pgid"] and p["exit"]==0 and p["gone"] is True
             and p["interrupted"] is False and p["first"] is None and p["action"] is None
             and p["cleanup_errors"]==[] and c["recording_errors"]==[],key+" process")
        need(c["argv"]==[x.replace("{work}",work).replace("{packet}",auth["out"])
                         for x in spec["argv"]],key+" argv")
        log=out/(key+".log")
        need(c["sha256"]==digest(log) and c["environment"]==load(out/"environment.json"),
             key+" ledger")
        if stage=="guest":
            need(c["before"]==c["after"]==auth["binary"],key+" identity")
            found=selections(log,cases[key])
            selected.append(dict(id=key,names=found))
            names.extend(found)
            pids.extend(verify_trace(out,c,cases[key]))
    clean=load(out/"cleanup.json")
    need(clean["completed"] and not clean["errors"] and
         clean["groups"]==[p["pgid"] for p in procs],"cleanup")
    if stage=="guest":
        need(not any(clean[k] for k in ("work_exists","fixture_exists","binary_retained")),
             "remaining scratch")
        need(load(out/"received.json")==load(out/"before-removal.json") and
             load(out/"received.json")["sha256"]==auth["binary"],"guest hashes")
        need(rows(out/"selections.jsonl")==selected and len(set(names))==len(names)==18,
             "selection ledger")
        need(len(set(pids))==len(pids)==13 and set(out.glob("trace-*.jsonl"))==
             {out/f"trace-{pid}.jsonl" for pid in pids},"trace inventory")
        snaps=0
        for pid in pids:
            events=rows(out/f"trace-{pid}.jsonl")
            states=[e["data"] for e in events if e["kind"]=="snapshot"]
            snaps+=len(states)
            need(all(set(s[3])==set(matrix["tables"]) for s in states),"table coverage")
            need([e["data"] for e in events if e["kind"]=="pragma"]==
                 [r for s in states for r in ([s[1],"PRAGMA integrity_check",[["ok"]]],
                                              [s[1],"PRAGMA foreign_key_check",[]])],"pragmas")
        need(snaps==61,"snapshot count")
    else:
        need(clean["binary_retained"] and load(out/"artifact.json")["machine"]==62,"artifact")
    return dict(stage=stage,commands=len(cmds),trace_count=len(pids),review="pending")


def joined(root):
    """Offline comparison of retrieved seals, outer records and transport ledger."""
    verify_list(HERE/"frozen.sha256",HERE)
    stages={}
    for stage in ("build","guest"):
        out=root/stage
        index=out/"manifest.sha256"
        need(verify_list(index,out)|{index.name}=={p.name for p in out.iterdir()},"inventory")
        outer=load(root/(stage+"-exit.json"))
        need(outer["exit"]==load(out/"status.json")["expected_exit"]==0 and
             outer["stdout"].strip()==stage+" "+digest(index),stage+" exit")
        need(reconcile(out,stage)==load(out/"reconciliation.json"),stage+" mechanical checks")
        stages[stage]=load(out/"approval.json")
    a,b=stages["build"],stages["guest"]
    need(a["attempt"]==b["attempt"] and a["attempt"] and a["one_attempt"] is True
         and b["one_attempt"] is True,"attempt")
    h=load(root/"build"/"artifact.json")["sha256"]
    tr=load(root/"transport.json")
    need(h==tr["dispatch"]==tr["receipt"]==b["binary"]==tr["local_before_removal"]
         and tr["guest_seal"]==digest(root/"guest"/"manifest.sha256")
         and tr["attempt"]==a["attempt"] and tr["transfer_exit"]==tr["retrieve_exit"]==0
         and tr["local_removed"] is True,"cross-host reconciliation")
    print("Mechanical reconciliation complete. Independent evidence review required.")


if __name__=="__main__":
    import sys
    need(len(sys.argv)==2,"retrieved evidence root")
    joined(Path(sys.argv[1]))
