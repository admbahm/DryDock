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

def reconcile(out, sealed=False):
    frozen = verify_list(out/"frozen.sha256",out)
    need(frozen==verify_list(HERE/"frozen.sha256",HERE) and digest(out/"frozen.sha256")==digest(HERE/"frozen.sha256"), "freeze mismatch")
    need(not (out/"STOP.txt").exists(),"stopped")
    plan = load(HERE/"matrix.json")
    cases = {s["schedule"]:s for s in load(HERE/"expected.json")["selections"]}
    commands, processes = rows(out/"executions.jsonl"),rows(out/"processes.jsonl")
    need([c["id"] for c in commands] == [c["id"] for c in plan["commands"]], "command inventory")
    need(len(commands)==len(processes)==len(set(r["pid"] for r in processes)), "process inventory")
    need(digest(out/"overlay.json")==digest(HERE/"overlay.template.json")==load(out/"overlay-id.json")["sha256"],"overlay identity")
    binary = load(out/"binary.json")
    need(binary["build"]=="build" and re.fullmatch("[0-9a-f]{64}",binary["sha256"]), "build ledger")
    names, pids, tests = [], [], []
    for spec, c, p in zip(plan["commands"],commands,processes):
        key=c["id"]
        need(all(c[k]==p[k] for k in ("id","pid","pgid","exit")) and c["pid"]==c["pgid"] and p["gone"] is True and c["exit"]==0, key+" process")
        need(all(c[k] == p[k] for k in ("gone","interrupted","first","action","cleanup_errors")) and
             p["interrupted"] is False and p["first"] is None and p["action"] is None and p["cleanup_errors"] == [] and
             c["recording_errors"] == [], key + " interrupted or incomplete")
        need(c["argv"]==[s.replace("{work}",c["work"]).replace("{packet}",str(out)).replace("{repo}",plan["repo"]) for s in spec["argv"]],key+" argv")
        path=out/(key+".log")
        need(digest(path)==c["sha256"],key+" log")
        if key in cases:
            need(binary["sha256"]==c["before"]==c["after"],key+" binary")
            names.extend(selections(path,cases[key]))
            tests.append(key)
            pids.extend(verify_trace(out,c,cases[key]))
    need(rows(out/"selections.jsonl")==[dict(id=k,names=[cases[k]["parent"]]+cases[k]["subtests"]) for k in tests],"selection ledger")
    need(tests==list(cases) and len(names)==len(set(names))==18,"case count")
    need(len(pids)==len(set(pids)) and set(out.glob("trace-*.jsonl"))=={out/("trace-%d.jsonl"%p) for p in pids},"helper ledger")
    clean=load(out/"cleanup.json")
    need(clean["groups"]==[p["pgid"] for p in processes] and clean["remaining"]==[] and clean["fixtures"]==[] and clean["removed"] and clean["completed"],"cleanup")
    if sealed:
        need(load(out/"runner-status.json")["expected_exit"]==0,"final status")
        listed=verify_list(out/"manifest.sha256",out)
        need(listed|{"manifest.sha256"}=={x.name for x in out.iterdir()},"packet inventory")
    return dict(commands=len(commands),parents=len(tests),subtests=len(names)-len(tests),helpers=len(pids)-len(tests),mechanical_checks="complete",owner_disposition="pending")

if __name__=="__main__":
    import sys
    print(json.dumps(reconcile(Path(sys.argv[1]).resolve(),sealed=True)))

