"""Outer capture only. Requires a separate authorized stage record."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def save(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, sort_keys=True)


def launch(stage, approval):
    if stage not in ("build", "guest"):
        raise ValueError("stage")
    os.umask(0o077)
    here = Path(__file__).resolve().parent
    auth = json.loads(approval.read_text())
    index = here/"frozen.sha256"
    if auth["stage"] != stage or hashlib.sha256(index.read_bytes()).hexdigest() != auth["freeze"]:
        raise ValueError("stage identity")
    root = Path(auth["out"]).parent
    if Path(auth["out"]).name != stage or not root.is_dir():
        raise ValueError("stage output")
    args = [sys.executable, "-E", "-s", "-B", str(here/"runner.py"),stage,str(approval)]
    base = dict(argv=args, cwd=str(Path.cwd()), start=now(), parent=os.getpid(),
                group=os.getpgrp(), stage=stage)
    start = time.monotonic_ns()
    save(root/(stage+"-launch.json"),base)
    stdout, stderr = [root/(stage+suffix) for suffix in ("-stdout.log","-stderr.log")]
    with stdout.open("xb") as so, stderr.open("xb") as se:
        process = subprocess.Popen(args, stdout=so, stderr=se)
        code = process.wait()
    save(root/(stage+"-exit.json"), dict(base, pid=process.pid, exit=code, end=now(),
         elapsed_ns=time.monotonic_ns()-start, stdout=stdout.read_text(errors="replace"),
         stderr_sha256=hashlib.sha256(stderr.read_bytes()).hexdigest()))
    raise SystemExit(code if code >= 0 else 1)


if __name__ == "__main__":
    launch(sys.argv[1],Path(sys.argv[2]).resolve(strict=True))
